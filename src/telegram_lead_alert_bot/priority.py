"""Priority scoring for incoming leads.

The score is a transparent points system, not a black box: urgent wording
and time-sensitive categories raise a lead to HIGH so the owner sees it
first. Every point can be explained to the business owner.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# (pattern, points, reason) — matched case-insensitively on word boundaries.
URGENT_SIGNALS: tuple[tuple[str, int, str], ...] = (
    (r"urgent(ly)?", 3, "says urgent"),
    (r"asap|as soon as possible", 3, "asks for ASAP"),
    (r"emergency", 3, "says emergency"),
    (r"today", 2, "mentions today"),
    (r"tomorrow", 2, "mentions tomorrow"),
    (r"this (morning|afternoon|evening|week)", 2, "near-term timing"),
    (r"right now|immediately|now\b", 2, "wants it now"),
    (r"deadline", 2, "mentions a deadline"),
    (r"ready to (pay|buy|book|order)", 2, "ready to transact"),
    (r"price|cost|quote|how much", 1, "asking about price"),
    (r"book(ing)?|reserve|appointment", 1, "booking intent"),
)

CATEGORY_POINTS = {
    "booking": 1,
    "sales": 1,
    "quote": 1,
    "support": 0,
    "other": 0,
}

HIGH_THRESHOLD = 3


@dataclass(frozen=True)
class PriorityResult:
    label: str  # "HIGH" or "NORMAL"
    score: int
    reasons: tuple[str, ...]


def score_lead(category: str, message: str) -> PriorityResult:
    """Score a lead from its category and message text."""
    score = CATEGORY_POINTS.get((category or "other").lower(), 0)
    reasons: list[str] = []
    if score:
        reasons.append(f"{category} category")

    text = (message or "").lower()
    for pattern, points, reason in URGENT_SIGNALS:
        if re.search(rf"\b(?:{pattern})\b", text):
            score += points
            reasons.append(reason)

    label = "HIGH" if score >= HIGH_THRESHOLD else "NORMAL"
    return PriorityResult(label=label, score=score, reasons=tuple(reasons))
