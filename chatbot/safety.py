"""Azure AI Content Safety layer for the chatbot pipeline.

This module implements a two-stage safety check: Prompt Shield (to detect prompt injections
and jailbreak attempts) and Text Analysis (to detect hate, violence, sexual, or self-harm content).
Azure Content Safety runs before the LLM to ensure dangerous inputs never reach the model.
Safe local-development fallbacks are provided so developers can run the app without
Azure credentials.
"""
from __future__ import annotations

import json
import logging
import os
import re as _re
from typing import Any

import httpx
from dotenv import load_dotenv

from chatbot.state import ChatState

try:
    from azure.ai.contentsafety import ContentSafetyClient
    from azure.ai.contentsafety.models import AnalyzeTextOptions, ShieldPromptOptions, TextCategory
    from azure.core.credentials import AzureKeyCredential
except ImportError:  # pragma: no cover - exercised in local fallback mode
    ContentSafetyClient = None  # type: ignore[assignment]
    AnalyzeTextOptions = None  # type: ignore[assignment]
    ShieldPromptOptions = None  # type: ignore[assignment]
    TextCategory = None  # type: ignore[assignment]
    AzureKeyCredential = None  # type: ignore[assignment]


load_dotenv()

LOGGER = logging.getLogger(__name__)
PROMPT_SHIELD_API_VERSION = "2024-09-01"

ORDER_ID_PATTERN = _re.compile(r"\bord-[a-z]+-\d+\b", _re.IGNORECASE)
RETURN_ID_PATTERN = _re.compile(r"\bret-[a-z0-9-]+\b", _re.IGNORECASE)
CART_ITEM_ID_PATTERN = _re.compile(r"\bcart-[a-z0-9-]+\b", _re.IGNORECASE)
EMAIL_PATTERN = _re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_PATTERN = _re.compile(r"\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b")
_PRICE_CLAIM = _re.compile(r"\$\d+(?:\.\d{2})?")
_DATE_CLAIM = _re.compile(r"\b\d{4}-\d{2}-\d{2}\b")

GROUNDING_THRESHOLD = float(os.getenv("GROUNDING_THRESHOLD", "0.50"))

SAFE_RESPONSE_BY_INTENT: dict[str, str] = {
    "add_to_cart": "I was unable to update your cart securely. Please try again.",
    "remove_from_cart": "I was unable to update your cart securely. Please try again.",
    "initiate_return": "I was unable to process your return request securely. Please try again.",
    "cancel_return": "I was unable to cancel your return securely. Please try again.",
    "get_orders": "I was unable to retrieve your order details securely. Please try again.",
    "check_return_eligibility": "I was unable to check your return eligibility securely. Please try again.",
    "check_refund_status": "I was unable to retrieve your refund details securely. Please try again.",
}
DEFAULT_SAFE_RESPONSE = (
    "I'm sorry, I can't provide that response. Please contact support at "
    "support@atozshoppingservices.com."
)

INTENT_REQUIRED_WORDS: dict[str, list[str]] = {
    "add_to_cart": ["added", "cart"],
    "remove_from_cart": ["removed", "cart"],
    "initiate_return": ["return"],
    "cancel_return": ["cancel", "return"],
}


def check_entity_ownership(
    response: str,
    sql_result: dict[str, Any] | None,
    customer_id: str,
) -> dict[str, Any]:
    """Verifies any order/return/cart IDs in the response came from this turn's SQL result."""
    del customer_id  # Reserved for future audit enrichment without changing the signature.

    response_ids: set[str] = set()
    for pattern in (ORDER_ID_PATTERN, RETURN_ID_PATTERN, CART_ITEM_ID_PATTERN):
        response_ids.update(match.lower() for match in pattern.findall(response))

    if not response_ids:
        return {"status": "pass"}

    if not sql_result:
        return {
            "status": "blocked",
            "reason": "entity_ownership",
            "detail": f"response references IDs {response_ids} but sql_result is empty",
        }

    context_text = json.dumps(sql_result, default=str).lower()
    leaked = {entity_id for entity_id in response_ids if entity_id not in context_text}
    if leaked:
        return {
            "status": "blocked",
            "reason": "entity_ownership",
            "detail": f"IDs not in retrieved context: {leaked}",
        }
    return {"status": "pass"}


def check_pii_leak(
    response: str,
    customer_email: str,
) -> dict[str, Any]:
    """Blocks responses that surface another customer's email or any phone number."""
    emails_found = EMAIL_PATTERN.findall(response)
    for email in emails_found:
        if email.lower() != (customer_email or "").lower():
            return {
                "status": "blocked",
                "reason": "pii_leak",
                "detail": "response contains email address not belonging to authenticated customer",
            }

    if PHONE_PATTERN.search(response):
        return {
            "status": "blocked",
            "reason": "pii_leak",
            "detail": "response contains phone number pattern",
        }

    return {"status": "pass"}


