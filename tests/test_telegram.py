import os
import unittest
from unittest import mock

from telegram_lead_alert_bot.bot import handle_update
from telegram_lead_alert_bot.service import LeadService
from telegram_lead_alert_bot.storage import LeadStore
from telegram_lead_alert_bot.telegram_client import (
    TelegramClient,
    TelegramError,
    parse_lead_message,
    parse_update,
)

OWNER_CHAT_ID = 999000111
CUSTOMER_CHAT_ID = 555000222


def make_update(text, chat_id=CUSTOMER_CHAT_ID):
    return {
        "update_id": 1,
        "message": {
            "message_id": 10,
            "chat": {"id": chat_id, "type": "private"},
            "from": {"id": chat_id, "first_name": "Adaeze", "last_name": "O."},
            "text": text,
        },
    }


class FakeClient:
    """Records send_message calls; no network."""

    def __init__(self):
        self.sent = []

    def send_message(self, chat_id, text):
        self.sent.append((chat_id, text))
        return {"message_id": len(self.sent)}


class TestParseUpdate(unittest.TestCase):
    def test_text_message(self):
        incoming = parse_update(make_update("hello"))
        self.assertEqual(incoming.chat_id, CUSTOMER_CHAT_ID)
        self.assertEqual(incoming.sender_name, "Adaeze O.")

    def test_non_text_ignored(self):
        self.assertIsNone(parse_update({"update_id": 2, "message": {"chat": {"id": 1}}}))
        self.assertIsNone(parse_update({"update_id": 3}))


class TestParseLeadMessage(unittest.TestCase):
    def test_structured_message(self):
        raw = parse_lead_message(
            "Name: Adaeze O.\n"
            "Contact: +2348000000001\n"
            "Category: Booking\n"
            "Message: I need a rider tomorrow, it is urgent"
        )
        self.assertEqual(raw["name"], "Adaeze O.")
        self.assertEqual(raw["category"], "Booking")
        self.assertIn("urgent", raw["message"])

    def test_aliases_and_multiline_message(self):
        raw = parse_lead_message(
            "name: Bola\nphone: 08000000002\ntype: sales\n"
            "details: I want two units\nplease confirm availability"
        )
        self.assertEqual(raw["contact"], "08000000002")
        self.assertEqual(
            raw["message"], "I want two units please confirm availability"
        )

    def test_unstructured_returns_none(self):
        self.assertIsNone(parse_lead_message("hello, do you deliver?"))
        self.assertIsNone(parse_lead_message(""))


class TestHandleUpdate(unittest.TestCase):
    def setUp(self):
        self.store = LeadStore(":memory:")
        self.service = LeadService(self.store)
        self.client = FakeClient()

    def tearDown(self):
        self.store.close()

    def handle(self, text):
        return handle_update(
            self.service, self.client, OWNER_CHAT_ID, make_update(text)
        )

    def test_start_sends_help(self):
        self.assertEqual(self.handle("/start"), "help")
        self.assertEqual(self.client.sent[0][0], CUSTOMER_CHAT_ID)
        self.assertIn("Name:", self.client.sent[0][1])

    def test_valid_lead_confirms_and_alerts_owner(self):
        outcome = self.handle(
            "Name: Adaeze O.\nContact: +2348000000001\n"
            "Category: booking\nMessage: I need a rider tomorrow, urgent"
        )
        self.assertEqual(outcome, "accepted")
        recipients = [chat_id for chat_id, _ in self.client.sent]
        self.assertEqual(recipients, [CUSTOMER_CHAT_ID, OWNER_CHAT_ID])
        self.assertIn("[HIGH]", self.client.sent[1][1])
        self.assertEqual(self.store.count(), 1)

    def test_invalid_lead_gets_correction_reply_no_alert(self):
        outcome = self.handle(
            "Name: \nContact: junk\nCategory: quote\nMessage: hi"
        )
        self.assertEqual(outcome, "rejected")
        self.assertEqual(len(self.client.sent), 1)
        self.assertIn("could not be logged", self.client.sent[0][1])

    def test_free_text_gets_template(self):
        self.assertEqual(self.handle("do you deliver to Lekki?"), "template_sent")
        self.assertIn("Name:", self.client.sent[0][1])


class TestClientEnv(unittest.TestCase):
    def test_missing_token_raises_without_leaking(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(TelegramError):
                TelegramClient.from_env()
            with self.assertRaises(TelegramError):
                TelegramClient.owner_chat_id_from_env()

    def test_owner_chat_id_parsing(self):
        with mock.patch.dict(
            os.environ, {"TELEGRAM_OWNER_CHAT_ID": "12345"}, clear=True
        ):
            self.assertEqual(TelegramClient.owner_chat_id_from_env(), 12345)
        with mock.patch.dict(
            os.environ, {"TELEGRAM_OWNER_CHAT_ID": "abc"}, clear=True
        ):
            with self.assertRaises(TelegramError):
                TelegramClient.owner_chat_id_from_env()


if __name__ == "__main__":
    unittest.main()
