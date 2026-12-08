"""Score every historical week with the TF-IDF candidate in a separate database and compare it with rules v1.1
(TFIDF_CLASSIFIER_PROPOSAL.md, step 4: rollout and rollback).

    python evaluation/candidate_run.py      # writes results/tfidf/candidate_run.md (about 30 s)

Both databases are built from scratch in a temporary folder, so neither the released database (var/) nor the
candidate database of `run.py --classifier tfidf` is touched. Compared per source and topic: the share of the
weekly sample over all 52 weeks and the pilot weeks, records whose automatic topics change, the weekly audit
queue and its minutes at the assumed rate, and the records left unresolved.
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from nimbus import build, config  # noqa: E402

OUT = ROOT / "evaluation" / "results" / "tfidf"
TOPICS = ["payment_stuck", "home_navigation", "cashback_missing", "cashback_rules"]
PILOT = ("2026-07-06", "2026-08-24")


def build_with(kind: str, folder: Path):
    config.CLASSIFIER, config.DB_PATH = kind, folder / f"{kind}.sqlite3"
    return build.ensure_db(force=True, log=lambda *_: None)


def summary(c) -> dict:
    out = {}
    for s in config.SOURCES:
        for t in TOPICS:
            for name, lo, hi in (("all weeks", "0000", "9999"), ("pilot weeks", *PILOT)):
                n, d = c.execute("SELECT SUM(k.n), SUM(k.denom) FROM snapshot_count k JOIN snapshot x USING(snapshot_id)"
                                 " WHERE x.edition=1 AND k.source=? AND k.topic=? AND x.week BETWEEN ? AND ?",
                                 (s, t, lo, hi)).fetchone()
                out[(s, t, name)] = (n or 0, d or 0)
    q = [r[0] for r in c.execute("SELECT COUNT(*) FROM audit_item a JOIN snapshot x USING(snapshot_id) "
                                 "WHERE x.edition=1 GROUP BY x.week")]
    u = [r[0] for r in c.execute("SELECT SUM(COALESCE(near_miss,'')!='') FROM snapshot_member m JOIN snapshot x "
                                 "USING(snapshot_id) WHERE x.edition=1 GROUP BY x.week")]
    assigned = {(r[0], r[1]) for r in c.execute("SELECT record_id, topic FROM assignment")}
    held = c.execute("SELECT COUNT(*) FROM snapshot WHERE status='held'").fetchone()[0]
    return {"shares": out, "queue": q, "unresolved": u, "assigned": assigned, "held": held,
            "version": c.execute("SELECT taxonomy_version FROM snapshot LIMIT 1").fetchone()[0]}


def main() -> None:
    if not config.TFIDF_ARTIFACT.exists():
        raise SystemExit("No TF-IDF artifact: run evaluation/train_tfidf.py export first.")
    tmp = Path(tempfile.mkdtemp())
    orig = (config.CLASSIFIER, config.DB_PATH)
    try:
        res = {}
        for kind in ("rules", "tfidf"):
            c = build_with(kind, tmp)
            res[kind] = summary(c)
            src = {r[0]: r[1] for r in c.execute("SELECT record_id, source FROM record")}
            c.close()
    finally:
        config.CLASSIFIER, config.DB_PATH = orig
        shutil.rmtree(tmp, ignore_errors=True)
    r, m = res["rules"], res["tfidf"]
    only_r, only_m = r["assigned"] - m["assigned"], m["assigned"] - r["assigned"]
    md = ["# Candidate run: TF-IDF vs rules v1.1 on all historical weeks", "",
          f"Rules `{r['version']}` and model `{m['version']}`, each built from scratch in its own database "
          f"(52 weekly editions; held editions: rules {r['held']}, model {m['held']}). Shares are pooled over the "
          f"weekly samples. These are differences, not accuracy: accuracy is in `comparison.md`.", "",
          "| Source | Topic | Rules: all weeks | Model: all weeks | Rules: pilot weeks | Model: pilot weeks | "
          "Records only the rules assign | Records only the model assigns |", "|---|---|---|---|---|---|---|---|"]
    for s in config.SOURCES:
        for t in TOPICS:
            cells = []
            for k in ("all weeks", "pilot weeks"):
                for x in (r, m):
                    n, d = x["shares"][(s, t, k)]
                    cells.append(f"{100 * n / d:.2f}% ({n:,} of {d:,})" if d else "-")
            a = sum(1 for (rid, tt) in only_r if tt == t and src[rid] == s)
            b = sum(1 for (rid, tt) in only_m if tt == t and src[rid] == s)
            md.append(f"| {config.SOURCE_LABEL[s]} | {t} | {cells[0]} | {cells[1]} | {cells[2]} | {cells[3]} | "
                      f"{a:,} | {b:,} |")
    rate = config.AUDIT_MINUTES_PER_RECORD
    md += ["", "| Weekly audit | Rules v1.1 | Model |", "|---|---|---|",
           f"| Queue (records), min–max | {min(r['queue'])}–{max(r['queue'])} | {min(m['queue'])}–{max(m['queue'])} |",
           f"| Minutes at an assumed {rate} min/record, min–max | {min(r['queue']) * rate:.0f}–"
           f"{max(r['queue']) * rate:.0f} | {min(m['queue']) * rate:.0f}–{max(m['queue']) * rate:.0f} |",
           f"| Sampled records left unresolved, min–max | {min(r['unresolved'])}–{max(r['unresolved'])} | "
           f"{min(m['unresolved'])}–{max(m['unresolved'])} |", "",
           f"Across the whole ledger ({len(src):,} records) the model and the rules disagree on "
           f"{len(only_r) + len(only_m):,} (record, topic) pairs: {len(only_r):,} only the rules assign and "
           f"{len(only_m):,} only the model assigns. Audit minutes are an assumed rate, not a measurement.", "",
           "Rollback: switching `--classifier` back to `rules` re-classifies the live tables and keeps every frozen "
           "edition, its quotes and every decision (`tests/test_tfidf.py`, RolloutAndRollback).", ""]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "candidate_run.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # output has ≥, · and –: never fail on a cp1252 or ASCII console
    main()
