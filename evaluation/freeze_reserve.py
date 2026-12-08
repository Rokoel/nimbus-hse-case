"""Freeze the reserved final sample before any GigaChat call (CODEBOOK_V1_2_DECISION_RU.md, step 2).

Writes, once:
  evaluation/data/splits_final_templates.json  per reserved ID: is its wording new, or was a template of it read
                                               during development? The final scoring reports both subsets.
  evaluation/results/locks/final_reserve.lock  sha256 of the manifest and of that file, and what has touched
                                               the reserved texts so far.

"Read during development" is the manifest's own definition: every record outside the pilot period (searched while
writing rules) plus every labeled or excluded record inside it. A reserved record is
  * exact-seen   when its exact template (evaluation/templates.py) occurs in the read data;
  * close-seen   when it is a close variant (same template group) of a read record, but not exact;
  * new          otherwise.

    python evaluation/freeze_reserve.py       (refuses to overwrite; about a minute)
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evaluation"))
import templates  # noqa: E402
from nimbus import ingest  # noqa: E402

DATA = ROOT / "evaluation" / "data"
MANIFEST = DATA / "splits_final.json"
NOVELTY = DATA / "splits_final_templates.json"
LOCK = ROOT / "evaluation" / "results" / "locks" / "final_reserve.lock"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    if NOVELTY.exists() or LOCK.exists():
        sys.exit("The reserved final sample is already frozen.")
    m = json.loads(MANIFEST.read_text(encoding="utf-8"))
    v1 = json.loads((DATA / "splits.json").read_text(encoding="utf-8"))
    v2 = json.loads((DATA / "splits_v2.json").read_text(encoding="utf-8"))
    pack = ingest.load_pack()
    assert pack.pack_sha256 == m["pack_sha256"]
    p0, p1 = (dt.date.fromisoformat(d) for d in m["window"])
    used = set(v1["test_ids"]) | set(v1["pilot_ids"]) | set(v1["excluded_dev_examples"]) | set(v2["test_ids"])
    reserved = {k: s for s, ids in m["ids"].items() for k in ids}
    recs = {r["record_id"]: r for r in pack.records}
    read = {r["record_id"] for r in pack.records
            if not (p0 <= dt.date.fromisoformat(r["day"]) <= p1) or r["record_id"] in used}
    assert not read & set(reserved), "a reserved record counts as read"
    items = {k: recs[k]["text"] for k in list(reserved) + sorted(read) if recs[k]["text"].strip()}
    groups = templates.groups(items, [r["text"] for r in pack.records])
    read_exact = {templates.exact(recs[k]["text"]) for k in read if recs[k]["text"].strip()}
    read_groups = {groups[k] for k in read if k in groups}
    novelty = {}
    for k in sorted(reserved):
        if k not in items:
            novelty[k] = "empty"
        elif templates.exact(items[k]) in read_exact:
            novelty[k] = "exact-seen"
        elif groups[k] in read_groups:
            novelty[k] = "close-seen"
        else:
            novelty[k] = "new"
    counts = {s: dict(Counter(novelty[k] for k in ids)) for s, ids in m["ids"].items()}
    NOVELTY.write_text(json.dumps({
        "manifest": MANIFEST.name, "manifest_sha256": sha(MANIFEST),
        "definition": __doc__.split("Writes, once:")[1].split("python evaluation")[0].strip(),
        "counts": counts, "novelty": novelty}, indent=0), encoding="utf-8")
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    LOCK.write_text(json.dumps({
        "frozen_at": dt.datetime.now().isoformat(timespec="seconds"),
        "manifest": {"file": str(MANIFEST.relative_to(ROOT)), "sha256": sha(MANIFEST)},
        "novelty": {"file": str(NOVELTY.relative_to(ROOT)), "sha256": sha(NOVELTY)},
        "ids": {s: len(v) for s, v in m["ids"].items()},
        "novelty_counts": counts,
        "touched_so_far": [
            "No reserved record has a label, and none was ever shown to a labeler or the developer as a labeled item.",
            "TF-IDF 1.0.0 scored the 1,418 reserved records that fall in weekly digest samples while choosing its "
            "uncertainty band (unlabeled, a count of unresolved records per week). The band is re-chosen without "
            "them from TF-IDF 1.1.0 on (evaluation/dev_base.py weekly_samples).",
            "evaluation/candidate_run.py and the candidate app classify every pack record, reserved ones included, "
            "to compare product behaviour; no parameter is chosen from that output.",
        ],
        "rules": [
            "Reserved IDs never enter development labels, GigaChat examples, threshold or band selection, or "
            "prompt choice (tests/test_reserve.py).",
            "The reserve is labeled only after a candidate is frozen, and scored once (TFIDF_CLASSIFIER_PROPOSAL.md, "
            "step 5.2). Results are reported on all reserved records and separately on the 'new' subset.",
        ],
    }, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(counts, indent=1))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # output has ≥, · and –: never fail on a cp1252 or ASCII console
    main()
