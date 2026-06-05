from __future__ import annotations

import math
import os
import re
import sys
import time
from pathlib import Path
from typing import Iterable

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from azure.core.credentials import AzureKeyCredential
from azure.core.exceptions import ResourceNotFoundError
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    HnswAlgorithmConfiguration,
    SearchField,
    SearchFieldDataType,
    SearchIndex,
    SearchableField,
    SimpleField,
    VectorSearch,
    VectorSearchProfile,
)
from dotenv import load_dotenv

from chatbot.tools.rag_tool import (
    _azure_hybrid_search,
    _build_embeddings_client,
    _build_search_client,
    _policies_root,
    _split_sections,
)


load_dotenv()

BATCH_EMBED_SIZE = 16
BATCH_UPLOAD_SIZE = 50
EMBEDDING_SLEEP_SECONDS = 0.5
REQUIRED_ENV_VARS = (
    "AZURE_OPENAI_ENDPOINT",
    "AZURE_OPENAI_API_KEY",
    "AZURE_OPENAI_EMBEDDING_DEPLOYMENT",
    "AZURE_SEARCH_ENDPOINT",
    "AZURE_SEARCH_API_KEY",
    "AZURE_SEARCH_INDEX_NAME",
)


def _validate_env_vars() -> tuple[str, ...]:
    missing = tuple(name for name in REQUIRED_ENV_VARS if not os.getenv(name))
    if missing:
        print(f"Missing required environment variables: {', '.join(missing)}", file=sys.stderr)
        sys.exit(1)
    return missing


def _build_index_client() -> SearchIndexClient:
    return SearchIndexClient(
        endpoint=os.environ["AZURE_SEARCH_ENDPOINT"],
        credential=AzureKeyCredential(os.environ["AZURE_SEARCH_API_KEY"]),
    )


def _build_index_schema(index_name: str) -> SearchIndex:
    return SearchIndex(
        name=index_name,
        fields=[
            SimpleField(name="id", type=SearchFieldDataType.String, key=True),
            SimpleField(name="source_file", type=SearchFieldDataType.String, filterable=True),
            SimpleField(name="section", type=SearchFieldDataType.String, filterable=True),
            SearchableField(name="text", type=SearchFieldDataType.String, searchable=True),
            SearchField(
                name="content_vector",
                type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                searchable=True,
                hidden=True,
                vector_search_dimensions=3072,
                vector_search_profile_name="default-profile",
            ),
        ],
        vector_search=VectorSearch(
            algorithms=[HnswAlgorithmConfiguration(name="default-hnsw")],
            profiles=[VectorSearchProfile(name="default-profile", algorithm_configuration_name="default-hnsw")],
        ),
    )


def _recreate_index(index_name: str) -> None:
    index_client = _build_index_client()
    try:
        index_client.delete_index(index_name)
        print(f"Deleted existing index '{index_name}'.")
    except ResourceNotFoundError:
        pass

    index_client.create_index(_build_index_schema(index_name))
    print(f"Created Azure AI Search index '{index_name}'.")


def _iter_batches(items: list[dict[str, object]], batch_size: int) -> Iterable[list[dict[str, object]]]:
    for start in range(0, len(items), batch_size):
        yield items[start : start + batch_size]


def _sanitize_chunk_id(relative_path: str, section_index: int) -> str:
    base = relative_path.replace("/", "_")
    sanitized = re.sub(r"[^a-zA-Z0-9_]+", "_", base).strip("_").lower()
    return f"{sanitized}_{section_index}"


def _collect_chunks(policies_dir: str | None = None) -> tuple[list[dict[str, object]], int]:
    policies_root = _policies_root(policies_dir)
    root = Path(__file__).resolve().parents[1]
    chunks: list[dict[str, object]] = []
    file_count = 0

    for file_path in sorted(policies_root.rglob("*.md")):
        file_count += 1
        relative_path = file_path.relative_to(root).as_posix()
        for section_index, section in enumerate(_split_sections(file_path), start=1):
            chunks.append(
                {
                    "id": _sanitize_chunk_id(relative_path, section_index),
                    "source_file": relative_path,
                    "section": section["section"],
                    "text": section["text"],
                }
            )

    return chunks, file_count


def _embed_chunks(chunks: list[dict[str, object]]) -> list[dict[str, object]]:
    embeddings_client = _build_embeddings_client()
    total_batches = math.ceil(len(chunks) / BATCH_EMBED_SIZE) if chunks else 0

    for batch_number, batch in enumerate(_iter_batches(chunks, BATCH_EMBED_SIZE), start=1):
        print(f"Embedding batch {batch_number}/{total_batches} ({len(batch)} chunks)...")
        texts = [f"{item['section']}: {item['text']}" for item in batch]
        vectors = embeddings_client.embed_documents(texts)
        for item, vector in zip(batch, vectors, strict=False):
            item["content_vector"] = vector
        if batch_number < total_batches:
            time.sleep(EMBEDDING_SLEEP_SECONDS)
    return chunks


def _upload_chunks(chunks: list[dict[str, object]]) -> None:
    search_client = _build_search_client()
    total_batches = math.ceil(len(chunks) / BATCH_UPLOAD_SIZE) if chunks else 0

    for batch_number, batch in enumerate(_iter_batches(chunks, BATCH_UPLOAD_SIZE), start=1):
        print(f"Uploading batch {batch_number}/{total_batches} ({len(batch)} chunks)...")
        results = search_client.upload_documents(documents=batch)
        failures = [result.key for result in results if not result.succeeded]
        if failures:
            raise RuntimeError(f"Failed to upload documents: {', '.join(failures)}")


def _run_smoke_test(index_name: str) -> list[dict[str, object]]:
    embeddings_client = _build_embeddings_client()
    search_client = _build_search_client()
    results = _azure_hybrid_search("return policy", embeddings_client, search_client, top_k=3)

    print("Smoke test query: return policy")
    if not results:
        print("WARNING: No smoke test results were returned.")
        return []

    for position, result in enumerate(results, start=1):
        print(
            f"{position}. {result['source_file']} | {result['section']} | score={result['score']:.4f}"
        )
    return results


def main() -> int:
    _validate_env_vars()
    index_name = os.getenv("AZURE_SEARCH_INDEX_NAME", "atoz-policies")

    _recreate_index(index_name)

    chunks, file_count = _collect_chunks()
    if not chunks:
        print("No policy chunks were found to index.", file=sys.stderr)
        return 1

    _embed_chunks(chunks)
    _upload_chunks(chunks)
    print(f"✓ Indexed {len(chunks)} chunks from {file_count} files into '{index_name}'")

    _run_smoke_test(index_name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
