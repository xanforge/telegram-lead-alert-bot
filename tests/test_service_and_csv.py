import csv
import tempfile
import unittest
from pathlib import Path

from telegram_lead_alert_bot.csv_io import export_csv, import_csv
from telegram_lead_alert_bot.service import LeadService
from telegram_lead_alert_bot.storage import LeadStore


class TestLeadService(unittest.TestCase):
    def setUp(self):
        self.store = LeadStore(":memory:")
        self.service = LeadService(self.store)

    def tearDown(self):
        self.store.close()

    def test_intake_accepts_and_alerts(self):
        result = self.service.intake(
            {
                "name": "Adaeze O.",
                "contact": "+2348000000001",
                "category": "booking",
                "message": "I need a rider tomorrow, it is urgent",
            }
        )
        self.assertTrue(result.accepted)
        self.assertEqual(result.lead.priority, "HIGH")
        self.assertIn("[HIGH]", result.alert_text)
        self.assertIn("Adaeze O.", result.alert_text)

    def test_intake_rejects_invalid_without_storing(self):
        result = self.service.intake(
            {"name": "", "contact": "junk", "category": "quote",
             "message": "hi"}
        )
        self.assertFalse(result.accepted)
        self.assertTrue(result.errors)
        self.assertEqual(self.store.count(), 0)

    def test_intake_rejects_duplicate(self):
        raw = {
            "name": "Adaeze O.",
            "contact": "+2348000000001",
            "category": "quote",
            "message": "Please send your price list",
        }
        self.assertTrue(self.service.intake(raw).accepted)
        second = self.service.intake(raw)
        self.assertFalse(second.accepted)
        self.assertIn("duplicate", second.errors[0])

    def test_daily_summary_and_stats(self):
        self.service.intake(
            {"name": "A", "contact": "+2348000000001", "category": "sales",
             "message": "What is the price today, ready to pay"}
        )
        summary = self.service.daily_summary()
        self.assertIn("1 new lead", summary)
        self.assertIn("sales=1", summary)
        stats = self.service.stats()
        self.assertEqual(stats["total"], 1)


class TestCsvIo(unittest.TestCase):
    def setUp(self):
        self.store = LeadStore(":memory:")
        self.service = LeadService(self.store)
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_import_then_export_round_trip(self):
        source = self.dir / "in.csv"
        source.write_text(
            "name,contact,category,message\n"
            "Adaeze O.,+2348000000001,booking,I need a rider tomorrow\n"
            "Bad Row,junk,quote,hi\n"
            "Adaeze O.,+2348000000001,booking,I need a rider tomorrow\n",
            encoding="utf-8",
        )
        results = import_csv(self.service, source)
        self.assertEqual([r.accepted for r in results], [True, False, False])

        out = self.dir / "out.csv"
        self.assertEqual(export_csv(self.store, out), 1)
        with open(out, newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(rows[0]["name"], "Adaeze O.")
        self.assertEqual(rows[0]["source"], "csv")

    def test_export_neutralises_spreadsheet_formulas(self):
        # Customer text is untrusted: a name/message/source starting with a
        # formula character must export as text, not a live spreadsheet
        # formula, when the owner opens the CSV in Excel or Sheets.
        self.service.intake(
            {"name": "=Adaeze", "contact": "+2348000000001",
             "category": "quote", "message": "=2+2 please send your price list",
             "source": "@evil"}
        )
        self.service.intake(
            {"name": "Bola", "contact": "+2348000000002",
             "category": "sales", "message": "Please send your price list"}
        )
        out = self.dir / "out.csv"
        self.assertEqual(export_csv(self.store, out), 2)
        with open(out, newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(rows[0]["name"], "'=Adaeze")
        self.assertEqual(rows[0]["message"], "'=2+2 please send your price list")
        self.assertEqual(rows[0]["source"], "'@evil")
        # Validated phone contacts keep their leading + (re-importable),
        # and ordinary text exports exactly as stored.
        self.assertEqual(rows[0]["contact"], "+2348000000001")
        self.assertEqual(rows[1]["name"], "Bola")
        self.assertEqual(rows[1]["message"], "Please send your price list")

    def test_import_requires_columns(self):
        source = self.dir / "bad.csv"
        source.write_text("name,message\nAdaeze,Hello there\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            import_csv(self.service, source)


if __name__ == "__main__":
    unittest.main()
