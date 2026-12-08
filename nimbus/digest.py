"""Weekly selection, shares, snapshot freeze and publication checks."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import random
import statistics
import subprocess

from . import __version__, config, db
from .classify import Classifier

STATUSES = ("empty", "no_issue", "vague", "near_miss", "other_issue", "analyst_cleared", "model_error")


def code_version() -> str:
    try:
        rev = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=str(config.ROOT),
                             capture_output=True, text=True, timeout=5).stdout.strip()
    except Exception:
        rev = ""
    return f"{__version__}+{rev}" if rev else __version__


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float | None, float | None]:
    if n == 0:
        return None, None
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, centre - half), min(1.0, centre + half)


def _order_key(week: str, source: str, record_id: str) -> str:
    return hashlib.sha256(f"{config.DIGEST_SEED}|{source}|{week}|{record_id}".encode()).hexdigest()


# ---------------------------------------------------------------- classification of the ledger
def classify_all(conn, classifier: Classifier) -> None:
    rows = conn.execute("SELECT record_id, source, text FROM record").fetchall()
    assigns, statuses = [], []
    by_source = getattr(classifier, "uses_source", False)     # candidates may apply source-specific thresholds
    for r in rows:
        res = classifier.classify(r["text"], source=r["source"]) if by_source else classifier.classify(r["text"])
        statuses.append((r["record_id"], res.status, ",".join(res.near_miss) or None))
        for e in res.evidence:
            feats = getattr(e, "features", None)
            assigns.append((r["record_id"], e.topic, e.rule_id, e.start, e.end, e.matched, classifier.version,
                            getattr(e, "score", None), getattr(e, "threshold", None), getattr(e, "model", None),
                            json.dumps(feats) if feats else None))
    with conn:
        conn.execute("DELETE FROM assignment")
        conn.execute("DELETE FROM record_status")
        conn.executemany("INSERT INTO assignment(record_id, topic, rule_id, span_start, span_end, matched, "
                         "taxonomy_version, score, threshold, model, features) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                         assigns)
        conn.executemany("INSERT INTO record_status VALUES(?,?,?)", statuses)
    db.set_meta(conn, "taxonomy_version", classifier.version)


# ---------------------------------------------------------------- weeks
def data_cutoff(conn) -> dt.datetime:
    rows = conn.execute("SELECT cutoff FROM import_batch").fetchall()
    return min(dt.datetime.fromisoformat(r["cutoff"]) for r in rows)


def digest_weeks(conn) -> list:
    last_day = data_cutoff(conn).date()
    if data_cutoff(conn).time() < dt.time(23, 0):     # the cutoff day itself is incomplete
        last_day -= dt.timedelta(days=1)
    weeks, w = [], config.DIGEST_FIRST_WEEK
    while w + dt.timedelta(days=6) <= last_day:
        weeks.append(w.isoformat())
        w += dt.timedelta(days=7)
    return weeks


# ---------------------------------------------------------------- snapshot
RECORD_FIELDS = ("record_id", "source", "ts", "day", "week", "text", "rating", "store", "platform", "channel",
                 "category_l1", "category_l2", "app_version", "release_id", "version_status", "issues")


def _rows_in(conn, sql: str, ids: list) -> list:
    out = []
    for i in range(0, len(ids), 500):
        chunk = ids[i:i + 500]
        out += conn.execute(sql.replace("{ids}", ",".join("?" * len(chunk))), chunk).fetchall()
    return out


def feeds(conn) -> dict:
    return {b["source"]: dict(b) for b in conn.execute("SELECT * FROM import_batch")}


def build_snapshot(conn, week: str, classifier: Classifier, *, simulate_late_feed: str | None = None,
                   note: str | None = None) -> int:
    """Freeze one weekly digest edition in a single transaction, then verify it.

    The edition carries its own evidence (record text and metadata, rule spans, automatic status), so a later
    import or rules change cannot alter what it showed. It is published only when every check passes.

    simulate_late_feed: 'chat' or 'review' makes that export cover only Monday and Tuesday of the week,
    reproducing a late export (used to demonstrate the hold path).
    """
    w0 = dt.date.fromisoformat(week)
    w_end = w0 + dt.timedelta(days=6)
    need_from, need_to = f"{w0.isoformat()} 00:00:00", f"{(w0 + dt.timedelta(days=7)).isoformat()} 00:00:00"
    topics = classifier.topic_ids
    checks, members, eligible, feed_meta = [], {}, {}, {}
    fd = feeds(conn)
    for src in config.SOURCES:
        label = config.SOURCE_LABEL[src]
        b = fd.get(src)
        cov = [b["coverage_start"], b["coverage_end"]] if b and b.get("coverage_start") else [None, None]
        rows = conn.execute("SELECT record_id, day FROM record WHERE source=? AND week=?", (src, week)).fetchall()
        if simulate_late_feed == src:
            arrived_to = w0 + dt.timedelta(days=2)
            cov[1] = f"{arrived_to.isoformat()} 00:00:00"
            rows = [r for r in rows if r["day"] < arrived_to.isoformat()]
        eligible[src] = len(rows)
        ordered = sorted(rows, key=lambda r: _order_key(week, src, r["record_id"]))
        members[src] = [r["record_id"] for r in ordered[:config.DIGEST_SAMPLE_PER_SOURCE]]

        covered = bool(cov[0] and cov[1]) and cov[0] <= need_from and cov[1] >= need_to
        if not b:
            detail = "no export imported"
        elif covered:
            detail = f"export declares {cov[0][:16]} to {cov[1][:16]}"
        else:
            detail = (f"export declares {(cov[0] or '?')[:16]} to {(cov[1] or '?')[:16]}; the week needs "
                      f"{need_from[:16]} to {need_to[:16]}")
        checks.append({"name": f"{label} export covers the whole week", "ok": covered, "detail": detail})

        prev = [conn.execute("SELECT COUNT(*) FROM record WHERE source=? AND week=?",
                             (src, (w0 - dt.timedelta(days=7 * k)).isoformat())).fetchone()[0]
                for k in range(1, 9)]
        prev = [p for p in prev if p > 0]
        baseline = statistics.median(prev) if prev else None
        if baseline is None:
            ok = eligible[src] > 0
            detail = f"{eligible[src]} records; no 8-week history yet, so coverage alone decides"
        else:
            ok = eligible[src] > 0 and eligible[src] >= config.COVERAGE_MIN_RATIO * baseline
            detail = f"{eligible[src]} records this week vs trailing 8-week median {baseline:.0f}"
        checks.append({"name": f"{label} volume within normal range", "ok": ok, "detail": detail})
        feed_meta[src] = {"file": b["file"] if b else None, "sha256": b["sha256"] if b else None,
                          "imported_at": b["imported_at"] if b else None, "coverage": cov,
                          "eligible": eligible[src], "simulated_late_export": simulate_late_feed == src}

    last_rel = conn.execute("SELECT MAX(date) FROM release WHERE date<=?", (w_end.isoformat(),)).fetchone()[0]
    rel_ok = bool(last_rel) and (w_end - dt.date.fromisoformat(last_rel)).days <= config.RELEASE_STALE_DAYS
    checks.append({"name": "Release calendar fresh", "ok": rel_ok,
                   "detail": f"latest release before week end: {last_rel}"})

    # Final assignments = automatic rule output, then analyst corrections in order (the last one wins).
    corr: dict = {}
    for c in conn.execute("SELECT record_id, topic, action FROM correction ORDER BY correction_id"):
        corr[(c["record_id"], c["topic"])] = c["action"]

    now = dt.datetime.now().isoformat(timespec="seconds")
    cutoff = data_cutoff(conn).isoformat(sep=" ")
    with conn:
        edition = conn.execute("SELECT COALESCE(MAX(edition),0)+1 FROM snapshot WHERE week=?", (week,)).fetchone()[0]
        cur = conn.execute(
            "INSERT INTO snapshot(week,edition,status,created_at,cutoff,taxonomy_version,code_version,data_sha256,"
            "checks,note,feeds) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (week, edition, "held", now, cutoff, classifier.version, code_version(),
             db.get_meta(conn, "pack_sha256", ""), "[]", note, json.dumps(feed_meta)))
        sid = cur.lastrowid
        for src in config.SOURCES:
            ids = members[src]
            recs = {r["record_id"]: r for r in _rows_in(conn, "SELECT * FROM record WHERE record_id IN ({ids})", ids)}
            st = {r["record_id"]: (r["status"], r["near_miss"]) for r in _rows_in(
                conn, "SELECT record_id, status, near_miss FROM record_status WHERE record_id IN ({ids})", ids)}
            final = {}
            for a in _rows_in(conn, "SELECT * FROM assignment WHERE record_id IN ({ids})", ids):
                final[(a["record_id"], a["topic"])] = ("model" if a["model"] else "rule", a["rule_id"],
                                                       a["span_start"], a["span_end"], a["matched"],
                                                       a["taxonomy_version"], a["score"], a["threshold"],
                                                       a["model"], a["features"])
            idset = set(ids)
            for (rid, topic), action in corr.items():
                if rid not in idset:
                    continue
                if action == "add":
                    final.setdefault((rid, topic), ("analyst",) + (None,) * 9)
                else:
                    final.pop((rid, topic), None)
            with_topic = {rid for (rid, _t) in final}
            final_status = {}
            for rid in ids:
                auto = st.get(rid, ("no_issue", None))[0]
                final_status[rid] = "topic" if rid in with_topic else ("analyst_cleared" if auto == "topic" else auto)
            conn.executemany("INSERT INTO snapshot_member VALUES(?,?,?,?,?,?,?)", [
                (sid, rid, src, st.get(rid, (None, None))[0], st.get(rid, (None, None))[1], final_status[rid],
                 json.dumps({f: recs[rid][f] for f in RECORD_FIELDS})) for rid in ids])
            conn.executemany("INSERT INTO snapshot_assignment(snapshot_id, record_id, topic, origin, rule_id, "
                             "span_start, span_end, matched, taxonomy_version, score, threshold, model, features) "
                             "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                             [(sid, rid, topic) + v for (rid, topic), v in final.items()])
            denom = len(ids)
            weight = (eligible[src] / denom) if denom else 0
            for topic in topics:
                hit = [rid for (rid, t) in final if t == topic]
                k = len(hit)
                lo, hi = wilson(k, denom)
                est = sum(weight * config.inverse_rate(src, dt.date.fromisoformat(recs[r]["day"])) for r in hit)
                conn.execute("INSERT INTO snapshot_count VALUES(?,?,?,?,?,?,?,?,?)",
                             (sid, src, topic, k, denom, eligible[src], lo, hi, est))
            # Composition: every sampled record is either 'topic' or exactly one residual.
            comp = {s: 0 for s in STATUSES}
            for rid in ids:
                if final_status[rid] != "topic":
                    comp[final_status[rid]] = comp.get(final_status[rid], 0) + 1
            for s_, k in comp.items():
                conn.execute("INSERT INTO snapshot_count VALUES(?,?,?,?,?,?,?,?,?)",
                             (sid, src, "status:" + s_, k, denom, eligible[src], None, None, None))
            # Analyst audit sample: partial evidence (also next to a supported topic), random assigned,
            # random unassigned. Fixed seed; at most AUDIT_BUDGET/6 per stratum and source.
            rng = random.Random(f"audit|{week}|{src}")
            per = config.AUDIT_BUDGET_PER_WEEK // (2 * 3)
            near = [r for r in ids if st.get(r, (None, None))[1]]
            nset = set(near)
            assigned = [r for r in sorted(with_topic) if r not in nset]
            unassigned = [r for r in ids if r not in with_topic and r not in nset and
                          final_status[r] not in ("empty", "model_error")]
            picks = []
            for stratum, pool in (("near-miss", near), ("random: has topic", assigned),
                                  ("random: no topic", unassigned)):
                for rid in rng.sample(pool, min(per, len(pool))):
                    picks.append((sid, rid, stratum))
            conn.executemany("INSERT OR IGNORE INTO audit_item VALUES(?,?,?)", picks)

        # A language-model candidate must have a valid answer for every sampled record; otherwise the edition is
        # held (the last verified edition stays) and the records are listed.
        if getattr(classifier, "needs_answers", False):
            sampled = [rid for src in config.SOURCES for rid in members[src]]
            missing = sorted(r["record_id"] for r in _rows_in(
                conn, "SELECT record_id FROM record_status WHERE status='model_error' AND record_id IN ({ids})",
                sampled))
            checks.append({"name": "Model answered every sampled record", "ok": not missing,
                           "detail": (f"{len(missing)} sampled record{'s have' if len(missing) != 1 else ' has'} no "
                                      f"valid {classifier.version} answer "
                                      f"({getattr(classifier, 'mode', 'cache')}), e.g. {', '.join(missing[:5])}"
                                      if missing else f"every sampled record has a valid {classifier.version} "
                                                      f"answer")})
        # Evidence check: every count links to exactly that many quote IDs, and the composition adds up.
        bad = []
        for c in conn.execute("SELECT source, topic, n, denom FROM snapshot_count WHERE snapshot_id=? AND topic NOT "
                              "LIKE 'status:%'", (sid,)):
            linked = conn.execute(
                "SELECT COUNT(DISTINCT sa.record_id) FROM snapshot_assignment sa JOIN snapshot_member sm "
                "ON sm.snapshot_id=sa.snapshot_id AND sm.record_id=sa.record_id "
                "WHERE sa.snapshot_id=? AND sm.source=? AND sa.topic=?", (sid, c["source"], c["topic"])).fetchone()[0]
            if linked != c["n"]:
                bad.append(f"{c['source']}/{c['topic']}: {c['n']} counted, {linked} linked")
        for src in config.SOURCES:
            parts = conn.execute("SELECT final_status, COUNT(*) FROM snapshot_member WHERE snapshot_id=? AND source=? "
                                 "GROUP BY 1", (sid, src)).fetchall()
            if sum(p[1] for p in parts) != len(members[src]):
                bad.append(f"{src}: composition {sum(p[1] for p in parts)} != sample {len(members[src])}")
        checks.append({"name": "Every count opens to its quotes", "ok": not bad,
                       "detail": "; ".join(bad) or "all counts match their quote lists; composition adds up"})
        status = "published" if all(c["ok"] for c in checks) else "held"
        conn.execute("UPDATE snapshot SET status=?, checks=? WHERE snapshot_id=?", (status, json.dumps(checks), sid))
    return sid


def build_missing(conn, classifier: Classifier, progress=print) -> int:
    """Build edition 1 for every digest week that has no edition yet. Existing editions are never touched."""
    have = {r[0] for r in conn.execute("SELECT DISTINCT week FROM snapshot")}
    weeks = digest_weeks(conn)
    todo = [w for w in weeks if w not in have]
    for w in todo:
        build_snapshot(conn, w, classifier, note="historical replay of the pack")
    if todo:
        progress(f"  built {len(todo)} weekly digests ({todo[0]} .. {todo[-1]}); kept {len(have)} weeks as frozen")
    else:
        progress(f"  all {len(weeks)} weeks already frozen; kept every edition")
    return len(todo)


# ---------------------------------------------------------------- reads for the UI
def latest_edition(conn, week: str, published_only: bool = False):
    q = "SELECT * FROM snapshot WHERE week=?" + (" AND status='published'" if published_only else "")
    return conn.execute(q + " ORDER BY edition DESC LIMIT 1", (week,)).fetchone()


def last_published_before(conn, week: str):
    return conn.execute("SELECT * FROM snapshot WHERE status='published' AND week<=? "
                        "ORDER BY week DESC, edition DESC LIMIT 1", (week,)).fetchone()


def counts(conn, snapshot_id: int) -> dict:
    out = {}
    for r in conn.execute("SELECT * FROM snapshot_count WHERE snapshot_id=?", (snapshot_id,)):
        out[(r["source"], r["topic"])] = dict(r)
    return out


def trend(conn, topic: str, source: str, upto_week: str) -> list:
    """Share per week from the latest published edition of each week, up to and including upto_week."""
    rows = conn.execute(
        "SELECT s.week, c.n, c.denom FROM snapshot s JOIN snapshot_count c ON c.snapshot_id=s.snapshot_id "
        "WHERE c.topic=? AND c.source=? AND s.status='published' AND s.week<=? AND s.edition = "
        "(SELECT MAX(edition) FROM snapshot s2 WHERE s2.week=s.week AND s2.status='published') ORDER BY s.week",
        (topic, source, upto_week)).fetchall()
    return [(r["week"], r["n"], r["denom"]) for r in rows]
