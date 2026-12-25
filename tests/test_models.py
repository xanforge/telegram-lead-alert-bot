import unittest

from telegram_lead_alert_bot.models import (
    ValidationError,
    is_valid_contact,
    message_hash,
    normalize_contact,
    validate_lead,
)


def raw(**overrides):
    base = {
        "name": "Adaeze O.",
        "contact": "+2348000000001",
        "category": "booking",
        "message": "I need a rider tomorrow please",
    }
    base.update(overrides)
    return base


class TestNormalizeContact(unittest.TestCase):
    def test_phone_formatting_variants_match(self):
        self.assertEqual(
            normalize_contact("+234 800-000-0001"), "+2348000000001"
        )
        self.assertEqual(normalize_contact(" (0800) 000 0001 "), "+2348000000001")

    def test_nigerian_number_formats_all_match(self):
        # Same customer, four common ways of writing one Nigerian number.
        expected = "+2348000000001"
        for variant in (
            "0800 000 0001",        # local trunk format
            "+234 800 000 0001",    # international
            "00234 800 000 0001",   # 00 international prefix
            "+234 0800 000 0001",   # trunk 0 kept after country code
        ):
            self.assertEqual(normalize_contact(variant), expected, variant)

    def test_bare_country_code_and_foreign_00_prefix(self):
        self.assertEqual(
            normalize_contact("234 800 000 0001"), "+2348000000001"
        )
        self.assertEqual(
            normalize_contact("0044 20 7946 0958"), "+442079460958"
        )

    def test_non_nigerian_local_number_untouched(self):
        # A short local number is not assumed to be Nigerian.
        self.assertEqual(normalize_contact("0800 0001"), "08000001")

    def test_email_lowercased(self):
        self.assertEqual(
            normalize_contact("Ada@Example.COM"), "ada@example.com"
        )

    def test_handle_lowercased(self):
        self.assertEqual(normalize_contact("@Adaeze_O"), "@adaeze_o")


class TestIsValidContact(unittest.TestCase):
    def test_accepts_email_phone_handle(self):
        self.assertTrue(is_valid_contact("ada@example.com"))
        self.assertTrue(is_valid_contact("+2348000000001"))
        self.assertTrue(is_valid_contact("08000000001"))
        self.assertTrue(is_valid_contact("@adaeze_o"))

    def test_rejects_junk(self):
        for bad in ("", "not-a-contact", "123", "ada@", "@x", "a b c"):
            self.assertFalse(is_valid_contact(bad), bad)


class TestValidateLead(unittest.TestCase):
    def test_valid_lead_is_normalised(self):
        lead = validate_lead(
            raw(name="  Adaeze   O. ", category="BOOKING",
                contact="+234 800-000-0001")
        )
        self.assertEqual(lead.name, "Adaeze O.")
        self.assertEqual(lead.category, "booking")
        self.assertEqual(lead.contact, "+2348000000001")
        self.assertEqual(lead.source, "telegram")

    def test_all_errors_reported_together(self):
        with self.assertRaises(ValidationError) as ctx:
            validate_lead(raw(name="", contact="junk", category="nope",
                              message="hi"))
        errors = " ".join(ctx.exception.errors)
        self.assertIn("name missing", errors)
        self.assertIn("invalid contact", errors)
        self.assertIn("invalid category", errors)
        self.assertIn("message too short", errors)

    def test_default_category_other(self):
        data = raw()
        del data["category"]
        self.assertEqual(validate_lead(data).category, "other")


class TestMessageHash(unittest.TestCase):
    def test_same_contact_and_message_same_hash(self):
        self.assertEqual(
            message_hash("+234 800-000-0001", "Need a rider  tomorrow"),
            message_hash("+2348000000001", "need a rider tomorrow"),
        )

    def test_local_and_international_format_same_hash(self):
        self.assertEqual(
            message_hash("0800 000 0001", "Need a rider tomorrow"),
            message_hash("+2348000000001", "need a rider tomorrow"),
        )

    def test_different_message_different_hash(self):
        self.assertNotEqual(
            message_hash("+2348000000001", "Need a rider"),
            message_hash("+2348000000001", "Need two riders"),
        )


if __name__ == "__main__":
    unittest.main()
