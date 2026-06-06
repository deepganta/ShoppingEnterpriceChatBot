"""Defines the shared state dictionary for the LangGraph chatbot pipeline.

This module contains the `ChatState` TypedDict, which represents the memory
object that flows through every node in the graph. It is updated incrementally
as the message passes through sanitization, authentication, routing, and tool execution.
"""
from __future__ import annotations

from typing import Any, TypedDict


class ChatState(TypedDict, total=False):
    # Input
    # Set by: User input. Read by: sanitizer_node, judge_node, rag_tool.
    raw_message: str 
    # Set by: sanitizer_node after passing all checks. Read by: judge_node, rag_tool.
    sanitized_message: str 
    # "pass" | "blocked". Set by: sanitizer_node. Read by: graph conditional edges.
    sanitization_status: str 
    # Populated if blocked. Set by: sanitizer_node. Read by: logging/debugging.
    sanitization_block_reason: str 

    # Auth
    # Set at login/session start. Read by: auth_guard_node, sql_tool.
    customer_id: str 
    # Set at login. Read by: sanitizer_node (for cross-user probe checks).
    customer_email: str 
    # Dict containing {first_name, loyalty_tier, total_orders}. Set by: auth_guard_node. Read by: response generator.
    customer_context: dict[str, Any] 
    # "authenticated" | "unauthenticated". Set by: auth_guard_node. Read by: graph conditional edges.
    auth_status: str 

    # Routing
    # "sql" | "rag" | "both" | "unknown". Set by: judge_node. Read by: graph conditional edges.
    route: str 
    # e.g., "get_orders", "check_return_eligibility". Set by: judge_node. Read by: sql_tool.
    intent: str 
    # e.g., {"product": "laptop", "order_id": "ord-002"}. Set by: judge_node. Read by: tools.
    entities: dict[str, Any] 

    # Tool outputs
    # Structured result. Set by: sql_tool, both_tools. Read by: response generator.
    sql_result: dict[str, Any] | None 
    # List of retrieved text chunks. Set by: rag_tool, both_tools. Read by: response generator.
    rag_chunks: list[dict[str, Any]] | None 

    # Final
    # The final AI reply. Set by: response generator. Read by: output_safety_node, user interface.
    generated_response: str | None 
    # Set if any node fails or blocks execution. Read by: user interface.
    error_message: str | None 
    # Set by output_safety_node if any safety check is triggered. Logged but not returned to client.
    safety_block_reason: str
    # Set by output_safety_node grounding check. Float 0.0-1.0.
    grounding_score: float
    # Prior conversation turns. Each entry: {"role": "user"|"assistant", "content": "..."}.
    # Set by: api.py on each request. Read by: judge_node, responder_node.
    conversation_history: list[dict[str, str]]
