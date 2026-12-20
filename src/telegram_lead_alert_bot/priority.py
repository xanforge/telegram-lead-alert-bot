"""Priority scoring for incoming leads.

The score is a transparent points system, not a black box: urgent wording
and time-sensitive categories raise a lead to HIGH so the owner sees it
first. Every point can be explained to the business owner.

Negated urgency does not score: "not urgent", "no deadline" and "not
ready to pay yet" are a customer explicitly telling you to relax, and
waking the owner for them trains the owner to ignore HIGH alerts. A
signal counts only when at least one mention of it is not negated within
its own clause, so "not urgent, but I need it today" still scores for
"today".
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

# Words that flip an urgency signal when they appear just before it in
# the same clause ("not urgent", "no emergency", "isn't a deadline").
NEGATORS = frozenset(
    {
        "not",
        "no",
        "never",
        "isn't",
        "aren't",
        "wasn't",
        "don't",
        "doesn't",
        "didn't",
        "isnt",
        "arent",
        "dont",
        "doesnt",
    }
)

# How many words before a signal to look for a negator. Three covers
# "it is not urgent" and "not ready to pay" without reaching across a
# clause into an unrelated "not".
_NEGATION_WINDOW = 3


def _is_negated(text: str, start: int) -> bool:
    """True if a negator appears just before ``start`` in the same clause."""
    before = text[:start].replace("’", "'")
    clause = re.split(r"[.!?;:,]", before)[-1]
    words = re.findall(r"[a-z']+", clause)
    return any(word in NEGATORS for word in words[-_NEGATION_WINDOW:])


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
        matches = re.finditer(rf"\b(?:{pattern})\b", text)
        if any(not _is_negated(text, match.start()) for match in matches):
            score += points
            reasons.append(reason)

    label = "HIGH" if score >= HIGH_THRESHOLD else "NORMAL"
    return PriorityResult(label=label, score=score, reasons=tuple(reasons))
