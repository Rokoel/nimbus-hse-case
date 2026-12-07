"""Regression tests for the acceptance audit (PROTOTYPE_AUDIT.md): history, publication, composition, links."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from nimbus import build, charts, config, digest, web  # noqa: E402
from nimbus.classify import Classifier  # noqa: E402

CLF = Classifier()


class TempDB(unittest.TestCase):
    """Each test class gets its own freshly built database in a temp folder."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.orig = config.DB_PATH
        config.DB_PATH = cls.tmp / "nimbus.sqlite3"
        cls.conn = build.ensure_db(force=True, log=lambda *_: None)

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()
        config.DB_PATH = cls.orig
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def app(self):
        return web.App(db_path=config.DB_PATH)

    def correct(self, rid, topic, action):
        with self.conn:
            self.conn.execute("INSERT INTO correction(record_id,topic,action,reason,analyst,created_at) "
                              "VALUES(?,?,?,?,?,?)", (rid, topic, action, "test", "test", "2026-12-07T00:00:00"))


def capture(conn) -> dict:
    """Everything a lead or auditor could have seen: editions, their quotes and spans, decisions."""
    return {
        "snapshots": [tuple(r) for r in conn.execute(
            "SELECT snapshot_id, week, edition, status, checks FROM snapshot ORDER BY snapshot_id")],
        "members": [tuple(r) for r in conn.execute(
            "SELECT snapshot_id, record_id, final_status, record_json FROM snapshot_member ORDER BY 1, 2")],
        "assignments": [tuple(r) for r in conn.execute(
            "SELECT * FROM snapshot_assignment ORDER BY 1, 2, 3")],
        "counts": [tuple(r) for r in conn.execute("SELECT * FROM snapshot_count ORDER BY 1, 2, 3")],
        "decisions": [tuple(r) for r in conn.execute("SELECT * FROM decision ORDER BY decision_id")],
        "corrections": [tuple(r) for r in conn.execute("SELECT * FROM correction ORDER BY correction_id")],
    }


class RebuildKeepsHistory(TempDB):
    def test_rebuild_twice_keeps_editions_quotes_and_decision_links(self):
        self.correct("rv7b471a4", "payment_stuck", "add")
        sid2 = digest.build_snapshot(self.conn, "2026-01-19", CLF, note="revised")
        sid1 = digest.latest_edition(self.conn, "2026-01-12", published_only=True)["snapshot_id"]
        app = self.app()
        for sid, src in ((sid1, "review"), (sid2, "review")):
            app.decide({"snapshot_id": str(sid), "topic": "payment_stuck", "source": src,
                        "decision": "investigate", "lead": "Payments lead", "reason": f"check {sid}"})
        before = capture(self.conn)
        self.conn.close()
        for _ in range(2):
            build.ensure_db(force=True, log=lambda *_: None).close()
        type(self).conn = conn = build.ensure_db(log=lambda *_: None)
        self.assertEqual(capture(conn), before)
        for d in conn.execute("SELECT * FROM decision"):
            page = self.app().topic_page(d["week"], d["topic"], d["source"], d["edition"])
            self.assertNotIn("No snapshot", page)
            self.assertIn(f"edition {d['edition']}", page)
        ed2 = self.app().topic_page("2026-01-19", "payment_stuck", "review", 2)
        self.assertIn("rv7b471a4", ed2)
        self.assertNotIn("rv7b471a4", self.app().topic_page("2026-01-19", "payment_stuck", "review", 1))

    def test_interrupted_rebuild_leaves_the_live_database_readable(self):
        before = capture(self.conn)
        self.conn.close()
        real = digest.classify_all

        def boom(*a, **k):
            raise RuntimeError("power cut during the rebuild")
        digest.classify_all = boom
        try:
            with self.assertRaises(RuntimeError):
                build.ensure_db(force=True, log=lambda *_: None)
        finally:
            digest.classify_all = real
        type(self).conn = conn = build.ensure_db(log=lambda *_: None)   # live file untouched: reused as is
        self.assertEqual(capture(conn), before)
        self.assertIn("Weekly digest", self.app().digest_page("2026-01-19"))
        conn.close()
        type(self).conn = build.ensure_db(force=True, log=lambda *_: None)   # a later rebuild clears the leftover
        self.assertFalse((config.DB_PATH.parent / (config.DB_PATH.name + ".staging")).exists())


