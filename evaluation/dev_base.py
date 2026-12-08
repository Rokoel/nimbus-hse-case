"""The frozen development base that every classifier is compared on (CODEBOOK_V1_2_DECISION_RU.md, step 1).

One list of development record IDs with their source, part, stratum, template group and grouped folds, plus the
hashes of the labels, the codebook and the reserved final sample. Rules v1.1, TF-IDF and GigaChat are all scored
on exactly these IDs and folds, so their errors can be paired record by record.

    python evaluation/dev_base.py freeze     # writes evaluation/data/dev_base_v1.2.json (refuses to overwrite)
    python evaluation/dev_base.py check      # verifies labels and reserve against the frozen base

Standard library only: the GigaChat harness and the tests use it without scikit-learn.
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from nimbus import config, digest, ingest  # noqa: E402

DATA = ROOT / "evaluation" / "data"
LABELS = DATA / "labels" / "dev_v1.2_labels.csv"
CODEBOOK = ROOT / "evaluation" / "codebook.md"
RESERVE = DATA / "splits_final.json"
BASE = DATA / "dev_base_v1.2.json"
TOPICS = ["payment_stuck", "home_navigation", "cashback_missing", "cashback_rules"]
SOURCES = ["review", "chat"]
OUTER, INNER = 5, 3


def h(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fold_of(group: str, k: int, salt: str) -> int:
    return int(h(f"{salt}|{group}"), 16) % k


def reserved_ids() -> set:
    return {k for v in json.loads(RESERVE.read_text(encoding="utf-8"))["ids"].values() for k in v}


def _label_rows() -> list:
    with open(LABELS, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def freeze() -> None:
    if BASE.exists():
        sys.exit(f"{BASE} exists: the development base is frozen.")
    rows = _label_rows()
    reserve = reserved_ids()
    clash = {r["record_id"] for r in rows} & reserve
    assert not clash, f"development labels contain reserved IDs: {sorted(clash)[:5]}"
    items = [{"id": r["record_id"], "source": r["source"], "part": r["part"], "stratum": r["stratum"],
              "group": r["template_group"], "outer": fold_of(r["template_group"], OUTER, "outer")} for r in rows]
    base = {
        "created": dt.datetime.now().isoformat(timespec="seconds"),
        "purpose": "one list of development IDs, template groups and folds for every classifier comparison",
        "labels": {"file": str(LABELS.relative_to(ROOT)), "sha256": sha(LABELS),
                   "codebook_version": "1.2", "provenance": "column 'provenance' of the labels file"},
        "codebook": {"file": str(CODEBOOK.relative_to(ROOT)), "sha256": sha(CODEBOOK),
                     "ratified": "CODEBOOK_V1_2_DECISION_RU.md (edition of commit e0bfed6)"},
        "reserve": {"file": str(RESERVE.relative_to(ROOT)), "sha256": sha(RESERVE), "ids": len(reserve),
                    "overlap_with_development": 0},
        "folds": {"outer": OUTER, "inner": INNER, "outer_rule": "sha256('outer|' + template_group) % 5",
                  "inner_rule": "inside outer fold f: sha256('inner' + f + '|' + template_group) % 3",
                  "groups": "evaluation/templates.py (exact and close variants, across sources)"},
        "counts": {f"{p}|{s}": n for (p, s), n in sorted(Counter((i["part"], i["source"]) for i in items).items())},
        "items": items,
    }
    BASE.write_text(json.dumps(base, indent=0), encoding="utf-8")
    print(f"froze {len(items)} development records ({base['counts']}) -> {BASE.relative_to(ROOT)}")


def check(base: dict | None = None) -> dict:
    base = base or json.loads(BASE.read_text(encoding="utf-8"))
    if sha(LABELS) != base["labels"]["sha256"]:
        raise RuntimeError(f"{LABELS.name} changed after the development base was frozen: refreeze deliberately "
                           "and report the change.")
    if sha(RESERVE) != base["reserve"]["sha256"]:
        raise RuntimeError(f"{RESERVE.name} changed after the development base was frozen.")
    ids = {i["id"] for i in base["items"]}
    if ids & reserved_ids():
        raise RuntimeError("development base overlaps the reserved final sample")
    return base


def load(with_text: bool = True) -> list:
    """Development items: id, source, text, part, stratum, group, gold topics, residual, outer fold."""
    base = check()
    labels = {r["record_id"]: r for r in _label_rows()}
    recs = {r["record_id"]: r for r in ingest.load_pack().records} if with_text else {}
    out = []
    for i in base["items"]:
        lab = labels[i["id"]]
        out.append(dict(i, text=recs[i["id"]]["text"] if with_text else None,
                        gold={t for t in lab["topics"].split(";") if t}, residual=lab["residual"]))
    return out


def inner_fold(item: dict, outer: int) -> int:
    return fold_of(item["group"], INNER, f"inner{outer}")


def weekly_sample_sizes(pack=None) -> Counter:
    """Non-empty sampled records per (week, source), reserved ones included: a count of IDs, no text is read."""
    return Counter((r["week"], r["source"]) for r in weekly_samples(pack, exclude=set()))


def weekly_samples(pack=None, exclude: set | None = None) -> list:
    """The records the weekly digests sample (same order and size as nimbus/digest.py), minus `exclude`.
    Used to size the uncertainty band; the reserved final sample is always excluded."""
    pack = pack or ingest.load_pack()
    exclude = reserved_ids() if exclude is None else exclude
    by_week = defaultdict(list)
    for r in pack.records:
        if r["week"] >= config.DIGEST_FIRST_WEEK.isoformat() and r["source"] in SOURCES:
            by_week[(r["week"], r["source"])].append(r)
    out = []
    for (week, s), rs in sorted(by_week.items()):
        rs = sorted(rs, key=lambda r: digest._order_key(week, s, r["record_id"]))[:config.DIGEST_SAMPLE_PER_SOURCE]
        out += [r for r in rs if r["text"].strip() and r["record_id"] not in exclude]
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # output has ≥, · and –: never fail on a cp1252 or ASCII console
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "freeze":
        freeze()
    elif cmd == "check":
        b = check()
        print(f"ok: {len(b['items'])} development records; labels, reserve and disjointness match the frozen base")
    else:
        sys.exit(__doc__)
