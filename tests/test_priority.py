import unittest

from telegram_lead_alert_bot.priority import score_lead


class TestScoreLead(unittest.TestCase):
    def test_plain_support_is_normal(self):
        result = score_lead("support", "My parcel has not arrived yet")
        self.assertEqual(result.label, "NORMAL")

    def test_urgent_booking_is_high(self):
        result = score_lead(
            "booking", "I need a rider tomorrow morning, it is urgent"
        )
        self.assertEqual(result.label, "HIGH")
        self.assertGreaterEqual(result.score, 3)
        self.assertTrue(result.reasons)

    def test_ready_to_pay_is_high(self):
        result = score_lead("sales", "What is the price today? Ready to pay")
        self.assertEqual(result.label, "HIGH")

    def test_word_boundaries_avoid_false_positives(self):
        # "now" inside "know" must not trigger urgency.
        result = score_lead("support", "I know the address, just checking in")
        self.assertEqual(result.label, "NORMAL")
        self.assertNotIn("wants it now", result.reasons)

    def test_negated_urgency_does_not_score(self):
        # A customer saying "not urgent" is telling you to relax; waking
        # the owner for it trains them to ignore HIGH alerts.
        result = score_lead(
            "support", "It is not urgent, no deadline, anytime next week"
        )
        self.assertEqual(result.label, "NORMAL")
        self.assertNotIn("says urgent", result.reasons)
        self.assertNotIn("mentions a deadline", result.reasons)

    def test_not_ready_to_pay_does_not_score(self):
        result = score_lead("sales", "I am not ready to pay yet, just asking")
        self.assertNotIn("ready to transact", result.reasons)

    def test_negation_does_not_cross_a_clause(self):
        # The "not" belongs to "urgent"; "today" is still a real signal.
        result = score_lead(
            "booking", "Not urgent at all, but please come today"
        )
        self.assertIn("mentions today", result.reasons)
        self.assertNotIn("says urgent", result.reasons)


if __name__ == "__main__":
    unittest.main()
