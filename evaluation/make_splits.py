"""Reserve the frozen test set and the pilot sample BEFORE any rule is written.

Partitions (all by record, after import validation and deduplication):
  * pilot   - the last 8 complete weeks of the pack (2026-07-06 .. 2026-08-30) are held out as
              the simulated pilot period. 200 reviews + 200 chats from it are labeled.
  * test    - 400 reviews + 400 chats drawn at random from 2026-01-05 .. 2026-07-05,
              the 26 weeks in which the three case incidents were active.
  * dev     - every other record outside the pilot period. Rules are written on dev only.

Selection is deterministic: records are ordered by sha256(seed|record_id) and the first N kept,
so the split does not depend on Python's random module or on file order.
The plan's worked examples are excluded from test and pilot because they informed the design.

Run:  python evaluation/make_splits.py      (refuses to overwrite an existing split)
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from nimbus import ingest  # noqa: E402

SEED = "nimbus-split-v1"
TEST_WINDOW = (dt.date(2026, 1, 5), dt.date(2026, 7, 5))
PILOT_WINDOW = (dt.date(2026, 7, 6), dt.date(2026, 8, 30))
TEST_N = {"review": 400, "chat": 400}
PILOT_N = {"review": 200, "chat": 200}
DEV_EXAMPLES = {"rve891ae0", "chc5da17b", "ch9993c8b", "rvca1ad08"}

OUT = ROOT / "evaluation" / "data"


def h(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def pick(records, n, tag):
    ordered = sorted(records, key=lambda r: h(f"{SEED}|{tag}|{r['record_id']}"))
    return ordered[:n]


def main() -> None:
    manifest_path = OUT / "splits.json"
    if manifest_path.exists() and "--force" not in sys.argv:
        sys.exit(f"{manifest_path} exists: the split is frozen. Use --force only to rebuild from scratch.")
    pack = ingest.load_pack()
    recs = pack.records

    def in_window(r, w):
        d = dt.date.fromisoformat(r["day"])
        return w[0] <= d <= w[1]

    test, pilot = [], []
    for src in ("review", "chat"):
        pool_t = [r for r in recs if r["source"] == src and in_window(r, TEST_WINDOW)
                  and r["record_id"] not in DEV_EXAMPLES]
        pool_p = [r for r in recs if r["source"] == src and in_window(r, PILOT_WINDOW)
                  and r["record_id"] not in DEV_EXAMPLES]
        test += pick(pool_t, TEST_N[src], f"test|{src}")
        pilot += pick(pool_p, PILOT_N[src], f"pilot|{src}")
    test_ids = {r["record_id"] for r in test}
    pilot_ids = {r["record_id"] for r in pilot}
    dev = [r for r in recs if r["record_id"] not in test_ids and not in_window(r, PILOT_WINDOW)]

    # Overlap check: identical normalised text between dev and the evaluation items.
    dev_texts = Counter(norm(r["text"]) for r in dev if r["text"].strip())
    def overlap(items):
        nonempty = [r for r in items if r["text"].strip()]
        dup = [r for r in nonempty if dev_texts.get(norm(r["text"]))]
        return {"non_empty": len(nonempty), "identical_text_in_dev": len(dup)}

    manifest = {
        "created": dt.date.today().isoformat(),
        "method": "sha256(seed|partition|source|record_id) order, first N; after import validation and dedup",
        "seed": SEED,
        "pack_sha256": pack.pack_sha256,
        "test_window": [d.isoformat() for d in TEST_WINDOW],
        "pilot_window": [d.isoformat() for d in PILOT_WINDOW],
        "excluded_dev_examples": sorted(DEV_EXAMPLES),
        "counts": {
            "test": dict(Counter(r["source"] for r in test)),
            "pilot_labeled": dict(Counter(r["source"] for r in pilot)),
            "pilot_period_all": dict(Counter(r["source"] for r in recs if in_window(r, PILOT_WINDOW))),
            "dev": dict(Counter(r["source"] for r in dev)),
        },
        "overlap": {"test": overlap(test), "pilot": overlap(pilot)},
        "known_limitation": ("The pack's texts are built from repeating phrases, so many short texts "
                             "(e.g. 'good app') also occur in dev. Records are disjoint; texts may not be."),
        "test_ids": sorted(test_ids),
        "pilot_ids": sorted(pilot_ids),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=1), encoding="utf-8")

    # Labeling sheets: text only (no rating, no Support category, no prediction), shuffled.
    lab = OUT / "labeling"
    lab.mkdir(exist_ok=True)
    for name, items in (("test", test), ("pilot", pilot)):
        items = sorted(items, key=lambda r: h(f"sheet|{name}|{r['record_id']}"))
        with open(lab / f"{name}_items.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["record_id", "source", "text"])
            for r in items:
                w.writerow([r["record_id"], r["source"], r["text"]])
    print(json.dumps({k: v for k, v in manifest.items() if k not in ("test_ids", "pilot_ids")}, indent=1))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # output has ≥, · and –: never fail on a cp1252 or ASCII console
    main()