class Publication(TempDB):
    def failed(self, sid):
        snap = self.conn.execute("SELECT * FROM snapshot WHERE snapshot_id=?", (sid,)).fetchone()
        return snap["status"], {c["name"]: c["ok"] for c in json.loads(snap["checks"])}

    def test_partial_first_week_is_held_without_a_baseline(self):
        status, checks = self.failed(digest.build_snapshot(self.conn, "2025-09-01", CLF, simulate_late_feed="chat"))
        self.assertEqual(status, "held")
        self.assertFalse(checks["Support chats export covers the whole week"])

    def test_high_volume_partial_weeks_are_held_even_when_volume_looks_normal(self):
        volume_fooled = 0
        for week in ("2026-01-05", "2026-01-12", "2026-01-19", "2026-01-26"):
            status, checks = self.failed(digest.build_snapshot(self.conn, week, CLF, simulate_late_feed="review"))
            self.assertEqual(status, "held", week)
            self.assertFalse(checks["Store reviews export covers the whole week"], week)
            volume_fooled += checks["Store reviews volume within normal range"]
        self.assertGreater(volume_fooled, 0, "the volume proxy alone would have published a partial week")

    def test_complete_low_volume_week_is_published(self):
        snap = digest.latest_edition(self.conn, "2025-09-08")
        checks = {c["name"]: c for c in json.loads(snap["checks"])}
        self.assertEqual(snap["status"], "published")
        self.assertTrue(checks["Support chats export covers the whole week"]["ok"])
        self.assertIn("median", checks["Support chats volume within normal range"]["detail"])

    def test_replay_after_the_late_export_arrives(self):
        held = digest.build_snapshot(self.conn, "2026-08-17", CLF, simulate_late_feed="chat")
        page = self.app().digest_page("2026-08-17")
        self.assertIn("is held, not published", page)
        self.assertNotIn("notified", page)                 # no claim of a notification that was never sent
        self.assertIn("Action for Product Ops", page)
        replay = digest.build_snapshot(self.conn, "2026-08-17", CLF, note="replayed export")
        self.assertGreater(replay, held)
        self.assertEqual(self.failed(replay)[0], "published")
        self.assertNotIn("is held", self.app().digest_page("2026-08-17"))

    def test_held_week_without_a_verified_edition_shows_no_numbers(self):
        with self.conn:
            for t in ("snapshot_count", "snapshot_assignment", "snapshot_member", "audit_item"):
                self.conn.execute(f"DELETE FROM {t} WHERE snapshot_id IN (SELECT snapshot_id FROM snapshot "
                                  f"WHERE week='2025-09-01')")
            self.conn.execute("DELETE FROM snapshot WHERE week='2025-09-01'")
        digest.build_snapshot(self.conn, "2025-09-01", CLF, simulate_late_feed="chat")
        page = self.app().digest_page("2025-09-01")
        self.assertIn("No earlier verified edition exists", page)
        self.assertNotIn('class="digest"', page)
        self.assertNotIn(" pp<", page)


