"""Human spot-check of the stand-in labels.

    python evaluation/spotcheck.py make    # writes data/labels/spotcheck_50.csv (already done; refuses to overwrite)
    python evaluation/spotcheck.py score   # after a teammate fills it in: agreement with the stand-in labels

50 test records, fixed seed: 25 the stand-in gave a topic, 25 it did not. The teammate fills
`human_topics` (same IDs as the codebook, ';'-separated, empty if none) WITHOUT looking at the
stand-in columns first (hide them), then `comment` where they disagree.
"""
from __future__ import annotations

import csv
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from nimbus import ingest  # noqa: E402

LAB = ROOT / "evaluation" / "data" / "labels"
SHEET = LAB / "spotcheck_50.csv"


def make() -> None:
    if SHEET.exists():
        sys.exit(f"{SHEET} exists; not overwriting.")
    with open(LAB / "test_labels.csv", newline="", encoding="utf-8") as f:
        labels = list(csv.DictReader(f))
    key = lambda r: hashlib.sha256(f"spotcheck|{r['record_id']}".encode()).hexdigest()  # noqa: E731
    pos = sorted((r for r in labels if r["topics"]), key=key)[:25]
    neg = sorted((r for r in labels if not r["topics"]), key=key)[:25]
    texts = {r["record_id"]: r["text"] for r in ingest.load_pack().records}
    rows = sorted(pos + neg, key=key)
    with open(SHEET, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["record_id", "text", "human_topics", "comment", "standin_topics", "standin_residual"])
        for r in rows:
            w.writerow([r["record_id"], texts[r["record_id"]], "", "", r["topics"], r["residual"]])
    print(f"wrote {SHEET} ({len(rows)} rows)")


def score() -> None:
    with open(SHEET, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    done = [r for r in rows if r["human_topics"].strip() or r["comment"].strip()]
    if not done:
        sys.exit("No human labels yet: fill human_topics (leave empty for 'no topic' but add a comment '-').")
    agree = sum(1 for r in done if set(filter(None, r["human_topics"].split(";"))) ==
                set(filter(None, r["standin_topics"].split(";"))))
    print(f"{agree} of {len(done)} records agree on the topic set ({agree / len(done):.0%}).")
    for r in done:
        h, s = r["human_topics"], r["standin_topics"]
        if set(filter(None, h.split(";"))) != set(filter(None, s.split(";"))):
            print(f"  {r['record_id']}: human={h or '-'} stand-in={s or '-'} {r['comment']}")


if __name__ == "__main__":
    {"make": make, "score": score}.get(sys.argv[1] if len(sys.argv) > 1 else "", lambda: sys.exit(__doc__))()
