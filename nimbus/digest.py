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

STATUSES = ("empty", "no_issue", "vague", "near_miss", "other_issue")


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
    rows = conn.execute("SELECT record_id, text FROM record").fetchall()
    assigns, statuses = [], []
    for r in rows:
        res = classifier.classify(r["text"])
        statuses.append((r["record_id"], res.status, ",".join(res.near_miss) or None))
        for e in res.evidence:
            assigns.append((r["record_id"], e.topic, e.rule_id, e.start, e.end, e.matched, classifier.version))
    with conn:
        conn.execute("DELETE FROM assignment")
        conn.execute("DELETE FROM record_status")
        conn.executemany("INSERT INTO assignment VALUES(?,?,?,?,?,?,?)", assigns)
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
def build_snapshot(conn, week: str, classifier: Classifier, *, simulate_late_feed: str | None = None,
                   note: str | None = None) -> int:
    """Freeze one weekly digest edition in a single transaction, then verify it.

    simulate_late_feed: 'chat' or 'review' drops that feed's records after Tuesday of the week,
    reproducing a late export (used to demonstrate the hold path).
    """
    w0 = dt.date.fromisoformat(week)
    w_end = w0 + dt.timedelta(days=6)
    topics = classifier.topic_ids
    checks = []
    members: dict = {}
    eligible: dict = {}
    for src in config.SOURCES:
        rows = conn.execute("SELECT record_id, day FROM record WHERE source=? AND week=?", (src, week)).fetchall()
        if simulate_late_feed == src:
            cut = (w0 + dt.timedelta(days=1)).isoformat()
            rows = [r for r in rows if r["day"] <= cut]
        eligible[src] = len(rows)
        ordered = sorted(rows, key=lambda r: _order_key(week, src, r["record_id"]))
        members[src] = [r["record_id"] for r in ordered[:config.DIGEST_SAMPLE_PER_SOURCE]]

        prev = [conn.execute("SELECT COUNT(*) FROM record WHERE source=? AND week=?",
                             (src, (w0 - dt.timedelta(days=7 * k)).isoformat())).fetchone()[0]
                for k in range(1, 9)]
        prev = [p for p in prev if p > 0]
        baseline = statistics.median(prev) if prev else None
        ok = eligible[src] > 0 and (baseline is None or eligible[src] >= config.COVERAGE_MIN_RATIO * baseline)
        detail = (f"{eligible[src]} records this week" +
                  (f" vs trailing 8-week median {baseline:.0f}" if baseline else ""))
        checks.append({"name": f"{config.SOURCE_LABEL[src]} feed complete", "ok": ok, "detail": detail})

    last_rel = conn.execute("SELECT MAX(date) FROM release WHERE date<=?", (w_end.isoformat(),)).fetchone()[0]
    rel_ok = bool(last_rel) and (w_end - dt.date.fromisoformat(last_rel)).days <= config.RELEASE_STALE_DAYS
    checks.append({"name": "Release calendar fresh", "ok": rel_ok,
                   "detail": f"latest release before week end: {last_rel}"})

    # Final assignments = automatic rule output, then analyst corrections in order.
    corrections = conn.execute("SELECT record_id, topic, action FROM correction ORDER BY correction_id").fetchall()
    corr: dict = {}
    for c in corrections:
        corr[(c["record_id"], c["topic"])] = c["action"]

    now = dt.datetime.now().isoformat(timespec="seconds")
    cutoff = data_cutoff(conn).isoformat(sep=" ")
    with conn:
        edition = conn.execute("SELECT COALESCE(MAX(edition),0)+1 FROM snapshot WHERE week=?", (week,)).fetchone()[0]
        cur = conn.execute(
            "INSERT INTO snapshot(week,edition,status,created_at,cutoff,taxonomy_version,code_version,data_sha256,"
            "checks,note) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (week, edition, "held", now, cutoff, classifier.version, code_version(),
             db.get_meta(conn, "pack_sha256", ""), "[]", note))
        sid = cur.lastrowid
        for src in config.SOURCES:
            conn.executemany("INSERT INTO snapshot_member VALUES(?,?,?)", [(sid, rid, src) for rid in members[src]])
            ids = members[src]
            auto = {}
            for i in range(0, len(ids), 500):
                chunk = ids[i:i + 500]
                for a in conn.execute(f"SELECT record_id, topic, rule_id FROM assignment WHERE record_id IN "
                                      f"({','.join('?' * len(chunk))})", chunk):
                    auto[(a["record_id"], a["topic"])] = a["rule_id"]
            final = dict(((k, ("rule", v)) for k, v in auto.items()))
            for (rid, topic), action in corr.items():
                if rid not in ids:
                    continue
                if action == "add":
                    final[(rid, topic)] = ("analyst", None)
                else:
                    final.pop((rid, topic), None)
            conn.executemany("INSERT INTO snapshot_assignment VALUES(?,?,?,?,?)",
                             [(sid, rid, topic, origin, rule) for (rid, topic), (origin, rule) in final.items()])
            denom = len(ids)
            days = {r["record_id"]: r["day"] for r in conn.execute(
                f"SELECT record_id, day FROM record WHERE record_id IN ({','.join('?' * len(ids))})", ids)} if ids else {}
            weight = (eligible[src] / denom) if denom else 0
            for topic in topics:
                hit = [rid for (rid, t) in final if t == topic]
                k = len(hit)
                lo, hi = wilson(k, denom)
                est = sum(weight * config.inverse_rate(src, dt.date.fromisoformat(days[r])) for r in hit)
                conn.execute("INSERT INTO snapshot_count VALUES(?,?,?,?,?,?,?,?,?)",
                             (sid, src, topic, k, denom, eligible[src], lo, hi, est))
            # status composition of the sample (records without a final topic keep their automatic status)
            with_topic = {rid for (rid, _t) in final}
            comp = {s: 0 for s in STATUSES}
            if ids:
                for r in conn.execute(f"SELECT record_id, status FROM record_status WHERE record_id IN "
                                      f"({','.join('?' * len(ids))})", ids):
                    if r["record_id"] not in with_topic and r["status"] in comp:
                        comp[r["status"]] += 1
            for s, k in comp.items():
                conn.execute("INSERT INTO snapshot_count VALUES(?,?,?,?,?,?,?,?,?)",
                             (sid, src, "status:" + s, k, denom, eligible[src], None, None, None))
            # analyst audit sample: near-misses, random assigned, random unassigned (fixed seed)
            rng = random.Random(f"audit|{week}|{src}")
            per = config.AUDIT_BUDGET_PER_WEEK // (2 * 3)
            statuses = {r["record_id"]: r["status"] for r in conn.execute(
                f"SELECT record_id, status FROM record_status WHERE record_id IN ({','.join('?' * len(ids))})",
                ids)} if ids else {}
            near = [r for r in ids if statuses.get(r) == "near_miss"]
            assigned = sorted(with_topic)
            unassigned = [r for r in ids if r not in with_topic and statuses.get(r) not in ("empty", "near_miss")]
            picks = []
            for stratum, pool in (("near-miss", near), ("random: has topic", assigned),
                                  ("random: no topic", unassigned)):
                for rid in rng.sample(pool, min(per, len(pool))):
                    picks.append((sid, rid, stratum))
            conn.executemany("INSERT OR IGNORE INTO audit_item VALUES(?,?,?)", picks)

        # Evidence check: every published count must link to exactly that many quote IDs.
        bad = []
        for c in conn.execute("SELECT source, topic, n FROM snapshot_count WHERE snapshot_id=? AND topic NOT LIKE "
                              "'status:%'", (sid,)):
            linked = conn.execute(
                "SELECT COUNT(DISTINCT sa.record_id) FROM snapshot_assignment sa JOIN snapshot_member sm "
                "ON sm.snapshot_id=sa.snapshot_id AND sm.record_id=sa.record_id "
                "WHERE sa.snapshot_id=? AND sm.source=? AND sa.topic=?", (sid, c["source"], c["topic"])).fetchone()[0]
            if linked != c["n"]:
                bad.append(f"{c['source']}/{c['topic']}: {c['n']} counted, {linked} linked")
        checks.append({"name": "Every count opens to its quotes", "ok": not bad,
                       "detail": "; ".join(bad) or "all counts match their quote lists"})
        status = "published" if all(c["ok"] for c in checks) else "held"
        conn.execute("UPDATE snapshot SET status=?, checks=? WHERE snapshot_id=?", (status, json.dumps(checks), sid))
    return sid


def build_all(conn, classifier: Classifier, progress=print) -> None:
    with conn:
        for t in ("snapshot", "snapshot_member", "snapshot_assignment", "snapshot_count", "audit_item"):
            conn.execute(f"DELETE FROM {t}")
    weeks = digest_weeks(conn)
    for w in weeks:
        build_snapshot(conn, w, classifier, note="historical replay of the pack")
    progress(f"  built {len(weeks)} weekly digests ({weeks[0]} .. {weeks[-1]})")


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
