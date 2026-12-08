"""Reserve the untouched representative sample for the next locked release test, before any TF-IDF tuning.

TFIDF_CLASSIFIER_PROPOSAL.md, step 1: reserve the sample with a sampling manifest, start with 400 records per
source, and plan the size from development prevalence so that rare topics can reach 20 positives; any extension
follows a rule declared here, in advance.

  pool     = the pilot period (2026-07-06 .. 2026-08-30) minus every record labeled so far (v1 test, v1 pilot,
             v2 test) and minus the development examples excluded in v1. Nothing else in the pack is untouched:
             everything outside the pilot period was searched while writing rules.
  order    = sha256(seed|final|source|record_id), per source.
  base     = the first 400 per source.
  extension (declared now): per source, continue in the same order up to the smallest N for which the rarest
             topic of that source reaches 20 positives with probability >= 0.9 under its development prevalence
             (binomial), or to the whole pool if that is smaller. Labels are collected for the base first; the
             extension is labeled only after the base, and only in this order.

Labels for this sample are collected only after a candidate is locked, by readers who do not hand them to the
developer before the single scoring (proposal, step 1 and step 5.2).

    python evaluation/reserve_final.py      (refuses to overwrite)
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evaluation"))
import templates  # noqa: E402
from nimbus import ingest  # noqa: E402

SEED = "nimbus-final-v1"
BASE = 400
TOPICS = ["payment_stuck", "home_navigation", "cashback_missing", "cashback_rules"]
DATA = ROOT / "evaluation" / "data"
OUT = DATA / "splits_final.json"


def h(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def p_at_least(k: int, n: int, p: float) -> float:
    if p <= 0:
        return 0.0
    below = sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k))
    return 1 - below


def needed(p: float, k: int = 20, conf: float = 0.9, cap: int = 20000) -> int | None:
    n = k
    while n <= cap:
        if p_at_least(k, n, p) >= conf:
            return n
        n += max(1, n // 50)
    return None


def main() -> None:
    if OUT.exists():
        sys.exit(f"{OUT} exists: the final sample is reserved.")
    v1 = json.loads((DATA / "splits.json").read_text(encoding="utf-8"))
    v2 = json.loads((DATA / "splits_v2.json").read_text(encoding="utf-8"))
    pack = ingest.load_pack()
    assert pack.pack_sha256 == v1["pack_sha256"] == v2["pack_sha256"]
    p0, p1 = (dt.date.fromisoformat(d) for d in v1["pilot_window"])
    used = set(v1["test_ids"]) | set(v1["pilot_ids"]) | set(v1["excluded_dev_examples"]) | set(v2["test_ids"])
    in_pilot = [r for r in pack.records if p0 <= dt.date.fromisoformat(r["day"]) <= p1]
    pool = [r for r in in_pilot if r["record_id"] not in used]

    # development prevalence in the same period: the labeled pilot-period records (v1 pilot, v2 test)
    lab = {}
    for f in ("pilot_labels.csv", "test_v2_labels.csv"):
        with open(DATA / "labels" / f, newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                lab[r["record_id"]] = set(filter(None, r["topics"].split(";")))
    src_of = {r["record_id"]: r["source"] for r in pack.records}
    prev = {}
    for s in ("review", "chat"):
        ids = [k for k in lab if src_of[k] == s]
        prev[s] = {t: sum(t in lab[k] for k in ids) / len(ids) for t in TOPICS}
        prev[s]["_n"] = len(ids)

    plan, ordered = {}, {}
    for s in ("review", "chat"):
        cand = sorted((r for r in pool if r["source"] == s), key=lambda r: h(f"{SEED}|final|{s}|{r['record_id']}"))
        ordered[s] = [r["record_id"] for r in cand]
        need = {t: needed(prev[s][t]) for t in TOPICS}
        target = max((n for n in need.values() if n), default=BASE)
        n_final = min(len(cand), max(BASE, target))
        plan[s] = {"pool": len(cand), "base": min(BASE, len(cand)), "planned_n": n_final,
                   "needed_for_20_positives_p90": need,
                   "expected_positives_at_planned_n": {t: round(prev[s][t] * n_final, 1) for t in TOPICS},
                   "p_at_least_20_at_planned_n": {t: round(p_at_least(20, n_final, prev[s][t]), 3) for t in TOPICS},
                   "short_of_20_expected": [t for t in TOPICS if prev[s][t] * n_final < 20]}

    # independence: how much of the reserved wording was already read during development
    read = [r for r in pack.records if not (p0 <= dt.date.fromisoformat(r["day"]) <= p1) or r["record_id"] in used]
    read_exact = {templates.exact(r["text"]) for r in read if r["text"].strip()}
    chosen = {r["record_id"]: r for s in ("review", "chat") for r in pool if r["record_id"] in
              set(ordered[s][:plan[s]["planned_n"]])}
    nonempty = {k: r for k, r in chosen.items() if r["text"].strip()}
    overlap = sum(1 for r in nonempty.values() if templates.exact(r["text"]) in read_exact)

    manifest = {
        "created": dt.date.today().isoformat(),
        "seed": SEED,
        "rule": " ".join(__doc__.split("extension (declared now):")[1].split("Labels for")[0].split()),
        "pack_sha256": pack.pack_sha256,
        "window": v1["pilot_window"],
        "excluded": "v1 test, v1 pilot, v1 excluded development examples, v2 test",
        "development_prevalence": prev,
        "plan": plan,
        "independence": {
            "non_empty_in_planned_sample": len(nonempty),
            "exact_template_also_in_read_data": overlap,
            "note": ("Records are disjoint from everything labeled or searched during development, but the pack is "
                     "built from phrase templates, so wording repeats. Results must also be reported on the "
                     "template-novel subset, and a later-period claim needs a new export."),
        },
        "ids": {s: ordered[s][:plan[s]["planned_n"]] for s in ("review", "chat")},
    }
    OUT.write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in manifest.items() if k != "ids"}, indent=1))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # output has ≥, · and –: never fail on a cp1252 or ASCII console
    main()
