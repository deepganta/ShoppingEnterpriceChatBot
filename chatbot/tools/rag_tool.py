"""RAG (Retrieval-Augmented Generation) tool for fetching relevant policy chunks.

This module implements a three-stage retrieval pipeline:

  Stage 1 — Hybrid Search (Azure AI Search):
    BM25 keyword search + dense vector search run simultaneously.
    Azure AI Search merges both result sets using Reciprocal Rank Fusion (RRF)
    and returns the top-10 most relevant candidates.

  Stage 2 — Cross-encoder Reranking (Cohere Rerank v4.0-pro on Azure AI Foundry):
    All 10 candidates are sent to Cohere in a single API call. Cohere reads the
    query and each document TOGETHER (cross-encoder style), producing a true
    relevance score. The top-5 highest-scoring chunks are returned.

  Fallback — Local Keyword Search:
    When Azure credentials are absent (local development), the pipeline falls back
    to a fast keyword + entity scoring search directly over the markdown policy files.
    This ensures the chatbot runs locally without any cloud dependencies.

Cost: Stage 1 uses Azure AI Search free tier ($0). Stage 2 uses Cohere pay-per-use
($2.00 per 1,000 queries — approximately $0.002 per chat message).
"""
from __future__ import annotations

import logging
import os
import re
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from langchain_openai import AzureOpenAIEmbeddings

from chatbot.state import ChatState

try:  # pragma: no cover - Azure search path is optional in local tests
    from azure.core.credentials import AzureKeyCredential
    from azure.search.documents import SearchClient
    from azure.search.documents.models import VectorizedQuery
except ImportError:  # pragma: no cover - optional dependency
    AzureKeyCredential = None  # type: ignore[assignment]
    SearchClient = None  # type: ignore[assignment]
    VectorizedQuery = None  # type: ignore[assignment]

try:  # pragma: no cover - Cohere path is optional in local tests
    import cohere
except ImportError:  # pragma: no cover - optional dependency
    cohere = None  # type: ignore[assignment]


load_dotenv()

LOGGER = logging.getLogger(__name__)

# Common English words that add no signal to keyword matching.
# Filtering these ensures scores reflect semantic content words only.
STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "can",
    "do",
    "for",
    "how",
    "i",
    "is",
    "me",
    "my",
    "of",
    "on",
    "the",
    "to",
    "what",
    "your",
}


def _project_root() -> Path:
    """Returns the absolute path to the repository root (two levels above this file)."""
    return Path(__file__).resolve().parents[2]


def _policies_root(policies_dir: str | None = None) -> Path:
    """Returns the absolute path to the policies directory.

    Args:
        policies_dir: Optional override path. When None, resolves to
            ``<project_root>/policies``.

    Returns:
        Absolute Path to the policies directory.
    """
    return Path(policies_dir) if policies_dir else _project_root() / "policies"


def _build_embeddings_client() -> AzureOpenAIEmbeddings:
    """Constructs an Azure OpenAI embeddings client from environment variables.

    Used by both the indexer (to embed policy chunks at index time) and
    the RAG tool (to embed the customer query at retrieval time).

    Returns:
        A configured ``AzureOpenAIEmbeddings`` instance pointing to the
        ``text-embedding-3-large`` deployment (or whichever model is set in
        ``AZURE_OPENAI_EMBEDDING_DEPLOYMENT``).
    """
    return AzureOpenAIEmbeddings(
        azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
        api_key=os.environ["AZURE_OPENAI_API_KEY"],
        api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-05-01-preview"),
        azure_deployment=os.environ["AZURE_OPENAI_EMBEDDING_DEPLOYMENT"],
    )


def _build_search_client() -> SearchClient:
    """Constructs an Azure AI Search client from environment variables.

    Also used by ``chatbot/indexer.py`` to upload document chunks.

    Returns:
        A configured ``SearchClient`` pointed at the ``AZURE_SEARCH_INDEX_NAME`` index.

    Raises:
        RuntimeError: If the ``azure-search-documents`` package is not installed.
    """
    if SearchClient is None or AzureKeyCredential is None:  # pragma: no cover - import guard
        raise RuntimeError("azure-search-documents is not installed.")
    return SearchClient(
        endpoint=os.environ["AZURE_SEARCH_ENDPOINT"],
        index_name=os.getenv("AZURE_SEARCH_INDEX_NAME", "atoz-policies"),
        credential=AzureKeyCredential(os.environ["AZURE_SEARCH_API_KEY"]),
    )


