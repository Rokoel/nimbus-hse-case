"""Human spot-check of the stand-in labels.

    python evaluation/spotcheck.py make [v1|v2]    # write the sheet (refuses to overwrite)
    python evaluation/spotcheck.py score [v1|v2]   # after a teammate fills it in: agreement with the stand-ins
    python evaluation/spotcheck.py review v2 FILE  # a second reader's sheet (e.g. spotcheck_v2_codex.csv) ->
                                                   # results/spotcheck_v2_<reader>.md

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


def review(path: Path) -> None:
    """Summarise a second reader's v2 sheet: agreement per stratum, every difference next to the app's output and
    the v1.2 development label, and what the locked v2 cells would be if those readings replaced the reference.
    The locked result is not changed: this is a sensitivity check by another reader."""
    import json
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    reader = rows[0]["reviewer"]
    topics = lambda v: set(filter(None, (v or "").split(";")))  # noqa: E731
    run_path = sorted((ROOT / "evaluation" / "results" / "runs").glob("test_v2__*.json"))[0]
    run = json.loads(run_path.read_text(encoding="utf-8"))
    with open(ROOT / "evaluation" / "results" / "errors_test_v2.csv", newline="", encoding="utf-8") as f:
        errs = list(csv.DictReader(f))
    app = {}
    for e_ in errs:
        app[e_["record_id"]] = (topics(e_["pred_topics"]), e_["pred_status"])
    with open(LAB / "dev_v1.2_labels.csv", newline="", encoding="utf-8") as f:
        dev = {r["record_id"]: r for r in csv.DictReader(f)}
    src = {r["record_id"]: r["source"] for r in ingest.load_pack().records}
    strata = {}
    for r in rows:
        st = strata.setdefault(r["stratum"], [0, 0])
        st[0] += 1
        st[1] += topics(r["review_topics"]) == topics(r["reference_topics"])
    diff = [r for r in rows if topics(r["review_topics"]) != topics(r["reference_topics"])]
    n_ok = sum(v[1] for v in strata.values())
    md = [f"# Spot-check of the v2 reference labels by a second reader: {reader}", "",
          f"Sheet `{path.relative_to(ROOT)}`, decision in `CODEBOOK_V1_2_DECISION_RU.md`. The reader saw the texts "
          f"without the reference columns and applied codebook **v{rows[0]['codebook']}**, the version test v2 was "
          f"labeled and scored with. **This is a model reading, not a human one**: the reference labels stay "
          f"model-made.", "",
          f"Identical topic sets: **{n_ok} of {len(rows)}**. The sheet deliberately contains every record where the "
          f"app and the reference disagree, so this rate does not carry over to the archive or to classifier "
          f"accuracy.", "", "| Stratum | Records | Same topics | Different |", "|---|---:|---:|---:|"]
    for st, (n, ok) in strata.items():
        md.append(f"| {st} | {n} | {ok} | {n - ok} |")
    md += ["", "## Every difference", "",
           "| Record | Source | Reference (v1.1) | Second reader (v1.1) | App (rules v1.1) | Dev label (v1.2) | "
           "Reader's reason |", "|---|---|---|---|---|---|---|"]
    with_app = 0
    for r in diff:
        a = app.get(r["record_id"])
        a_txt = (";".join(sorted(a[0])) or a[1]) if a else "same as reference"
        d = dev.get(r["record_id"])
        d_txt = (d["topics"] or d["residual"]) if d else "-"
        with_app += bool(a) and a[0] == topics(r["review_topics"])
        md.append(f"| {r['record_id']} | {src[r['record_id']]} | {r['reference_topics'] or r['reference_residual']} | "
                  f"{r['review_topics'] or r['review_residual']} | {a_txt} | {d_txt} | {r['reason']} |")
    same_dev = sum(1 for r in diff if r["record_id"] in dev and topics(dev[r["record_id"]]["topics"]) ==
                   topics(r["review_topics"]))
    open_ = [r["record_id"] for r in diff if r["record_id"] in dev and topics(dev[r["record_id"]]["topics"]) !=
             topics(r["review_topics"])]
    md += ["", f"In {with_app} of {len(diff)} differences the second reader gives the app's topic set: each is a "
           f"topic the reference has and the app missed. Under codebook v1.2 the development label already equals "
           f"the second reader's set in {same_dev} of {len(diff)}. The development labels of the other "
           f"{len(open_)} ({', '.join(open_)}) still differ from this reading and stay as labeled: they are the "
           "boundary cases the decision lists for implementation (a ticket or scanner failure after a purchase "
           "versus a payment that did not complete, and a second cashback topic without its own evidence). A human "
           "reading settles them.", "",
           "## Sensitivity: test v2 if these readings replaced the reference", "",
           f"Locked run `{run['run_id']}` is unchanged. Recomputed only to show how much the verdicts depend on the "
           "disputed labels.", "", "| Cell | Locked: P / R (positives) | Verdict | With the second reader: P / R "
           "(positives) | Verdict |", "|---|---|---|---|---|"]
    for x in (x for x in run["rows"] if x["scope"] == "topic"):
        tp, fp, fn = x["tp"], x["fp"], x["fn"]
        for r in diff:
            if src[r["record_id"]] != x["source"]:
                continue
            ref, alt = x["topic"] in topics(r["reference_topics"]), x["topic"] in topics(r["review_topics"])
            pred = x["topic"] in app[r["record_id"]][0] if r["record_id"] in app else ref
            tp += (alt and pred) - (ref and pred)
            fp += ((not alt) and pred) - ((not ref) and pred)
            fn += (alt and not pred) - (ref and not pred)
        pos = tp + fn
        p = tp / (tp + fp) if tp + fp else None
        rc = tp / pos if pos else None
        v = ("insufficient evidence" if p is None or rc is None else "fail" if p < 0.9 or rc < 0.8 else
             "pass" if pos >= 20 else "insufficient evidence")
        f_ = lambda q: "-" if q is None else f"{q * 100:.0f}%"  # noqa: E731
        md.append(f"| {x['source']}/{x['topic']} | {f_(x['precision'])} / {f_(x['recall'])} ({x['positives']}) | "
                  f"{x['verdict']} | {f_(p)} / {f_(rc)} ({pos}) | {v} |")
    md += ["", "The released verdict stays the locked one. A cell that changes here depends on labels a second "
           "model reader disputes; a human reading of these records decides them.", ""]
    name = reader.split()[0].lower()
    out = ROOT / "evaluation" / "results" / f"spotcheck_v2_{name}.md"
    out.write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # output has ≥, · and –: never fail on a cp1252 or ASCII console
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    which = sys.argv[2] if len(sys.argv) > 2 else "v1"
    if cmd == "make":
        make_v2() if which == "v2" else make()
    elif cmd == "score" and which in SHEETS:
        score(which)
    elif cmd == "review" and which == "v2" and len(sys.argv) > 3:
        review(Path(sys.argv[3]).resolve())
    else:
        sys.exit(__doc__)