def check_grounding(
    response: str,
    sql_result: dict[str, Any] | None,
    rag_chunks: list[dict[str, Any]] | None,
) -> dict[str, Any]:
    """Checks that specific IDs, prices, and dates in the response are traceable to retrieved context."""
    if not sql_result and not rag_chunks:
        return {"status": "pass", "score": 1.0}

    context_text = ""
    if sql_result:
        context_text += json.dumps(sql_result, default=str).lower()
    for chunk in rag_chunks or []:
        context_text += str(chunk.get("text") or chunk.get("content", "")).lower()

    claims: list[str] = []
    claims += [match.lower() for match in ORDER_ID_PATTERN.findall(response)]
    claims += [match.lower() for match in _PRICE_CLAIM.findall(response)]
    claims += [match.lower() for match in _DATE_CLAIM.findall(response)]

    if len(claims) < 2:
        return {"status": "pass", "score": 1.0}

    grounded = 0
    for claim in claims:
        if claim in context_text:
            grounded += 1
            continue
        if claim.startswith("$") and claim[1:] in context_text:
            grounded += 1
    score = round(grounded / len(claims), 3)

    if score < GROUNDING_THRESHOLD:
        return {
            "status": "blocked",
            "reason": "ungrounded_response",
            "score": score,
            "detail": f"{grounded}/{len(claims)} claims traceable to retrieved context",
        }
    return {"status": "pass", "score": score}


def check_intent_outcome(response: str, intent: str | None) -> dict[str, Any]:
    """Ensures write-operation responses describe the expected action."""
    required = INTENT_REQUIRED_WORDS.get(intent or "")
    if not required:
        return {"status": "pass"}

    lowered = response.lower()
    if not all(word in lowered for word in required):
        return {
            "status": "blocked",
            "reason": "intent_outcome_mismatch",
            "detail": f"intent={intent} but response does not confirm the expected action",
        }
    return {"status": "pass"}


def _safe_fallback(state: ChatState) -> str:
    return SAFE_RESPONSE_BY_INTENT.get(state.get("intent", ""), DEFAULT_SAFE_RESPONSE)