class CompositionAndEditions(TempDB):
    WEEK = "2026-03-16"

    def test_every_sampled_record_is_counted_once_after_add_remove_and_reversal(self):
        ed1 = digest.latest_edition(self.conn, self.WEEK, published_only=True)["snapshot_id"]
        m = {r["record_id"]: r for r in self.conn.execute(
            "SELECT * FROM snapshot_member WHERE snapshot_id=? AND source='review'", (ed1,))}
        topical = [r for r in m if m[r]["status"] == "topic"]
        plain = [r for r in m if m[r]["status"] == "no_issue"]
        only_one = next(r for r in topical if self.conn.execute(
            "SELECT COUNT(*) FROM assignment WHERE record_id=?", (r,)).fetchone()[0] == 1)
        topic = self.conn.execute("SELECT topic FROM assignment WHERE record_id=?", (only_one,)).fetchone()[0]
        self.correct(only_one, topic, "remove")                  # last topic removed
        self.correct(plain[0], "home_navigation", "add")         # topic added
        self.correct(plain[1], "cashback_rules", "add")          # reversal: add then remove
        self.correct(plain[1], "cashback_rules", "remove")
        sid = digest.build_snapshot(self.conn, self.WEEK, CLF, note="corrections")
        self.assertEqual(self.conn.execute("SELECT status FROM snapshot WHERE snapshot_id=?", (sid,)).fetchone()[0],
                         "published")
        for src in config.SOURCES:
            denom = digest.counts(self.conn, sid)[(src, "payment_stuck")]["denom"]
            cnt = digest.counts(self.conn, sid)
            residual = sum(cnt[(src, "status:" + s)]["n"] for s in digest.STATUSES)
            with_topic = self.conn.execute("SELECT COUNT(DISTINCT sa.record_id) FROM snapshot_assignment sa JOIN "
                                           "snapshot_member sm USING(snapshot_id, record_id) WHERE sa.snapshot_id=? "
                                           "AND sm.source=?", (sid, src)).fetchone()[0]
            self.assertEqual(with_topic + residual, denom, src)
        fs = {r[0]: r[1] for r in self.conn.execute(
            "SELECT record_id, final_status FROM snapshot_member WHERE snapshot_id=?", (sid,))}
        self.assertEqual(fs[only_one], "analyst_cleared")
        self.assertEqual(fs[plain[0]], "topic")
        self.assertEqual(fs[plain[1]], "no_issue")
        page = self.app().digest_page(self.WEEK)
        self.assertIn("topic removed by an analyst 1", page)
        with self.conn:
            self.conn.execute("DELETE FROM correction")

    def test_record_page_links_open_the_exact_edition(self):
        self.correct("rv7b471a4", "payment_stuck", "add")
        digest.build_snapshot(self.conn, "2026-01-19", CLF, note="revised")
        rec = self.app().record_page("rv7b471a4")
        self.assertIn('href="/week/2026-01-19?edition=1"', rec)
        self.assertIn('href="/week/2026-01-19?edition=2"', rec)
        ed1 = self.app().digest_page("2026-01-19", 1)
        ed2 = self.app().digest_page("2026-01-19", 2)
        self.assertIn("28 of 400", ed1)
        self.assertIn("You are viewing edition 1", ed1)
        self.assertIn("29 of 400", ed2)
        with self.conn:
            self.conn.execute("DELETE FROM correction")


class Units(unittest.TestCase):
    def test_supported_topic_does_not_hide_partial_evidence_for_another(self):
        r = CLF.classify("The cashback for my groceries was not credited. Also the payment to AquaNet failed "
                         "with an error.")
        self.assertEqual((r.status, r.topics, r.near_miss), ("topic", ["cashback_missing"], ["payment_stuck"]))

    def test_charts_handle_empty_zero_full_and_multi_week_series(self):
        cases = {"empty": [], "zero": [("2026-01-05", 0, 10), ("2026-01-12", 0, 12)],
                 "one of one": [("2026-01-05", 1, 1)],
                 "multi": [("2026-01-05", 1, 1), ("2026-01-12", 3, 400), ("2026-01-19", 0, 0)]}
        for name, pts in cases.items():
            svg = charts.line_chart([("review", "Store reviews", pts), ("chat", "Support chats", [])], [], name)
            self.assertTrue(svg.startswith("<"), name)
            self.assertIsInstance(charts.sparkline(pts, "chat"), str)
        self.assertIn("100%", charts.line_chart([("review", "R", [("2026-01-05", 1, 1)])], [], "full"))

    def test_fingerprint_covers_every_input_that_changes_derived_data(self):
        for name in ("classify.py", "ingest.py", "digest.py", "config.py", "taxonomy.json", "real_words.txt"):
            self.assertIn(name, build.DERIVED_INPUTS)
        tmp = Path(tempfile.mkdtemp())
        try:
            shutil.copytree(build.PKG, tmp / "nimbus")
            orig_pkg, base = build.PKG, build.fingerprint()
            build.PKG = tmp / "nimbus"
            self.assertEqual(build.fingerprint(), base)
            for name in ("classify.py", "real_words.txt", "ingest.py"):
                f = tmp / "nimbus" / name
                original = f.read_bytes()
                f.write_bytes(original + b"\n")
                self.assertNotEqual(build.fingerprint(), base, name)
                f.write_bytes(original)
        finally:
            build.PKG = orig_pkg
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
