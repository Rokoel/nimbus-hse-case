"""Import, digest, publication and web checks on a throwaway database (the real one is untouched)."""
import json
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from nimbus import build, config, db, digest, ingest, web  # noqa: E402
from nimbus.classify import Classifier  # noqa: E402


class Pipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.orig = config.DB_PATH
        config.DB_PATH = cls.tmp / "test.sqlite3"
        cls.conn = build.ensure_db(force=True, log=lambda *_: None)
        cls.clf = Classifier()

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()
        config.DB_PATH = cls.orig
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # ---------------- import
    def test_import_counts_and_quarantine(self):
        b = {r["file"]: r for r in self.conn.execute("SELECT * FROM import_batch")}
        rv = b["store_reviews.csv.gz"]
        self.assertEqual((rv["rows_read"], rv["rows_loaded"], rv["rows_quarantined"], rv["rows_duplicate"]),
                         (39370, 39136, 78, 156))
        self.assertEqual(b["support_chats_sample.csv.gz"]["rows_loaded"], 5437)
        reasons = {r[0] for r in self.conn.execute("SELECT DISTINCT reason FROM quarantine")}
        self.assertEqual(reasons, {"missing timestamp"})

    def test_dotted_dates_repaired_into_the_november_gap(self):
        n = self.conn.execute("SELECT COUNT(*) FROM record WHERE issues LIKE '%DD.MM.YYYY%'").fetchone()[0]
        self.assertEqual(n, 215)
        days = {r[0] for r in self.conn.execute("SELECT DISTINCT day FROM record WHERE issues LIKE '%DD.MM%'")}
        self.assertTrue(all("2024-11-04" <= d <= "2024-11-12" for d in days))

    def test_reimport_is_idempotent(self):
        before = self.conn.execute("SELECT COUNT(*) FROM record").fetchone()[0]
        ingest.store_pack(self.conn, ingest.load_pack())
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM record").fetchone()[0], before)

    def test_web_chats_keep_unknown_version_bucket(self):
        n = self.conn.execute("SELECT COUNT(*) FROM record WHERE channel='web' AND release_id IS NULL").fetchone()[0]
        self.assertEqual(n, self.conn.execute("SELECT COUNT(*) FROM record WHERE channel='web'").fetchone()[0])

    # ---------------- digest
    def test_all_historical_weeks_published_and_counts_link_to_quotes(self):
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM snapshot WHERE status='published'").fetchone()[0], 52)
        bad = self.conn.execute(
            "SELECT c.snapshot_id, c.source, c.topic, c.n, (SELECT COUNT(*) FROM snapshot_assignment sa JOIN "
            "snapshot_member sm ON sm.snapshot_id=sa.snapshot_id AND sm.record_id=sa.record_id WHERE "
            "sa.snapshot_id=c.snapshot_id AND sm.source=c.source AND sa.topic=c.topic) AS linked FROM snapshot_count c "
            "WHERE c.topic NOT LIKE 'status:%' AND c.n != linked").fetchall()
        self.assertEqual(bad, [])

    def test_sample_is_capped_and_deterministic(self):
        w = "2026-03-16"
        a = digest.counts(self.conn, digest.latest_edition(self.conn, w)["snapshot_id"])
        self.assertEqual(a[("review", "home_navigation")]["denom"], config.DIGEST_SAMPLE_PER_SOURCE)
        sid = digest.build_snapshot(self.conn, w, self.clf, note="test rebuild")
        b = digest.counts(self.conn, sid)
        self.assertEqual({k: v["n"] for k, v in a.items()}, {k: v["n"] for k, v in b.items()})

    def test_late_feed_is_held_and_last_verified_is_kept(self):
        w = "2026-08-17"
        sid = digest.build_snapshot(self.conn, w, self.clf, simulate_late_feed="chat")
        snap = self.conn.execute("SELECT * FROM snapshot WHERE snapshot_id=?", (sid,)).fetchone()
        self.assertEqual(snap["status"], "held")
        failed = [c["name"] for c in json.loads(snap["checks"]) if not c["ok"]]
        self.assertIn("Support chats export covers the whole week", failed)
        self.assertEqual(digest.latest_edition(self.conn, w, published_only=True)["edition"], 1)

    def test_correction_enters_revised_edition_and_keeps_automatic_label(self):
        w = "2026-01-19"
        first = digest.latest_edition(self.conn, w, published_only=True)
        rid = "rv7b471a4"   # "payments are painfully slow": partial evidence, sampled and audited this week
        self.assertTrue(self.conn.execute("SELECT 1 FROM snapshot_member WHERE snapshot_id=? AND record_id=?",
                                          (first["snapshot_id"], rid)).fetchone())
        n0 = digest.counts(self.conn, first["snapshot_id"])[("review", "payment_stuck")]["n"]
        with self.conn:
            self.conn.execute("INSERT INTO correction(record_id,topic,action,reason,analyst,created_at) "
                              "VALUES(?,?,?,?,?,?)", (rid, "payment_stuck", "add", "slow payment after R-17", "test", "2026-12-07T00:00:00"))
        sid = digest.build_snapshot(self.conn, w, self.clf, note="revised")
        self.assertEqual(digest.counts(self.conn, sid)[("review", "payment_stuck")]["n"], n0 + 1)
        self.assertIsNone(self.conn.execute("SELECT 1 FROM assignment WHERE record_id=? AND topic='payment_stuck'",
                                            (rid,)).fetchone())
        with self.conn:
            self.conn.execute("DELETE FROM correction")

    # ---------------- web
    def test_web_routes_and_forms(self):
        app = web.App(db_path=config.DB_PATH)
        srv = web.serve("127.0.0.1", 0, app)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        try:
            for path in ["/", "/week/2026-01-19", "/week/2026-01-19/topic/payment_stuck?source=chat",
                         "/trends", "/audit", "/decisions", "/data", "/record/rve891ae0", "/search?q=money+gone"]:
                with urllib.request.urlopen(base + path) as r:
                    self.assertEqual(r.status, 200, path)
                    self.assertNotIn("Something failed", r.read().decode())
            sid = digest.latest_edition(self.conn, "2026-01-19", published_only=True)["snapshot_id"]
            data = urllib.parse.urlencode({"snapshot_id": sid, "topic": "payment_stuck", "source": "review",
                                           "decision": "investigate", "lead": "Payments lead",
                                           "reason": "spike after R-17"}).encode()
            with urllib.request.urlopen(base + "/decide", data=data) as r:
                self.assertEqual(r.status, 200)
            with urllib.request.urlopen(base + "/decisions") as r:
                self.assertIn("spike after R-17", r.read().decode())
            bad = urllib.parse.urlencode({"snapshot_id": sid, "topic": "payment_stuck", "decision": "act",
                                          "lead": "", "reason": ""}).encode()
            with self.assertRaises(urllib.error.HTTPError) as cm:
                urllib.request.urlopen(base + "/decide", data=bad)
            cm.exception.close()                     # the error holds the response body open
            self.assertEqual(cm.exception.code, 400)
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
