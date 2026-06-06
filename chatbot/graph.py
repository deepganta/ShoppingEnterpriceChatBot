"""LangGraph pipeline definition.

This module constructs the `StateGraph` that manages the execution flow of the chatbot.
It defines the nodes (functions that mutate state) and conditional edges (routing logic).
"""
from __future__ import annotations

import asyncio
from pathlib import Path

from langgraph.graph import END, StateGraph

from chatbot.auth import load_customer_context
from chatbot.judge import route_message
from chatbot.responder import generate_response
from chatbot.safety import ContentSafetyChecker, output_safety_node
from chatbot.sanitizer import sanitize_input
from chatbot.state import ChatState
from chatbot.tools.rag_tool import retrieve_policy
from chatbot.tools.sql_tool import query_database


def build_graph(db_path: str) -> StateGraph:
    """Constructs and compiles the chatbot LangGraph.

    Flow:
      sanitizer_node
          ├─ blocked  → END
          └─ pass     → auth_guard_node
                           ├─ unauthenticated → END
                           └─ authenticated   → judge_node
                                                   ├─ sql    → sql_node   → responder → output_safety → END
                                                   ├─ rag    → rag_node   → responder → output_safety → END
                                                   ├─ both   → both_tools → responder → output_safety → END
                                                   └─ unknown→ rag_node   → responder → output_safety → END

    Args:
        db_path: Path to the SQLite fallback database.
        
    Returns:
        A compiled LangGraph StateGraph instance.
    """
    safety_checker = ContentSafetyChecker()
    policies_dir = str(Path(__file__).resolve().parents[1] / "policies")

    async def sanitizer_node(state: ChatState) -> ChatState:
        """Reads raw_message, applies safety/business rules, sets sanitization_status."""
        raw_message = state.get("raw_message", "")

        shield_result = await safety_checker.check_prompt_shield(raw_message)
        if shield_result["status"] == "blocked":
            return {
                **state,
                "sanitization_status": "blocked",
                "sanitization_block_reason": shield_result["reason"],
                "error_message": "We can't process that request.",
            }

        content_result = await safety_checker.check_text_content(raw_message)
        if content_result["status"] == "blocked":
            return {
                **state,
                "sanitization_status": "blocked",
                "sanitization_block_reason": content_result["reason"],
                "error_message": "We can't process that request.",
            }

        custom_result = sanitize_input(raw_message, state.get("customer_email", ""))
        if custom_result["status"] == "blocked":
            return {
                **state,
                "sanitization_status": "blocked",
                "sanitization_block_reason": custom_result["reason"],
                "error_message": "We can't process that request.",
            }

        return {
            **state,
            "sanitization_status": "pass",
            "sanitized_message": raw_message,
        }

    async def auth_guard_node(state: ChatState) -> ChatState:
        """Reads customer_id, verifies DB account status, sets auth_status and customer_context."""
        customer_id = state.get("customer_id")
        if not customer_id:
            return {
                **state,
                "auth_status": "unauthenticated",
                "error_message": "Please log in to continue.",
            }

        customer_context = load_customer_context(customer_id, db_path)
        if customer_context.get("error") == "not_found":
            return {
                **state,
                "auth_status": "unauthenticated",
                "error_message": "Please log in to continue.",
            }
        if customer_context.get("error") == "account_suspended":
            return {
                **state,
                "auth_status": "unauthenticated",
                "error_message": "This account is not active.",
            }

        return {
            **state,
            "auth_status": "authenticated",
            "customer_email": customer_context.get("email", ""),
            "customer_context": {
                "first_name": customer_context.get("first_name"),
                "loyalty_tier": customer_context.get("loyalty_tier"),
                "total_orders": customer_context.get("total_orders"),
                "total_spent": customer_context.get("total_spent"),
            },
        }

    async def judge_node(state: ChatState) -> ChatState:
        """Invokes LLM router to classify the query. Updates state with route and intent."""
        return await route_message(state)

    async def sql_node(state: ChatState) -> ChatState:
        """Executes the SQL database lookup. Updates state with sql_result."""
        sql_result = await asyncio.to_thread(query_database, state, db_path)
        return {**state, "sql_result": sql_result}

    async def rag_node(state: ChatState) -> ChatState:
        """Executes the vector/keyword policy retrieval. Updates state with rag_chunks."""
        rag_chunks = await asyncio.to_thread(retrieve_policy, state, policies_dir)
        return {**state, "rag_chunks": rag_chunks}

    async def both_tools_node(state: ChatState) -> ChatState:
        """Executes both SQL and RAG queries concurrently to minimise pipeline latency.
        
        `asyncio.gather` guarantees they run in parallel. Updates state with both results.
        """
        sql_result, rag_chunks = await asyncio.gather(
            asyncio.to_thread(query_database, state, db_path),
            asyncio.to_thread(retrieve_policy, state, policies_dir),
        )
        return {**state, "sql_result": sql_result, "rag_chunks": rag_chunks}

    async def responder_node(state: ChatState) -> ChatState:
        """Builds the grounded natural-language answer from tool outputs."""
        return await generate_response(state)

    async def output_safety_wrapper(state: ChatState) -> ChatState:
        """Validates output via Azure Content Safety checks before returning it to the user."""
        return await output_safety_node(state, safety_checker=safety_checker)

    graph = StateGraph(ChatState)
    graph.add_node("sanitizer", sanitizer_node)
    graph.add_node("auth_guard", auth_guard_node)
    graph.add_node("judge", judge_node)
    graph.add_node("sql_tool", sql_node)
    graph.add_node("rag_tool", rag_node)
    graph.add_node("both_tools", both_tools_node)
    graph.add_node("responder", responder_node)
    graph.add_node("output_safety", output_safety_wrapper)

    graph.set_entry_point("sanitizer")

    graph.add_conditional_edges(
        "sanitizer",
        lambda state: "blocked" if state.get("sanitization_status") == "blocked" else "pass",
        {"blocked": END, "pass": "auth_guard"},
    )
    graph.add_conditional_edges(
        "auth_guard",
        lambda state: "authenticated" if state.get("auth_status") == "authenticated" else "unauthenticated",
        {"authenticated": "judge", "unauthenticated": END},
    )
    graph.add_conditional_edges(
        "judge",
        lambda state: state.get("route", "rag"),
        {
            "sql": "sql_tool",
            "rag": "rag_tool",
            "both": "both_tools",
            "unknown": "rag_tool",
        },
    )

    graph.add_edge("sql_tool", "responder")
    graph.add_edge("rag_tool", "responder")
    graph.add_edge("both_tools", "responder")
    graph.add_edge("responder", "output_safety")
    graph.add_edge("output_safety", END)

    return graph.compile()
