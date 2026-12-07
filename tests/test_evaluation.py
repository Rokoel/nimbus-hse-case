"""Evaluator provenance: a development run never changes a frozen test's values or metadata."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evaluation"))
import evaluate as ev  # noqa: E402


class Provenance(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.orig = (ev.OUT, ev.RUNS, ev.LOCKS)
        shutil.copytree(ev.RUNS, self.tmp / "runs")
        shutil.copytree(ev.LOCKS, self.tmp / "locks")
        ev.OUT, ev.RUNS, ev.LOCKS = self.tmp, self.tmp / "runs", self.tmp / "locks"

    def tearDown(self):
        ev.OUT, ev.RUNS, ev.LOCKS = self.orig
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_pilot_run_with_changed_rules_leaves_the_frozen_test_untouched(self):
        test_run = ev.designated("test_v1")
        run_file = ev.RUNS / f"{test_run['run_id']}.json"
        before_file = run_file.read_bytes()
        before_section = "\n".join(ev.section("test_v1", test_run))
        self.assertNotEqual(ev.code_hash(), test_run["versions"]["code_and_rules_sha256_16"])   # rules changed
        rec = ev.run("pilot_v1")
        self.assertEqual(rec["kind"], "development")
        ev.compose()
        self.assertEqual(run_file.read_bytes(), before_file)
        self.assertEqual("\n".join(ev.section("test_v1", ev.designated("test_v1"))), before_section)
        self.assertIn(before_section, (self.tmp / "results.md").read_text(encoding="utf-8"))
        self.assertEqual(ev.designated("pilot_v1")["run_id"], rec["run_id"])

    def test_locked_test_refuses_changed_rules(self):
        with self.assertRaises(SystemExit):
            ev.run("test_v1")


if __name__ == "__main__":
    unittest.main()
