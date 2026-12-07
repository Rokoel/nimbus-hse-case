"""Paths and fixed parameters. Everything that changes a published number lives here."""
from __future__ import annotations

import datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACK_ZIP = ROOT / "materials" / "case-06-nimbus-data.zip"
PACK_PREFIX = "case-06-nimbus-data/"
TAXONOMY = Path(__file__).resolve().parent / "taxonomy.json"
VAR_DIR = ROOT / "var"                      # generated, not committed
DB_PATH = VAR_DIR / "nimbus.sqlite3"

SOURCES = ("review", "chat")
SOURCE_LABEL = {"review": "Store reviews", "chat": "Support chats"}

# Export sampling rates documented in the pack README.
REVIEW_RATE_SWITCH = dt.date(2026, 1, 1)    # 1 in 30 before, 1 in 10 on/after
REVIEW_INV_RATE_BEFORE = 30
REVIEW_INV_RATE_AFTER = 10
CHAT_INV_RATE = 650

PACK_SNAPSHOT_DATE = dt.date(2026, 8, 31)   # end of day, per pack README
DIGEST_SAMPLE_PER_SOURCE = 400              # target per source per weekly digest
DIGEST_SEED = "nimbus-digest-v1"
# Weekly digests cover the weeks where both feeds exist in the pack.
DIGEST_FIRST_WEEK = dt.date(2025, 9, 1)

# Publication checks.
COVERAGE_MIN_RATIO = 0.5        # a feed below 50% of its trailing 8-week median is "incomplete"
RELEASE_STALE_DAYS = 28         # trains leave every 14 days; 28 days without one = stale calendar
SMALL_SLICE_N = 100             # denominators below this are flagged as small

AUDIT_BUDGET_PER_WEEK = 120     # Design A: 120 records x 1.5 min = 3 h
AUDIT_MINUTES_PER_RECORD = 1.5


def inverse_rate(source: str, day: dt.date) -> int:
    if source == "chat":
        return CHAT_INV_RATE
    return REVIEW_INV_RATE_AFTER if day >= REVIEW_RATE_SWITCH else REVIEW_INV_RATE_BEFORE


def week_start(day: dt.date) -> dt.date:
    return day - dt.timedelta(days=day.weekday())
