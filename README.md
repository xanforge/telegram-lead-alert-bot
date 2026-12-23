# Telegram Lead & Alert Bot

[![CI](https://github.com/xanforge/telegram-lead-alert-bot/actions/workflows/ci.yml/badge.svg)](https://github.com/xanforge/telegram-lead-alert-bot/actions/workflows/ci.yml)
[![Demo](https://github.com/xanforge/telegram-lead-alert-bot/actions/workflows/demo.yml/badge.svg)](https://github.com/xanforge/telegram-lead-alert-bot/actions/workflows/demo.yml)
[![Release](https://github.com/xanforge/telegram-lead-alert-bot/actions/workflows/release.yml/badge.svg)](https://github.com/xanforge/telegram-lead-alert-bot/actions/workflows/release.yml)

**Structured enquiry capture for small businesses — no enquiry buried in chat, no lead answered late.**

Small businesses take bookings, orders, and questions through chat all day. The problem: enquiries arrive as free text, get buried under newer messages, arrive without a phone number, or get sent twice. This bot fixes that with a simple, guided format:

1. A customer messages the bot in a clear structure (name, contact, category, message).
2. The bot **validates** it — missing or invalid details get one clear correction reply, not silence.
3. **Duplicates are filtered** (same contact + same message, even with different phone formatting).
4. Urgent leads are **flagged HIGH priority** with transparent, explainable signals.
5. The business owner gets an **instant alert**; the customer gets a confirmation.
6. Every lead is **logged to SQLite** and exportable to CSV/spreadsheet, with a daily summary.

Built with **Python 3.10+ standard library only** — zero dependencies to install, audit, or break.

> Demo data in this repo is fictional. This is a working open-source build of the intake → alert → log system XanForge customises for clients (their own bot, categories, fields, and hosting).

---

## Features

- 📥 **Structured intake** via Telegram (`Name: / Contact: / Category: / Message:`), with field aliases (`phone`, `email`, `type`, `details`…) and multi-line messages
- ✅ **Validation** — email / phone / @handle contacts, category whitelist, length limits, all errors reported in one reply
- 🔁 **Duplicate detection** — normalised contact + message hash with a database-level UNIQUE constraint
  - Nigerian numbers normalise across formats — `0800 000 0001`, `+234 800 000 0001`, `00234 800 000 0001`, and `+234 0800 000 0001` are recognised as the same customer, so reformatting a number cannot create a duplicate lead
- 🔔 **Priority scoring** — urgent wording ("urgent", "tomorrow", "ready to pay"…) and category raise a lead to HIGH, with the reasons shown in the alert
- 🗄️ **SQLite storage** — single-file database, no server needed
- 📊 **CSV import/export + daily summary + stats** — spreadsheet-ready reporting, with formula-injection-safe export (customer text starting with `=`, `+`, `-`, or `@` is neutralised so it cannot become a live formula when the owner opens the file in Excel/Sheets)
- 🤖 **Telegram polling bot** — `/start`, `/help`, confirmations, owner alerts; token from environment only
- 🧪 **Tested** — `unittest` suite covering validation, dedupe, priority, storage, CSV, service layer, and Telegram parsing (mocked, no network)
- 📦 **Zero dependencies** — stdlib only (`sqlite3`, `urllib`, `csv`, `argparse`…)

## Architecture

```mermaid
flowchart LR
    C[Customer on Telegram] -->|structured message| B[Bot polling loop<br/>bot.py]
    B --> P[Message parser<br/>telegram_client.py]
    P --> S[Service layer<br/>service.py]
    CSV[CSV import<br/>csv_io.py] --> S
    CLI[CLI demo / stats<br/>cli.py] --> S
    S --> V[Validation<br/>models.py]
    S --> PR[Priority scoring<br/>priority.py]
    S --> DB[(SQLite<br/>storage.py<br/>dedupe hash UNIQUE)]
    S -->|owner alert| O[Business owner]
    S -->|confirmation / correction| C
    DB --> EX[CSV export +<br/>daily summary]
```

The **service layer is the single place business rules live** — Telegram, CSV import, and the CLI all go through the same `intake()` pipeline, so behaviour is identical on every channel.

## Quickstart (demo, 30 seconds)

No install, no token, no setup:

```bash
git clone https://github.com/xanforge/telegram-lead-alert-bot.git
cd telegram-lead-alert-bot
./telegram-lead-alert-bot demo
```

You'll see the full pipeline on fictional data: owner alerts (including HIGH-priority flags), a junk enquiry rejected by validation, a duplicate filtered, and the daily summary.

## Executable

There are four ways to run it — all Python 3.10+, standard library only:

**1. Directly from the checkout (no install):**

```bash
./telegram-lead-alert-bot demo     # tracked executable launcher
./run.sh demo                      # same thing via shell wrapper
PYTHONPATH=src python -m telegram_lead_alert_bot demo
```

On Windows: `run.bat demo` (uses the `py` launcher if available).

**2. Single-file executable zipapp** — build one portable file you can copy anywhere Python 3.10+ exists:

```bash
python3 scripts/build_zipapp.py    # or: make build
./dist/telegram-lead-alert-bot.pyz demo
./dist/telegram-lead-alert-bot.pyz --help
```

The `.pyz` carries a `#!/usr/bin/env python3` shebang and the executable bit on Linux/macOS. On Windows, run it as `py dist\telegram-lead-alert-bot.pyz demo`. The built file is git-ignored; `scripts/build_zipapp.py` rebuilds it from source.

**3. Installed console script:**

```bash
pip install .
telegram-lead-alert-bot demo
```

**4. Make targets:** `make demo`, `make test`, `make build`, `make install`, `make clean`.

## CLI usage

```bash
# Import leads from CSV (validation + dedupe applied per row)
telegram-lead-alert-bot import examples/sample_leads.csv --db leads.db

# Export everything to a spreadsheet-ready CSV
telegram-lead-alert-bot export leads.csv --db leads.db

# Counts by category/priority + today's summary
telegram-lead-alert-bot stats --db leads.db

# Run the live Telegram bot (env vars required, see below)
telegram-lead-alert-bot run-bot --db leads.db
```

Without installing, prefix commands with `PYTHONPATH=src python -m telegram_lead_alert_bot` instead of `telegram-lead-alert-bot`.

## Telegram setup

1. On Telegram, message **[@BotFather](https://t.me/BotFather)**, send `/newbot`, and follow the prompts. You'll receive a **bot token** (looks like `123456789:AA...`).
2. Send your new bot any message (e.g. `/start`) from the account that should receive owner alerts.
3. Find your numeric chat id: open `https://api.telegram.org/bot<YOUR_TOKEN>/getUpdates` in a browser and read `"chat": {"id": ...}`.
4. Set the environment variables (see [`.env.example`](.env.example)):

   ```bash
   export TELEGRAM_BOT_TOKEN="123456789:AA..."   # your token from BotFather
   export TELEGRAM_OWNER_CHAT_ID="123456789"     # your numeric chat id
   ```

5. Start the bot:

   ```bash
   telegram-lead-alert-bot run-bot --db leads.db
   ```

6. Share your bot's `t.me/YourBotName` link with customers. They send `/start` to get the format, then their enquiry.

### Message format customers send

```text
Name: Adaeze O.
Contact: +2348000000001
Category: booking
Message: I need a rider tomorrow morning, it is urgent please.
```

Categories: `booking`, `quote`, `sales`, `support`, `other`. Aliases accepted: `phone`/`email` for contact, `type` for category, `details`/`enquiry` for message. Free-text messages get a friendly reply with the template; invalid structured messages get a specific correction list.

### Owner alert example

```text
🔔 [HIGH] New booking lead: Adaeze O.
Contact: +2348000000001
Message: I need a rider tomorrow morning, it is urgent please.
Source: telegram
Priority signals: booking category, says urgent, mentions tomorrow
```

## CSV format

Import (header required; `category` and `source` optional):

```csv
name,contact,category,message,source
Demo Customer A,+2348000000001,quote,"Hello, please send your price list.",csv
```

See [`examples/sample_leads.csv`](examples/sample_leads.csv). Export includes `id`, `created_at`, `priority`, and `priority_score` for reporting.

## Environment variables

| Variable | Required for | Description |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | `run-bot` | Bot token from @BotFather |
| `TELEGRAM_OWNER_CHAT_ID` | `run-bot` | Numeric chat id that receives owner alerts |

## Security & privacy

- **Tokens live in environment variables only** — never hard-coded, never logged, never included in error messages. `.env` and `*.db` are git-ignored.
- **Collect the minimum.** The bot asks for name, one contact route, category, and a short message. Do **not** use it to collect confidential documents, medical details, passwords, OTPs, or payment credentials.
- **Exports are spreadsheet-safe.** Customer-supplied name/message/source cells that start with a formula character (`=`, `+`, `-`, `@`) are prefixed with an apostrophe on CSV export, so a crafted enquiry cannot turn into a live formula in Excel/Google Sheets. Validated phone contacts keep their leading `+`, so exports stay re-importable.
- **Lead data stays yours** — a local SQLite file you control; export or delete it any time. Back it up like any business record, and respect your local data-protection obligations (e.g. Nigeria Data Protection Act, GDPR) for the personal data customers send you.
- If a token ever leaks, revoke it immediately via @BotFather (`/revoke`) and issue a new one.

## Testing

```bash
python -m unittest discover -s tests -t . -v
```

No network or token needed — Telegram handling is tested with a fake client. CI runs the suite plus executable smoke tests on Python 3.10, 3.11, and 3.12 (see [CI/CD](#cicd-github-actions)).

## Project layout

```text
src/telegram_lead_alert_bot/
├── models.py           # Lead model, contact normalisation, validation
├── priority.py         # Transparent priority scoring
├── storage.py          # SQLite storage + dedupe
├── service.py          # Intake pipeline, owner alerts, daily summary
├── csv_io.py           # CSV import/export
├── telegram_client.py  # Bot API client (urllib) + message parsing
├── bot.py              # Polling loop + update handling
└── cli.py              # demo / import / export / stats / run-bot
tests/                  # unittest suite (no network)
examples/               # fictional sample leads
telegram-lead-alert-bot # executable launcher (./telegram-lead-alert-bot demo)
run.sh / run.bat        # no-install wrappers for Unix / Windows
scripts/build_zipapp.py # builds dist/telegram-lead-alert-bot.pyz
Makefile                # make demo / test / build / install / clean
.github/workflows/      # ci.yml (test+build+artifact), demo.yml, release.yml
```

## CI/CD (GitHub Actions)

This repo builds, tests, and releases itself from GitHub — three workflows in [`.github/workflows/`](.github/workflows/):

| Workflow | Trigger | What it does |
|---|---|---|
| **CI** (`ci.yml`) | push to `main`, pull request, manual | Matrix test on Python 3.10 / 3.11 / 3.12: unit tests, `./telegram-lead-alert-bot demo`, `./run.sh --help`, builds the `.pyz`, runs `./dist/telegram-lead-alert-bot.pyz demo`, uploads the `.pyz` as a workflow artifact (30-day retention) |
| **Demo** (`demo.yml`) | manual only | Runs the fictional-data demo on a GitHub-hosted runner and publishes the output to the job summary |
| **Release** (`release.yml`) | tag `v*`, or manual with optional version input | Tests, builds the `.pyz`, smoke-tests it, creates a GitHub Release with generated notes and the `.pyz` attached |

**Run the demo from GitHub (no local install):** open the repo's **Actions** tab → **Demo** → **Run workflow** → open the finished run to read the demo output in the job summary. CI can also be re-run manually the same way (**Actions → CI → Run workflow**).

**Download the built executable:** either from a CI run's **Artifacts** section (`telegram-lead-alert-bot-pyz`), or from the **Releases** page for a tagged version. Then:

```bash
chmod +x telegram-lead-alert-bot.pyz
./telegram-lead-alert-bot.pyz demo
```

**Cut a release:**

```bash
git tag v0.1.0
git push origin v0.1.0
```

The Release workflow tests, builds, and publishes `v0.1.0` with the `.pyz` attached. You can also trigger it manually (**Actions → Release → Run workflow**) and optionally type the version.

> **Honest limit:** GitHub Actions is for CI, builds, demos, and releases — it is **not** a 24/7 host for the live bot (jobs are time-limited and stop when the run ends). Run `run-bot` on your own machine/VPS/hosting for a live deployment; use Actions to verify and ship each version.

## Roadmap

- [ ] Inline-button category picker (tap instead of type)
- [ ] Webhook mode for hosted deployments
- [ ] Google Sheets sync alongside CSV export
- [ ] WhatsApp channel adapter (same service layer)
- [ ] Owner commands: `/today`, `/leads`, `/export` inside Telegram
- [ ] Optional AI summarisation of long enquiries (with human review)

## Built by XanForge

I build practical automation for small businesses and professional offices:

- **Telegram Lead & Alert Bots** — structured intake, instant owner alerts, spreadsheet logging (this project, customised to your fields and categories)
- **Spreadsheet workflow automation** — validation, de-duplication, reporting, scheduled summaries
- **API monitoring & integrations** — uptime alerts, Telegram notifications, REST API glue
- **WhatsApp-enquiry business websites**

Want this set up for your business — your bot, your categories, live in 7 days? Two pilot slots are open at a fixed pilot price in exchange for honest feedback.

- GitHub: [github.com/xanforge](https://github.com/xanforge)
- Business contact: https://xanforge.github.io/contact.html

## License

[MIT](LICENSE) © 2026 Blxkhearted Xvn. Use it, fork it, ship it — attribution appreciated.