def _should_use_azure_search() -> bool:
    """Returns True only when all Azure Search AND OpenAI env vars are set AND SDK is installed.

    All six conditions must be satisfied simultaneously:
    - Azure OpenAI endpoint, key, and embedding deployment (needed to embed the query)
    - Azure AI Search endpoint, key, and index name (needed to query the index)
    - ``azure-search-documents`` SDK importable at runtime

    When any condition is false the pipeline silently falls back to local keyword search,
    allowing the chatbot to run in development without cloud credentials.

    Returns:
        True if the full Azure RAG path can be safely executed, False otherwise.
    """
    return bool(
        os.getenv("AZURE_OPENAI_ENDPOINT")
        and os.getenv("AZURE_OPENAI_API_KEY")
        and os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT")
        and os.getenv("AZURE_SEARCH_ENDPOINT")
        and os.getenv("AZURE_SEARCH_API_KEY")
        and os.getenv("AZURE_SEARCH_INDEX_NAME")
        and SearchClient is not None
        and VectorizedQuery is not None
        and AzureKeyCredential is not None
    )


def _split_sections(file_path: Path) -> list[dict[str, str]]:
    """Splits a markdown policy file into section-level chunks.

    Uses ``##`` headers as chunk boundaries. The section title is kept paired
    with its body so each chunk carries full context for embedding and retrieval.
    Content before the first ``##`` header is returned as an "Introduction" chunk.

    Args:
        file_path: Absolute path to the ``.md`` file to split.

    Returns:
        List of dicts, each with keys ``"section"`` (title string) and
        ``"text"`` (body string). Empty sections are skipped.
    """
    text = file_path.read_text(encoding="utf-8")
    parts = re.split(r"(?m)^##\s+", text)
    sections: list[dict[str, str]] = []
    if not parts:
        return sections

    if parts[0].strip():
        sections.append({"section": "Introduction", "text": parts[0].strip()})

    for part in parts[1:]:
        lines = part.splitlines()
        if not lines:
            continue
        section_title = lines[0].strip()
        body = "\n".join(lines[1:]).strip()
        if body:
            sections.append({"section": section_title, "text": body})
    return sections


def _keyword_tokens(query: str, entities: dict[str, Any]) -> set[str]:
    """Extracts meaningful keyword tokens from a query and any extracted entities.

    Tokenises the query to lowercase alphanumeric words, removes stopwords and
    very short tokens (≤2 chars), then augments with tokens from the extracted
    product name entity. This gives the local fallback search a richer signal.

    Args:
        query: The customer's sanitised message.
        entities: Dict of entities extracted by the LLM judge (e.g. ``{"product_name": "laptop"}``).

    Returns:
        Set of meaningful keyword strings ready for scoring against policy text.
    """
    tokens = {
        token
        for token in re.findall(r"[a-z0-9']+", query.lower())
        if len(token) > 2 and token not in STOPWORDS
    }
    product_name = entities.get("product_name")
    if product_name:
        tokens.update(token for token in re.findall(r"[a-z0-9']+", str(product_name).lower()) if len(token) > 2)
    return tokens


def _local_keyword_search(query: str, entities: dict[str, Any], policies_dir: str | None = None) -> list[dict[str, Any]]:
    """Fallback keyword search over local markdown policy files.

    Scores every section of every policy file against the query tokens.
    Scoring rules:
    - +1.0 per query token found anywhere in the chunk text
    - +3.0 if the extracted product name appears in the chunk (strong signal)
    - +2.0 if query contains "return" and section title is "Return Eligibility"
    - +2.0 if query contains "refund" and section title is "Refund Details"

    If nothing scores above zero, returns the first section of ``policy_index.md``
    as a safe fallback so the LLM always receives some context.

    Args:
        query: The customer's sanitised message.
        entities: Entities extracted by the LLM judge (used for product name boost).
        policies_dir: Optional override path to the policies directory.

    Returns:
        Up to 5 highest-scoring chunk dicts, each with keys:
        ``source_file``, ``section``, ``text``, ``score``.
    """
    policies_root = _policies_root(policies_dir)
    tokens = _keyword_tokens(query, entities)
    chunks: list[dict[str, Any]] = []

    for file_path in policies_root.rglob("*.md"):
        relative_path = file_path.relative_to(_project_root()).as_posix()
        for section in _split_sections(file_path):
            haystack = f"{relative_path} {section['section']} {section['text']}".lower()
            score = 0.0
            for token in tokens:
                if token in haystack:
                    score += 1.0
            if entities.get("product_name") and str(entities["product_name"]).lower() in haystack:
                score += 3.0
            if "return" in tokens and "return eligibility" in section["section"].lower():
                score += 2.0
            if "refund" in tokens and "refund details" in section["section"].lower():
                score += 2.0
            if score <= 0:
                continue
            chunks.append(
                {
                    "source_file": relative_path,
                    "section": section["section"],
                    "text": section["text"],
                    "score": round(score, 2),
                }
            )

    if not chunks:
        # Nothing scored — return the master policy index as a safe fallback so
        # the response generator always receives at least one context document.
        fallback_file = policies_root / "policy_index.md"
        if fallback_file.exists():
            fallback_section = _split_sections(fallback_file)[0]
            return [
                {
                    "source_file": fallback_file.relative_to(_project_root()).as_posix(),
                    "section": fallback_section["section"],
                    "text": fallback_section["text"],
                    "score": 0.1,
                }
            ]
        return []

    chunks.sort(key=lambda item: item["score"], reverse=True)
    return chunks[:5]


