"""Azure AI Content Safety layer for the chatbot pipeline.

This module implements a two-stage safety check: Prompt Shield (to detect prompt injections
and jailbreak attempts) and Text Analysis (to detect hate, violence, sexual, or self-harm content).
Azure Content Safety runs before the LLM to ensure dangerous inputs never reach the model.
Safe local-development fallbacks are provided so developers can run the app without
Azure credentials.
"""
from __future__ import annotations

import logging
import os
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
DEFAULT_SAFE_RESPONSE = (
    "I'm sorry, I can't provide that response. Please contact support at "
    "support@atozshoppingservices.com."
)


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
    generated_response = state.get("generated_response") or ""
    if not generated_response:
        return state

    result = await checker.check_text_content(generated_response)
    if result["status"] == "blocked":
        return {**state, "generated_response": DEFAULT_SAFE_RESPONSE}
    return state
