import unittest

from telegram_lead_alert_bot.models import validate_lead
from telegram_lead_alert_bot.storage import DuplicateLeadError, LeadStore


def make_lead(**overrides):
    base = {
        "name": "Adaeze O.",
        "contact": "+2348000000001",
        "category": "booking",
        "message": "I need a rider tomorrow please",
    }
    base.update(overrides)
    return validate_lead(base)


class TestLeadStore(unittest.TestCase):
    def setUp(self):
        self.store = LeadStore(":memory:")

    def tearDown(self):
        self.store.close()

    def test_add_assigns_id_and_round_trips(self):
        stored = self.store.add(make_lead())
        self.assertIsNotNone(stored.id)
        leads = self.store.all_leads()
        self.assertEqual(len(leads), 1)
        self.assertEqual(leads[0].name, "Adaeze O.")
        self.assertEqual(leads[0].contact, "+2348000000001")

    def test_duplicate_contact_and_message_rejected(self):
        self.store.add(make_lead())
        with self.assertRaises(DuplicateLeadError):
            # Same person, differently formatted phone, same message.
            self.store.add(make_lead(contact="+234 800-000-0001"))

    def test_same_contact_new_message_allowed(self):
        self.store.add(make_lead())
        self.store.add(make_lead(message="Actually I need two riders please"))
        self.assertEqual(self.store.count(), 2)

    def test_counts_by_category_and_priority(self):
        self.store.add(make_lead())
        self.store.add(
            make_lead(contact="+2348000000002", category="sales",
                      message="Please send your price list")
        )
        self.assertEqual(
            self.store.counts_by_category(), {"booking": 1, "sales": 1}
        )
        self.assertEqual(self.store.counts_by_priority(), {"NORMAL": 2})


if __name__ == "__main__":
    unittest.main()
