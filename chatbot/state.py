from __future__ import annotations

from typing import Any, TypedDict


class ChatState(TypedDict, total=False):
    # Input
    raw_message: str
    sanitized_message: str
    sanitization_status: str
    sanitization_block_reason: str

    # Auth
    customer_id: str
    customer_email: str
    customer_context: dict[str, Any]
    auth_status: str

    # Routing
    route: str
    intent: str
    entities: dict[str, Any]

    # Tool outputs
    sql_result: dict[str, Any] | None
    rag_chunks: list[dict[str, Any]] | None

    # Final
    generated_response: str | None
    error_message: str | None

