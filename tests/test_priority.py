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


if __name__ == "__main__":
    unittest.main()
