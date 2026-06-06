"""LLM routing judge module using GPT-4o.

Implements an LLM-as-a-judge pattern to classify customer messages. Instead of fragile
keyword matching, GPT-4o determines whether the message requires querying the live SQL
database, searching the RAG policy index, or both in parallel.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_openai import AzureChatOpenAI

from chatbot.state import ChatState


load_dotenv()

# The core routing instructions passed to GPT-4o.
# It explicitly distinguishes between SQL (live data requests) and RAG (policy/rules questions)
# and defines the output schema required by the pipeline.
SYSTEM_PROMPT = """You are a routing judge for the A to Z Shopping Services customer support chatbot.

Your only job is to classify the customer's message and return a JSON object.
Never answer the question yourself — only classify it.
- When the customer uses a pronoun ("it", "this", "that") or a vague reference, resolve it from the conversation history above to determine the correct entity and intent.

Classification rules:
- "sql": The answer requires looking up or modifying this specific customer's live data
- "rag": The answer requires knowledge of policies, rules, or company information
- "both": The answer requires BOTH live customer data AND policy knowledge

Important distinctions:
- "my product history" / "products I bought" / "what did I order" = sql, intent: get_orders
- "what products do you sell" / "list your products" = sql, intent: get_catalog
- "I want to buy X" / "add X to cart" / "order X" / "I want to order X" = sql, intent: add_to_cart
- "remove X from my cart" / "delete X from cart" = sql, intent: remove_from_cart
- "what's in my cart" / "show my cart" / "view cart" = sql, intent: view_cart
- "I want to return X" / "return this" / "return my X" / "initiate a return" = sql, intent: initiate_return
- "cancel my return" / "I don't want to return it anymore" / "cancel the return" = sql, intent: cancel_return
- "can I return X" / "is X returnable" / "am I eligible to return" = both, intent: check_return_eligibility
- "how do I buy" / "how to purchase" / "how to place an order" = rag, intent: purchase_inquiry
- "what is the return policy" = rag, intent: policy_query

Always return valid JSON only. No explanation. No preamble.

