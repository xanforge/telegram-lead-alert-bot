"""Telegram polling loop.

Flow per incoming message:

- ``/start`` or ``/help`` -> reply with the lead format template.
- Structured lead message -> service intake -> confirm to sender, alert owner.
- Anything else -> reply with the template so the sender can resend properly.

The handler is a pure function of (service, client, owner_chat_id, update),
which makes it testable with a fake client and no network.
"""

from __future__ import annotations

import time

from .service import LeadService
from .telegram_client import (
    HELP_TEXT,
    TelegramClient,
    TelegramError,
    parse_lead_message,
    parse_update,
)


def handle_update(
    service: LeadService,
    client: TelegramClient,
    owner_chat_id: int,
    update: dict,
) -> str:
    """Handle one Telegram update. Returns a short outcome label."""
    incoming = parse_update(update)
    if incoming is None:
        return "ignored"

    text = incoming.text.strip()
    command = text.split()[0].lower() if text else ""
    # Strip @BotName suffix Telegram appends in group chats.
    command = command.split("@")[0]

    if command in ("/start", "/help"):
        client.send_message(incoming.chat_id, HELP_TEXT)
        return "help"

    raw = parse_lead_message(text)
    if raw is None:
        client.send_message(
            incoming.chat_id,
            "Thanks! To make sure your enquiry is logged and answered fast, "
            "please resend it in this format:\n\n" + HELP_TEXT.split("\n\n", 1)[-1],
        )
        return "template_sent"

    result = service.intake(raw)
    if not result.accepted:
        client.send_message(
            incoming.chat_id,
            "⚠️ Your enquiry could not be logged yet:\n"
            + "\n".join(f"- {error}" for error in result.errors)
            + "\n\nPlease correct and resend.",
        )
        return "rejected"

    client.send_message(
        incoming.chat_id,
        "✅ Thank you! Your enquiry has been logged and the business has "
        "been alerted. They will contact you shortly.",
    )
    if result.alert_text:
        client.send_message(owner_chat_id, result.alert_text)
    return "accepted"


def run_polling(
    service: LeadService,
    client: TelegramClient,
    owner_chat_id: int,
    *,
    poll_timeout: int = 30,
    retry_delay: float = 5.0,
) -> None:
    """Long-poll Telegram forever. Ctrl+C to stop."""
    offset: int | None = None
    print("Bot polling started. Press Ctrl+C to stop.")
    while True:
        try:
            updates = client.get_updates(offset=offset, timeout=poll_timeout)
        except TelegramError as exc:
            print(f"Polling error: {exc}. Retrying in {retry_delay}s…")
            time.sleep(retry_delay)
            continue
        for update in updates:
            update_id = update.get("update_id")
            if isinstance(update_id, int):
                offset = update_id + 1
            try:
                outcome = handle_update(service, client, owner_chat_id, update)
                print(f"update {update_id}: {outcome}")
            except TelegramError as exc:
                print(f"update {update_id}: send failed: {exc}")
