"""Score the locked rules on the frozen test set (once) and on the labeled pilot sample.

    python evaluation/evaluate.py            # writes evaluation/results/*
    python evaluation/evaluate.py --pilot-only

Metric (spec / architecture board): per source, for the priority topics,
precision = TP / (TP + FP) and recall = TP / (TP + FN), counted per (record, topic) pair.
Threshold: precision >= 90% and recall >= 80%. A missed positive is an FN even when the app abstained.
Headline = pooled over the four topics per source; per-topic rows show their support and are flagged
"thin" below 20 positives, where one error moves recall by 5+ points.

The frozen test set may be scored once per locked rule version. A second run with different code or
rules is refused: it would turn the test set into tuning data (see results/scoring_log.md).
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import math
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from nimbus import __version__, config, ingest  # noqa: E402
from nimbus.classify import Classifier  # noqa: E402

DATA = ROOT / "evaluation" / "data"
OUT = ROOT / "evaluation" / "results"
P_MIN, R_MIN = 0.90, 0.80
THIN = 20
TOPICS = ["payment_stuck", "home_navigation", "cashback_missing", "cashback_rules"]


def code_hash() -> str:
    h = hashlib.sha256()
    # the "model": everything that decides a label (text cleaning, rules, typo repair)
    for p in [ROOT / "nimbus/ingest.py", ROOT / "nimbus/classify.py", ROOT / "nimbus/taxonomy.json",
              ROOT / "nimbus/real_words.txt"]:
        h.update(p.name.encode())
        h.update(p.read_bytes())
    return h.hexdigest()[:16]


def wilson(k, n, z=1.96):
    if n == 0:
        return None, None
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return round(max(0, c - half), 4), round(min(1, c + half), 4)


def load_labels(name):
    with open(DATA / "labels" / f"{name}_labels.csv", newline="", encoding="utf-8") as f:
        return {r["record_id"]: r for r in csv.DictReader(f)}


def score(name, labels, recs, clf):
    rows, errors = [], []
    tally = {(s, t): Counter() for s in config.SOURCES for t in TOPICS}
    residual = Counter()
    for rid, lab in labels.items():
        r = recs[rid]
        res = clf.classify(r["text"])
        pred = set(res.topics)
        gold = {t for t in lab["topics"].split(";") if t}
        for t in TOPICS:
            c = tally[(r["source"], t)]
            if t in gold and t in pred:
                c["tp"] += 1
            elif t in pred:
                c["fp"] += 1
                ev = next(e for e in res.evidence if e.topic == t)
                errors.append({"record_id": rid, "source": r["source"], "topic": t, "error": "FP",
                               "rule": ev.rule_id, "matched": ev.matched, "gold_topics": lab["topics"],
                               "gold_residual": lab["residual"], "pred_topics": ";".join(sorted(pred)),
                               "pred_status": res.status, "text": r["text"]})
            elif t in gold:
                c["fn"] += 1
                errors.append({"record_id": rid, "source": r["source"], "topic": t, "error": "FN", "rule": "",
                               "matched": "", "gold_topics": lab["topics"], "gold_residual": lab["residual"],
                               "pred_topics": ";".join(sorted(pred)), "pred_status": res.status, "text": r["text"]})
        if not gold and not pred:
            mapped = "vague" if res.status == "near_miss" else res.status
            residual[(lab["residual"], mapped)] += 1

    def row(scope, source, topic, c):
        tp, fp, fn = c["tp"], c["fp"], c["fn"]
        p = tp / (tp + fp) if tp + fp else None
        rc = tp / (tp + fn) if tp + fn else None
        return {"set": name, "scope": scope, "source": source, "topic": topic, "positives": tp + fn,
                "predicted": tp + fp, "tp": tp, "fp": fp, "fn": fn,
                "precision": None if p is None else round(p, 4), "precision_ci": wilson(tp, tp + fp),
                "recall": None if rc is None else round(rc, 4), "recall_ci": wilson(tp, tp + fn),
                "meets_threshold": (p is not None and rc is not None and p >= P_MIN and rc >= R_MIN),
                "thin": tp + fn < THIN}

    n_by_source = Counter(recs[rid]["source"] for rid in labels)
    for s in config.SOURCES:
        pooled = Counter()
        for t in TOPICS:
            pooled.update(tally[(s, t)])
        rows.append(row("pooled", s, "all four topics", pooled) | {"records": n_by_source[s]})
    allp = Counter()
    for c in tally.values():
        allp.update(c)
    rows.append(row("pooled", "both", "all four topics", allp) | {"records": len(labels)})
    for s in config.SOURCES:
        for t in TOPICS:
            rows.append(row("topic", s, t, tally[(s, t)]) | {"records": n_by_source[s]})
    agree = sum(v for (g, p), v in residual.items() if g == p)
    resid = {"records_with_no_topic_in_both": sum(residual.values()), "status_agreement": agree,
             "confusion": {f"{g} -> {p}": v for (g, p), v in sorted(residual.items())}}
    return rows, errors, resid


def fmt(v):
    return "-" if v is None else f"{v * 100:.1f}%"


def md_table(rows):
    out = ["| Set | Source | Topic | Records | Positives | TP | FP | FN | Precision (95% CI) | Recall (95% CI) | "
           "Meets ≥90% P / ≥80% R |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        pci = "" if r["precision_ci"][0] is None else f' ({fmt(r["precision_ci"][0])}–{fmt(r["precision_ci"][1])})'
        rci = "" if r["recall_ci"][0] is None else f' ({fmt(r["recall_ci"][0])}–{fmt(r["recall_ci"][1])})'
        topic = f'**{r["topic"]}**' if r["scope"] == "pooled" else r["topic"]
        meets = ("yes" if r["meets_threshold"] else "**no**") + (" (thin)" if r["thin"] else "")
        out.append(f'| {r["set"]} | {r["source"]} | {topic} | {r["records"]} | {r["positives"]} | {r["tp"]} | '
                   f'{r["fp"]} | {r["fn"]} | {fmt(r["precision"])}{pci} | {fmt(r["recall"])}{rci} | {meets} |')
    return "\n".join(out)


def main():
    pilot_only = "--pilot-only" in sys.argv
    OUT.mkdir(parents=True, exist_ok=True)
    split = json.loads((DATA / "splits.json").read_text())
    pack = ingest.load_pack()
    if pack.pack_sha256 != split["pack_sha256"]:
        sys.exit("The data pack differs from the one the split was frozen on.")
    recs = {r["record_id"]: r for r in pack.records}
    clf = Classifier()
    ch = code_hash()
    lock = OUT / "test_scored.lock"
    sets = [("pilot", load_labels("pilot"))]
    if not pilot_only:
        if lock.exists() and lock.read_text().split()[0] != ch and "--rescore-consumes-benchmark" not in sys.argv:
            sys.exit(f"The frozen test set was already scored with code/rules {lock.read_text().split()[0]}. "
                     f"Current {ch} differs. Re-scoring would make the test set tuning data. Use --pilot-only, or "
                     f"--rescore-consumes-benchmark and report that the benchmark is consumed.")
        sets.insert(0, ("test", load_labels("test")))
    all_rows, summary = [], {}
    for name, labels in sets:
        rows, errors, resid = score(name, labels, recs, clf)
        all_rows += rows
        summary[name] = {"residual": resid}
        with open(OUT / f"errors_{name}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(errors[0].keys()) if errors else ["record_id"])
            w.writeheader()
            w.writerows(errors)
    now = dt.datetime.now().isoformat(timespec="seconds")
    p0, p1 = split["pilot_window"]
    pilot_counts = Counter(r["source"] for r in pack.records if p0 <= r["day"] <= p1)
    est = sum(config.inverse_rate(r["source"], dt.date.fromisoformat(r["day"]))
              for r in pack.records if p0 <= r["day"] <= p1)
    versions = {"app_version": __version__, "code_and_rules_sha256_16": ch, "taxonomy_version": clf.version,
                "codebook": "evaluation/codebook.md v1.0", "data_pack_sha256": pack.pack_sha256,
                "split_seed": split["seed"], "labels": "Claude stand-in labelers A/B (test), C (pilot); see README",
                "python": sys.version.split()[0], "scored_at": now}
    result = {"metric": "precision = TP/(TP+FP), recall = TP/(TP+FN) over (record, topic) pairs, priority topics",
              "threshold": {"precision": P_MIN, "recall": R_MIN, "source": "spec / architecture board"},
              "versions": versions, "test_window": split["test_window"], "pilot_window": split["pilot_window"],
              "pilot_period": {"weeks": 8, "records_in_pack": dict(pilot_counts),
                               "estimated_real_records": round(est), "labeled_sample": split["counts"]["pilot_labeled"]},
              "rows": all_rows, "residual": {k: v["residual"] for k, v in summary.items()}}
    prev = json.loads((OUT / "results.json").read_text()) if (OUT / "results.json").exists() and pilot_only else None
    if prev:   # keep the test rows from the single scoring run
        result["rows"] = [r for r in prev["rows"] if r["set"] == "test"] + all_rows
        result["residual"] = {"test": prev["residual"].get("test")} | result["residual"]
    (OUT / "results.json").write_text(json.dumps(result, indent=1))
    rows = result["rows"]
    md = [f"# Results on the frozen test set and the pilot\n",
          f"Metric: precision = TP/(TP+FP), recall = TP/(TP+FN), counted per (record, topic) for the four priority "
          f"topics. Threshold (spec): precision ≥ 90% and recall ≥ 80% per source. 95% intervals are Wilson.\n",
          f"Versions: app {__version__} · code+rules sha256 {ch} · taxonomy {clf.version} · codebook v1.0 · "
          f"pack {pack.pack_sha256[:12]} · split seed {split['seed']} · scored {now} · Python {versions['python']}\n",
          f"Test set: {split['counts']['test']['review']} reviews + {split['counts']['test']['chat']} chats drawn at "
          f"random from {split['test_window'][0]} to {split['test_window'][1]}. Pilot: the held-out 8 weeks "
          f"{p0} to {p1}; {pilot_counts['review']:,} reviews and {pilot_counts['chat']:,} chats in the pack "
          f"(≈{est:,.0f} real records at the export rates), of which 200 + 200 were labeled.\n",
          md_table(rows), "",
          "Pooled rows are the headline. Topic rows marked *thin* have fewer than 20 positives: read them as "
          "examples, not rates. Errors: `errors_test.csv`, `errors_pilot.csv`; causes: `known_failures.md`."]
    (OUT / "results.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    rerun = not pilot_only and lock.exists() and lock.read_text().split()[0] == ch
    what = ", ".join(n for n, _ in sets)
    if rerun:   # same locked code and rules give the same numbers: a reproduction, not a new look at the test set
        what = f"{what} (test re-run with the same locked code/rules as {lock.read_text().split()[1]}: reproduction)"
    with open(OUT / "scoring_log.md", "a", encoding="utf-8") as f:
        f.write(f"- {now}: scored {what} with code/rules {ch}, taxonomy {clf.version}\n")
    if not pilot_only and not lock.exists():
        lock.write_text(f"{ch} {now}\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