def _azure_hybrid_search(
    query: str,
    embeddings_client: AzureOpenAIEmbeddings,
    search_client: SearchClient,
    top_k: int = 10,
) -> list[dict[str, Any]]:
    """Stage 1 of the RAG pipeline: hybrid BM25 + vector search with RRF merging.

    Sends two parallel queries to Azure AI Search:
    - ``search_text``: BM25 keyword search over the ``text`` field
    - ``vector_queries``: dense kNN vector search over ``content_vector``

    Azure AI Search merges both result sets internally using Reciprocal Rank Fusion
    (RRF), which sums ``1 / (60 + rank)`` across both lists and re-ranks by combined
    score. This is more accurate than either approach alone because it captures both
    exact keyword matches and semantic similarity.

    Args:
        query: The customer's sanitised message (used as both the keyword query
            and the text to embed for vector search).
        embeddings_client: Pre-built Azure OpenAI embeddings client.
        search_client: Pre-built Azure AI Search client pointed at the policy index.
        top_k: Number of candidates to retrieve. Defaults to 10 for Cohere reranking.

    Returns:
        Up to ``top_k`` chunk dicts with keys: ``source_file``, ``section``,
        ``text``, ``score`` (the RRF-merged @search.score from Azure).

    Raises:
        RuntimeError: If ``VectorizedQuery`` is unavailable (SDK not installed).
    """
    if VectorizedQuery is None:  # pragma: no cover - import guard
        raise RuntimeError("VectorizedQuery is unavailable because azure-search-documents is not installed.")

    query_vector = embeddings_client.embed_query(query)
    results = search_client.search(
        search_text=query,
        vector_queries=[
            VectorizedQuery(
                vector=query_vector,
                k_nearest_neighbors=top_k,
                fields="content_vector",
                kind="vector",
                # exhaustive=True forces exact kNN scan instead of approximate HNSW,
                # giving higher recall at the cost of slightly more compute.
                exhaustive=True,
            )
        ],
        select=["source_file", "section", "text"],
        top=top_k,
    )
    return [
        {
            "source_file": result["source_file"],
            "section": result["section"],
            "text": result["text"],
            "score": float(result.get("@search.score", 0.0)),
        }
        for result in results
    ]


def _normalize_cohere_base_url(endpoint: str) -> str:
    """Strips path suffixes added by Azure AI Foundry from the Cohere endpoint URL.

    Azure AI Foundry provides endpoints in the form:
        ``https://name.region.inference.ai.azure.com/v1/rerank``

    The Cohere Python SDK appends its own ``/v1/rerank`` path, so passing the full
    Azure URL would result in a doubled path. This function strips any trailing
    ``/v1/rerank``, ``/rerank``, or ``/v1`` suffixes to produce a clean base URL.

    Args:
        endpoint: The raw endpoint URL from ``COHERE_RERANK_ENDPOINT``.

    Returns:
        The base URL with path suffixes removed, suitable for ``cohere.Client(base_url=...)``.
    """
    normalized = endpoint.rstrip("/")
    normalized = re.sub(r"/v1/rerank/?$", "", normalized)
    normalized = re.sub(r"/rerank/?$", "", normalized)
    normalized = re.sub(r"/v1/?$", "", normalized)
    return normalized


