"""CSV import/export.

Import format (header required, column order flexible)::

    name,contact,category,message,source
    Demo Customer A,+2348000000001,quote,Please send a price list,csv

``source`` is optional and defaults to ``csv``. Export writes every stored
lead, including priority and timestamps, ready to open in a spreadsheet.
"""

from __future__ import annotations

import csv
from pathlib import Path

from .service import IntakeResult, LeadService
from .storage import LeadStore

IMPORT_FIELDS = ("name", "contact", "category", "message", "source")
EXPORT_FIELDS = (
    "id",
    "created_at",
    "name",
    "contact",
    "category",
    "message",
    "source",
    "priority",
    "priority_score",
)


def import_csv(service: LeadService, path: str | Path) -> list[IntakeResult]:
    """Import every row through the service layer (validation + dedupe)."""
    results: list[IntakeResult] = []
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError("CSV file has no header row")
        missing = {"name", "contact", "message"} - {
            (name or "").strip().lower() for name in reader.fieldnames
        }
        if missing:
            raise ValueError(
                f"CSV is missing required column(s): {', '.join(sorted(missing))}"
            )
        for row in reader:
            raw = {
                (key or "").strip().lower(): (value or "").strip()
                for key, value in row.items()
                if key
            }
            raw.setdefault("category", "other")
            raw.setdefault("source", "csv")
            if not raw.get("source"):
                raw["source"] = "csv"
            results.append(service.intake(raw))
    return results


def export_csv(store: LeadStore, path: str | Path) -> int:
    """Write all leads to ``path``. Returns the number of rows written."""
    leads = store.all_leads()
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(EXPORT_FIELDS))
        writer.writeheader()
        for lead in leads:
            writer.writerow(
                {
                    "id": lead.id,
                    "created_at": lead.created_at.isoformat(),
                    "name": lead.name,
                    "contact": lead.contact,
                    "category": lead.category,
                    "message": lead.message,
                    "source": lead.source,
                    "priority": lead.priority,
                    "priority_score": lead.priority_score,
                }
            )
    return len(leads)
