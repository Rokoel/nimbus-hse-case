"""Score the rules on an evaluation set and compose the report from immutable run records.

    python evaluation/evaluate.py --set test_v2     # the fresh test: scored once for a locked rules version
    python evaluation/evaluate.py --set pilot_v1    # development sets can be rescored at any time
    python evaluation/evaluate.py                   # rebuild results.md / results.json from the run records

Gate (architecture board, implementation plan): for EACH priority topic in EACH source,
precision = TP/(TP+FP) >= 90% and recall = TP/(TP+FN) >= 80%, counted per (record, topic) pair.
A missed positive is an FN even when the app abstained. A cell passes only with at least MIN_SUPPORT
labeled positives; a cell that meets the targets on fewer is "insufficient evidence", never a pass.
Pooled rows are shown as context; they cannot compensate for a failed or unproven cell.

Every run is written once to results/runs/<run_id>.json with its own code, taxonomy, data, split, label and
codebook hashes, Python version and time. Runs are never edited. The report takes, for each set, the run named
in that set's lock (locked test sets) or the latest run (development sets), and prints that run's own metadata.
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
from nimbus import __version__, config, ingest  # noqa: E402
from nimbus.classify import Classifier  # noqa: E402

DATA = ROOT / "evaluation" / "data"
OUT = ROOT / "evaluation" / "results"
RUNS = OUT / "runs"
LOCKS = OUT / "locks"
P_MIN, R_MIN = 0.90, 0.80
MIN_SUPPORT = 20
TOPICS = ["payment_stuck", "home_navigation", "cashback_missing", "cashback_rules"]
MODEL_FILES = ["nimbus/ingest.py", "nimbus/classify.py", "nimbus/taxonomy.json", "nimbus/real_words.txt"]

SETS = {
    "test_v2": {"title": "Fresh test set v2", "split": "splits_v2.json", "ids": "test_ids",
                "labels": "test_v2_labels.csv", "codebook": "codebook_v1.1.md", "locked": True,
                "role": "400 reviews + 400 chats never read during development, drawn from the held-out pilot "
                        "period; two independent blind stand-in readers per item, disagreements adjudicated by a "
                        "third. Scored once for the locked rules."},
    "test_v1": {"title": "Test set v1 (consumed)", "split": "splits.json", "ids": "test_ids",
                "labels": "test_labels.csv", "codebook": "codebook_v1.0.md", "locked": True,
                "role": "Scored once with rules v1.0; its errors were then read, so it is development data now. "
                        "One stand-in reader per item."},
    "pilot_v1": {"title": "Pilot-period sample v1", "split": "splits.json", "ids": "pilot_ids",
                 "labels": "pilot_labels.csv", "codebook": "codebook_v1.0.md", "locked": False,
                 "role": "200 + 200 records from the pilot period, one stand-in reader per item (codebook v1.0). "
                         "Development data: scored with v1.0 together with test v1 and its errors read; rules v1.1 "
                         "were written after that, so a v1.1 run here is optimistic and is not a claim. Every "
                         "earlier run stays in `runs/` (the v1.0 scoring: `runs/pilot_v1__aaf1e5ae73c9647f__*`)."},
}


def sha(path: Path, n: int = 16) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:n]


def code_hash() -> str:
    """The "model": everything that decides a label (text cleaning, rules, typo repair)."""
    h = hashlib.sha256()
    for rel in MODEL_FILES:
        p = ROOT / rel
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


def verdict(p, r, positives) -> str:
    if p is None or r is None:
        return "insufficient evidence"
    if not (p >= P_MIN and r >= R_MIN):
        return "fail"
    return "pass" if positives >= MIN_SUPPORT else "insufficient evidence"


def load_labels(fname: str) -> dict:
    with open(DATA / "labels" / fname, newline="", encoding="utf-8") as f:
        return {r["record_id"]: r for r in csv.DictReader(f)}


def score(name, labels, recs, clf):
    errors = []
    tally = {(s, t): Counter() for s in config.SOURCES for t in TOPICS}
    residual = Counter()
    for rid, lab in labels.items():
        r = recs[rid]
        res = clf.classify(r["text"])
        pred = set(res.topics)
        gold = {t for t in lab["topics"].split(";") if t}
        for t in TOPICS:
            c = tally[(r["source"], t)]
            base = {"record_id": rid, "source": r["source"], "topic": t, "gold_topics": lab["topics"],
                    "gold_residual": lab["residual"], "pred_topics": ";".join(sorted(pred)),
                    "pred_status": res.status, "partial": ",".join(res.near_miss), "text": r["text"]}
            if t in gold and t in pred:
                c["tp"] += 1
            elif t in pred:
                c["fp"] += 1
                ev = next(e for e in res.evidence if e.topic == t)
                errors.append(dict(base, error="FP", rule=ev.rule_id, matched=ev.matched))
            elif t in gold:
                c["fn"] += 1
                errors.append(dict(base, error="FN", rule="", matched=""))
        if not gold and not pred:
            mapped = "vague" if res.status == "near_miss" else res.status
            residual[(lab["residual"], mapped)] += 1
    n_by_source = Counter(recs[rid]["source"] for rid in labels)

    def row(scope, source, topic, c, records):
        tp, fp, fn = c["tp"], c["fp"], c["fn"]
        p = tp / (tp + fp) if tp + fp else None
        rc = tp / (tp + fn) if tp + fn else None
        return {"set": name, "scope": scope, "source": source, "topic": topic, "records": records,
                "positives": tp + fn, "predicted": tp + fp, "tp": tp, "fp": fp, "fn": fn,
                "precision": None if p is None else round(p, 4), "precision_ci": wilson(tp, tp + fp),
                "recall": None if rc is None else round(rc, 4), "recall_ci": wilson(tp, tp + fn),
                "verdict": verdict(p, rc, tp + fn)}

    rows = [row("topic", s, t, tally[(s, t)], n_by_source[s]) for s in config.SOURCES for t in TOPICS]
    for s in config.SOURCES:
        pooled = Counter()
        for t in TOPICS:
            pooled.update(tally[(s, t)])
        rows.append(row("pooled", s, "all four topics", pooled, n_by_source[s]))
    agree = sum(v for (g, p), v in residual.items() if g == p)
    resid = {"records_with_no_topic_in_both": sum(residual.values()), "status_agreement": agree,
             "confusion": {f"{g} -> {p}": v for (g, p), v in sorted(residual.items())}}
    return rows, errors, resid


# ---------------------------------------------------------------- runs
def read_lock(name: str):
    p = LOCKS / f"{name}.lock"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def run(name: str, allow_consume: bool = False) -> dict:
    spec = SETS[name]
    split_file = DATA / spec["split"]
    split = json.loads(split_file.read_text(encoding="utf-8"))
    labels_file = DATA / "labels" / spec["labels"]
    if not labels_file.exists():
        sys.exit(f"No labels yet for {name}: {labels_file}")
    pack = ingest.load_pack()
    if pack.pack_sha256 != split["pack_sha256"]:
        sys.exit("The data pack differs from the one the split was frozen on.")
    ch = code_hash()
    lock = read_lock(name) if spec["locked"] else None
    kind = "development"
    if spec["locked"]:
        if lock and lock["code_and_rules_sha256_16"] != ch and not allow_consume:
            sys.exit(f"{name} was already scored with code/rules {lock['code_and_rules_sha256_16']} (run "
                     f"{lock['run_id']}). Current {ch} differs: rescoring would turn this test set into tuning data. "
                     f"Use --rescore-consumes-benchmark only to report that the benchmark is consumed.")
        kind = ("first scoring" if not lock else
                "reproduction (same locked code and rules)" if lock["code_and_rules_sha256_16"] == ch else
                "rescoring with other code: consumes the benchmark")
    labels = load_labels(spec["labels"])
    ids = set(split[spec["ids"]])
    if set(labels) != ids:
        sys.exit(f"Labels for {name} do not cover exactly the split's {len(ids)} records.")
    recs = {r["record_id"]: r for r in pack.records}
    clf = Classifier()
    rows, errors, resid = score(name, labels, recs, clf)
    now = dt.datetime.now().isoformat(timespec="seconds")
    run_id = f"{name}__{ch}__{now.replace(':', '-')}"
    record = {
        "run_id": run_id, "set": name, "title": spec["title"], "role": spec["role"], "kind": kind,
        "scored_at": now, "python": sys.version.split()[0],
        "versions": {"app_version": __version__, "code_and_rules_sha256_16": ch, "model_files": MODEL_FILES,
                     "taxonomy_version": clf.version, "codebook": spec["codebook"],
                     "codebook_sha256_16": sha(ROOT / "evaluation" / spec["codebook"]),
                     "data_pack_sha256": pack.pack_sha256, "split_manifest": spec["split"],
                     "split_manifest_sha256_16": sha(split_file), "split_seed": split["seed"],
                     "labels": spec["labels"], "labels_sha256_16": sha(labels_file)},
        "metric": "precision = TP/(TP+FP), recall = TP/(TP+FN) over (record, topic) pairs, per topic per source",
        "threshold": {"precision": P_MIN, "recall": R_MIN, "min_positives_for_a_pass": MIN_SUPPORT},
        "records": dict(Counter(recs[r]["source"] for r in labels)),
        "rows": rows, "residual": resid, "errors": errors,
    }
    RUNS.mkdir(parents=True, exist_ok=True)
    path = RUNS / f"{run_id}.json"
    if path.exists():
        sys.exit(f"{path} exists; run records are never overwritten.")
    path.write_text(json.dumps(record, indent=1), encoding="utf-8")
    if spec["locked"] and not lock:
        LOCKS.mkdir(parents=True, exist_ok=True)
        (LOCKS / f"{name}.lock").write_text(json.dumps({"run_id": run_id, "code_and_rules_sha256_16": ch,
                                                        "scored_at": now}, indent=1), encoding="utf-8")
    with open(OUT / "scoring_log.md", "a", encoding="utf-8") as f:
        f.write(f"- {now}: scored {name} ({kind}) with code/rules {ch}, taxonomy {clf.version}: run {run_id}\n")
    return record


def designated(name: str):
    lock = read_lock(name)
    if lock:
        p = RUNS / f"{lock['run_id']}.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    runs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(RUNS.glob(f"{name}__*.json"))]
    return max(runs, key=lambda r: r["scored_at"]) if runs else None


# ---------------------------------------------------------------- report
def fmt(v):
    return "-" if v is None else f"{v * 100:.1f}%"


def ci(pair):
    return "" if pair[0] is None else f" ({fmt(pair[0])}–{fmt(pair[1])})"


def gate_grid(run_rec) -> str:
    cell = {(r["source"], r["topic"]): r for r in run_rec["rows"] if r["scope"] == "topic"}
    out = ["| Topic | Store reviews: P / R (positives) | Verdict | Support chats: P / R (positives) | Verdict |",
           "|---|---|---|---|---|"]
    for t in TOPICS:
        parts = []
        for s in config.SOURCES:
            r = cell[(s, t)]
            parts.append(f'{fmt(r["precision"])} / {fmt(r["recall"])} ({r["positives"]})')
            parts.append(r["verdict"] if r["verdict"] == "pass" else f'**{r["verdict"]}**')
        out.append(f"| {t} | " + " | ".join(parts) + " |")
    return "\n".join(out)


def detail_table(run_rec) -> str:
    out = ["| Source | Topic | Records | Positives | TP | FP | FN | Precision (95% CI) | Recall (95% CI) | Verdict |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for r in run_rec["rows"]:
        topic = f'*{r["topic"]} (context only)*' if r["scope"] == "pooled" else r["topic"]
        v = "-" if r["scope"] == "pooled" else r["verdict"]
        out.append(f'| {r["source"]} | {topic} | {r["records"]} | {r["positives"]} | {r["tp"]} | {r["fp"]} | '
                   f'{r["fn"]} | {fmt(r["precision"])}{ci(r["precision_ci"])} | '
                   f'{fmt(r["recall"])}{ci(r["recall_ci"])} | {v} |')
    return "\n".join(out)


def codebook_ref(v: dict) -> str:
    """The codebook a run used, found by its recorded hash: the file may have been renamed since (codebook.md holds
    the current edition, older editions keep a versioned name)."""
    name, h = v["codebook"], v["codebook_sha256_16"]
    folder = ROOT / "evaluation"
    if (folder / name).exists() and sha(folder / name) == h:
        return f"`{name}` ({h})"
    for f in sorted(folder.glob("codebook*.md")):
        if sha(f) == h:
            return f"`{f.name}` ({h}; named `{name}` when scored)"
    return f"`{name}` ({h}; that edition is no longer in the repository)"


def meta_block(run_rec) -> str:
    v = run_rec["versions"]
    return (f"Run `{run_rec['run_id']}` · {run_rec['kind']} · scored {run_rec['scored_at']} · "
            f"Python {run_rec['python']}  \nCode+rules sha256 `{v['code_and_rules_sha256_16']}` · taxonomy "
            f"{v['taxonomy_version']} · codebook {codebook_ref(v)} · labels "
            f"`{v['labels']}` ({v['labels_sha256_16']}) · split `{v['split_manifest']}` "
            f"({v['split_manifest_sha256_16']}, seed {v['split_seed']}) · pack {v['data_pack_sha256'][:12]}" +
            (f"  \n*{run_rec['provenance']}*" if run_rec.get("provenance") else ""))


def section(name: str, run_rec) -> list:
    spec = SETS[name]
    md = [f"## {spec['title']}", "", spec["role"], ""]
    if not run_rec:
        return md + ["*Not scored yet.*", ""]
    n = Counter(x["verdict"] for x in run_rec["rows"] if x["scope"] == "topic")
    return md + [meta_block(run_rec), "",
                 f"**{n['pass']} of 8 cells pass, {n['fail']} fail, {n['insufficient evidence']} have insufficient "
                 f"evidence.**", "", gate_grid(run_rec), "",
                 "<details><summary>All rows with counts and 95% intervals</summary>", "", detail_table(run_rec), "",
                 "</details>", ""]


def compose() -> str:
    runs = {name: designated(name) for name in SETS}
    md = ["# Evaluation results", "",
          "Gate (architecture board): **for each priority topic in each source, precision ≥ 90% and recall ≥ 80%**. "
          f"A cell passes only with at least {MIN_SUPPORT} labeled positives; a cell that meets the targets on fewer "
          "is *insufficient evidence*. Pooled rows are context only. Each section comes from one immutable run "
          "record in `runs/` and prints that run's own versions: scoring one set never changes another.", ""]
    for name in SETS:
        md += section(name, runs[name])
    md.append("Errors per set: `errors_<set>.csv`; causes: `known_failures.md`; development comparison of "
              "candidates: `candidates.md`.")
    text = "\n".join(md) + "\n"
    (OUT / "results.md").write_text(text, encoding="utf-8")
    (OUT / "results.json").write_text(json.dumps({k: v for k, v in runs.items() if v}, indent=1), encoding="utf-8")
    fields = ["record_id", "source", "topic", "error", "rule", "matched", "gold_topics", "gold_residual",
              "pred_topics", "pred_status", "partial", "text"]
    for name, r in runs.items():
        if r:
            with open(OUT / f"errors_{name}.csv", "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore", restval="")
                w.writeheader()
                w.writerows(r["errors"])
    return text


def main():
    args = sys.argv[1:]
    if "--set" in args:
        name = args[args.index("--set") + 1]
        if name not in SETS:
            sys.exit(f"Unknown set {name}; one of {', '.join(SETS)}")
        rec = run(name, allow_consume="--rescore-consumes-benchmark" in args)
        print(f"wrote run {rec['run_id']} ({rec['kind']})")
    print(compose())


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # output has ≥, · and –: never fail on a cp1252 or ASCII console
    main()
