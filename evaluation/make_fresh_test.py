"""Reserve the fresh test set v2 for rules v1.1, before those rules are locked.

The v1 test set was scored once with rules v1.0 and its errors were read, so it is now development data.
v2 is drawn only from records that nobody has read while writing or tuning rules:

  pool = the held-out pilot period (2026-07-06 .. 2026-08-30) minus the 400 v1 pilot records that were
         labeled and scored. Rule development never used the pilot period (see make_splits.py).
  v2   = 400 reviews + 400 chats, ordered by sha256(seed|test-v2|source|record_id), first 400 per source.

The pack ends on 2026-08-31, so there is no later period left for a separate dated pilot. The pilot replay
(the eight weekly digests of the same period) is reported as operating evidence, not as a second test.

Run:  python evaluation/make_fresh_test.py     (refuses to overwrite)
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

SEED = "nimbus-split-v2"
N = {"review": 400, "chat": 400}
DATA = ROOT / "evaluation" / "data"
OUT = DATA / "splits_v2.json"


def h(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def main() -> None:
    if OUT.exists():
        sys.exit(f"{OUT} exists: the v2 test set is frozen.")
    v1 = json.loads((DATA / "splits.json").read_text(encoding="utf-8"))
    pack = ingest.load_pack()
    if pack.pack_sha256 != v1["pack_sha256"]:
        sys.exit("The data pack differs from the one v1 was frozen on.")
    p0, p1 = (dt.date.fromisoformat(d) for d in v1["pilot_window"])
    used = set(v1["test_ids"]) | set(v1["pilot_ids"]) | set(v1["excluded_dev_examples"])
    in_pilot = [r for r in pack.records if p0 <= dt.date.fromisoformat(r["day"]) <= p1]
    pool = [r for r in in_pilot if r["record_id"] not in used]
    test = []
    for src in ("review", "chat"):
        cand = sorted((r for r in pool if r["source"] == src), key=lambda r: h(f"{SEED}|test-v2|{src}|{r['record_id']}"))
        test += cand[:N[src]]
    seen_texts = Counter(norm(r["text"]) for r in pack.records
                         if r["text"].strip() and not (p0 <= dt.date.fromisoformat(r["day"]) <= p1))
    seen_texts.update(norm(r["text"]) for r in in_pilot if r["record_id"] in used and r["text"].strip())
    nonempty = [r for r in test if r["text"].strip()]
    manifest = {
        "created": dt.date.today().isoformat(),
        "seed": SEED,
        "method": "sha256(seed|test-v2|source|record_id) order, first 400 per source, from the untouched pool",
        "pack_sha256": pack.pack_sha256,
        "window": v1["pilot_window"],
        "pool": dict(Counter(r["source"] for r in pool)),
        "counts": dict(Counter(r["source"] for r in test)),
        "overlap": {"non_empty": len(nonempty),
                    "identical_text_in_read_data": sum(1 for r in nonempty if seen_texts.get(norm(r["text"])))},
        "note": ("Records are disjoint from everything read during development; texts may repeat because the pack "
                 "is built from phrase templates. The overlap above counts identical normalised texts."),
        "test_ids": sorted(r["record_id"] for r in test),
    }
    OUT.write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    sheet = DATA / "labeling" / "test_v2_items.csv"
    with open(sheet, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["record_id", "source", "text"])
        for r in sorted(test, key=lambda r: h(f"sheet|v2|{r['record_id']}")):
            w.writerow([r["record_id"], r["source"], r["text"]])
    print(json.dumps({k: v for k, v in manifest.items() if k != "test_ids"}, indent=1))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # output has ≥, · and –: never fail on a cp1252 or ASCII console
    main()
