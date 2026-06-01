from __future__ import annotations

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


load_dotenv()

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
    return Path(__file__).resolve().parents[2]


def _policies_root(policies_dir: str | None = None) -> Path:
    return Path(policies_dir) if policies_dir else _project_root() / "policies"


def _should_use_azure_search() -> bool:
    return bool(
        os.getenv("AZURE_SEARCH_ENDPOINT")
        and os.getenv("AZURE_SEARCH_API_KEY")
        and os.getenv("AZURE_SEARCH_INDEX_NAME")
        and SearchClient is not None
        and VectorizedQuery is not None
        and AzureKeyCredential is not None
    )


def _split_sections(file_path: Path) -> list[dict[str, str]]:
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


def _azure_vector_search(query: str) -> list[dict[str, Any]]:  # pragma: no cover - Azure path is optional in local tests
    endpoint = os.environ["AZURE_SEARCH_ENDPOINT"]
    api_key = os.environ["AZURE_SEARCH_API_KEY"]
    index_name = os.getenv("AZURE_SEARCH_INDEX_NAME", "shopsmart-policies")

    embeddings = AzureOpenAIEmbeddings(
        azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
        api_key=os.environ["AZURE_OPENAI_API_KEY"],
        api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-05-01-preview"),
        azure_deployment=os.environ["AZURE_OPENAI_EMBEDDING_DEPLOYMENT"],
    )
    query_vector = embeddings.embed_query(query)

    vector_query = VectorizedQuery(
        vector=query_vector,
        k_nearest_neighbors=int(os.getenv("RAG_TOP_K", "5")),
        fields="content_vector",
        kind="vector",
        exhaustive=True,
    )

    client = SearchClient(endpoint=endpoint, index_name=index_name, credential=AzureKeyCredential(api_key))
    results = client.search(
        search_text=query,
        vector_queries=[vector_query],
        select=["source_file", "section", "text"],
        top=int(os.getenv("RAG_TOP_K", "5")),
    )

    chunks: list[dict[str, Any]] = []
    for result in results:
        chunks.append(
            {
                "source_file": result.get("source_file", ""),
                "section": result.get("section", ""),
                "text": result.get("text", ""),
                "score": float(result.get("@search.score", 0.0)),
            }
        )
    return chunks


def retrieve_policy(state: ChatState, policies_dir: str | None = None) -> list[dict[str, Any]]:
    query = state.get("sanitized_message") or state.get("raw_message") or ""
    entities = state.get("entities", {})

    if _should_use_azure_search():
        try:
            return _azure_vector_search(query)
        except Exception:
            pass

    return _local_keyword_search(query, entities, policies_dir=policies_dir)

