"""Telegram Lead & Alert Bot — structured enquiry capture for small businesses."""

from .models import Lead, ValidationError, validate_lead
from .service import IntakeResult, LeadService
from .storage import LeadStore

__version__ = "1.0.0"

__all__ = [
    "IntakeResult",
    "Lead",
    "LeadService",
    "LeadStore",
    "ValidationError",
    "__version__",
    "validate_lead",
]
