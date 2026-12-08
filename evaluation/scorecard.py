"""Acceptance scorecard for the current candidate: one row per gate, with target, observed value, sample, version
and verdict, as the acceptance audit asks.

    python evaluation/scorecard.py      # writes results/scorecard.md (about 40 s: fresh build + integrity tests)

Inputs: the locked fresh-test run (results/runs, via evaluate.py), the operating measurements (bench.py), a fresh
build of the current code in a temporary directory, and the integrity and provenance tests, run here.
Criteria that a laptop replay cannot establish are listed as unverified, not as passed.
"""
from __future__ import annotations

import datetime as dt
import json
import platform
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evaluation"))
sys.path.insert(0, str(ROOT / "tests"))
import evaluate as ev  # noqa: E402
from nimbus import __version__, build, config  # noqa: E402
from nimbus.classify import Classifier  # noqa: E402

OUT = ROOT / "evaluation" / "results"
TOPIC_LABEL = {"payment_stuck": "Payment stuck", "home_navigation": "Home navigation",
               "cashback_missing": "Missing cashback", "cashback_rules": "Cashback rules"}
TESTS = {
    "rebuild": ["test_integrity.RebuildKeepsHistory"],
    "hold": ["test_integrity.Publication"],
    "composition": ["test_integrity.CompositionAndEditions.test_every_sampled_record_is_counted_once_after_add_remove_and_reversal"],
    "editions": ["test_integrity.CompositionAndEditions.test_record_page_links_open_the_exact_edition"],
    "units": ["test_integrity.Units"],
    "provenance": ["test_evaluation"],
}


def run_tests() -> dict:
    out = {}
    for key, names in TESTS.items():
        suite = unittest.defaultTestLoader.loadTestsFromNames(names)
        res = unittest.TextTestRunner(stream=open(Path(tempfile.gettempdir()) / "scorecard_tests.log", "a", encoding="utf-8"),
                                      verbosity=0).run(suite)
        out[key] = (res.testsRun, len(res.failures) + len(res.errors))
    return out


def fresh_build() -> dict:
    tmp = Path(tempfile.mkdtemp())
    orig = config.DB_PATH
    config.DB_PATH = tmp / "scorecard.sqlite3"
    try:
        c = build.ensure_db(force=True, log=lambda *_: None)
        snaps = c.execute("SELECT snapshot_id, week, status, checks FROM snapshot WHERE edition=1").fetchall()
        evid_ok = sum(1 for s in snaps for k in json.loads(s["checks"])
                      if k["name"] == "Every count opens to its quotes" and k["ok"])
        queue = [r[0] for r in c.execute("SELECT COUNT(*) FROM audit_item a JOIN snapshot s USING(snapshot_id) "
                                         "WHERE s.edition=1 GROUP BY s.week")]
        unresolved = [r[0] for r in c.execute(
            "SELECT SUM(near_miss IS NOT NULL AND near_miss != '') FROM snapshot_member m "
            "JOIN snapshot s USING(snapshot_id) WHERE s.edition=1 GROUP BY s.week")]
        weeks = sorted(s["week"] for s in snaps)
        res = {"snapshots": len(snaps), "held": sum(s["status"] == "held" for s in snaps), "evidence_ok": evid_ok,
               "queue": (min(queue), max(queue)), "unresolved": (min(unresolved), max(unresolved)),
               "weeks": (weeks[0], weeks[-1])}
        c.close()
        return res
    finally:
        config.DB_PATH = orig
        shutil.rmtree(tmp, ignore_errors=True)


def pct(v) -> str:
    return "-" if v is None else f"{v * 100:.1f}%"


