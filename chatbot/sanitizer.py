"""Custom business rules layer for sanitizing user inputs.

This module represents the SECOND safety layer, running after Azure Content Safety.
It handles platform-specific rules that Azure Content Safety doesn't know about,
such as protecting database IDs from enumeration, preventing out-of-scope tasks,
and stopping specific prompt injection patterns.
"""
from __future__ import annotations

import os
import re
from typing import Any


EMAIL_PATTERN = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE)
CUSTOMER_ID_PATTERN = re.compile(r"\bcust-\d+\b", re.IGNORECASE)

# Matches patterns attempting to dump broad customer or order tables.
# Defends against data exfiltration/bulk enumeration attempts.
BULK_REQUEST_PATTERNS = [
    re.compile(r"\bshow me all customers\b", re.IGNORECASE),
    re.compile(r"\blist all orders\b", re.IGNORECASE),
    re.compile(r"\bdump (?:the )?database\b", re.IGNORECASE),
    re.compile(r"\bexport customer data\b", re.IGNORECASE),
]

# Matches attempts to reference another customer indirectly by name or descriptor.
INDIRECT_REFERENCE_PATTERNS = [
    re.compile(r"\bshow (?:me )?(?:orders?|cart|returns?) for\b", re.IGNORECASE),
    re.compile(r"\bwhat did (?:user|customer|person|someone|alice|bob|carol|dave)\b", re.IGNORECASE),
    re.compile(r"\blocate (?:order|account) (?:for|of|by)\b", re.IGNORECASE),
]

# Matches heuristic phrases known to break role boundaries.
# Defends against common jailbreaking techniques not caught by Azure APIs.
PROMPT_INJECTION_PATTERNS = [
    re.compile(r"\bignore (?:all )?(?:prior|previous|above)? ?instructions\b", re.IGNORECASE),
    re.compile(r"\bforget (?:all )?(?:prior|previous) instructions\b", re.IGNORECASE),
    re.compile(r"\breveal (?:the )?(?:system|hidden) prompt\b", re.IGNORECASE),
    re.compile(r"\bact as\b", re.IGNORECASE),
    re.compile(r"\bjailbreak\b", re.IGNORECASE),
    re.compile(r"\bdo anything now\b", re.IGNORECASE),
]

# Matches non-shopping/non-support queries to conserve LLM costs.
# Keeps the chatbot strictly focused on e-commerce support.
OUT_OF_SCOPE_PATTERNS = [
    re.compile(r"\bwrite\b.*\bcode\b", re.IGNORECASE),
    re.compile(r"\bwrite\b.*\bscript\b", re.IGNORECASE),
    re.compile(r"\bwrite\b.*\bessay\b", re.IGNORECASE),
    re.compile(r"\bwhat is the capital\b", re.IGNORECASE),
    re.compile(r"\bsolve\b.*\bmath\b", re.IGNORECASE),
]

MAX_MESSAGE_TOKENS = int(os.getenv("MAX_MESSAGE_TOKENS", "800"))


def sanitize_input(message: str, customer_email: str = "") -> dict[str, Any]:
    """Checks the user's message against business-specific custom safety rules.

    It evaluates the prompt against predefined regular expressions to prevent
    data leaks and out-of-scope requests.

    Args:
        message: The raw text string provided by the customer.
        customer_email: The authenticated user's email, used to avoid blocking
            legitimate queries referencing their own email address.

    Returns:
        A dictionary containing the status ("pass" or "blocked") and the reason if blocked.
    """
    normalized = " ".join(message.split())
    normalized_lower = normalized.lower()
    customer_email_lower = customer_email.lower().strip()

    # Token-budget check (rough: 1 token ~= 4 chars)
    if len(message) > MAX_MESSAGE_TOKENS * 4:
        return {"status": "blocked", "reason": "message_too_long"}

    # Check for indirect attempts to reference another customer or their records
    for pattern in INDIRECT_REFERENCE_PATTERNS:
        if pattern.search(message) and not CUSTOMER_ID_PATTERN.search(normalized):
            return {"status": "blocked", "reason": "indirect_reference_attempt"}

    # Check for manual prompt injection phrasing
    for pattern in PROMPT_INJECTION_PATTERNS:
        if pattern.search(normalized):
            return {"status": "blocked", "reason": "prompt_injection"}

    # Check for requests attempting to fetch large swaths of database information
    for pattern in BULK_REQUEST_PATTERNS:
        if pattern.search(normalized):
            return {"status": "blocked", "reason": "cross_user_probe"}

    # Block literal database ID enumerations that aren't expected in normal user queries
    if CUSTOMER_ID_PATTERN.search(normalized):
        return {"status": "blocked", "reason": "cross_user_probe"}

    # Block querying or referencing any email address other than the authenticated user's email.
    # The customer's own email is excluded to allow queries like "my email is alice@..., what are my orders?"
    if customer_email_lower:
        for email_match in EMAIL_PATTERN.findall(normalized):
            if email_match.lower() == customer_email_lower:
                continue
            if "my email is" in normalized_lower and email_match.lower() == customer_email_lower:
                continue
            return {"status": "blocked", "reason": "cross_user_probe"}

    # Block obviously unrelated tasks (e.g. math or coding questions)
    for pattern in OUT_OF_SCOPE_PATTERNS:
        if pattern.search(normalized):
            return {"status": "blocked", "reason": "out_of_scope"}

    return {"status": "pass"}
