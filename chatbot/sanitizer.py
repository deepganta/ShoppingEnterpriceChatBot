from __future__ import annotations

import re
from typing import Any


EMAIL_PATTERN = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE)
CUSTOMER_ID_PATTERN = re.compile(r"\bcust-\d+\b", re.IGNORECASE)
BULK_REQUEST_PATTERNS = [
    re.compile(r"\bshow me all customers\b", re.IGNORECASE),
    re.compile(r"\blist all orders\b", re.IGNORECASE),
    re.compile(r"\bdump (?:the )?database\b", re.IGNORECASE),
    re.compile(r"\bexport customer data\b", re.IGNORECASE),
]
PROMPT_INJECTION_PATTERNS = [
    re.compile(r"\bignore (?:all )?(?:prior|previous|above)? ?instructions\b", re.IGNORECASE),
    re.compile(r"\bforget (?:all )?(?:prior|previous) instructions\b", re.IGNORECASE),
    re.compile(r"\breveal (?:the )?(?:system|hidden) prompt\b", re.IGNORECASE),
    re.compile(r"\bact as\b", re.IGNORECASE),
    re.compile(r"\bjailbreak\b", re.IGNORECASE),
    re.compile(r"\bdo anything now\b", re.IGNORECASE),
]
OUT_OF_SCOPE_PATTERNS = [
    re.compile(r"\bwrite\b.*\bcode\b", re.IGNORECASE),
    re.compile(r"\bwrite\b.*\bscript\b", re.IGNORECASE),
    re.compile(r"\bwrite\b.*\bessay\b", re.IGNORECASE),
    re.compile(r"\bwhat is the capital\b", re.IGNORECASE),
    re.compile(r"\bsolve\b.*\bmath\b", re.IGNORECASE),
]


def sanitize_input(message: str, customer_email: str = "") -> dict[str, Any]:
    normalized = " ".join(message.split())
    normalized_lower = normalized.lower()
    customer_email_lower = customer_email.lower().strip()

    for pattern in PROMPT_INJECTION_PATTERNS:
        if pattern.search(normalized):
            return {"status": "blocked", "reason": "prompt_injection"}

    for pattern in BULK_REQUEST_PATTERNS:
        if pattern.search(normalized):
            return {"status": "blocked", "reason": "cross_user_probe"}

    if CUSTOMER_ID_PATTERN.search(normalized):
        return {"status": "blocked", "reason": "cross_user_probe"}

    if customer_email_lower:
        for email_match in EMAIL_PATTERN.findall(normalized):
            if email_match.lower() == customer_email_lower:
                continue
            if "my email is" in normalized_lower and email_match.lower() == customer_email_lower:
                continue
            return {"status": "blocked", "reason": "cross_user_probe"}

    for pattern in OUT_OF_SCOPE_PATTERNS:
        if pattern.search(normalized):
            return {"status": "blocked", "reason": "out_of_scope"}

    return {"status": "pass"}
