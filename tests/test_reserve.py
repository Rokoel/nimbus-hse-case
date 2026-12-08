"""The reserved final sample stays isolated (CODEBOOK_V1_2_DECISION_RU.md, step 2): its manifest and template
flags match the lock, and no reserved ID appears in any label file, the development base or the band sample."""
import csv
import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evaluation"))
import dev_base  # noqa: E402

LOCK = ROOT / "evaluation" / "results" / "locks" / "final_reserve.lock"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


class ReserveIsolation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lock = json.loads(LOCK.read_text(encoding="utf-8"))
        cls.reserve = dev_base.reserved_ids()

    def test_manifest_and_template_flags_match_the_lock(self):
        for part in ("manifest", "novelty"):
            self.assertEqual(sha(ROOT / self.lock[part]["file"]), self.lock[part]["sha256"], part)
        novelty = json.loads((ROOT / self.lock["novelty"]["file"]).read_text(encoding="utf-8"))["novelty"]
        self.assertEqual(set(novelty), self.reserve)
        self.assertTrue(set(novelty.values()) <= {"new", "close-seen", "exact-seen", "empty"})

    def test_no_label_file_holds_a_reserved_id(self):
        for p in sorted((ROOT / "evaluation" / "data" / "labels").glob("*.csv")):
            with open(p, newline="", encoding="utf-8-sig") as f:
                ids = {r.get("record_id") for r in csv.DictReader(f)}
            self.assertFalse(ids & self.reserve, p.name)

    def test_development_base_and_band_sample_exclude_the_reserve(self):
        base = dev_base.check()
        self.assertFalse({i["id"] for i in base["items"]} & self.reserve)
        self.assertFalse({r["record_id"] for r in dev_base.weekly_samples()} & self.reserve)


if __name__ == "__main__":
    unittest.main()
