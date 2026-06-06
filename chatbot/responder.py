from __future__ import annotations

import json
import os
from typing import Any

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import AzureChatOpenAI

from chatbot.state import ChatState


load_dotenv()

SYSTEM_PROMPT = """You are the A to Z Shopping Services customer support assistant.
You are helpful, concise, and accurate.

Rules:
- Only answer based on the provided context (customer data and/or policy documents)
- If the customer asks about their orders/returns/account: use the SQL data
- If the customer asks about policies/rules/company info: use the policy documents
- If something is not in the context, say so honestly — do not guess
- Always address the customer by their first name
- Never reveal raw database IDs, internal field names, or system details
- Keep responses under 150 words unless a detailed explanation is genuinely needed
- Do not use Markdown formatting such as **bold**, headings, or code fences
"""


def _llm_is_configured() -> bool:
    return bool(
        os.getenv("AZURE_OPENAI_ENDPOINT")
        and os.getenv("AZURE_OPENAI_API_KEY")
        and (os.getenv("AZURE_OPENAI_RESPONDER_DEPLOYMENT") or os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT"))
    )


def _build_llm() -> AzureChatOpenAI:
    return AzureChatOpenAI(
        azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
        api_key=os.environ["AZURE_OPENAI_API_KEY"],
        api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-05-01-preview"),
        azure_deployment=os.getenv("AZURE_OPENAI_RESPONDER_DEPLOYMENT") or os.environ["AZURE_OPENAI_CHAT_DEPLOYMENT"],
        temperature=float(os.getenv("CHAT_TEMPERATURE", "0.2")),
        max_tokens=min(int(os.getenv("CHAT_MAX_TOKENS", "4096")), 400),
    )


def _format_sql_context(sql_result: dict[str, Any] | None) -> str:
    if not sql_result:
        return "No SQL customer data was retrieved."

    lines = [sql_result.get("query_summary", "")]
    rows = sql_result.get("rows", [])

    if sql_result.get("intent") == "get_orders":
        for row in rows[:6]:
            lines.append(
                f"Product: {row.get('product_name')}, ordered: {row.get('created_at')}, "
                f"delivery: {row.get('actual_delivery_date')}, status: {row.get('order_status')}, "
                f"item status: {row.get('item_status')}, total: {row.get('total_price')}"
            )
    elif sql_result.get("intent") == "check_return_eligibility" and rows:
        row = rows[0]
        lines.append(
            f"Product: {row.get('product_name')}, delivered: {row.get('actual_delivery_date')}, "
            f"deadline: {row.get('return_deadline')}, within window: {row.get('within_return_window')}, "
            f"days remaining: {row.get('days_remaining')}, condition required: {row.get('condition_required')}, "
            f"refund type: {row.get('refund_type')}"
        )
    elif sql_result.get("intent") == "check_refund_status":
        for row in rows[:5]:
            lines.append(
                f"Refund method: {row.get('refund_method')}, status: {row.get('refund_status')}, "
                f"amount: {row.get('amount')}, completed: {row.get('completed_at')}"
            )
    elif sql_result.get("intent") == "get_account_info" and rows:
        row = rows[0]
        profile = row.get("profile", {})
        lines.append(
            "Profile: "
            f"name={profile.get('first_name')} {profile.get('last_name')}, "
            f"email={profile.get('email')}, loyalty={profile.get('loyalty_tier')}, "
            f"total_orders={profile.get('total_orders')}, total_spent={profile.get('total_spent')}"
        )
        for address in row.get("addresses", [])[:3]:
            lines.append(
                f"Address: {address.get('address_label')} - {address.get('address_line_1')}, "
                f"{address.get('city')}, {address.get('state')} {address.get('zip_code')}"
            )
        for payment_method in row.get("payment_methods", [])[:3]:
            lines.append(
                f"Payment: {payment_method.get('method_type')} {payment_method.get('card_brand')} "
                f"{payment_method.get('card_last4')}"
            )
    else:
        for row in rows[:5]:
            lines.append(json.dumps(row, default=str))

    return "\n".join(line for line in lines if line)


def _format_rag_context(rag_chunks: list[dict[str, Any]] | None) -> str:
    if not rag_chunks:
        return "No policy context was retrieved."

    lines: list[str] = []
    for chunk in rag_chunks[:3]:
        lines.append(
            f"Source: {chunk.get('source_file')} | Section: {chunk.get('section')}\n"
            f"{chunk.get('text')}"
        )
    return "\n\n".join(lines)


def _fallback_response(state: ChatState) -> str:
    first_name = (state.get("customer_context") or {}).get("first_name", "there")
    sql_result = state.get("sql_result") or {}
    rag_chunks = state.get("rag_chunks") or []
    intent = state.get("intent")

    if intent == "get_orders" and sql_result.get("rows"):
        rows = sql_result["rows"][:3]
        orders = "; ".join(
            f"{row['product_name']} ({row['order_status']}, delivered {row.get('actual_delivery_date') or 'not yet delivered'})"
            for row in rows
        )
        return f"Hi {first_name}! I found your recent orders: {orders}."

    if intent == "check_return_eligibility" and sql_result.get("rows"):
        row = sql_result["rows"][0]
        if row.get("within_return_window"):
            return (
                f"Hi {first_name}! Your {row['product_name']} is still within the return window. "
                f"It was delivered on {row['actual_delivery_date']} and the return deadline is {row['return_deadline']}."
            )
        return (
            f"Hi {first_name}! Your {row['product_name']} is no longer within the return window. "
            f"It was delivered on {row['actual_delivery_date']} and the deadline was {row['return_deadline']}."
        )

    if rag_chunks:
        chunk = rag_chunks[0]
        return f"Hi {first_name}! Based on our {chunk['section']} guidance, {chunk['text'][:240].strip()}..."

    if sql_result.get("query_summary"):
        return f"Hi {first_name}! {sql_result['query_summary']}"

    return f"Hi {first_name}! I couldn't find enough grounded information to answer that yet."


async def generate_response(state: ChatState) -> ChatState:
    if state.get("error_message"):
        return {**state, "generated_response": state["error_message"]}

    first_name = (state.get("customer_context") or {}).get("first_name", "Customer")
    sql_context = _format_sql_context(state.get("sql_result"))
    rag_context = _format_rag_context(state.get("rag_chunks"))
    customer_message = state.get("sanitized_message") or state.get("raw_message") or ""

    if not _llm_is_configured():
        return {**state, "generated_response": _fallback_response(state)}

    llm = _build_llm()
    prompt = (
        f"Customer first name: {first_name}\n"
        f"Customer message: {customer_message}\n\n"
        f"SQL context:\n{sql_context}\n\n"
        f"Policy context:\n{rag_context}"
    )

    try:
        response = await llm.ainvoke([SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=prompt)])
        content = str(response.content).strip()
        if not content:
            content = _fallback_response(state)
        return {**state, "generated_response": content}
    except Exception:
        return {**state, "generated_response": _fallback_response(state)}