def _cohere_rerank(
    query: str,
    candidates: list[dict[str, Any]],
    top_k: int = 5,
) -> list[dict[str, Any]]:
    """Stage 2 of the RAG pipeline: cross-encoder reranking via Cohere Rerank v4.0-pro.

    Takes the top-10 candidates from hybrid search and re-scores them using Cohere's
    cross-encoder model. Unlike bi-encoder similarity (which encodes query and document
    separately), the cross-encoder reads query + document TOGETHER in a single forward
    pass, producing a more accurate relevance score.

    All candidates are scored in a single API call ($0.002 per call at our volume).

    Graceful fallback: If Cohere credentials are absent or the API call fails, candidates
    are returned sorted by their original hybrid score so the pipeline never crashes.

    Args:
        query: The customer's sanitised message.
        candidates: List of chunk dicts from ``_azure_hybrid_search`` (up to 10).
        top_k: Number of top results to return after reranking. Defaults to 5.

    Returns:
        Up to ``top_k`` chunk dicts sorted by Cohere relevance score (descending).
        Each dict contains the original chunk fields plus ``score`` (Cohere relevance)
        and ``rerank_position`` (the candidate's original index before reranking).
    """
    if not candidates:
        return candidates

    endpoint = os.getenv("COHERE_RERANK_ENDPOINT")
    api_key = os.getenv("COHERE_RERANK_API_KEY")
    model = os.getenv("COHERE_RERANK_MODEL", "Cohere-rerank-v4.0-pro")

    # Fall back to original hybrid scores if Cohere is not configured or SDK missing.
    if not endpoint or not api_key or cohere is None:
        return sorted(candidates, key=lambda candidate: candidate["score"], reverse=True)[:top_k]

    base_url = _normalize_cohere_base_url(endpoint)
    client = cohere.Client(api_key=api_key, base_url=base_url)
    # Combine section title + body so Cohere sees full context for each chunk.
    documents = [f"{candidate['section']}: {candidate['text']}" for candidate in candidates]

    try:
        response = client.rerank(
            model=model,
            query=query,
            documents=documents,
            top_n=top_k,
        )
    except Exception as exc:  # pragma: no cover - networked path not exercised in local tests
        LOGGER.warning("Cohere rerank failed, using original hybrid scores: %s", exc)
        return sorted(candidates, key=lambda candidate: candidate["score"], reverse=True)[:top_k]

    reranked: list[dict[str, Any]] = []
    for result in response.results:
        chunk = candidates[result.index]
        reranked.append(
            {
                **chunk,
                "score": float(result.relevance_score),
                # rerank_position records the candidate's original index for debugging.
                "rerank_position": result.index,
            }
        )
    return reranked


def retrieve_policy(state: ChatState, policies_dir: str | None = None) -> list[dict[str, Any]]:
    """Main entry point for policy retrieval — orchestrates the full three-stage pipeline.

    Flow:
        1. Read ``sanitized_message`` (or ``raw_message``) and ``entities`` from state.
        2. If Azure credentials are fully configured → run hybrid search (Stage 1)
           then Cohere reranking (Stage 2) → return top-5 chunks.
        3. If Azure is unavailable or any step fails → fall back to local keyword
           search and log a warning (never raises, never returns empty on fallback).

    Args:
        state: The LangGraph ``ChatState`` dict. Reads: ``sanitized_message``,
            ``raw_message``, ``entities``.
        policies_dir: Optional override path to the policies directory. Used by
            tests to point at a specific fixture directory.

    Returns:
        List of up to 5 chunk dicts, each containing:
        ``source_file`` (str), ``section`` (str), ``text`` (str), ``score`` (float).
        The response generator (TASK-006) uses these chunks as grounding context.
    """
    query = state.get("sanitized_message") or state.get("raw_message") or ""
    entities = state.get("entities", {})

    if _should_use_azure_search():
        try:
            embeddings_client = _build_embeddings_client()
            search_client = _build_search_client()
            # Stage 1: hybrid BM25 + vector search → top 10 candidates via RRF
            candidates = _azure_hybrid_search(query, embeddings_client, search_client, top_k=10)
            # Stage 2: cross-encoder reranking → final top 5
            return _cohere_rerank(query, candidates, top_k=5)
        except Exception as exc:
            LOGGER.warning("Azure RAG pipeline failed, using local fallback: %s", exc)

    return _local_keyword_search(query, entities, policies_dir=policies_dir)
