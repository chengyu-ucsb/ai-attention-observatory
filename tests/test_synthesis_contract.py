"""Integrated weekly prose must remain attributable and add editorial value."""
import copy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import compose_issue as composer
import edition_references as refs
import test_compose_issue
import test_editorial_quality_gate


class SynthesisContractTests(unittest.TestCase):
    def fixture(self):
        _, packet = test_compose_issue.CompositionTests().fixture()
        sources = packet[:2]
        first = 'The Source 1 survey describes how willing learners felt to continue using the tutor.'
        second = 'The Source 2 assessment records what learners could explain after they put the tutor away.'
        shared = 'Read together, these accounts distinguish willingness to keep using assistance from the capability someone can demonstrate without it.'
        boundary = 'The two settings cannot establish that enthusiastic learners retained more knowledge, because that relationship was not measured across the same people.'
        raw = {
            'short': 'What remains', 'title': 'Which outcome counts as a useful gain?',
            'paragraphs': [{'sentences': [
                {'text': shared, 'kind': 'synthesis', 'keys': ['S1', 'S2']},
                {'text': first, 'kind': 'evidence', 'keys': ['S1']},
                {'text': second, 'kind': 'evidence', 'keys': ['S2']},
                {'text': boundary, 'kind': 'synthesis', 'keys': ['S1', 'S2']},
            ]}],
            'citations': {'S1': 'Source 1 survey', 'S2': 'Source 2 assessment'},
            'evidence': {s['key']: next(iter(refs.source_options(s))) for s in sources},
        }
        return raw, sources

    def test_integrated_text_preserves_the_authored_argument_without_source_blocks(self):
        raw, sources = self.fixture()
        resolved = refs.resolve_section_references(raw, sources)
        self.assertTrue(resolved['text'].startswith('Read together'))
        self.assertEqual(resolved['text'], ' '.join(s['text'] for s in raw['paragraphs'][0]['sentences']))
        self.assertNotIn('Source 1:', resolved['text'])
        self.assertEqual(len(resolved['claim_bindings']), 4)
        self.assertNotIn('paragraphs', resolved)
        self.assertIn('paragraphs', raw)  # Preserve the original checkpoint candidate.
        composer.resolve_inline_citations(resolved, sources)

    def test_each_critic_sees_its_own_facts_and_shared_interpretation(self):
        raw, sources = self.fixture()
        section = refs.resolve_section_references(raw, sources)
        draft = {'signals': [section], 'tension': {'evidence': []}}
        first, second = raw['paragraphs'][0]['sentences'][1:3]
        for source, own, other in ((sources[0], first, second), (sources[1], second, first)):
            with self.subTest(source=source['key']):
                assigned = refs.source_claims(draft, source)
                self.assertIn(own['text'], assigned)
                self.assertNotIn(other['text'], assigned)
                self.assertIn(raw['paragraphs'][0]['sentences'][0]['text'], assigned)
                self.assertIn(raw['paragraphs'][0]['sentences'][3]['text'], assigned)

    def test_unbound_modified_or_foreign_claims_fail_closed(self):
        raw, sources = self.fixture()
        for mutation in ('unknown', 'unscoped', 'mixed_evidence', 'missing_citation', 'wrong_citation_scope', 'mixed_format'):
            bad = copy.deepcopy(raw)
            sentence = bad['paragraphs'][0]['sentences'][1]
            if mutation == 'unknown': sentence['keys'] = ['S99']
            if mutation == 'unscoped': sentence['keys'] = []
            if mutation == 'mixed_evidence': sentence['keys'] = ['S1', 'S2']
            if mutation == 'missing_citation': bad['citations'].pop('S2')
            if mutation == 'wrong_citation_scope': bad['citations']['S1'] = 'Source 2 assessment'
            if mutation == 'mixed_format': bad['text'] = 'An unreviewed alternative text.'
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                refs.resolve_section_references(bad, sources)
        section = refs.resolve_section_references(raw, sources)
        for mutation in ('add_text', 'remove_binding', 'change_scope'):
            bad = copy.deepcopy(section)
            if mutation == 'add_text': bad['text'] += ' This unbound claim promises lasting gains.'
            if mutation == 'remove_binding': bad['claim_bindings'].pop()
            if mutation == 'change_scope': bad['claim_bindings'][0]['keys'] = ['S99']
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                composer.validate_section(bad, sources)

    def test_tension_can_pose_a_comparison_without_repeating_source_notes(self):
        raw, sources = self.fixture()
        tension = {k: copy.deepcopy(v) for k, v in raw.items() if k not in ('short', 'evidence')}
        tension['citations'] = [{'key': key, 'text': value} for key, value in tension['citations'].items()]
        result = refs.resolve_frame_references({'tension': tension}, sources)['tension']
        self.assertEqual(result['text'], refs.resolve_section_references(raw, sources)['text'])
        self.assertNotIn('source_notes', result)
        self.assertEqual({key for c in result['claim_bindings'] for key in c['keys']}, {'S1', 'S2'})

    def test_schema_makes_the_relationship_and_sentence_scope_explicit(self):
        _, sources = self.fixture()
        schema = refs.plan_response_schema(sources)
        theme = schema['properties']['themes']
        self.assertEqual((theme['minItems'], theme['maxItems']), (1, 4))
        self.assertTrue({'question', 'relationship', 'editorial_value', 'comparison_boundary', 'source_roles'} <=
                        set(theme['items']['required']))
        section = refs.section_response_schema(sources)
        self.assertNotIn('source_notes', section['properties'])
        self.assertEqual(set(section['properties']['paragraphs']['items']['properties']['sentences']['items']['required']),
                         {'text', 'kind', 'keys'})

    def test_one_supported_comparison_can_form_a_short_edition(self):
        draft, packet = test_compose_issue.CompositionTests().fixture()
        section = copy.deepcopy(draft['signals'][0])
        plan = {'themes': [{
            'short': section['short'], 'title': section['title'], 'keys': ['S1', 'S2'],
            'question': 'What can a learner still do when assistance stops?',
            'relationship': 'distinguish',
            'editorial_value': 'Readers can separate a successful assisted task from capability retained afterwards.',
            'comparison_boundary': 'Different settings and measures do not establish a common causal effect.',
            'source_roles': [
                {'key': 'S1', 'role': 'This account describes participation and experience during the assisted task.'},
                {'key': 'S2', 'role': 'This account motivates a separate evaluation after the assistance ends.'},
            ]}]}
        frame = {k: copy.deepcopy(v) for k, v in draft.items() if k != 'signals'}
        frame['tension'] = copy.deepcopy(section)
        frame['tension'].pop('evidence')
        model = Mock()
        model.create_chat_completion.side_effect = [
            {'choices': [{'message': {'content': json.dumps(v)}}]} for v in (plan, section, frame)]
        got = composer.draft_in_stages(model, packet, {}, review_sections=False)
        self.assertEqual(len(got['signals']), 1)
        self.assertEqual(got['edition_format'], 'full')
        self.assertEqual(len(packet), 4)  # Narrative selection does not shrink the source shelf.
        self.assertEqual({a['key'] for a in got['signals'][0]['evidence']}, {'S1', 'S2'})
        self.assertEqual(model.create_chat_completion.call_count, 3)
        selection = got['visual_selection']
        self.assertEqual(selection['review']['status'], 'needs_review')
        self.assertEqual(selection['overview'], [])
        self.assertEqual(selection['sections'], {'signal-1': []})
        self.assertEqual(selection['visuals'], [])
        self.assertIn('editorial choice', selection['review']['rationale'])
        self.assertIn('one to four', model.create_chat_completion.call_args_list[0].kwargs['messages'][1]['content'])

    def test_visual_review_default_tracks_actual_sections_without_mutating_older_copy(self):
        old = {'signals': [{}, {}], 'supplements': [{}],
               'visual_selection': {'version': 1, 'overview': ['reviewed-existing-visual']}}
        before = copy.deepcopy(old)
        selection = composer.pending_weekly_visual_selection(old)
        self.assertEqual(old, before)
        self.assertEqual(selection['sections'], {
            'signal-1': [], 'signal-2': [], 'edition-supplement-1': []})
        self.assertEqual(selection['review']['status'], 'needs_review')
        self.assertEqual(selection['overview'], [])
        self.assertEqual(selection['visuals'], [])

    def test_factual_pass_cannot_override_a_failed_added_value_review(self):
        fixture = test_editorial_quality_gate.EditorialQualityGateTests()
        draft, packet = fixture.fixture()
        review = fixture.receipt(draft, packet)
        target = next(c for c in review['checks'] if c['criterion'] == 'editorial_added_value')
        target.update({'pass': False, 'reason': 'This passage lists two accounts but never develops the relationship between their outcomes.'})
        with self.assertRaisesRegex(ValueError, 'cannot pass'):
            composer.validate_editorial_review(review, draft, packet)
        review.update(decision='revise', revision_targets=['theme:1'],
                      issues=['Theme 1: explain what comparing the outcomes adds beyond the two article accounts.'])
        resolved = refs.resolve_review_references(review, draft, packet, composer.REVIEW_CRITERIA)
        self.assertEqual(resolved['revision_targets'], ['theme:1'])
        composer.validate_editorial_review(resolved, draft, packet)
        review['revision_targets'] = ['theme:99']
        with self.assertRaisesRegex(ValueError, 'actual theme'):
            composer.validate_editorial_review(review, draft, packet)


if __name__ == '__main__':
    unittest.main()
