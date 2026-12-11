"""Service layer: intake -> validate -> score -> dedupe -> store -> alert.

This is the one place business rules live. The CLI, CSV importer, and
Telegram bot all call :meth:`LeadService.intake` so behaviour is identical
no matter which channel a lead arrives through.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, time, timezone

from .models import Lead, ValidationError, validate_lead
from .priority import score_lead
from .storage import DuplicateLeadError, LeadStore


@dataclass(frozen=True)
class IntakeResult:
    accepted: bool
    lead: Lead | None = None
    errors: tuple[str, ...] = ()
    alert_text: str | None = None
    priority_reasons: tuple[str, ...] = ()


def format_owner_alert(lead: Lead, reasons: tuple[str, ...] = ()) -> str:
    """Plain-text alert the business owner receives for a new lead."""
    lines = [
        f"🔔 [{lead.priority}] New {lead.category} lead: {lead.name}",
        f"Contact: {lead.contact}",
        f"Message: {lead.message}",
        f"Source: {lead.source}",
    ]
    if reasons:
        lines.append(f"Priority signals: {', '.join(reasons)}")
    return "\n".join(lines)


class LeadService:
    def __init__(self, store: LeadStore) -> None:
        self.store = store

    def intake(self, raw: dict) -> IntakeResult:
        """Process one raw lead mapping. Never raises for bad input."""
        try:
            lead = validate_lead(raw)
        except ValidationError as exc:
            return IntakeResult(accepted=False, errors=tuple(exc.errors))

        priority = score_lead(lead.category, lead.message)
        lead = replace(
            lead, priority=priority.label, priority_score=priority.score
        )

        try:
            stored = self.store.add(lead)
        except DuplicateLeadError as exc:
            return IntakeResult(accepted=False, errors=(str(exc),))

        return IntakeResult(
            accepted=True,
            lead=stored,
            alert_text=format_owner_alert(stored, priority.reasons),
            priority_reasons=priority.reasons,
        )

    def daily_summary(self, day: datetime | None = None) -> str:
        """One-line summary of leads received on ``day`` (UTC, default today)."""
        day = day or datetime.now(timezone.utc)
        start = datetime.combine(day.date(), time.min, tzinfo=timezone.utc)
        by_category = self.store.counts_by_category(since=start)
        by_priority = self.store.counts_by_priority(since=start)
        total = sum(by_category.values())
        if total == 0:
            return f"No new leads on {day.date().isoformat()}."
        breakdown = ", ".join(
            f"{category}={count}" for category, count in by_category.items()
        )
        high = by_priority.get("HIGH", 0)
        return (
            f"{total} new lead(s) on {day.date().isoformat()}: {breakdown} "
            f"({high} HIGH priority)"
        )

    def stats(self) -> dict:
        return {
            "total": self.store.count(),
            "by_category": self.store.counts_by_category(),
            "by_priority": self.store.counts_by_priority(),
        }
