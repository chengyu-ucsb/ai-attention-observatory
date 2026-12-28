"""The bounded visual worker consumes current decisions without promoting them."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from visual_work_queue import build_work_queue, edition_priority_ids, record_deferral, write_work_queue


def review(status="needs_review", *, published=True, date="2026-11-23",
           reason="source_table_or_figure", hint=None):
    visual = {"status": status, "reason": reason,
              "source_url": "https://example.org/article", "locators": ["Table 2"],
              "source_fingerprint": "a" * 64}
    if hint:
        visual["format"] = hint
    return {"title": "A source-specific question", "source_date": date,
            "published": published, "visual": visual}


class VisualWorkQueueTests(unittest.TestCase):
    def test_weekly_priority_and_stale_rechecks_respect_the_batch_bound(self):
        articles = {
            "doi:archive-new": review(date="2026-11-25"),
            "doi:archive-stale": review(date="2026-11-01", reason="recheck_registered_adaptation"),
            "doi:week-new": review(date="2026-11-29"),
            "doi:week-stale": review(date="2026-11-26", reason="recheck_registered_adaptation"),
            "doi:already-ready": review(status="ready"),
        }
        packet = build_work_queue({"articles": articles}, weekly_ids={"doi:week-new", "doi:week-stale"}, limit=3)
        self.assertEqual([item["id"] for item in packet["next"]],
                         ["doi:week-stale", "doi:week-new", "doi:archive-stale"])
        self.assertEqual(packet["pending_total"], 4)
        self.assertEqual(packet["remaining_after_batch"], 1)
        self.assertEqual(packet["counts"]["published"]["ready"], 1)

    def test_held_and_registry_only_records_cannot_enter_public_work(self):
        report = {"articles": {"doi:held": review(published=False), "doi:live": review(),
                               "doi:prose": review(status="text_only")}}
        registry = {"visuals": [{"doi": "held", "kind": "reviewed_comparison"},
                                {"doi": "not-in-current-register", "kind": "reviewed_comparison"}]}
        packet = build_work_queue(report, registry, weekly_ids={"doi:held"})
        self.assertEqual([item["id"] for item in packet["next"]], ["doi:live"])
        self.assertEqual([item["id"] for item in packet["held"]["next"]], ["doi:held"])
        self.assertEqual(packet["statuses"]["doi:held"], {"status": "needs_review", "published": False})
        self.assertEqual(packet["counts"]["all"]["text_only"], 1)
        self.assertNotIn("doi:not-in-current-register", packet["statuses"])

    def test_suggestions_do_not_assign_a_factual_visual_or_include_unseen_values(self):
        report = {"articles": {"doi:unknown": review(), "doi:concept": review(hint="process_or_concept"),
                               "url:https://example.org/report": review(hint="side_by_side")}}
        packet = build_work_queue(report)
        rows = {row["id"]: row for row in packet["next"]}
        self.assertEqual(rows["doi:concept"]["suggested_formats"], ["proposed_process", "proposed_model"])
        self.assertEqual(rows["url:https://example.org/report"]["suggested_formats"][0], "comparison_cards")
        for row in rows.values():
            self.assertTrue(row["format_requires_source_review"])
            self.assertEqual(row["status"], "needs_review")
            self.assertNotIn("values", row)
            self.assertNotIn("rows", row)
        self.assertEqual(rows["doi:unknown"]["locators"], ["Table 2"])

    def test_rebuild_is_deterministic_and_changed_or_removed_evidence_updates_work(self):
        report = {"articles": {"doi:b": review(), "doi:a": review()}}
        original = deepcopy(report)
        before = build_work_queue(report)
        report["articles"] = dict(reversed(list(report["articles"].items())))
        self.assertEqual(before, build_work_queue(report))
        self.assertEqual(report, original)
        report["articles"]["doi:a"]["visual"]["source_fingerprint"] = "b" * 64
        changed = build_work_queue(report)
        self.assertNotEqual(before["input_sha256"], changed["input_sha256"])
        del report["articles"]["doi:b"]
        self.assertNotIn("doi:b", build_work_queue(report)["statuses"])

    def test_duplicate_old_visuals_cannot_select_an_ambiguous_previous_layout(self):
        report = {"articles": {"doi:10.1234/example": review(reason="recheck_registered_adaptation")}}
        registry = {"visuals": [{"doi": "10.1234/example", "kind": "reviewed_model"},
                                {"doi": "10.1234/example", "kind": "reviewed_comparison"}]}
        packet = build_work_queue(report, registry)
        self.assertEqual(packet["next"][0]["suggested_formats"], ["comparison_table", "comparison_cards"])

    def test_changed_grouped_comparison_keeps_a_supported_recheck_suggestion(self):
        report = {"articles": {"doi:10.1234/example": review(reason="recheck_registered_adaptation")}}
        registry = {"visuals": [{"doi": "10.1234/example", "kind": "reviewed_comparison",
                                 "chart": {"kind": "grouped_bar"}}]}
        packet = build_work_queue(report, registry)
        self.assertEqual(packet["next"][0]["suggested_formats"], ["grouped_bar_chart", "comparison_table"])
        self.assertIn("grouped_bar_chart", packet["supported_formats"])
        self.assertEqual(packet["next"][0]["status"], "needs_review")

    def test_invalid_status_and_unbounded_batch_fail_instead_of_becoming_ready(self):
        for limit in (0, 13, -1, True, 1.5):
            with self.assertRaises(ValueError):
                build_work_queue({"articles": {}}, limit=limit)
        with self.assertRaises(ValueError):
            build_work_queue({"articles": {"doi:bad": review(status="approved-by-queue")}})

    def test_written_queue_uses_same_week_and_does_not_rewrite_source_decisions(self):
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory)
            report = {"articles": {"doi:10.1234/old": review(), "doi:10.1234/new": review()}}
            report_path = data / "reading-review.json"
            report_path.write_text(json.dumps(report))
            (data / "public-weekly.json").write_text(json.dumps({"items": [{"doi": "10.1234/new"}]}))
            before = report_path.read_bytes()
            packet = write_work_queue(data, limit=1)
            self.assertEqual(packet["next"][0]["id"], "doi:10.1234/new")
            self.assertEqual(report_path.read_bytes(), before)
            queue_path = data / "visual-work-queue.json"
            written = queue_path.read_bytes()
            modified = queue_path.stat().st_mtime_ns
            self.assertEqual(write_work_queue(data, limit=1), packet)
            self.assertEqual(queue_path.read_bytes(), written)
            self.assertEqual(queue_path.stat().st_mtime_ns, modified)


    def test_featured_citations_outrank_newer_discovery_without_admitting_held_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory)
            report = {"articles": {
                "doi:10.1234/featured": review(date="2026-12-22"),
                "doi:10.1234/newer": review(date="2026-12-27"),
                "doi:10.1234/uncited": review(date="2026-12-27"),
                "doi:10.1234/held": review(published=False),
            }}
            (data / "reading-review.json").write_text(json.dumps(report))
            original_report = (data / "reading-review.json").read_bytes()
            (data / "public-weekly.json").write_text(json.dumps({"items": [{"doi": "10.1234/newer"}]}))
            (data / "public-featured-issue.json").write_text(json.dumps({
                "status": "published", "edition_format": "full",
                "sources": [{"id": value} for value in
                            ("10.1234/featured", "10.1234/held", "10.1234/uncited")],
                "signals": [{"source_ids": ["10.1234/featured", "10.1234/held", "10.1234/unlisted"]}],
            }))
            # build_public supplies an explicit, freshly built rolling set.
            packet = write_work_queue(data, weekly_ids={"doi:10.1234/newer"}, limit=1)
            self.assertEqual([row["id"] for row in packet["next"]], ["doi:10.1234/featured"])
            self.assertEqual([row["id"] for row in packet["held"]["next"]], ["doi:10.1234/held"])
            self.assertFalse(packet["statuses"]["doi:10.1234/held"]["published"])
            self.assertNotIn("doi:10.1234/unlisted", packet["statuses"])
            self.assertEqual((data / "reading-review.json").read_bytes(), original_report)
            # The CLI read path uses the same priority, without creating a decision.
            from visual_work_queue import main
            output = StringIO()
            with redirect_stdout(output):
                main(["--data-dir", str(data), "--limit", "1"])
            self.assertEqual(json.loads(output.getvalue())["next"][0]["id"], "doi:10.1234/featured")

    def test_draft_coverage_or_uncited_featured_payload_uses_rolling_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory)
            (data / "public-weekly.json").write_text(json.dumps({"items": [{"doi": "10.1234/rolling"}]}))
            for status, format_name, citations in (
                    ("awaiting_publication", "full", ["10.1234/featured"]),
                    ("published", "coverage", ["10.1234/featured"]),
                    ("published", "full", ["10.1234/not-in-shelf"]),
            ):
                with self.subTest(status=status, format=format_name, citations=citations):
                    (data / "public-featured-issue.json").write_text(json.dumps({
                        "status": status, "edition_format": format_name,
                        "sources": [{"id": "10.1234/featured"}],
                        "signals": [{"source_ids": citations}],
                    }))
                    self.assertEqual(edition_priority_ids(data), {"doi:10.1234/rolling"})
                    self.assertEqual(edition_priority_ids(data, {"doi:10.1234/fresh"}),
                                     {"doi:10.1234/fresh"})

    def test_featured_priority_keeps_current_source_deferrals(self):
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory)
            (data / "reading-review.json").write_text(json.dumps({"articles": {
                "doi:10.1234/featured": review(), "doi:10.1234/next": review(),
            }}))
            (data / "public-featured-issue.json").write_text(json.dumps({
                "status": "published", "edition_format": "compact",
                "sources": [{"id": "10.1234/featured"}],
                "signals": [{"citations": [{"source_id": "10.1234/featured"}]}],
            }))
            record_deferral(data, "doi:10.1234/featured", "The original table is temporarily unavailable.",
                            as_of="2026-12-28T12:00:00Z")
            packet = write_work_queue(data, as_of="2026-12-28T13:00:00Z")
            self.assertEqual([row["id"] for row in packet["next"]], ["doi:10.1234/next"])
            self.assertEqual(packet["pending_total"], 2)
            self.assertEqual(packet["deferred"][0]["id"], "doi:10.1234/featured")
            self.assertEqual(packet["statuses"]["doi:10.1234/featured"],
                             {"status": "needs_review", "published": True})

    def test_unavailable_first_candidates_do_not_starve_later_work(self):
        report = {"articles": {f"doi:{i}": review() for i in range(6)}}
        state = {"version": 1, "holds": {f"doi:{i}": {
            "source_fingerprint": "a" * 64, "reason": "The source table is unavailable.",
            "retry_after": "2026-12-03T12:00:00Z"} for i in range(4)}}
        packet = build_work_queue(report, state=state, as_of="2026-11-30T12:00:00Z")
        self.assertEqual([row["id"] for row in packet["next"]], ["doi:4", "doi:5"])
        self.assertEqual(packet["pending_total"], 6)
        self.assertEqual(packet["available_total"], 2)
        self.assertEqual(packet["counts"]["published"]["deferred"], 4)
        self.assertTrue(all(row["status"] == "needs_review" for row in packet["statuses"].values()))
        # Clock advancement alone does not churn a queue within the same hold.
        self.assertEqual(packet, build_work_queue(report, state=state, as_of="2026-12-01T12:00:00Z"))

    def test_corrected_source_reopens_before_cooldown_and_expired_holds_retry(self):
        report = {"articles": {"doi:a": review(), "doi:held": review(published=False)}}
        state = {"version": 1, "holds": {identity: {
            "source_fingerprint": "a" * 64, "reason": "A source image has not loaded.",
            "retry_after": "2026-12-03T12:00:00Z"} for identity in report["articles"]}}
        report["articles"]["doi:a"]["visual"]["source_fingerprint"] = "b" * 64
        current = build_work_queue(report, state=state, as_of="2026-11-30T12:00:00Z")
        self.assertEqual([row["id"] for row in current["next"]], ["doi:a"])
        self.assertEqual(current["held"]["next"], [])
        retried = build_work_queue(report, state=state, as_of="2026-12-03T12:00:00Z")
        self.assertEqual([row["id"] for row in retried["held"]["next"]], ["doi:held"])
        self.assertEqual(retried["deferred"], [])
        del report["articles"]["doi:held"]
        self.assertNotIn("doi:held", build_work_queue(report, state=state)["statuses"])

    def test_deferral_is_bounded_source_bound_and_keeps_publication_status(self):
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory)
            report = {"articles": {"doi:a": review(), "doi:ready": review(status="ready")}}
            (data / "reading-review.json").write_text(json.dumps(report))
            before = (data / "reading-review.json").read_bytes()
            state = record_deferral(data, "doi:a", "The complete source table could not be read.",
                                    as_of="2026-11-30T12:00:00Z")
            self.assertEqual(state["holds"]["doi:a"]["retry_after"], "2026-12-03T12:00:00Z")
            packet = write_work_queue(data, as_of="2026-11-30T12:00:00Z")
            self.assertEqual(packet["next"], [])
            self.assertEqual(packet["statuses"]["doi:a"], {"status": "needs_review", "published": True})
            self.assertEqual((data / "reading-review.json").read_bytes(), before)
            for identity, retry in (("doi:ready", None), ("doi:unknown", None),
                                    ("doi:a", "2026-11-30T11:59:59Z"),
                                    ("doi:a", "2027-02-01T00:00:00Z"),
                                    ("doi:a", "2026-12-01T00:00:00")):
                with self.assertRaises(ValueError):
                    record_deferral(data, identity, "Observed blocker", retry, as_of="2026-11-30T12:00:00Z")


if __name__ == "__main__":
    unittest.main()
