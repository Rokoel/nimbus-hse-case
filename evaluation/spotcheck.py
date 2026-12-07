"""Human spot-check of the stand-in labels.

    python evaluation/spotcheck.py make [v1|v2]    # write the sheet (refuses to overwrite)
    python evaluation/spotcheck.py score [v1|v2]   # after a teammate fills it in: agreement with the stand-ins

v1 (test v1, codebook v1.0): 50 records, fixed seed: 25 the stand-in gave a topic, 25 it did not.
v2 (fresh test v2, codebook v1.1): every record where the app and the reference label disagree (these decide the
verdicts), every adjudicated record, then 20 agreed positives and 20 agreed negatives by fixed seed. The strata
are reported separately: the first two are chosen on purpose, so their agreement is not a random-sample rate.

The teammate fills `human_topics` (same IDs as the codebook, ';'-separated, empty if none) WITHOUT looking at
the stand-in columns first (hide them), then `comment` where they disagree.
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
SHEETS = {"v1": LAB / "spotcheck_50.csv", "v2": LAB / "spotcheck_v2.csv"}
SHEET = SHEETS["v1"]


def make_v2() -> None:
    sheet = SHEETS["v2"]
    if sheet.exists():
        sys.exit(f"{sheet} exists; not overwriting.")
    with open(LAB / "test_v2_labels.csv", newline="", encoding="utf-8") as f:
        labels = {r["record_id"]: r for r in csv.DictReader(f)}
    with open(ROOT / "evaluation" / "results" / "errors_test_v2.csv", newline="", encoding="utf-8") as f:
        errors = {r["record_id"] for r in csv.DictReader(f)}
    adjudicated = {k for k, r in labels.items() if r["labeler"].startswith("adjudicated")}
    key = lambda rid: hashlib.sha256(f"spotcheck-v2|{rid}".encode()).hexdigest()  # noqa: E731
    rest = sorted((k for k in labels if k not in errors | adjudicated), key=key)
    pos = [k for k in rest if labels[k]["topics"]][:20]
    neg = [k for k in rest if not labels[k]["topics"]][:20]
    stratum = {**{k: "agreed positive" for k in pos}, **{k: "agreed negative" for k in neg},
               **{k: "adjudicated" for k in adjudicated}, **{k: "app disagrees" for k in errors}}
    texts = {r["record_id"]: r["text"] for r in ingest.load_pack().records}
    with open(sheet, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["record_id", "text", "human_topics", "comment", "standin_topics", "standin_residual", "stratum"])
        for k in sorted(stratum, key=key):
            w.writerow([k, texts[k], "", "", labels[k]["topics"], labels[k]["residual"], stratum[k]])
    print(f"wrote {sheet} ({len(stratum)} rows)")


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


def score(which: str = "v1") -> None:
    with open(SHEETS[which], newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    done = [r for r in rows if r["human_topics"].strip() or r["comment"].strip()]
    if not done:
        sys.exit("No human labels yet: fill human_topics (leave empty for 'no topic' but add a comment '-').")
    agree = sum(1 for r in done if set(filter(None, r["human_topics"].split(";"))) ==
                set(filter(None, r["standin_topics"].split(";"))))
    print(f"{agree} of {len(done)} records agree on the topic set ({agree / len(done):.0%}).")
    for st in sorted({r.get("stratum", "") for r in done} - {""}):
        part = [r for r in done if r["stratum"] == st]
        ok = sum(1 for r in part if set(filter(None, r["human_topics"].split(";"))) ==
                 set(filter(None, r["standin_topics"].split(";"))))
        print(f"  {st}: {ok} of {len(part)}")
    for r in done:
        h, s = r["human_topics"], r["standin_topics"]
        if set(filter(None, h.split(";"))) != set(filter(None, s.split(";"))):
            print(f"  {r['record_id']}: human={h or '-'} stand-in={s or '-'} {r['comment']}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    which = sys.argv[2] if len(sys.argv) > 2 else "v1"
    if cmd == "make":
        make_v2() if which == "v2" else make()
    elif cmd == "score" and which in SHEETS:
        score(which)
    else:
        sys.exit(__doc__)
