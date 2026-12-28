"""Edition evidence must stay bound to the published source and current article."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))

import build_newsletter
import build_reader
from build_visuals import reviewed_visuals, visual_digest
from edition_visuals import (edition_evidence_visuals, render_evidence_visual, section_evidence_visuals,
                            edition_visual_plan, weekly_reading_digest, weekly_visual_digest,
                            render_weekly_visual, plan_visual_html)


class EditionEvidenceVisualTests(unittest.TestCase):
    def setUp(self):
        self.visual = deepcopy(reviewed_visuals()[0])
        source = self.visual['source']
        self.record = {
            'kind': 'scholarly', 'doi': self.visual['doi'],
            'url': 'https://doi.org/' + self.visual['doi'], 'title': 'A checked study',
            'reading': {
                'level': 'full_text', 'original_summary': True,
                'original_summary_id': self.visual['reading_id'],
                **{'source_' + key: source[key] for key in ('url', 'version', 'sha256')},
                'review_scope': 'PRIVATE_REVIEW_NOTE',
            },
            'analysis': {'results': 'PRIVATE_ARTICLE_BODY'},
            'original_reading': {'evidence': 'PRIVATE_OPERATIONAL_RECEIPT'},
            'visual': self.visual,
        }
        self.identity = self.record['doi']
        self.issue = {
            'status': 'published', 'edition_date': '2026-12-28', 'number': '11',
            'subject': 'The Attention Brief — A checked comparison',
            'headline': 'A checked comparison', 'deck': 'Follow the comparison.',
            'letter': 'Read the findings with their limits.', 'source_count': 1,
            'sources': [{'id': self.identity, 'title': self.record['title'],
                         'url': self.record['url'], 'kind': 'scholarly'}],
            'signals': [{'short': 'The comparison', 'title': 'What differed',
                         'text': 'The original theme paragraph remains intact.',
                         'source_ids': [self.identity]}],
            'tension': {'title': 'What remains uncertain', 'text': 'The design has limits.',
                        'source_ids': []},
            'experiment': {'title': 'Reflect', 'text': 'Consider one task.', 'caution': 'A reflection.'},
            'closer': 'Check the original source.',
        }

    def selected(self):
        return edition_evidence_visuals(self.issue, [self.record])

    def test_export_keeps_display_and_bindings_without_internal_notes(self):
        chosen = self.selected()
        self.assertEqual(list(chosen), [self.identity])
        page = chosen[self.identity]
        self.assertEqual(page['visual']['rows'], self.visual['rows'])
        self.assertEqual(page['visual']['source'], self.visual['source'])
        self.assertEqual(page['reading']['source_sha256'], self.record['reading']['source_sha256'])
        self.assertEqual(set(page['visual']['review']), {'kind', 'status', 'payload_sha256'})
        self.assertNotIn('PRIVATE_', json.dumps(chosen))
        self.assertNotIn('scope', page['visual']['review'])
        self.assertNotIn('analysis', page)
        self.assertNotIn('original_reading', page)

    def test_stale_receipt_wrong_title_and_other_identity_cannot_inherit_figure(self):
        for location, key, value in [
                ('reading', 'source_sha256', '0' * 64),
                ('reading', 'original_summary_id', 'different-reading'),
                ('record', 'title', 'A different study'),
                ('record', 'doi', '10.9999/other-study')]:
            changed = deepcopy(self.record)
            target = changed if location == 'record' else changed[location]
            target[key] = value
            with self.subTest(key=key):
                self.assertEqual(edition_evidence_visuals(self.issue, [changed]), {})
        self.assertEqual(edition_evidence_visuals(self.issue, [self.record, self.record]), {})
        draft = deepcopy(self.issue)
        draft['status'] = 'awaiting_publication'
        self.assertEqual(edition_evidence_visuals(draft, [self.record]), {})

    def test_changed_public_payload_and_unapproved_data_fail_closed(self):
        changed = deepcopy(self.record)
        changed['visual']['rows'][0][-1] = 'An unsupported finding'
        self.assertEqual(edition_evidence_visuals(self.issue, [changed]), {})
        changed = deepcopy(self.record)
        changed['visual'] = {'kind': 'illustration_only', 'reason': 'reviewed_visual_requires_recheck'}
        self.assertEqual(edition_evidence_visuals(self.issue, [changed]), {})
        private = deepcopy(self.visual)
        private['source']['private_note'] = 'PRIVATE_SOURCE_NOTE'
        private['review']['payload_sha256'] = visual_digest(private)
        changed = deepcopy(self.record)
        changed['visual'] = private
        with patch('build_visuals.reviewed_visuals', return_value=[private]):
            self.assertEqual(edition_evidence_visuals(self.issue, [changed]), {})

    def test_static_figure_precedes_theme_copy_and_preserves_attribution(self):
        page = build_newsletter.render_issue(self.issue, evidence_records=[self.record])
        self.assertIn('data-visual-id="' + self.visual['id'] + '"', page)
        self.assertLess(page.index('<figure class="edition-evidence"'),
                        page.index(self.issue['signals'][0]['text']))
        self.assertIn(self.visual['source']['url'], page)
        self.assertIn(build_newsletter.esc(self.visual['caption']), page)
        for row in self.visual['rows']:
            for value in row:
                self.assertIn(build_newsletter.esc(value), page)
        self.assertNotIn('PRIVATE_', page)
        self.assertIn("show(panels[0].id)", page)
        self.assertEqual(page.count('data-visual-id="' + self.visual['id'] + '"'), 1)

    def test_presentation_does_not_change_issue_feed_or_history_rendering(self):
        before = deepcopy(self.issue)
        original_page = build_newsletter.render_issue(self.issue)
        original_feed = build_newsletter.rss_content(self.issue)
        digest = build_reader.sha256(build_reader.encoded(self.issue)).hexdigest()
        build_newsletter.render_issue(self.issue, evidence_records=[self.record])
        self.assertEqual(self.issue, before)
        self.assertEqual(build_newsletter.rss_content(self.issue), original_feed)
        self.assertEqual(build_newsletter.render_issue(self.issue), original_page)
        self.assertNotIn('<figure class="edition-evidence"', original_page)
        self.assertIn('content="' + digest + '"', original_page)

    def test_reader_manifest_carries_same_figure_without_touching_edition_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = root / 'data'
            data.mkdir()
            for name, value in [('public-library', [self.record]),
                                ('public-featured-issue', self.issue),
                                ('public-weekly', {'run': {}, 'items': []})]:
                (data / (name + '.json')).write_text(json.dumps(value))
            build_reader.build(root)
            manifest = json.loads((data / 'reader-manifest.json').read_text())
            self.assertEqual(manifest['evidence_visuals'], self.selected())
            self.assertEqual(manifest['issue'], build_reader.feed_snapshot(self.issue))
            self.assertEqual(manifest['edition_sha256'],
                             build_reader.sha256(build_reader.encoded(self.issue)).hexdigest())
            self.assertNotIn('PRIVATE_', json.dumps(manifest))

    def test_bars_keep_exact_values_scale_and_accessible_table(self):
        visual = deepcopy(self.visual)
        visual.update(headers=['Task', 'First group', 'Second group'],
                      rows=[['First task', '5.20', '4.70'], ['Second task', '7.10', '6.30']],
                      chart={'kind': 'grouped_bar', 'maximum': 10, 'unit': 'points out of 10'})
        visual['review']['payload_sha256'] = visual_digest(visual)
        self.record['visual'] = visual
        with patch('build_visuals.reviewed_visuals', return_value=[visual]):
            selected = self.selected()
        markup = render_evidence_visual(selected[self.identity])
        self.assertIn('width:52.0000%', markup)
        self.assertIn('Scale: 0–10 points out of 10', markup)
        self.assertIn('>5.20</strong>', markup)
        self.assertIn('>5.20</td>', markup)
        self.assertIn('Read exact values', markup)
        self.assertIn('<table>', markup)

    def test_procedure_and_proposal_keep_distinct_labels_and_all_relationships(self):
        visual = deepcopy(self.visual)
        for key in ('headers', 'rows', 'chart', 'layout'):
            visual.pop(key, None)
        visual.update(kind='reviewed_sequence', basis='study_procedure', steps=[
            {'id': 'practice', 'title': 'Practice', 'detail': 'Complete the assigned task.'},
            {'id': 'test', 'title': 'Test', 'detail': 'Complete the later assessment.'}])
        visual['review']['payload_sha256'] = visual_digest(visual)
        self.record['visual'] = visual
        with patch('build_visuals.reviewed_visuals', return_value=[visual]):
            markup = section_evidence_visuals(self.issue['signals'][0], self.selected())
        self.assertIn('Study procedure', markup)
        self.assertIn('<ol class="edition-evidence-steps">', markup)
        self.assertIn('Complete the later assessment.', markup)
        visual.pop('steps')
        visual.update(kind='reviewed_model', basis='proposed_model', nodes=[
            {'id': 'inspect', 'title': 'Inspect', 'detail': 'Inspect the plan.'},
            {'id': 'check', 'title': 'Check', 'detail': 'Check its evidence.'},
            {'id': 'revise', 'title': 'Revise', 'detail': 'Revisit the plan.'}], edges=[
            {'from': 'inspect', 'to': 'check', 'label': 'Identify a question'},
            {'from': 'check', 'to': 'revise', 'label': 'Use the evidence'}])
        visual['review']['payload_sha256'] = visual_digest(visual)
        with patch('build_visuals.reviewed_visuals', return_value=[visual]):
            markup = section_evidence_visuals(self.issue['signals'][0], self.selected())
        self.assertIn('Proposed relationships', markup)
        self.assertIn('Proposed connection', markup)
        self.assertIn('Identify a question', markup)
        self.assertIn('Use the evidence', markup)
        self.assertNotIn('<svg', markup)


class WeeklySynthesisVisualTests(unittest.TestCase):
    setUp = EditionEvidenceVisualTests.setUp

    def weekly_fixture(self):
        self.record.pop('original_reading', None)
        other = deepcopy(self.record)
        other.update(doi='10.9999/second-source', url='https://example.org/second-source',
                     title='A second checked source')
        other.pop('visual')
        other['reading']['source_url'] = other['url']
        self.records = [self.record, other]
        self.issue['sources'].append({'id': other['doi'], 'title': other['title'],
                                      'url': other['url'], 'kind': 'scholarly'})
        self.issue['signals'][0]['source_ids'].append(other['doi'])
        self.spec = {
            'id': 'retained-work', 'kind': 'weekly_comparison',
            'title': 'What does the comparison help us distinguish?',
            'description': 'These readings ask different questions about assistance.',
            'headers': ['Question', 'Evidence contributed', 'What remains open'],
            'rows': [['What was performed?', 'A checked performance account.', 'A wider effect is untested.'],
                     ['What was reported?', 'A checked report of experience.', 'Performance was not observed.']],
            'caption': 'An editorial comparison of distinct evidence; no pooled effect is estimated.',
            'row_source_ids': [[self.identity], [other['doi']]],
            'sources': [{'id': row['doi'], 'reading_sha256': weekly_reading_digest(row),
                         'locator': 'The checked findings and limitations.',
                         'attribution': row['title']} for row in self.records],
        }
        self.spec['review'] = {'kind': 'source-checked-editorial', 'status': 'accepted',
                               'payload_sha256': weekly_visual_digest(self.spec),
                               'scope': 'PRIVATE_EDITORIAL_CHECK'}
        self.issue['visual_selection'] = {
            'version': 1, 'overview': ['weekly:retained-work'],
            'sections': {'signal-1': []}, 'visuals': [self.spec]}
        return self.records

    def test_explicit_weekly_selection_does_not_repeat_article_figures(self):
        self.weekly_fixture()
        plan = edition_visual_plan(self.issue, self.records)
        self.assertEqual(plan['mode'], 'editorial')
        self.assertEqual(plan['overview'], ['weekly:retained-work'])
        self.assertEqual(plan['sections']['signal-1'], [])
        self.assertEqual(list(plan['visuals']), ['weekly:retained-work'])
        page = build_newsletter.render_issue(self.issue, evidence_records=self.records)
        self.assertEqual(page.count('data-visual-id="retained-work"'), 1)
        self.assertNotIn('data-visual-id="' + self.visual['id'] + '"', page)
        self.assertLess(page.index('data-visual-id="retained-work"'), page.index('id="signal-1"'))
        self.assertIn('Across this week’s readings', page)
        self.assertIn('Sources 1', page)
        self.assertIn('https://example.org/second-source', page)
        self.assertNotIn('PRIVATE_', page)
        self.assertNotIn('PRIVATE_', json.dumps(plan))
        # Article publication keeps its own accepted figure.
        self.assertIn(self.identity, edition_evidence_visuals(self.issue, self.records))

    def test_changed_reading_or_display_withdraws_weekly_visual_without_fallback(self):
        self.weekly_fixture()
        for kind in ('reading', 'display', 'title', 'ambiguous'):
            records = deepcopy(self.records)
            issue = deepcopy(self.issue)
            if kind == 'reading':
                records[1]['reading']['findings'] = 'A newly corrected finding.'
            elif kind == 'display':
                issue['visual_selection']['visuals'][0]['rows'][0][-1] = 'An unsupported certainty.'
            elif kind == 'title':
                records[1]['title'] = 'A different publication'
            else:
                records.append(records[1])
            with self.subTest(kind=kind):
                plan = edition_visual_plan(issue, records)
                self.assertEqual(plan['overview'], [])
                self.assertEqual(plan['visuals'], {})
                self.assertEqual(plan['held'][0]['id'], 'weekly:retained-work')
                self.assertIn('requires_source_or_display_review', plan['held'][0]['reason'])
                self.assertNotIn('<figure', plan_visual_html(plan, 'overview'))
                self.assertNotIn('data-visual-id=', build_newsletter.render_issue(issue, evidence_records=records))

    def test_row_attribution_and_source_membership_are_required(self):
        self.weekly_fixture()
        cases = []
        for field, value in [('row_source_ids', [[self.identity], [self.identity]]),
                             ('chart', {'kind': 'bar', 'maximum': 100}),
                             ('kind', 'reviewed_comparison')]:
            changed = deepcopy(self.issue)
            spec = changed['visual_selection']['visuals'][0]
            spec[field] = value
            spec['review']['payload_sha256'] = weekly_visual_digest(spec)
            cases.append(changed)
        changed = deepcopy(self.issue)
        changed['sources'] = changed['sources'][:1]
        cases.append(changed)
        for issue in cases:
            self.assertEqual(edition_visual_plan(issue, self.records)['visuals'], {})

    def test_unknown_selection_is_rejected_and_explicit_prose_is_valid(self):
        self.weekly_fixture()
        self.issue['visual_selection']['overview'] = ['weekly:typo']
        with self.assertRaisesRegex(ValueError, 'unknown'):
            edition_visual_plan(self.issue, self.records)
        self.issue['visual_selection'].update(overview=[], visuals=[])
        plan = edition_visual_plan(self.issue, self.records)
        self.assertEqual(plan['visuals'], {})
        self.assertEqual(plan['held'], [])
        self.assertNotIn('data-visual-id=', build_newsletter.render_issue(self.issue, evidence_records=self.records))

    def test_new_empty_selection_requires_its_editorial_decision(self):
        self.weekly_fixture()
        self.issue['visual_selection'].update(overview=[], visuals=[], review={
            'status': 'needs_review', 'rationale': 'Choose the visual that explains the weekly question.'})
        pending = edition_visual_plan(self.issue, self.records)
        self.assertEqual(pending['visuals'], {})
        self.assertEqual(pending['held'], [{'id': 'weekly:selection',
                                           'reason': 'editorial_selection_review_pending'}])
        self.issue['visual_selection']['review'] = {
            'status': 'accepted', 'rationale': 'The distinction is clearer in the two concise paragraphs.'}
        accepted = edition_visual_plan(self.issue, self.records)
        self.assertEqual(accepted['visuals'], {})
        self.assertEqual(accepted['held'], [])
        self.issue['visual_selection']['review']['rationale'] = ''
        with self.assertRaisesRegex(ValueError, 'rationale'):
            edition_visual_plan(self.issue, self.records)

    def test_editor_can_choose_an_article_figure_for_a_specific_theme(self):
        self.weekly_fixture()
        self.issue['visual_selection']['sections']['signal-1'] = [self.identity]
        plan = edition_visual_plan(self.issue, self.records)
        self.assertEqual(plan['sections']['signal-1'], [self.identity])
        page = build_newsletter.render_issue(self.issue, evidence_records=self.records)
        self.assertEqual(page.count('data-visual-id="' + self.visual['id'] + '"'), 1)
        self.assertEqual(page.count('data-visual-id="retained-work"'), 1)

    def test_legacy_editions_keep_existing_article_selection(self):
        plan = edition_visual_plan(self.issue, [self.record])
        self.assertEqual(plan['mode'], 'article_legacy')
        self.assertEqual(plan['overview'], [self.identity])
        self.assertEqual(plan['sections'], {'signal-1': [self.identity]})

    def test_manifest_keeps_weekly_selection_and_article_receipts_separate(self):
        self.weekly_fixture()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = root / 'data'
            data.mkdir()
            for name, value in [('public-library', self.records),
                                ('public-featured-issue', self.issue),
                                ('public-weekly', {'run': {}, 'items': []})]:
                (data / (name + '.json')).write_text(json.dumps(value))
            build_reader.build(root)
            manifest = json.loads((data / 'reader-manifest.json').read_text())
            self.assertEqual(list(manifest['evidence_visuals']), [self.identity])
            self.assertEqual(list(manifest['edition_visuals']['visuals']), ['weekly:retained-work'])
            self.assertEqual(manifest['edition_sha256'],
                             build_reader.sha256(build_reader.encoded(self.issue)).hexdigest())


if __name__ == '__main__':
    unittest.main()
