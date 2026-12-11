"""Allow ``python -m telegram_lead_alert_bot …``."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
