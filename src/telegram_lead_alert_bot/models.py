"""Lead model, normalisation, and validation.

Validation is deliberately strict enough to keep junk out of a small
business's lead log, while staying forgiving about formatting: phone
numbers may contain spaces, dashes, and a leading ``+``; categories are
case-insensitive; extra whitespace is trimmed everywhere.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

CATEGORIES = ("booking", "quote", "sales", "support", "other")

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PHONE_RE = re.compile(r"^\+?\d{7,15}$")

MAX_NAME_LEN = 80
MAX_CONTACT_LEN = 120
MAX_MESSAGE_LEN = 1000
MIN_MESSAGE_LEN = 5


class ValidationError(ValueError):
    """Raised when a lead fails validation. ``errors`` lists every problem."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = list(errors)
        super().__init__("; ".join(self.errors))


def normalize_contact(contact: str) -> str:
    """Normalise a contact for storage and duplicate detection.

    Emails are lower-cased. Phone-like contacts keep a leading ``+`` and
    digits only, so ``+234 800-000-0001`` and ``+2348000000001`` match.
    Nigerian numbers written the local way (``0800 000 0001``), with the
    ``00`` international prefix (``00234 800 000 0001``), or with a trunk
    ``0`` after the country code (``+234 0800 000 0001``) all normalise to
    the same ``+234...`` form, so one customer cannot slip past duplicate
    detection just by reformatting their number. Anything else (e.g. a
    Telegram ``@handle``) is lower-cased and trimmed.
    """
    value = (contact or "").strip()
    if _EMAIL_RE.match(value):
        return value.lower()
    digits = re.sub(r"\D", "", value)
    if digits and re.fullmatch(r"\+?[\d\s\-()]+", value):
        if not value.startswith("+") and digits.startswith("00"):
            return "+" + digits[2:]
        if value.startswith("+") and re.fullmatch(r"2340[789]\d{9}", digits):
            return "+234" + digits[4:]
        if not value.startswith("+") and re.fullmatch(r"0[789]\d{9}", digits):
            return "+234" + digits[1:]
        return ("+" if value.startswith("+") else "") + digits
    return value.lower()


def is_valid_contact(contact: str) -> bool:
    """Return True for a plausible email, phone number, or @handle."""
    value = (contact or "").strip()
    if not value or len(value) > MAX_CONTACT_LEN:
        return False
    if _EMAIL_RE.match(value):
        return True
    if _PHONE_RE.match(normalize_contact(value)):
        return True
    return bool(re.fullmatch(r"@[A-Za-z0-9_]{3,32}", value))


def message_hash(contact: str, message: str) -> str:
    """Stable hash of normalised contact + message, used for dedupe."""
    normalised_message = " ".join((message or "").lower().split())
    payload = f"{normalize_contact(contact)}\n{normalised_message}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Lead:
    """A validated lead enquiry."""

    name: str
    contact: str
    category: str
    message: str
    source: str = "telegram"
    priority: str = "NORMAL"
    priority_score: int = 0
    created_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    id: int | None = None

    @property
    def dedupe_hash(self) -> str:
        return message_hash(self.contact, self.message)


def validate_lead(raw: dict) -> Lead:
    """Validate a raw mapping and return a :class:`Lead`.

    Expected keys: ``name``, ``contact``, ``category``, ``message`` and
    optionally ``source``. Raises :class:`ValidationError` listing every
    problem found, so callers can show the sender one complete reply.
    """
    errors: list[str] = []

    name = " ".join(str(raw.get("name") or "").split())
    contact = str(raw.get("contact") or "").strip()
    category = str(raw.get("category") or "other").strip().lower()
    message = " ".join(str(raw.get("message") or "").split())
    source = str(raw.get("source") or "telegram").strip().lower() or "telegram"

    if not name:
        errors.append("name missing")
    elif len(name) > MAX_NAME_LEN:
        errors.append(f"name too long (max {MAX_NAME_LEN} characters)")

    if not contact:
        errors.append("contact missing")
    elif not is_valid_contact(contact):
        errors.append("invalid contact (use an email, phone number, or @handle)")

    if category not in CATEGORIES:
        errors.append(
            f"invalid category {category!r} (choose one of: {', '.join(CATEGORIES)})"
        )

    if len(message) < MIN_MESSAGE_LEN:
        errors.append(f"message too short (min {MIN_MESSAGE_LEN} characters)")
    elif len(message) > MAX_MESSAGE_LEN:
        errors.append(f"message too long (max {MAX_MESSAGE_LEN} characters)")

    if errors:
        raise ValidationError(errors)

    return Lead(
        name=name,
        contact=normalize_contact(contact),
        category=category,
        message=message,
        source=source,
    )
