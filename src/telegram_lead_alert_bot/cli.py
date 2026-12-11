"""Command-line interface.

Examples::

    telegram-lead-alert-bot demo
    telegram-lead-alert-bot import examples/sample_leads.csv --db leads.db
    telegram-lead-alert-bot export leads.csv --db leads.db
    telegram-lead-alert-bot stats --db leads.db
    telegram-lead-alert-bot run-bot --db leads.db
"""

from __future__ import annotations

import argparse
import sys

from .bot import run_polling
from .csv_io import export_csv, import_csv
from .service import LeadService
from .storage import LeadStore
from .telegram_client import TelegramClient, TelegramError

DEMO_LEADS: list[dict] = [
    {
        "name": "Demo Customer A",
        "contact": "+2348000000001",
        "category": "quote",
        "message": "Hello, please send your price list for dispatch within Lagos.",
        "source": "demo",
    },
    {
        "name": "Demo Customer B",
        "contact": "+2348000000002",
        "category": "booking",
        "message": "I need a rider tomorrow morning, it is urgent please.",
        "source": "demo",
    },
    {
        "name": "Demo Customer C",
        "contact": "demo.customer.c@example.com",
        "category": "support",
        "message": "My parcel has not arrived yet, can you check the status?",
        "source": "demo",
    },
    {
        "name": "Demo Customer D",
        "contact": "@demo_customer_d",
        "category": "sales",
        "message": "What is the price today? I am ready to pay.",
        "source": "demo",
    },
    # Invalid on purpose: shows validation rejecting junk.
    {
        "name": "",
        "contact": "not-a-contact",
        "category": "quote",
        "message": "hi",
        "source": "demo",
    },
    # Duplicate of Demo Customer A: shows dedupe.
    {
        "name": "Demo Customer A",
        "contact": "+234 800-000-0001",
        "category": "quote",
        "message": "Hello, please send your price list for dispatch within Lagos.",
        "source": "demo",
    },
]


def _print_result(index: int, result) -> None:
    if result.accepted and result.lead:
        print(result.alert_text)
        print()
    else:
        print(f"✗ enquiry #{index} rejected: {'; '.join(result.errors)}")


def cmd_demo(_args: argparse.Namespace) -> int:
    """Run the full pipeline on fictional data, in memory. No setup needed."""
    with LeadStore(":memory:") as store:
        service = LeadService(store)
        print(f"Simulating {len(DEMO_LEADS)} incoming enquiries…\n")
        print("OWNER ALERTS:")
        accepted = rejected = 0
        for index, raw in enumerate(DEMO_LEADS, start=1):
            result = service.intake(raw)
            _print_result(index, result)
            accepted += int(result.accepted)
            rejected += int(not result.accepted)
        print(f"Accepted: {accepted}, rejected: {rejected}")
        print(f"Daily summary: {service.daily_summary()}")
    return 0


def cmd_import(args: argparse.Namespace) -> int:
    with LeadStore(args.db) as store:
        service = LeadService(store)
        try:
            results = import_csv(service, args.csv_file)
        except (OSError, ValueError) as exc:
            print(f"Import failed: {exc}", file=sys.stderr)
            return 1
        accepted = sum(int(r.accepted) for r in results)
        for index, result in enumerate(results, start=1):
            if not result.accepted:
                print(f"✗ row {index}: {'; '.join(result.errors)}")
        print(f"Imported {accepted}/{len(results)} leads into {args.db}.")
        print(service.daily_summary())
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    with LeadStore(args.db) as store:
        count = export_csv(store, args.csv_file)
    print(f"Exported {count} lead(s) to {args.csv_file}.")
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    with LeadStore(args.db) as store:
        service = LeadService(store)
        stats = service.stats()
        print(f"Total leads: {stats['total']}")
        print(f"By category: {stats['by_category'] or '{}'}")
        print(f"By priority: {stats['by_priority'] or '{}'}")
        print(service.daily_summary())
    return 0


def cmd_run_bot(args: argparse.Namespace) -> int:
    try:
        client = TelegramClient.from_env()
        owner_chat_id = TelegramClient.owner_chat_id_from_env()
    except TelegramError as exc:
        print(f"Cannot start bot: {exc}", file=sys.stderr)
        print(
            "Set TELEGRAM_BOT_TOKEN and TELEGRAM_OWNER_CHAT_ID "
            "(see README / .env.example).",
            file=sys.stderr,
        )
        return 1
    with LeadStore(args.db) as store:
        service = LeadService(store)
        try:
            run_polling(service, client, owner_chat_id)
        except KeyboardInterrupt:
            print("\nBot stopped.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="telegram-lead-alert-bot",
        description=(
            "Capture structured Telegram enquiries, validate and dedupe "
            "them, alert the business owner instantly, and log every lead."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("demo", help="run the pipeline on fictional demo data")

    p_import = sub.add_parser("import", help="import leads from a CSV file")
    p_import.add_argument("csv_file")
    p_import.add_argument("--db", default="leads.db")

    p_export = sub.add_parser("export", help="export all leads to a CSV file")
    p_export.add_argument("csv_file")
    p_export.add_argument("--db", default="leads.db")

    p_stats = sub.add_parser("stats", help="show lead counts and today's summary")
    p_stats.add_argument("--db", default="leads.db")

    p_bot = sub.add_parser("run-bot", help="start the Telegram polling bot")
    p_bot.add_argument("--db", default="leads.db")
    return parser


_COMMANDS = {
    "demo": cmd_demo,
    "import": cmd_import,
    "export": cmd_export,
    "stats": cmd_stats,
    "run-bot": cmd_run_bot,
}


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return _COMMANDS[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())