Format:
{
  "route": "sql" | "rag" | "both",
  "intent": "<one of: get_orders, get_order_detail, get_catalog, add_to_cart, remove_from_cart, view_cart, initiate_return, cancel_return, check_return_eligibility, initiate_return, check_refund_status, get_account_info, policy_query, product_query, purchase_inquiry, company_query, mixed>",
  "entities": {
    "product_name": "<if mentioned>",
    "order_id": "<if mentioned>",
    "return_reason": "<one of: wrong_item, defective, damaged_in_transit, not_as_described, changed_mind, missing_parts, late_delivery, other — if the customer stated a reason>",
    "action": "<return | refund | track | cancel | buy | add_to_cart | remove_from_cart | other>"
  }
}
"""

# Fallback dictionary to forcefully map known product name mentions to their canonical entity names,
# ensuring the downstream SQL search works properly even if the LLM fails to extract exact matches.
PRODUCT_KEYWORDS = {
    "novastar x20 smartphone": "NovaStar X20 Smartphone",
    "novastar x20": "NovaStar X20 Smartphone",
    "smartphone": "NovaStar X20 Smartphone",
    "phone": "NovaStar X20 Smartphone",
    "techbook pro 15 laptop": "TechBook Pro 15 Laptop",
    "techbook pro 15": "TechBook Pro 15 Laptop",
    "laptop": "TechBook Pro 15 Laptop",
    "soundwave pro anc headphones": "SoundWave Pro ANC Headphones",
    "headphones": "SoundWave Pro ANC Headphones",
    "swiftstride runner pro shoes": "SwiftStride Runner Pro Shoes",
    "shoes": "SwiftStride Runner Pro Shoes",
    "brewmaster elite coffee maker": "BrewMaster Elite Coffee Maker",
    "coffee maker": "BrewMaster Elite Coffee Maker",
    "the art of clean code": "The Art of Clean Code",
    "book": "The Art of Clean Code",
    "ergoplus mesh office chair": "ErgoPlus Mesh Office Chair",
    "chair": "ErgoPlus Mesh Office Chair",
    "glowlab advanced skincare set": "GlowLab Advanced Skincare Set",
    "skincare": "GlowLab Advanced Skincare Set",
    "cyber quest 2025": "Cyber Quest 2025",
    "video game": "Cyber Quest 2025",
    "game": "Cyber Quest 2025",
    "steeledge pro 8-piece knife set": "SteelEdge Pro 8-Piece Knife Set",
    "knife set": "SteelEdge Pro 8-Piece Knife Set",
}


def _llm_is_configured() -> bool:
    """Checks if Azure OpenAI environment variables are present.
    
    Allows local testing pipelines to gracefully fall back when API keys are absent.
    """
    return bool(
        os.getenv("AZURE_OPENAI_ENDPOINT")
        and os.getenv("AZURE_OPENAI_API_KEY")
        and os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT")
    )


def _build_llm() -> AzureChatOpenAI:
    """Instantiates the AzureChatOpenAI client.
    
    Sets temperature=0 because the LLM is acting as a deterministic classifier,
    not a creative generator. Consistency in routing is paramount.
    """
    return AzureChatOpenAI(
        azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
        api_key=os.environ["AZURE_OPENAI_API_KEY"],
        api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-05-01-preview"),
        azure_deployment=os.environ["AZURE_OPENAI_CHAT_DEPLOYMENT"],
        temperature=0,
    )


async def _invoke_llm(message: str, history: list[dict[str, str]] | None = None) -> str | None:
    """Invokes the Azure OpenAI LLM to classify the message. Returns None if unconfigured."""
    if not _llm_is_configured():
        return None
    llm = _build_llm()
    messages: list[Any] = [SystemMessage(content=SYSTEM_PROMPT)]

    if history:
        for turn in history[-10:]:
            role = turn.get("role", "user")
            content = turn.get("content", "")
            if role == "user":
                messages.append(HumanMessage(content=content))
            else:
                messages.append(AIMessage(content=content))

    messages.append(HumanMessage(content=message))
    response = await llm.ainvoke(messages)
    return str(response.content)


def _recent_history_text(history: list[dict[str, str]] | None) -> list[str]:
    return [turn.get("content", "") for turn in reversed(history or []) if turn.get("content")]


def _product_from_history(history: list[dict[str, str]] | None) -> str | None:
    for content in _recent_history_text(history):
        normalized = content.lower()
        for keyword, canonical_name in PRODUCT_KEYWORDS.items():
            if keyword in normalized:
                return canonical_name
    return None


def _delivered_product_from_history(history: list[dict[str, str]] | None) -> str | None:
    unique_products = list(dict.fromkeys(PRODUCT_KEYWORDS.values()))
    for content in _recent_history_text(history):
        normalized = content.lower()
        if "delivered" not in normalized:
            continue
        segments = [segment.strip() for segment in re.split(r"[;\n]", content) if segment.strip()]
        for segment in segments:
            segment_lower = segment.lower()
            if "(delivered" not in segment_lower and "status: delivered" not in segment_lower:
                continue
            for product_name in unique_products:
                if product_name.lower() in segment_lower:
                    return product_name
        for product_name in unique_products:
            if product_name.lower() in normalized:
                return product_name
    return None


def _order_id_from_history(history: list[dict[str, str]] | None) -> str | None:
    for content in _recent_history_text(history):
        match = re.search(r"\bord-\d+\b", content.lower())
        if match:
            return match.group(0)
    return None


def _extract_entities(message: str, history: list[dict[str, str]] | None = None) -> dict[str, str]:
    """Extracts entities heuristically from the message.
    
    Args:
        message: The customer's message text.
        
    Returns:
        A dictionary containing identified order IDs, canonical product names, and action intents.
    """
    entities: dict[str, str] = {}
    normalized = message.lower()

    order_match = re.search(r"\bord-\d+\b", normalized)
    if order_match:
        entities["order_id"] = order_match.group(0)

    for keyword, canonical_name in PRODUCT_KEYWORDS.items():
        if keyword in normalized:
            entities["product_name"] = canonical_name
            break

    return_reason_map = {
        "defective": "defective",
        "broken": "defective",
        "not working": "defective",
        "faulty": "defective",
        "stopped working": "defective",
        "damaged in transit": "damaged_in_transit",
        "damaged during shipping": "damaged_in_transit",
        "damaged": "damaged_in_transit",
        "wrong item": "wrong_item",
        "wrong product": "wrong_item",
        "incorrect item": "wrong_item",
        "not as described": "not_as_described",
        "different from description": "not_as_described",
        "changed my mind": "changed_mind",
        "don't want": "changed_mind",
        "no longer want": "changed_mind",
        "no longer need": "changed_mind",
        "missing parts": "missing_parts",
        "incomplete": "missing_parts",
        "missing accessories": "missing_parts",
        "late delivery": "late_delivery",
        "arrived late": "late_delivery",
        "came late": "late_delivery",
    }
    for phrase, reason_code in return_reason_map.items():
        if phrase in normalized:
            entities["return_reason"] = reason_code
            break

    if "order_id" not in entities:
        recent_order_id = _order_id_from_history(history)
        if recent_order_id:
            entities["order_id"] = recent_order_id

    if "product_name" not in entities and any(
        token in f" {normalized} "
        for token in (" it ", " this ", " that ", " this product ", " that product ", " this one ", " that one ")
    ):
        recent_product = _product_from_history(history)
        if recent_product:
            entities["product_name"] = recent_product

    if "product_name" not in entities and "delivered one" in normalized:
        delivered_product = _delivered_product_from_history(history)
        if delivered_product:
            entities["product_name"] = delivered_product

    if ("remove" in normalized and "cart" in normalized) or ("delete" in normalized and "cart" in normalized) or ("take out" in normalized and "cart" in normalized):
        entities["action"] = "remove_from_cart"
    elif "add to cart" in normalized or "want to buy" in normalized or "want to order" in normalized:
        entities["action"] = "add_to_cart"
    elif "return" in normalized or "returnable" in normalized:
        entities["action"] = "return"
    elif "refund" in normalized:
        entities["action"] = "refund"
    elif "track" in normalized or "where is" in normalized or "status" in normalized:
        entities["action"] = "track"
    elif "cancel" in normalized:
        entities["action"] = "cancel"
    elif "buy" in normalized or "purchase" in normalized or "add to cart" in normalized:
        entities["action"] = "buy"
    else:
        entities["action"] = "other"

    return entities


def _heuristic_route(message: str, history: list[dict[str, str]] | None = None) -> dict[str, Any]:
    """Fallback mechanism for routing when the LLM is unavailable.
    
    Maps common keyword sets directly to expected SQL/RAG intent routes.
    This is critical for CI/CD environments where hitting an active API endpoint is disabled.
    
    Args:
        message: The customer's message text.
        
    Returns:
        A structured dictionary matching the expected JSON output format.
    """
    normalized = message.lower()
    entities = _extract_entities(message, history)

    policy_keywords = ("policy", "terms", "privacy", "warranty", "how do returns work", "company", "about")
    product_spec_keywords = ("spec", "feature", "stock", "seller", "price", "describe")
    catalog_keywords = (
        "list of products", "what products", "products you offer", "products you sell",
        "what do you sell", "your catalog", "all products", "show me products",
        "what can i buy", "available products",
    )
    order_keywords = (
        "my order", "my orders", "order status", "recent orders", "refund status", "refund", "my refund",
        "account", "payment method", "address", "my product history", "product history",
        "products i bought", "products i ordered", "what i bought", "what i ordered",
        "i bought", "i ordered", "my purchases", "my history", "my past orders",
    )
    return_keywords = ("return", "returnable", "eligible", "can i return", "want to return")
    cart_add_keywords = (
        "add to cart", "add this to my cart", "add that to my cart",
        "i want to buy", "i want to order", "i'll buy", "i will buy",
        "place an order for", "make a purchase",
    )
    cart_remove_keywords = (
        "remove from cart", "remove this from", "remove that from",
        "delete from cart", "take out of cart",
    )
    view_cart_keywords = (
        "my cart", "view my cart", "show my cart", "what's in my cart",
        "what is in my cart", "cart items",
    )
    initiate_return_keywords = (
        "want to return", "i want to return", "return this", "return it",
        "return my", "initiate return", "start a return", "create a return",
        "make a return",
    )
    cancel_return_keywords = (
        "cancel my return", "cancel return", "cancel the return",
        "don't want to return", "no longer want to return", "stop the return",
    )
    buy_process_keywords = (
        "how do i buy", "how to buy", "how can i buy",
        "how do i purchase", "how to purchase", "how can i order",
    )

    history = history or []
    if entities.get("return_reason") and not any(keyword in normalized for keyword in initiate_return_keywords):
        recent_contents = [turn.get("content", "").lower() for turn in history[-4:]]
        if any("return" in c for c in recent_contents):
            return {"route": "sql", "intent": "initiate_return", "entities": entities}

    if any(keyword in normalized for keyword in cancel_return_keywords):
        return {"route": "sql", "intent": "cancel_return", "entities": entities}

    if any(keyword in normalized for keyword in initiate_return_keywords):
        return {"route": "sql", "intent": "initiate_return", "entities": entities}

    if any(keyword in normalized for keyword in cart_remove_keywords) or (
        ("remove" in normalized or "delete" in normalized or "take out" in normalized) and "cart" in normalized
    ):
        return {"route": "sql", "intent": "remove_from_cart", "entities": entities}

    if any(keyword in normalized for keyword in view_cart_keywords):
        return {"route": "sql", "intent": "view_cart", "entities": entities}

    if any(keyword in normalized for keyword in cart_add_keywords):
        return {"route": "sql", "intent": "add_to_cart", "entities": entities}

    if any(keyword in normalized for keyword in buy_process_keywords):
        return {"route": "rag", "intent": "purchase_inquiry", "entities": entities}

    if any(keyword in normalized for keyword in catalog_keywords):
        return {"route": "sql", "intent": "get_catalog", "entities": entities}

    if any(keyword in normalized for keyword in order_keywords):
        if "refund" in normalized:
            return {"route": "sql", "intent": "check_refund_status", "entities": entities}
        if "account" in normalized or "address" in normalized or "payment method" in normalized:
            return {"route": "sql", "intent": "get_account_info", "entities": entities}
        if entities.get("order_id"):
            return {"route": "sql", "intent": "get_order_detail", "entities": entities}
        return {"route": "sql", "intent": "get_orders", "entities": entities}

    if "delivered one" in normalized and entities.get("product_name"):
        return {"route": "sql", "intent": "get_orders", "entities": entities}

    if any(keyword in normalized for keyword in return_keywords) and (
        "my " in normalized or " i " in f" {normalized} " or entities.get("product_name")
    ):
        return {"route": "both", "intent": "check_return_eligibility", "entities": entities}

    if any(keyword in normalized for keyword in policy_keywords):
        return {"route": "rag", "intent": "policy_query", "entities": entities}

    if any(keyword in normalized for keyword in product_spec_keywords) or entities.get("product_name"):
        return {"route": "rag", "intent": "product_query", "entities": entities}

    if "who are you" in normalized or "about" in normalized:
        return {"route": "rag", "intent": "company_query", "entities": entities}

    return {"route": "rag", "intent": "unknown", "entities": entities}


def _parse_llm_payload(payload: str) -> dict[str, Any] | None:
    """Parses and sanitises the JSON string returned by the LLM.
    
    Often the LLM wraps JSON payloads in Markdown code blocks (e.g., ```json ... ```).
    This method attempts direct loading, then strips markdown, and finally uses regex to
    snip out the JSON object if prepended text exists.
    """
    if not payload:
        return None

    stripped = payload.strip()
    if stripped.startswith("```"):
        stripped = re.sub(r"^```(?:json)?\s*", "", stripped)
        stripped = re.sub(r"\s*```$", "", stripped)

    # Attempt direct JSON parsing first
    try:
        result = json.loads(stripped)
        if isinstance(result, dict):
            return result
    except json.JSONDecodeError:
        pass

    # Attempt regex extraction if there are markdown/text wrappers around the braces
    json_match = re.search(r"\{.*\}", stripped, re.DOTALL)
    if not json_match:
        return None

    try:
        result = json.loads(json_match.group(0))
    except json.JSONDecodeError:
        return None
    return result if isinstance(result, dict) else None


async def route_message(state: ChatState) -> ChatState:
    """Core node function to determine the processing route.
    
    Executes the LLM to classify the intent and target datastore. Falls back to
    heuristic routing if the LLM fails to parse or is unconfigured. 
    
    Args:
        state: The LangGraph ChatState.
        
    Returns:
        The updated ChatState with `route`, `intent`, and `entities` populated.
    """
    message = state.get("sanitized_message") or state.get("raw_message") or ""
    history = state.get("conversation_history") or []
    try:
        llm_payload = await _invoke_llm(message, history)
    except TypeError:
        llm_payload = await _invoke_llm(message)
    parsed = _parse_llm_payload(llm_payload or "")

    if parsed is None:
        parsed = _heuristic_route(message, history)

    route = parsed.get("route", "rag")
    if route not in {"sql", "rag", "both"}:
        route = "rag"

    return {
        **state,
        "route": route,
        "intent": parsed.get("intent", "unknown"),
        "entities": parsed.get("entities") or _extract_entities(message, history),
    }
