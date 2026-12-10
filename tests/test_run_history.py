"""Run-history retention tests."""
import json
from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from run_history import bounded_run_history, compact_run_history

class RunHistoryTests(unittest.TestCase):
    def test_prunes_oldest_to_byte_budget_and_preserves_newest(self):
        prior=[{"date":f"2026-12-{day:02d}","payload":"x"*900} for day in range(1,10)]
        run={"date":"2026-12-10","payload":"new"}
        result=bounded_run_history(prior,run,max_entries=52,max_bytes=3500)
        self.assertLessEqual(len((json.dumps(result,indent=2)+"\n").encode()),3500)
        self.assertEqual(result[-1],run)
        self.assertGreater(result[0]["date"],"2026-12-01")

    def test_replaces_same_date_and_honors_entry_bound(self):
        prior=[{"date":"2026-12-08","value":1},{"date":"2026-12-09","value":1}]
        run={"date":"2026-12-09","value":2}
        self.assertEqual(bounded_run_history(prior,run,max_entries=2,max_bytes=10000),
                         [{"date":"2026-12-08","value":1},run])

    def test_compacts_an_existing_verbose_history(self):
        prior=[{"date":f"2026-12-{day:02d}","payload":"x"*900} for day in range(1,10)]
        result=compact_run_history(prior,max_entries=52,max_bytes=3500)
        self.assertLessEqual(len((json.dumps(result,indent=2)+"\n").encode()),3500)
        self.assertEqual(result[-1],prior[-1])

    def test_rejects_one_oversized_receipt(self):
        with self.assertRaises(ValueError):
            bounded_run_history([],{"date":"2026-12-09","payload":"x"*500},max_bytes=100)

if __name__=="__main__":
    unittest.main()
