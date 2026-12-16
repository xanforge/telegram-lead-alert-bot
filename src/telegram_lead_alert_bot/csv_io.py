"""CSV import/export.

Import format (header required, column order flexible)::

    name,contact,category,message,source
    Demo Customer A,+2348000000001,quote,Please send a price list,csv

``source`` is optional and defaults to ``csv``. Export writes every stored
lead, including priority and timestamps, ready to open in a spreadsheet.
Free-text cells are neutralised against spreadsheet formula injection (see
:func:`spreadsheet_safe`), because the export is exactly the file a business
owner opens in Excel or Google Sheets.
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

# Characters a spreadsheet treats as the start of a formula when they lead a
# cell. Customer text is untrusted: a "message" like ``=HYPERLINK(...)`` must
# stay text when the owner opens the export, not become a live formula.
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def spreadsheet_safe(value: object) -> object:
    """Return ``value`` safe to write as a spreadsheet cell.

    Strings whose first non-space character could start a formula get a
    leading apostrophe, which Excel/Sheets render as a text marker (the
    apostrophe itself is not displayed). Everything else is returned
    unchanged, so normal names and messages export exactly as stored.
    Validated contacts are not passed through here: a phone number must
    keep its leading ``+`` so the export can be re-imported.
    """
    if isinstance(value, str) and value.lstrip(" ").startswith(_FORMULA_PREFIXES):
        return "'" + value
    return value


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
                    "name": spreadsheet_safe(lead.name),
                    "contact": lead.contact,
                    "category": lead.category,
                    "message": spreadsheet_safe(lead.message),
                    "source": spreadsheet_safe(lead.source),
                    "priority": lead.priority,
                    "priority_score": lead.priority_score,
                }
            )
    return len(leads)
