"""TF-IDF candidate: inference parity with the training pipeline, the classifier contract, and rollout/rollback.

The parity fixture is written by `evaluation/train_tfidf.py export` from scikit-learn; these tests need only the
standard library.
"""
import json
import math
import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from nimbus import build, config, digest, web  # noqa: E402
from nimbus import tfidf  # noqa: E402

ARTIFACT = ROOT / "nimbus" / "models" / "tfidf.json"
FIXTURE = ROOT / "tests" / "fixtures" / "tfidf_parity.json"


@unittest.skipUnless(ARTIFACT.exists() and FIXTURE.exists(), "no exported TF-IDF artifact")
class Parity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.clf = tfidf.TfidfClassifier(ARTIFACT)
        cls.fx = json.loads(FIXTURE.read_text(encoding="utf-8"))

    def test_fixture_belongs_to_this_artifact(self):
        self.assertEqual(self.fx["artifact_sha256"], self.clf.artifact_sha256)

    def test_feature_values_match_scikit_learn(self):
        for case in self.fx["cases"]:
            got = self.clf.features(case["text"])
            want = {int(k): v for k, v in case["features"].items()}
            self.assertEqual(set(got), set(want), case["text"][:40])
            for j, v in want.items():
                self.assertAlmostEqual(got[j], v, places=12, msg=case["text"][:40])

    def test_scores_and_decisions_match_scikit_learn(self):
        for case in self.fx["cases"]:
            x = self.clf.features(case["text"])
            for t, z in case["decision"].items():
                mine = self.clf.decision(x, t)
                self.assertAlmostEqual(mine, z, places=9, msg=f"{t}: {case['text'][:40]}")
                p_ref = 1 / (1 + math.exp(-z))
                for src in config.SOURCES:
                    thr = self.clf.thresholds_for(src)[0][t]
                    if abs(p_ref - thr) > 1e-9:      # away from an exact tie the decision must be identical
                        self.assertEqual(self.clf.squash(mine) >= thr, p_ref >= thr, f"{t}: {case['text'][:40]}")

    def test_thresholds_follow_the_evaluated_procedure(self):
        """One threshold per source exactly when both sources have >= 20 positive template groups (as in the
        comparison), and the uncertainty band was sized without any reserved final-sample ID."""
        art = self.clf.artifact
        for t in self.clf.topic_ids:
            m = art["model"][t]
            per_source = all(n >= 20 for n in m["positive_groups"].values())
            self.assertEqual(isinstance(m["threshold"], dict), per_source, t)
        self.assertIn("minus every reserved", art["selection"]["band_sample"])
        if self.clf.uses_source:
            with self.assertRaises(ValueError):
                self.clf.classify("My payment is stuck in processing.")

    def test_contract(self):
        self.assertEqual(self.clf.classify("").status, "empty")
        self.assertEqual(self.clf.classify("   \n").status, "empty")
        for case, src in ((c, s) for c in self.fx["cases"] for s in config.SOURCES):
            r = self.clf.classify(case["text"], source=src)
            self.assertIn(r.status, ("topic", "empty", "near_miss", "vague", "other_issue", "no_issue"))
            self.assertEqual(r.status == "topic", bool(r.evidence))
            for ev in r.evidence:
                self.assertIn(ev.topic, self.clf.topic_ids)
                self.assertGreaterEqual(ev.score, ev.threshold)
                self.assertTrue(ev.rule_id.startswith("model:"))
                self.assertIsNone(ev.start)
                self.assertTrue(all(f["weight"] > 0 for f in ev.features))
            self.assertFalse(set(r.near_miss) & set(r.topics))


class TieAndPreprocessing(unittest.TestCase):
    """Synthetic artifact: exact ties, sublinear TF, char n-grams of short words, number tokens."""

    def artifact(self, threshold):
        art = {"version": "test", "topics": ["payment_stuck", "home_navigation", "cashback_missing", "cashback_rules"],
               "features": {"numnorm": True, "vectorizers": [
                   {"analyzer": "word", "ngram_range": [1, 2], "sublinear_tf": True,
                    "vocabulary": ["stuck", "payment stuck", "xnumx"], "idf": [2.0, 3.0, 1.0]},
                   {"analyzer": "char_wb", "ngram_range": [3, 5], "sublinear_tf": True,
                    "vocabulary": [" a ", " ok "], "idf": [1.5, 1.0]}]},
               "model": {t: {"coef": [0.0] * 5, "intercept": 0.0, "threshold": threshold, "band_low": 0.4}
                         for t in ["payment_stuck", "home_navigation", "cashback_missing", "cashback_rules"]}}
        p = Path(tempfile.mkdtemp()) / "a.json"
        p.write_text(json.dumps(art), encoding="utf-8")
        return tfidf.TfidfClassifier(p)

    def test_source_specific_threshold(self):
        clf = self.artifact({"review": 0.5, "chat": 0.6})   # score exactly 0.5
        self.assertTrue(clf.uses_source)
        self.assertEqual(clf.classify("anything", source="review").topics, clf.topic_ids)
        self.assertEqual(clf.classify("anything", source="chat").status, "near_miss")
        with self.assertRaises(ValueError):
            clf.classify("anything")

    def test_score_equal_to_threshold_is_positive(self):
        clf = self.artifact(0.5)                       # all weights 0 -> score exactly 0.5
        self.assertEqual(clf.classify("anything at all").topics, clf.topic_ids)

    def test_just_below_threshold_is_unresolved(self):
        clf = self.artifact(0.5000001)
        r = clf.classify("anything at all")
        self.assertEqual((r.status, r.near_miss), ("near_miss", clf.topic_ids))

    def test_preprocessing(self):
        clf = self.artifact(0.9)
        x = clf.features("Payment STUCK stuck 12 $3.50")
        w = 1 + math.log(2)                            # "stuck" twice, sublinear
        raw = {0: w * 2.0, 1: 3.0, 2: (1 + math.log(1)) * 1.0}
        norm = math.sqrt(sum(v * v for v in raw.values()))
        self.assertAlmostEqual(x[0], raw[0] / norm, places=12)
        self.assertAlmostEqual(x[2], raw[2] / norm, places=12)   # "$3.50" -> money token, "12" -> number token
        self.assertEqual(tfidf.char_wb_ngrams("a ok", 3, 5), [" a ", " ok", "ok ", " ok "])
        self.assertIn(4, clf.features("ok"))