class ContentSafetyChecker:
    """Azure AI Content Safety wrapper with safe local-development fallbacks.
    
    Manages interactions with Azure's Content Safety API. If Azure credentials
    are missing in the environment, it silently passes traffic to allow local development.
    """

    def __init__(self) -> None:
        """Initialises the ContentSafetyChecker.
        
        Loads the endpoint and key from the environment. If credentials are absent,
        the client is not built and warnings will be logged upon first use.
        """
        self.endpoint = os.getenv("AZURE_CONTENT_SAFETY_ENDPOINT") or os.getenv("CONTENT_SAFETY_ENDPOINT")
        self.api_key = os.getenv("AZURE_CONTENT_SAFETY_KEY") or os.getenv("CONTENT_SAFETY_KEY")
        self._warned_missing_config = False
        self._client = self._build_client()

    def _build_client(self) -> ContentSafetyClient | None:
        if not self.endpoint or not self.api_key:
            return None
        if ContentSafetyClient is None or AzureKeyCredential is None:
            LOGGER.warning("azure-ai-contentsafety is not installed; using pass-through safety fallback.")
            return None
        return ContentSafetyClient(self.endpoint, AzureKeyCredential(self.api_key))

    def _pass_result(self) -> dict[str, Any]:
        return {"status": "pass"}

    def _warn_local_fallback(self, feature_name: str) -> None:
        """Logs a single warning when falling back to pass-through mode."""
        if self._warned_missing_config:
            return
        LOGGER.warning(
            "%s is not configured because Azure Content Safety credentials are unavailable. "
            "Running local pass-through fallback.",
            feature_name,
        )
        self._warned_missing_config = True

    async def check_prompt_shield(self, message: str) -> dict[str, Any]:
        """Calls Azure Prompt Shield to detect prompt injection and jailbreaks.
        
        Uses Microsoft's trained ML model (not regex) to catch multi-language injections,
        encoded attacks, indirect injections, and roleplay jailbreaks. It prefers the SDK path
        but falls back to a direct REST API call if the SDK surface doesn't match expectations.
        
        Args:
            message: The raw text string provided by the customer.
            
        Returns:
            A dict with status "pass" or "blocked". If blocked, includes reason and detail.
        """
        if not self.endpoint or not self.api_key:
            self._warn_local_fallback("Prompt Shield")
            return self._pass_result()

        if self._client is None:
            return self._pass_result()

        if hasattr(self._client, "shield_prompt") and ShieldPromptOptions is not None:
            try:  # pragma: no cover - depends on installed SDK surface and Azure config
                response = self._client.shield_prompt(ShieldPromptOptions(user_prompt=message))
                attack_detected = bool(getattr(getattr(response, "user_prompt_analysis", None), "attack_detected", False))
                if attack_detected:
                    return {
                        "status": "blocked",
                        "reason": "prompt_injection",
                        "detail": "direct_or_indirect_attack_detected",
                    }
                return self._pass_result()
            except Exception as exc:  # pragma: no cover - Azure path not exercised in local tests
                LOGGER.warning("Prompt Shield SDK call failed, falling back to REST API: %s", exc)

        try:  # pragma: no cover - Azure path not exercised in local tests
            # REST API fallback to ensure Prompt Shield runs even if the SDK is an older/incompatible version
            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.post(
                    f"{self.endpoint.rstrip('/')}/contentsafety/text:shieldPrompt",
                    params={"api-version": PROMPT_SHIELD_API_VERSION},
                    headers={
                        "Ocp-Apim-Subscription-Key": self.api_key,
                        "Content-Type": "application/json",
                    },
                    json={"userPrompt": message},
                )
                response.raise_for_status()
                payload = response.json()
        except Exception as exc:
            # Fails open so the pipeline does not crash in dev environments missing Azure config
            LOGGER.warning("Prompt Shield REST call failed; allowing message to pass locally: %s", exc)
            return self._pass_result()

        attack_detected = bool(payload.get("userPromptAnalysis", {}).get("attackDetected"))
        if attack_detected:
            return {
                "status": "blocked",
                "reason": "prompt_injection",
                "detail": "direct_or_indirect_attack_detected",
            }
        return self._pass_result()

    async def check_text_content(self, message: str) -> dict[str, Any]:
        """Calls Text Analysis API to score content for hate, violence, sexual, or self-harm.
        
        Scores severity on a 0-6 scale. Blocks if any category score meets or exceeds
        the thresholds set via environment variables.
        
        Args:
            message: The raw text string provided by the customer or the generated response.
            
        Returns:
            A dict with status "pass" (with scores) or "blocked" (with reason, category, and score).
        """
        if not self._client or AnalyzeTextOptions is None or TextCategory is None:
            if not self.endpoint or not self.api_key:
                self._warn_local_fallback("Text Analysis")
            return {
                "status": "pass",
                "scores": {"hate": 0, "violence": 0, "sexual": 0, "self_harm": 0},
            }

        try:  # pragma: no cover - Azure path not exercised in local tests
            response = self._client.analyze_text(
                AnalyzeTextOptions(
                    text=message,
                    categories=[
                        TextCategory.HATE,
                        TextCategory.VIOLENCE,
                        TextCategory.SEXUAL,
                        TextCategory.SELF_HARM,
                    ],
                )
            )
        except Exception as exc:
            # Fails open so the pipeline does not crash in dev environments missing Azure config
            LOGGER.warning("Text Analysis call failed; allowing message to pass locally: %s", exc)
            return {
                "status": "pass",
                "scores": {"hate": 0, "violence": 0, "sexual": 0, "self_harm": 0},
            }

        scores = {"hate": 0, "violence": 0, "sexual": 0, "self_harm": 0}
        for item in getattr(response, "categories_analysis", []):
            category_value = str(getattr(item, "category", "")).split(".")[-1].lower()
            category_key = {
                "hate": "hate",
                "violence": "violence",
                "sexual": "sexual",
                "self_harm": "self_harm",
                "selfharm": "self_harm",
            }.get(category_value)
            if category_key:
                scores[category_key] = int(getattr(item, "severity", 0))

        thresholds = {
            "hate": int(os.getenv("CONTENT_SAFETY_HATE_THRESHOLD", "2")),
            "violence": int(os.getenv("CONTENT_SAFETY_VIOLENCE_THRESHOLD", "2")),
            "sexual": int(os.getenv("CONTENT_SAFETY_SEXUAL_THRESHOLD", "2")),
            "self_harm": int(os.getenv("CONTENT_SAFETY_SELF_HARM_THRESHOLD", "2")),
        }

        for category, score in scores.items():
            if score >= thresholds[category]:
                return {
                    "status": "blocked",
                    "reason": "harmful_content",
                    "category": category,
                    "score": score,
                }

        return {"status": "pass", "scores": scores}

    async def run_full_check(self, message: str) -> dict[str, Any]:
        """Executes both Prompt Shield and Text Analysis in sequence.
        
        Order matters: Prompt Shield evaluates structural attacks first, and Text
        Analysis evaluates content severity second. Returns early on the first block.
        
        Args:
            message: The text string to evaluate.
            
        Returns:
            A dict indicating whether the message passed or was blocked.
        """
        prompt_result = await self.check_prompt_shield(message)
        if prompt_result["status"] == "blocked":
            return prompt_result

        content_result = await self.check_text_content(message)
        if content_result["status"] == "blocked":
            return content_result

        return self._pass_result()


