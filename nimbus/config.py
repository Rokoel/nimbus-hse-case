"""Paths and fixed parameters. Everything that changes a published number lives here."""
from __future__ import annotations

import datetime as dt
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACK_ZIP = ROOT / "materials" / "case-06-nimbus-data.zip"
PACK_PREFIX = "case-06-nimbus-data/"
TAXONOMY = Path(__file__).resolve().parent / "taxonomy.json"
# Which classifier feeds the digest. "rules" (taxonomy.json) is the released one; "tfidf" (TFIDF_CLASSIFIER_PROPOSAL.md)
# and "gigachat" (CODEBOOK_V1_2_DECISION_RU.md; offline replay of cached answers) are candidates, selected with
# `python run.py --classifier NAME` or NIMBUS_CLASSIFIER=NAME (nimbus/classifiers.py).
CLASSIFIER = os.environ.get("NIMBUS_CLASSIFIER", "rules")
TFIDF_ARTIFACT = Path(__file__).resolve().parent / "models" / "tfidf.json"
GIGACHAT_FROZEN = Path(__file__).resolve().parent / "models" / "gigachat.json"
GIGACHAT_CACHE = Path(__file__).resolve().parent / "models" / "gigachat_cache.jsonl"


def candidate_files(kind: str) -> tuple:
    """The files a candidate classifier reads; they are part of the rebuild fingerprint."""
    return {"tfidf": (TFIDF_ARTIFACT,), "gigachat": (GIGACHAT_FROZEN, GIGACHAT_CACHE)}.get(kind, ())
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
# The period each export declares it covers, inclusive (pack README, "Files"). A real daily export states
# its covered day in its manifest; the pack states one window per file. A weekly digest is published only
# when every feed declares coverage of the whole week: row volume alone cannot prove a week is complete.
FEED_DECLARED = {"review": (dt.date(2023, 9, 1), dt.date(2026, 8, 31)),
                 "chat": (dt.date(2025, 9, 1), dt.date(2026, 8, 31))}
DIGEST_SAMPLE_PER_SOURCE = 400              # target per source per weekly digest
DIGEST_SEED = "nimbus-digest-v1"
# Weekly digests cover the weeks where both feeds exist in the pack.
DIGEST_FIRST_WEEK = dt.date(2025, 9, 1)

# Publication checks.
COVERAGE_MIN_RATIO = 0.5        # volume anomaly: below 50% of the trailing 8-week median holds the week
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