@unittest.skipUnless(ARTIFACT.exists(), "no exported TF-IDF artifact")
class RolloutAndRollback(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.orig = (config.DB_PATH, config.CLASSIFIER)
        config.DB_PATH = self.tmp / "t.sqlite3"

    def tearDown(self):
        config.DB_PATH, config.CLASSIFIER = self.orig
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_switch_to_model_and_back_keeps_editions_quotes_and_decisions(self):
        config.CLASSIFIER = "rules"
        c = build.ensure_db(log=lambda *_: None)
        w = "2026-08-10"
        snap = digest.latest_edition(c, w, published_only=True)
        quotes_before = {r[0] for r in c.execute("SELECT record_id FROM snapshot_assignment WHERE snapshot_id=?",
                                                 (snap["snapshot_id"],))}
        with c:
            c.execute("INSERT INTO decision(snapshot_id,week,edition,source,topic,decision,reason,lead,created_at) "
                      "VALUES(?,?,?,?,?,?,?,?,?)", (snap["snapshot_id"], w, 1, "review", "payment_stuck",
                                                    "investigate", "test", "lead", "2026-12-08T00:00:00"))
        n_snap = c.execute("SELECT COUNT(*) FROM snapshot").fetchone()[0]
        c.close()

        config.CLASSIFIER = "tfidf"                    # rollout: the candidate classifies the ledger
        c = build.ensure_db(log=lambda *_: None)
        self.assertEqual(c.execute("SELECT COUNT(*) FROM snapshot").fetchone()[0], n_snap)
        self.assertTrue(c.execute("SELECT COUNT(*) FROM assignment WHERE model IS NOT NULL").fetchone()[0])
        clf = tfidf.TfidfClassifier(config.TFIDF_ARTIFACT)
        sid = digest.build_snapshot(c, w, clf, note="model edition")
        row = c.execute("SELECT origin, score, threshold, model, features FROM snapshot_assignment WHERE "
                        "snapshot_id=? LIMIT 1", (sid,)).fetchone()
        self.assertEqual(row["origin"], "model")
        self.assertGreaterEqual(row["score"], row["threshold"])
        self.assertTrue(json.loads(row["features"]))
        app = web.App(db_path=config.DB_PATH)
        pick = c.execute("SELECT sa.topic, sm.source, s.edition FROM snapshot_assignment sa JOIN snapshot_member sm "
                         "ON sm.snapshot_id=sa.snapshot_id AND sm.record_id=sa.record_id JOIN snapshot s ON "
                         "s.snapshot_id=sa.snapshot_id WHERE sa.snapshot_id=? AND sa.origin='model' LIMIT 1",
                         (sid,)).fetchone()
        page = app.topic_page(w, pick["topic"], pick["source"], pick["edition"])
        self.assertIn("not a probability", page)
        self.assertNotIn("matched rule", page)
        c.close()

        config.CLASSIFIER = "rules"                    # rollback
        c = build.ensure_db(log=lambda *_: None)
        self.assertEqual(c.execute("SELECT COUNT(*) FROM snapshot").fetchone()[0], n_snap + 1)
        first = c.execute("SELECT snapshot_id FROM snapshot WHERE week=? AND edition=1", (w,)).fetchone()[0]
        self.assertEqual({r[0] for r in c.execute("SELECT record_id FROM snapshot_assignment WHERE snapshot_id=?",
                                                  (first,))}, quotes_before)
        self.assertEqual(c.execute("SELECT COUNT(*) FROM decision").fetchone()[0], 1)
        self.assertEqual(c.execute("SELECT origin FROM snapshot_assignment WHERE snapshot_id=? LIMIT 1",
                                   (sid,)).fetchone()[0], "model")      # the model edition is kept as it was
        self.assertIsNone(c.execute("SELECT 1 FROM assignment WHERE model IS NOT NULL").fetchone())
        c.close()


if __name__ == "__main__":
    unittest.main()
