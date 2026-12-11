"""Minimal Telegram Bot API client (stdlib ``urllib`` only) + message parsing.

The bot token is read from the ``TELEGRAM_BOT_TOKEN`` environment variable
and the owner's chat id from ``TELEGRAM_OWNER_CHAT_ID``. Tokens are never
hard-coded, logged, or included in error messages.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass

API_BASE = "https://api.telegram.org"

LEAD_TEMPLATE = (
    "Name: Your name\n"
    "Contact: +2348000000000\n"
    "Category: booking | quote | sales | support | other\n"
    "Message: What do you need?"
)

HELP_TEXT = (
    "👋 Send your enquiry in this format and the business will be alerted "
    "instantly:\n\n"
    f"{LEAD_TEMPLATE}\n\n"
    "Commands: /start, /help"
)


class TelegramError(RuntimeError):
    """Raised when the Telegram API call fails (token never included)."""


@dataclass(frozen=True)
class IncomingMessage:
    chat_id: int
    text: str
    sender_name: str = ""


def parse_update(update: dict) -> IncomingMessage | None:
    """Extract a text message from a Telegram update, or None if not text."""
    message = update.get("message") or update.get("edited_message")
    if not isinstance(message, dict):
        return None
    text = message.get("text")
    chat = message.get("chat") or {}
    if not text or "id" not in chat:
        return None
    sender = message.get("from") or {}
    name = " ".join(
        part for part in (sender.get("first_name"), sender.get("last_name")) if part
    )
    return IncomingMessage(chat_id=int(chat["id"]), text=text, sender_name=name)


_FIELD_ALIASES = {
    "name": "name",
    "contact": "contact",
    "phone": "contact",
    "email": "contact",
    "category": "category",
    "type": "category",
    "message": "message",
    "details": "message",
    "enquiry": "message",
    "inquiry": "message",
}


def parse_lead_message(text: str) -> dict | None:
    """Parse a structured lead message into a raw lead dict.

    Expected format (one field per line, case-insensitive keys)::

        Name: Adaeze O.
        Contact: +2348000000001
        Category: booking
        Message: I need a dispatch rider tomorrow, it is urgent

    Returns None when the text is not a structured lead (no recognised
    ``Key: value`` lines, or the message field is missing). A missing name
    or contact is left for validation to report, so the sender gets one
    clear correction reply instead of silence.
    """
    fields: dict[str, str] = {}
    current_key: str | None = None
    for line in (text or "").splitlines():
        if ":" in line:
            key, _, value = line.partition(":")
            canonical = _FIELD_ALIASES.get(key.strip().lower())
            if canonical:
                fields[canonical] = value.strip()
                current_key = canonical
                continue
        # Continuation line: append to the previous field (multi-line message).
        if current_key and line.strip():
            fields[current_key] = f"{fields[current_key]} {line.strip()}".strip()

    if not fields or "message" not in fields:
        return None
    fields.setdefault("category", "other")
    fields.setdefault("source", "telegram")
    return fields


class TelegramClient:
    """Tiny wrapper over the two Bot API methods this project needs."""

    def __init__(self, token: str, timeout: int = 35) -> None:
        if not token:
            raise TelegramError("Telegram bot token is empty")
        self._token = token
        self._timeout = timeout

    @classmethod
    def from_env(cls) -> "TelegramClient":
        token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
        if not token:
            raise TelegramError(
                "TELEGRAM_BOT_TOKEN environment variable is not set"
            )
        return cls(token)

    @staticmethod
    def owner_chat_id_from_env() -> int:
        raw = os.environ.get("TELEGRAM_OWNER_CHAT_ID", "").strip()
        if not raw:
            raise TelegramError(
                "TELEGRAM_OWNER_CHAT_ID environment variable is not set"
            )
        try:
            return int(raw)
        except ValueError as exc:
            raise TelegramError(
                "TELEGRAM_OWNER_CHAT_ID must be a numeric chat id"
            ) from exc

    def _call(self, method: str, payload: dict) -> dict:
        request = urllib.request.Request(
            f"{API_BASE}/bot{self._token}/{method}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as response:
                body = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise TelegramError(
                f"Telegram API {method} failed with HTTP {exc.code}"
            ) from exc
        except urllib.error.URLError as exc:
            raise TelegramError(
                f"Telegram API {method} network error: {exc.reason}"
            ) from exc
        if not body.get("ok"):
            raise TelegramError(
                f"Telegram API {method} error: {body.get('description', 'unknown')}"
            )
        return body.get("result", {})

    def send_message(self, chat_id: int, text: str) -> dict:
        return self._call(
            "sendMessage", {"chat_id": chat_id, "text": text}
        )

    def get_updates(self, offset: int | None = None, timeout: int = 30) -> list[dict]:
        payload: dict = {"timeout": timeout, "allowed_updates": ["message"]}
        if offset is not None:
            payload["offset"] = offset
        result = self._call("getUpdates", payload)
        return result if isinstance(result, list) else []