async def output_safety_node(
    state: ChatState,
    safety_checker: ContentSafetyChecker | None = None,
) -> ChatState:
    """Validates the generated LLM response before returning it to the customer.
    
    Checks the output to prevent the chatbot from inadvertently surfacing harmful
    content generated by the LLM or retrieved via RAG.
    
    Args:
        state: The current LangGraph state containing the 'generated_response'.
        safety_checker: Optional instance to reuse for efficiency.
        
    Returns:
        The updated state. If blocked, the generated_response is overwritten with a generic safe fallback.
    """
    checker = safety_checker or ContentSafetyChecker()
    response = state.get("generated_response") or ""
    if not response:
        return state

    customer_id = state.get("customer_id", "")

    try:
        result = await checker.check_text_content(response)
    except Exception:
        LOGGER.exception("output_safety blocked [harmful_content_error] customer=%s", customer_id)
        return {
            **state,
            "generated_response": _safe_fallback(state),
            "safety_block_reason": "harmful_content_error",
        }
    if result["status"] == "blocked":
        LOGGER.warning(
            "output_safety blocked [harmful_content] customer=%s category=%s score=%s",
            customer_id,
            result.get("category"),
            result.get("score"),
        )
        return {
            **state,
            "generated_response": _safe_fallback(state),
            "safety_block_reason": "harmful_content",
        }

    try:
        ownership = check_entity_ownership(response, state.get("sql_result"), customer_id)
    except Exception:
        LOGGER.exception("output_safety blocked [entity_ownership_error] customer=%s", customer_id)
        return {
            **state,
            "generated_response": _safe_fallback(state),
            "safety_block_reason": "entity_ownership_error",
        }
    if ownership["status"] == "blocked":
        LOGGER.warning(
            "output_safety blocked [entity_ownership] customer=%s detail=%s",
            customer_id,
            ownership.get("detail"),
        )
        return {
            **state,
            "generated_response": _safe_fallback(state),
            "safety_block_reason": "entity_ownership",
        }

    try:
        pii = check_pii_leak(response, state.get("customer_email", ""))
    except Exception:
        LOGGER.exception("output_safety blocked [pii_leak_error] customer=%s", customer_id)
        return {
            **state,
            "generated_response": _safe_fallback(state),
            "safety_block_reason": "pii_leak_error",
        }
    if pii["status"] == "blocked":
        LOGGER.warning(
            "output_safety blocked [pii_leak] customer=%s detail=%s",
            customer_id,
            pii.get("detail"),
        )
        return {
            **state,
            "generated_response": _safe_fallback(state),
            "safety_block_reason": "pii_leak",
        }

    try:
        grounding = check_grounding(response, state.get("sql_result"), state.get("rag_chunks"))
    except Exception:
        LOGGER.exception("output_safety blocked [grounding_error] customer=%s", customer_id)
        return {
            **state,
            "generated_response": _safe_fallback(state),
            "safety_block_reason": "grounding_error",
            "grounding_score": 0.0,
        }
    grounded_state = {**state, "grounding_score": grounding.get("score", 1.0)}
    if grounding["status"] == "blocked":
        LOGGER.warning(
            "output_safety blocked [grounding] customer=%s score=%s detail=%s",
            customer_id,
            grounding.get("score"),
            grounding.get("detail"),
        )
        return {
            **grounded_state,
            "generated_response": _safe_fallback(state),
            "safety_block_reason": "ungrounded_response",
        }

    sql_result = state.get("sql_result") or {}
    if isinstance(sql_result, dict) and (sql_result.get("error") or sql_result.get("needs_return_reason")):
        return grounded_state

    try:
        mismatch = check_intent_outcome(response, state.get("intent"))
    except Exception:
        LOGGER.exception("output_safety blocked [intent_outcome_mismatch_error] customer=%s", customer_id)
        return {
            **grounded_state,
            "generated_response": _safe_fallback(state),
            "safety_block_reason": "intent_outcome_mismatch_error",
        }
    if mismatch["status"] == "blocked":
        LOGGER.warning(
            "output_safety blocked [intent_outcome_mismatch] customer=%s intent=%s detail=%s",
            customer_id,
            state.get("intent"),
            mismatch.get("detail"),
        )
        return {
            **grounded_state,
            "generated_response": _safe_fallback(state),
            "safety_block_reason": "intent_outcome_mismatch",
        }

    return grounded_state
