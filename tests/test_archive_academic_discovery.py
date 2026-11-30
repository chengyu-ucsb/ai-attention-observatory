import datetime as dt
import gzip
import json
from pathlib import Path
import tempfile
import unittest

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from academic_state import DiscoveryState
from archive_academic_discovery import archive_inactive_windows


class ArchiveAcademicDiscoveryTests(unittest.TestCase):
    def test_old_windows_are_archived_by_week_and_current_state_stays_resumable(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            state_path = root / "data" / "academic-discovery-state.json"
            old = DiscoveryState(state_path, mode="preparation",
                                 window={"from": "2026-11-02", "to": "2026-11-02"})
            old.save()
            current = DiscoveryState(state_path, mode="closeout",
                                     window={"from": "2026-11-23", "to": "2026-11-29"})
            current.save()

            result = archive_inactive_windows(state_path, root / "data" / "academic-discovery-archive",
                                              today=dt.date(2026, 11, 30), keep_weeks=2)

            self.assertEqual(result["archived_windows"], 1)
            state = json.loads(state_path.read_text())
            self.assertNotIn("preparation:2026-11-02:2026-11-02", state["windows"])
            self.assertIn("closeout:2026-11-23:2026-11-29", state["windows"])
            archive = json.loads(gzip.decompress(
                (root / "data" / "academic-discovery-archive" / "2026-11-02.json.gz").read_bytes()))
            self.assertIn("preparation:2026-11-02:2026-11-02", archive["windows"])
            resumed = DiscoveryState(state_path, mode="closeout",
                                     window={"from": "2026-11-23", "to": "2026-11-29"})
            self.assertTrue(resumed.had_window)

    def test_existing_archive_must_match_before_live_window_is_removed(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            state_path = root / "data" / "academic-discovery-state.json"
            state = DiscoveryState(state_path, mode="preparation",
                                   window={"from": "2026-11-02", "to": "2026-11-02"})
            state.save()
            archive_dir = root / "data" / "academic-discovery-archive"
            archive_dir.mkdir(parents=True)
            bad = {"schema_version": 1, "kind": "academic_discovery_window_archive",
                   "week": "2026-11-02", "windows": {"unexpected": {}}}
            (archive_dir / "2026-11-02.json.gz").write_bytes(gzip.compress(json.dumps(bad).encode(), mtime=0))
            with self.assertRaises(ValueError):
                archive_inactive_windows(state_path, archive_dir, today=dt.date(2026, 11, 30), keep_weeks=2)
            self.assertIn("preparation:2026-11-02:2026-11-02", json.loads(state_path.read_text())["windows"])


if __name__ == "__main__":
    unittest.main()
