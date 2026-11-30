"""Source and meaning boundaries for the reusable factual visual formats."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from build_reader import article
from build_visuals import reviewed_visual, reviewed_visuals, visual_assessment, visual_digest, visual_spec


class EvidenceVisualTypesTests(unittest.TestCase):
    def setUp(self):
        self.visual = deepcopy(reviewed_visuals()[0])
        source = self.visual['source']
        self.record = {'kind': 'scholarly', 'doi': self.visual['doi'], 'reading': {
            'original_summary': True, 'original_summary_id': self.visual['reading_id'],
            **{'source_' + key: source[key] for key in ('url', 'version', 'sha256')}}}

    def checked(self, visual):
        visual['review']['payload_sha256'] = visual_digest(visual)
        return reviewed_visual(self.record, [visual])

    def sequence(self):
        visual = deepcopy(self.visual)
        for key in ('rows', 'headers', 'chart', 'layout'):
            visual.pop(key, None)
        visual.update(kind='reviewed_sequence', basis='study_procedure', steps=[
            {'id': 'practice', 'title': 'Practice', 'detail': 'Participants complete the assigned practice task.'},
            {'id': 'test', 'title': 'Test', 'detail': 'They then complete the specified assessment.'}])
        return visual

    def model(self):
        visual = self.sequence()
        visual.pop('steps')
        visual.update(kind='reviewed_model', basis='proposed_model', nodes=[
            {'id': 'inspect', 'title': 'Inspect', 'detail': 'Inspect the proposed plan.'},
            {'id': 'check', 'title': 'Check', 'detail': 'Check the evidence behind a decision.'},
            {'id': 'revise', 'title': 'Revise', 'detail': 'Revise and revisit the proposal.'}], edges=[
            {'from': 'inspect', 'to': 'check', 'label': 'Identify a question'},
            {'from': 'check', 'to': 'revise', 'label': 'Use the checked evidence'},
            {'from': 'revise', 'to': 'inspect', 'label': 'Reconsider the revision'}])
        return visual

    def test_sequence_survives_reader_export_and_is_explicit_about_basis(self):
        visual = self.sequence()
        self.record['visual'] = self.checked(visual)
        self.assertEqual(article(self.record)['visual']['steps'], visual['steps'])
        self.assertEqual(visual_assessment(self.record)['format'], 'sequence')
        visual['basis'] = 'measured_causal_path'
        self.assertIsNone(self.checked(visual))

    def test_sequence_rejects_omitted_steps_duplicate_ids_and_numeric_effect_overlay(self):
        visual = self.sequence()
        for change in ('missing', 'duplicate', 'extra_chart', 'long_title'):
            invalid = deepcopy(visual)
            if change == 'missing': invalid['steps'].pop()
            elif change == 'duplicate': invalid['steps'][1]['id'] = invalid['steps'][0]['id']
            elif change == 'extra_chart': invalid['chart'] = {'kind': 'bar', 'maximum': 10, 'unit': 'points'}
            else: invalid['steps'][0]['title'] = 'A' * 81
            self.assertIsNone(self.checked(invalid), change)

    def test_a_proposed_cycle_is_valid_but_unknown_self_or_duplicate_edges_are_not(self):
        visual = self.model()
        self.assertIsNotNone(self.checked(visual))
        for target in ('absent', 'inspect'):
            invalid = deepcopy(visual)
            invalid['edges'][0]['to'] = target
            self.assertIsNone(self.checked(invalid))
        invalid = deepcopy(visual)
        invalid['edges'].append(deepcopy(invalid['edges'][0]))
        self.assertIsNone(self.checked(invalid))
        invalid = deepcopy(visual)
        invalid['basis'] = 'causal_effect'
        self.assertIsNone(self.checked(invalid))

    def test_disconnected_model_is_not_a_complete_relationship_map(self):
        visual = self.model()
        visual['nodes'].append({'id': 'other', 'title': 'Other', 'detail': 'An unsupported detached idea.'})
        self.assertIsNone(self.checked(visual))

    def test_grouped_chart_preserves_two_series_and_rejects_truncation_and_unknown_values(self):
        visual = deepcopy(self.visual)
        visual.update(headers=['Group', 'Prediction', 'Test'], rows=[['A', '8.00', '7.44'], ['B', '8.84', '8.64']],
                      chart={'kind': 'grouped_bar', 'maximum': 10, 'unit': 'points out of 10'})
        self.assertEqual(self.checked(visual)['rows'][0][1], '8.00')
        for value in ('NaN', '-0.5', 'unknown', '12'):
            invalid = deepcopy(visual)
            invalid['rows'][0][2] = value
            self.assertIsNone(self.checked(invalid))
        invalid = deepcopy(visual)
        invalid['chart']['minimum'] = 7
        self.assertIsNone(self.checked(invalid))

    def test_qualitative_cards_cannot_disguise_a_chart(self):
        visual = deepcopy(self.visual)
        visual['layout'] = 'cards'
        self.assertIsNotNone(self.checked(visual))
        visual['chart'] = {'kind': 'grouped_bar', 'maximum': 10, 'unit': 'points'}
        self.assertIsNone(self.checked(visual))

    def test_duplicate_registry_candidates_never_win_by_order(self):
        visual = self.sequence()
        self.checked(visual)
        duplicate = deepcopy(visual)
        duplicate['id'] += '-other'
        duplicate['review']['payload_sha256'] = visual_digest(duplicate)
        self.assertIsNone(reviewed_visual(self.record, [visual, duplicate]))

    def test_changed_source_suppresses_legacy_fallback_and_reopens_work(self):
        visual = self.sequence()
        self.checked(visual)
        self.record['reading']['source_sha256'] = '0' * 64
        with patch('build_visuals.reviewed_visuals', return_value=[visual]):
            self.record['visual'] = visual_spec(self.record)
            self.assertEqual(self.record['visual'], {'kind': 'illustration_only', 'reason': 'reviewed_visual_requires_recheck'})
            self.assertEqual(visual_assessment(self.record)['reason'], 'recheck_registered_adaptation')

    def test_registered_visual_with_missing_source_or_locator_stays_in_recheck_queue(self):
        for malformed in ({}, {'url': 'https://example.org/source'}, None):
            visual = self.sequence()
            visual['source'] = malformed
            with patch('build_visuals.reviewed_visuals', return_value=[visual]):
                self.record['visual'] = visual_spec(self.record)
                result = visual_assessment(self.record)
                self.assertEqual(result['status'], 'needs_review')
                self.assertEqual(result['reason'], 'recheck_registered_adaptation')
                self.assertEqual(result['locators'], [])

    def test_source_url_is_a_real_https_attribution(self):
        for url in ('javascript:alert(1)', 'https://', 'https://user:password@example.org/source'):
            visual = self.sequence()
            visual['source']['url'] = url
            self.record['reading']['source_url'] = url
            self.assertIsNone(self.checked(visual))


if __name__ == '__main__':
    unittest.main()
