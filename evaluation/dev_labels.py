"""Development labels under codebook v1.2 (TFIDF_CLASSIFIER_PROPOSAL.md, step 1).

    python evaluation/dev_labels.py sheets DIR    # write the reading sheets to DIR and the selection manifest
    python evaluation/dev_labels.py merge DIR     # merge readings + adjudication into the development label table

Two parts:

* Reconciled history. Every v1 item (test v1, pilot v1; one reader, codebook v1.0) gets a new blind reading under
  v1.2. Every v2 item (two readers + adjudicator, codebook v1.1) whose text touches a boundary that v1.2 changed
  (pending cashback, a returned payment or refund, a receipt) gets one too; the other v2 items keep their v1.1
  label, which v1.2 does not change. A third reader settles every difference between the new reading and the
  earlier label.
* Enriched set. 600 records from the development pool (outside the pilot period, never labeled), chosen by
  declared keyword strata so that rare phrasing, multi-issue messages and the counterexamples named in the
  proposal (pending verification, an ordinary refund, a neutral cashback timing question, a receipt request)
  are present, plus a random stratum. Two blind readings each, a third reader for differences. It is used for
  training and for diagnosis, reported separately, never for representative precision estimates.

Readers see only codebook v1.2 and the texts. Earlier labels, readers and reasons stay in their files.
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
sys.path.insert(0, str(ROOT / "evaluation"))
import templates  # noqa: E402
from nimbus import ingest  # noqa: E402

DATA = ROOT / "evaluation" / "data"
LAB = DATA / "labels"
MANIFEST = DATA / "dev_v1.2_manifest.json"
SEED = "nimbus-dev-v1.2"
TOPICS = ["payment_stuck", "home_navigation", "cashback_missing", "cashback_rules"]
V12_BOUNDARY = re.compile(r"pending cashback|cashback[^.?!]{0,40}pending|\breturn(?:ed)?\b|\brefund|receipt|"
                          r"statement", re.I)
PAY = r"\b(?:pay|paid|payment|purchase|bill|fuel|ticket|quickpay|top[- ]?up)"
STRATA = [   # (name, per source, pattern): declared before any of these records was read
    ("payment wording", 60, re.compile(PAY + r"\w*\b.*\b(?:money|charged|taken|held|returned|refund|confirm|"
                                              r"went through|arriv|receiv|days|week|spinn|hang|hung|stuck|pending|"
                                              r"processing|error|nothing)", re.I | re.S)),
    ("cashback rules wording", 60, re.compile(r"cashback.*\b(?:cap|categor|rate|usually|used to|warn|small print|"
                                              r"joke|changed|less|lower|cut|percent)|\d+ ?%", re.I | re.S)),
    ("missing cashback wording", 50, re.compile(r"cashback.*\b(?:pending|not credited|didn't|did not|never|"
                                                r"missing|where|still|promised|got nothing)", re.I | re.S)),
    ("navigation wording", 50, re.compile(r"\b(?:find|where is|where did|where can|where are|hidden|buried|menu|"
                                          r"home screen|layout|redesign|icon|banner|stories)\b", re.I)),
    ("counterexamples", 40, re.compile(r"verif|identity|\brefund|\breturn(?:ed)?\b|receipt|statement|"
                                       r"when (?:is|will)[^.?!]*cashback", re.I)),
    ("random", 40, None),
]


def h(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def read_csv(path: Path) -> list:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list, fields: list) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def sheets(out: Path) -> None:
    if MANIFEST.exists():
        sys.exit(f"{MANIFEST} exists: the development selection is fixed.")
    out.mkdir(parents=True, exist_ok=True)
    pack = ingest.load_pack()
    recs = {r["record_id"]: r for r in pack.records}
    v1 = json.loads((DATA / "splits.json").read_text(encoding="utf-8"))
    v2 = json.loads((DATA / "splits_v2.json").read_text(encoding="utf-8"))
    final = json.loads((DATA / "splits_final.json").read_text(encoding="utf-8"))
    p0, p1 = (dt.date.fromisoformat(d) for d in v1["pilot_window"])
    labeled = set(v1["test_ids"]) | set(v1["pilot_ids"]) | set(v2["test_ids"])
    reserved = {k for v in final["ids"].values() for k in v}

    hist = [r["record_id"] for f in ("test_labels.csv", "pilot_labels.csv") for r in read_csv(LAB / f)]
    v2_boundary = [r["record_id"] for r in read_csv(LAB / "test_v2_labels.csv")
                   if V12_BOUNDARY.search(recs[r["record_id"]]["text"])]
    reconcile = [k for k in hist + v2_boundary if recs[k]["text"].strip()]

    pool = [r for r in pack.records if r["text"].strip() and r["record_id"] not in labeled | reserved
            | set(v1["excluded_dev_examples"]) and not (p0 <= dt.date.fromisoformat(r["day"]) <= p1)]
    chosen, stratum = [], {}
    for name, per, pat in STRATA:
        for s in ("review", "chat"):
            cand = sorted((r for r in pool if r["source"] == s and r["record_id"] not in stratum
                           and (pat is None or pat.search(r["text"]))),
                          key=lambda r: h(f"{SEED}|{name}|{s}|{r['record_id']}"))
            for r in cand[:per]:
                stratum[r["record_id"]] = name
                chosen.append(r["record_id"])
    assert not (set(chosen) & set(reconcile))

    # Reconciliation readings: one new reader per item, three readers R1-R3.
    rec_sorted = sorted(reconcile, key=lambda k: h(f"{SEED}|sheet|R|{k}"))
    # Enriched: three parts; each reader reads two parts, so every item has two different readers.
    enr_sorted = sorted(chosen, key=lambda k: h(f"{SEED}|sheet|E|{k}"))
    parts = [enr_sorted[i::3] for i in range(3)]
    plan = {"R1": rec_sorted[0::3], "R2": rec_sorted[1::3], "R3": rec_sorted[2::3],
            "E1": parts[0] + parts[1], "E2": parts[1] + parts[2], "E3": parts[2] + parts[0]}
    for reader, ids in plan.items():
        ids = sorted(ids, key=lambda k: h(f"{SEED}|order|{reader}|{k}"))
        write_csv(out / f"items_{reader}.csv",
                  [{"n": i + 1, "record_id": k, "source": recs[k]["source"], "text": recs[k]["text"]}
                   for i, k in enumerate(ids)], ["n", "record_id", "source", "text"])
    manifest = {
        "created": dt.date.today().isoformat(), "seed": SEED, "codebook": "codebook.md (v1.2)",
        "reconcile": {"v1_items": len([k for k in reconcile if k in set(hist)]),
                      "v2_boundary_items": len(v2_boundary), "v2_boundary_pattern": V12_BOUNDARY.pattern,
                      "empty_texts_kept_as_labeled": len(hist) - len([k for k in hist if recs[k]["text"].strip()])},
        "enriched": {"strata": [{"name": n, "per_source": p, "pattern": (pat.pattern if pat else None)}
                                for n, p, pat in STRATA],
                     "counts": dict(Counter(f"{stratum[k]}|{recs[k]['source']}" for k in chosen)),
                     "ids": {k: stratum[k] for k in chosen}},
        "readers": {k: len(v) for k, v in plan.items()},
    }
    MANIFEST.write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in manifest.items() if k != "enriched"}, indent=1))
    print(json.dumps(manifest["enriched"]["counts"], indent=1))


def _topics(s: str) -> str:
    return ";".join(sorted(t for t in (s or "").split(";") if t))


def merge(src: Path) -> None:
    pack = ingest.load_pack()
    recs = {r["record_id"]: r for r in pack.records}
    man = json.loads(MANIFEST.read_text(encoding="utf-8"))
    readings = []
    for f in sorted((src / "out").glob("[RE][123]_*.csv")):
        reader = f.name.split("_")[0]
        for r in read_csv(f):
            readings.append({"record_id": r["record_id"], "reader": reader, "codebook": "v1.2",
                             "topics": _topics(r["topics"]), "residual": r["residual"] if not r["topics"] else "",
                             "note": r.get("note", "")})
    earlier = {}
    for f, cb, who in (("test_labels.csv", "v1.0", "v1 stand-in (A/B)"), ("pilot_labels.csv", "v1.0", "v1 stand-in (C)"),
                       ("test_v2_labels.csv", "v1.1", "v2 readers")):
        for r in read_csv(LAB / f):
            earlier[r["record_id"]] = {"topics": _topics(r["topics"]), "residual": r["residual"], "codebook": cb,
                                       "labeler": r.get("labeler") or who}
    adj = {}
    if (src / "out" / "adjudicated_dev.csv").exists():
        adj = {r["record_id"]: r for r in read_csv(src / "out" / "adjudicated_dev.csv")}
    by = {}
    for r in readings:
        by.setdefault(r["record_id"], []).append(r)

    def same(a, b):
        return a["topics"] == b["topics"] and (a["topics"] or a["residual"] == b["residual"])

    rows, pending = [], []
    enriched = man["enriched"]["ids"]
    for rid in sorted(set(earlier) | set(enriched)):
        r = recs[rid]
        part = "enriched" if rid in enriched else "history"
        new = by.get(rid, [])
        if part == "history" and not new:          # empty text, or a v2 item v1.2 does not change
            e = earlier[rid]
            lab, how, cb = e, ("v1.1 label, unchanged by v1.2" if e["codebook"] == "v1.1"
                               else "empty text"), e["codebook"]
            if e["codebook"] == "v1.0" and r["text"].strip():
                raise SystemExit(f"missing reading for {rid}")
            if not r["text"].strip():
                lab = {"topics": "", "residual": "empty"}
        else:
            other = new[1] if part == "enriched" else dict(earlier[rid], reader="earlier")
            if part == "enriched" and len(new) != 2:
                raise SystemExit(f"{rid}: {len(new)} readings")
            if same(new[0], other):
                lab, how, cb = new[0], ("two v1.2 readers agree" if part == "enriched"
                                        else f"v1.2 reading agrees with the {earlier[rid]['codebook']} label"), "v1.2"
            elif rid in adj:
                lab, how, cb = ({"topics": _topics(adj[rid]["topics"]), "residual": adj[rid]["residual"]},
                                "adjudicated under v1.2", "v1.2")
            else:
                pending.append({"record_id": rid, "source": r["source"], "text": r["text"],
                                "reading_A_topics": new[0]["topics"], "reading_A_residual": new[0]["residual"],
                                "reading_A_note": new[0]["note"], "reading_B_topics": other["topics"],
                                "reading_B_residual": other["residual"], "reading_B_note": other.get("note", "")})
                continue
        rows.append({"record_id": rid, "source": r["source"], "part": part,
                     "stratum": enriched.get(rid, "representative " + ("v2" if earlier.get(rid, {}).get(
                         "codebook") == "v1.1" else "v1")),
                     "topics": lab["topics"], "residual": "" if lab["topics"] else (lab["residual"] or "no_issue"),
                     "codebook": cb, "provenance": how})
    if pending:
        import random
        random.Random(SEED).shuffle(pending)      # A/B order carries no provenance for the adjudicator
        for p in pending:
            if random.Random(p["record_id"]).random() < 0.5:
                for k in ("topics", "residual", "note"):
                    p[f"reading_A_{k}"], p[f"reading_B_{k}"] = p[f"reading_B_{k}"], p[f"reading_A_{k}"]
        write_csv(src / "adjudicate_dev.csv", [dict(p, n=i + 1) for i, p in enumerate(pending)],
                  ["n", "record_id", "source", "text", "reading_A_topics", "reading_A_residual", "reading_A_note",
                   "reading_B_topics", "reading_B_residual", "reading_B_note"])
        print(f"{len(pending)} differences to adjudicate -> {src / 'adjudicate_dev.csv'}")
        return
    texts = {k: recs[k]["text"] for k in (r["record_id"] for r in rows) if recs[k]["text"].strip()}
    grp = templates.groups(texts, [r["text"] for r in pack.records])
    for r in rows:
        r["template_group"] = grp.get(r["record_id"], "empty")
    write_csv(LAB / "dev_v1.2_labels.csv", rows,
              ["record_id", "source", "part", "stratum", "topics", "residual", "codebook", "provenance",
               "template_group"])
    write_csv(LAB / "dev_v1.2_readings.csv", readings, ["record_id", "reader", "codebook", "topics", "residual", "note"])
    if adj:
        write_csv(LAB / "dev_v1.2_adjudicated.csv", list(adj.values()), list(next(iter(adj.values())).keys()))
    c = Counter((r["part"], r["provenance"]) for r in rows)
    print(json.dumps({f"{a} | {b}": n for (a, b), n in sorted(c.items())}, indent=1))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # output has ≥, · and –: never fail on a cp1252 or ASCII console
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd in ("sheets", "merge") and len(sys.argv) > 2:
        (sheets if cmd == "sheets" else merge)(Path(sys.argv[2]))
    else:
        sys.exit(__doc__)
