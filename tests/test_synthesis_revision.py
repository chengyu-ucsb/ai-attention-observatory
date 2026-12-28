"""A reviewed synthesis revision stays reproducible without changing edition identity."""
import contextlib
import copy
import hashlib
import io
import json
import pathlib
import sys
import unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_issue as issues
import build_newsletter


class SynthesisRevisionTests(unittest.TestCase):
    def audits(self):
        paths = sorted((ROOT / "data" / "edition-audits").glob("*-synthesis.json"))
        self.assertTrue(paths, "The synthesis revision needs its saved source review.")
        return [(path, json.loads(path.read_text(encoding="utf-8"))) for path in paths]

    def original(self, audit):
        relative = pathlib.PurePosixPath(audit["original_snapshot"])
        self.assertFalse(relative.is_absolute())
        self.assertNotIn("..", relative.parts)
        self.assertEqual(relative.parts[:2], ("data", "edition-revisions"))
        raw = (ROOT / relative).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), audit["original_sha256"])
        original = json.loads(raw)
        self.assertEqual(original["edition_date"], audit["edition_date"])
        return original

    def test_original_snapshots_remain_unchanged(self):
        for path, audit in self.audits():
            with self.subTest(audit=path.name):
                self.assertEqual(audit["kind"], "synthesis_revision")
                self.original(audit)

    def test_latest_synthesis_rebuilds_through_existing_source_checks(self):
        published = [
            json.loads(path.read_text(encoding="utf-8"))
            for path in sorted((ROOT / "data" / "approved-issues").glob("????-??-??.json"))
        ]
        latest = next(issue for issue in reversed(published) if issue.get("status") == "published")
        selected = [audit for _, audit in self.audits()
                    if audit["edition_date"] == latest["edition_date"]]
        if not selected:
            self.skipTest("The latest edition is not a recorded synthesis revision.")
        self.assertEqual(len(selected), 1)
        audit = selected[0]
        original = self.original(audit)
        self.assertEqual([s["id"] for s in latest["sources"]],
                         [s["id"] for s in original["sources"]])
        for key in ("number", "edition_date", "publication_window",
                    "published_at", "first_published_date", "feed_id", "feed_published_at"):
            self.assertEqual(latest.get(key), original.get(key), key)
        self.assertEqual(build_newsletter.feed_identity(latest),
                         build_newsletter.feed_identity(original))
        drafts = json.loads((ROOT / "data" / "issue-editorial.json").read_text(encoding="utf-8"))
        self.assertEqual(issues.correction_digest(drafts[latest["edition_date"]]),
                         audit["revised_editorial_sha256"])

        captured = {}
        permitted = {issues.DATA / "public-issue.json",
                     issues.DATA / "public-featured-issue.json"}

        def capture(path, text, *args, **kwargs):
            self.assertIn(path, permitted, "Unexpected mutation in the correction check")
            captured[path.name] = json.loads(text)
            return len(text)

        # Capture output only; the real source-date, receipt and citation
        # validators still execute against the authoritative repository.
        with patch.object(pathlib.Path, "write_text", capture), \
             patch.object(issues, "write_work_queue", return_value={}), \
             contextlib.redirect_stdout(io.StringIO()):
            rebuilt = issues.build(latest["edition_date"], use_published_sources=True)
        expected = copy.deepcopy(latest)
        rebuilt = copy.deepcopy(rebuilt)
        expected.pop("updated_at", None)
        rebuilt.pop("updated_at", None)
        self.assertEqual(rebuilt, expected)
        self.assertEqual(captured["public-issue.json"]["edition_date"], latest["edition_date"])


if __name__ == "__main__":
    unittest.main()