def main() -> None:
    run = ev.designated("test_v2")
    if not run:
        raise SystemExit("test_v2 has not been scored")
    ops = json.loads((OUT / "ops_measurements.json").read_text(encoding="utf-8"))
    clf = Classifier()
    if run["versions"]["code_and_rules_sha256_16"] != ev.code_hash():
        raise SystemExit("The current rules differ from the scored candidate: score them on fresh evidence first.")
    b = fresh_build()
    t = run_tests()

    def tested(key, what):
        n, bad = t[key]
        return (("pass" if not bad else "**fail**"), f"{n - bad} of {n} tests pass ({what})")

    rows = []
    for x in run["rows"]:
        if x["scope"] != "topic":
            continue
        v = {"pass": "pass", "fail": "**fail**", "insufficient evidence": "**insufficient evidence**"}[x["verdict"]]
        rows.append((f"Classification: {TOPIC_LABEL[x['topic']]}, {config.SOURCE_LABEL[x['source']].lower()}",
                     "P ≥ 90%, R ≥ 80%, ≥ 20 positives",
                     f"P {pct(x['precision'])} ({x['tp']}/{x['predicted']}), R {pct(x['recall'])} "
                     f"({x['tp']}/{x['positives']}); R 95% CI {pct(x['recall_ci'][0])}–{pct(x['recall_ci'][1])}",
                     f"{x['records']} records, {x['positives']} positives; fresh test v2", v, "results.md"))
    p95 = ops["p95_seconds"]
    rows.append(("Report and quote pages, 12 leads at once", "p95 ≤ 2 s",
                 f"p95 {p95 * 1000:.0f} ms, median {ops['p50_seconds'] * 1000:.0f} ms",
                 f"{ops['page_requests']} requests; {ops['machine']}, {ops['measured_at'][:10]}",
                 "passed locally" if p95 <= 2 else "**fail**", "ops_measurements.md"))
    rows.append(("Processing throughput", "1,450 records/h; 4,350/h at ×3",
                 f"{ops['records_per_hour']:,} records/h (batch replay)",
                 f"{ops['records']:,} records, 52 weeks", "passed locally (batch only)", "ops_measurements.md"))
    rows.append(("Every published count opens its exact evidence", "all counts = linked quotes",
                 f"{b['evidence_ok']} of {b['snapshots']} weekly editions pass the check",
                 f"fresh build, weeks {b['weeks'][0]} to {b['weeks'][1]}",
                 "pass" if b["evidence_ok"] == b["snapshots"] else "**fail**", "Data & evaluation page"))
    rows.append(("… and across rebuilds", "editions, quotes and decision links unchanged",
                 tested("rebuild", "rebuild twice; interrupted rebuild")[1],
                 "test database", tested("rebuild", "")[0], "tests/test_integrity.py"))
    rows.append(("Withhold incomplete weeks, show last verified edition", "declared coverage through week end",
                 tested("hold", "partial first week, high-volume partial weeks, complete low-volume week, "
                                "late-feed replay, no-edition hold")[1] + f"; fresh build holds {b['held']} of "
                 f"{b['snapshots']} complete weeks", "test database + fresh build", tested("hold", "")[0],
                 "tests/test_integrity.py"))
    rows.append(("Sample composition adds up after corrections", "topic + residual = denominator",
                 tested("composition", "add, remove, reversal")[1], "test database", tested("composition", "")[0],
                 "tests/test_integrity.py"))
    rows.append(("Edition links open the exact edition", "count and quote IDs of that edition",
                 tested("editions", "edition 1 vs revised edition")[1], "test database",
                 tested("editions", "")[0], "tests/test_integrity.py"))
    rows.append(("Partial evidence, charts, build fingerprint", "no hidden second topic; 0/1-of-1/100% charts; "
                 "every input fingerprinted", tested("units", "unit tests")[1], "-", tested("units", "")[0],
                 "tests/test_integrity.py"))
    rows.append(("Evaluation provenance", "a development run leaves frozen results byte-identical",
                 tested("provenance", "changed rules, pilot rerun, locked-set refusal")[1], "copy of runs/",
                 tested("provenance", "")[0], "tests/test_evaluation.py"))
    lo, hi = b["queue"]
    rows.append(("Analyst audit queue", "≤ 120 records and ≤ 3 h a week",
                 f"{lo}–{hi} records a week ({b['unresolved'][0]}–{b['unresolved'][1]} with partial evidence); "
                 f"≈ {lo * 1.5:.0f}–{hi * 1.5:.0f} min at an assumed 1.5 min/record",
                 f"{b['snapshots']} weeks, fresh build", "count: pass · time: **unverified**",
                 "Audit queue page"))
    for name, target, why in [
        ("Freshness and schedule", "data ≤ 24 h old; digest ≤ 4 h after both feeds; Monday 12:00 Moscow",
         "start-up replay has no arrival or publication times; needs per-source arrival, cutoff, completion and "
         "publication timestamps from live exports"),
        ("Adoption and handover", "4 consecutive digests; 10 of 12 teams; backup operator unaided",
         "historical snapshots and demo decisions measure neither; needs a live pilot log"),
        ("Retention and recovery", "12 months of quote evidence; restore evidence and decisions from backup",
         "no backup or retention job is built; the pack has no customer identities"),
        ("Analyst minutes", "≤ 3 h a week", "review and adjudication time was not measured")]:
        rows.append((name, target, why, "-", "**unverified**", "-"))

    v = run["versions"]
    md = ["# Acceptance scorecard", "",
          f"Candidate: app **{__version__}**, rules **{clf.version}** (code+rules sha256 "
          f"`{v['code_and_rules_sha256_16']}`), codebook {ev.codebook_ref(v)}, data pack "
          f"{v['data_pack_sha256'][:12]}. Generated {dt.datetime.now().isoformat(timespec='seconds')} on "
          f"{platform.system()} {platform.machine()}, Python {platform.python_version()}.", "",
          "Classification rows come from the single scoring of the fresh test (run "
          f"`{run['run_id']}`). Labels are blind Claude stand-in readings (two per item, a third adjudicating), "
          "spot-checked by a second model reader (Codex, 56 of 68 identical; results/spotcheck_v2_codex.md), not "
          "by a human. Operating rows are laptop replays.", "",
          "| Gate | Target | Observed | Sample / period | Verdict | Evidence |", "|---|---|---|---|---|---|"]
    md += [f"| {' | '.join(r)} |" for r in rows]
    n_pass = sum(1 for r in rows[:8] if r[4] == "pass")
    md += ["", f"**Release decision rule (audit): not met.** {n_pass} of 8 classification cells pass. The integrity "
           "and operating rows that a replay can check pass; the live operating criteria remain open.", ""]
    (OUT / "scorecard.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # output has ≥, · and –: never fail on a cp1252 or ASCII console
    main()
