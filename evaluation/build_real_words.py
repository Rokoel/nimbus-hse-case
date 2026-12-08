"""Build nimbus/real_words.txt: words seen >= 8 times in the DEV partition.

The typo repair in classify.py only rewrites a token that is NOT a real word and is one edit away from
an anchor ("casback" -> "cashback"), so real words such as "saying" or "sending" are never turned into
"paying" or "pending". Built from dev only; test and pilot texts are not read.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from nimbus import ingest  # noqa: E402

MIN_COUNT = 8


def main() -> None:
    split = json.loads((ROOT / "evaluation/data/splits.json").read_text(encoding="utf-8"))
    test = set(split["test_ids"])
    p0, p1 = (dt.date.fromisoformat(d) for d in split["pilot_window"])
    vocab = Counter()
    for r in ingest.load_pack().records:
        if r["record_id"] in test or p0 <= dt.date.fromisoformat(r["day"]) <= p1:
            continue
        vocab.update(re.findall(r"[a-z][a-z'\-]*", r["text"].lower()))
    words = sorted(w for w, c in vocab.items() if c >= MIN_COUNT)
    (ROOT / "nimbus/real_words.txt").write_text("\n".join(words) + "\n", encoding="utf-8")
    print(len(words), "words")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # output has ≥, · and –: never fail on a cp1252 or ASCII console
    main()
