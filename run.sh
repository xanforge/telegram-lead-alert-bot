#!/bin/sh
# Run telegram-lead-alert-bot from this checkout, no install needed.
# Usage: ./run.sh demo | ./run.sh --help | ./run.sh import examples/sample_leads.csv --db leads.db
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
PYTHON=${PYTHON:-python3}

PYTHONPATH="$SCRIPT_DIR/src${PYTHONPATH:+:$PYTHONPATH}" exec "$PYTHON" -m telegram_lead_alert_bot "$@"
