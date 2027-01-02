from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from build_newsletter import ATOM, CONTENT, json_feed, rss_item
from build_reader import article, encoded
from build_visuals import reviewed_visuals
from edition_visuals import (edition_evidence_visuals, render_evidence_visual, edition_visual_plan,
                            weekly_visual_digest, weekly_reading_digest, render_weekly_visual)
from reader_issue import feed_snapshot
from verify_publication import verify, evidence_expectations, BASE


class PublicationVerificationTests(unittest.TestCase):
    def setUp(self):
        self.issue = {'edition_date': '2026-11-09', 'headline': 'What changed?',
                      'subject': 'The Attention Brief: What changed?', 'status': 'published',
                      'letter': 'These are the updated findings.',
                      'updated_at': '2026-11-09T19:00:00+00:00',
                      'publication_window': {'from': '2026-11-02', 'to': '2026-11-08'}}
        self.url = BASE + 'issues/2026-11-09.html'
        self.publish_fixture()

    def publish_fixture(self):
        digest = sha256(encoded(self.issue)).hexdigest()
        published = feed_snapshot(self.issue)
        self.manifest = {'edition_id': self.issue['edition_date'], 'issue': published,
                         'edition_sha256': digest, 'reader_sha256': sha256(encoded(published)).hexdigest(),
                         'index_url': 'data/reader/indexes/a.json'}
        self.feed = ET.fromstring('<rss><channel/></rss>')
        self.feed.find('channel').append(rss_item(self.issue))
        self.json_feed = json_feed([self.issue])
        self.pages = {BASE + 'data/reader-manifest.json': encoded(self.manifest),
                      self.url: ('<meta name="observatory-edition-sha256" content="' + digest
                                 + '"><h1>What changed?</h1>').encode()}

    def verify(self):
        self.pages[BASE + 'issue-feed.xml'] = ET.tostring(self.feed)
        self.pages[BASE + 'data/issue-feed.json'] = encoded(self.json_feed)
        return verify(self.manifest, reader=self.pages.__getitem__, approved_issue=self.issue)

    def test_only_matching_live_manifest_permalink_and_feed_are_success(self):
        result = self.verify()
        self.assertEqual(result['status'], 'live_verified')
        self.assertEqual(result['edition_id'], '2026-11-09')
        self.feed.find('channel').clear()
        with self.assertRaisesRegex(ValueError, 'feed_entry_missing'):
            self.verify()

    def test_old_deployed_issue_is_not_new_publication_success(self):
        stale = deepcopy(self.manifest)
        stale['edition_id'] = '2026-11-07'
        self.pages[BASE + 'data/reader-manifest.json'] = encoded(stale)
        with self.assertRaisesRegex(ValueError, 'manifest_mismatch'):
            self.verify()

    def test_same_id_with_stale_json_content_is_not_publication_success(self):
        self.json_feed['items'][0]['content_html'] = '<p>Still preparing the issue.</p>'
        with self.assertRaisesRegex(ValueError, 'feed_content_mismatch'):
            self.verify()

    def test_stale_fields_under_current_rss_guid_are_rejected(self):
        first = self.feed.find('./channel/item')
        for field in ('title', 'description', 'pubDate', f'{{{ATOM}}}updated', f'{{{CONTENT}}}encoded'):
            with self.subTest(field=field):
                value = first.findtext(field)
                first.find(field).text = 'Previous edition copy'
                with self.assertRaisesRegex(ValueError, 'rss_feed_content_mismatch'):
                    self.verify()
                first.find(field).text = value

    def test_matching_edition_must_lead_both_feeds(self):
        older = dict(self.issue, edition_date='2026-11-02')
        self.feed.find('channel').insert(0, rss_item(older))
        with self.assertRaisesRegex(ValueError, 'missing_or_not_first'):
            self.verify()
        self.feed.find('channel').remove(self.feed.find('./channel/item'))
        self.json_feed['items'].insert(0, json_feed([older])['items'][0])
        with self.assertRaisesRegex(ValueError, 'feed_content_mismatch'):
            self.verify()

    def test_stale_reader_projection_is_rejected_even_if_archive_id_matches(self):
        stale = deepcopy(self.manifest)
        stale['issue']['headline'] = 'Old reader copy'
        stale['reader_sha256'] = sha256(encoded(stale['issue'])).hexdigest()
        self.pages[BASE + 'data/reader-manifest.json'] = encoded(stale)
        with self.assertRaisesRegex(ValueError, 'deployed_reader_hash_invalid'):
            self.verify()

    def test_retained_legacy_feed_identity_requires_canonical_monday_link(self):
        legacy = BASE + 'issues/2026-11-13.html'
        self.issue['feed_id'] = legacy
        self.publish_fixture()
        self.assertEqual(self.verify()['status'], 'live_verified')
        self.assertEqual(self.feed.findtext('./channel/item/guid'), legacy)
        self.json_feed['items'][0]['url'] = legacy
        with self.assertRaisesRegex(ValueError, 'feed_content_mismatch'):
            self.verify()


    def visual_fixture(self):
        visual = deepcopy(reviewed_visuals()[0])
        source = visual['source']
        self.record = {'kind': 'scholarly', 'doi': visual['doi'],
                       'url': 'https://doi.org/' + visual['doi'], 'title': 'A checked study',
                       'reading': {'level': 'full_text', 'original_summary': True,
                                   'original_summary_id': visual['reading_id'],
                                   **{'source_' + key: source[key] for key in ('url', 'version', 'sha256')}},
                       'visual': visual}
        self.issue['sources'] = [{'id': self.record['doi'], 'title': self.record['title'],
                                 'url': self.record['url'], 'kind': 'scholarly'}]
        self.issue['signals'] = [{'title': 'A checked result', 'text': 'The result and its limits.',
                                 'source_ids': [self.record['doi']]}]
        self.publish_fixture()
        evidence = edition_evidence_visuals(self.issue, [self.record])
        self.assertEqual(len(evidence), 1)
        self.manifest['evidence_visuals'] = evidence
        self.figure = render_evidence_visual(evidence[self.record['doi']])
        self.pages[self.url] += self.figure.encode()
        self.pages[BASE + 'newsletter.html'] = self.pages[self.url]
        self.publish_article(article(self.record))

    def publish_article(self, page):
        raw = encoded(page)
        path = 'data/reader/articles/' + sha256(raw).hexdigest() + '.json'
        self.pages[BASE + path] = raw
        cards = encoded([{'doi': self.record['doi'], 'article_payload': path}])
        index = 'data/reader/indexes/' + sha256(cards).hexdigest() + '.json'
        self.pages[BASE + index] = cards
        self.manifest['index_url'] = index
        self.pages[BASE + 'data/reader-manifest.json'] = encoded(self.manifest)

    def test_accepted_visual_is_verified_across_manifest_static_pages_and_article(self):
        self.visual_fixture()
        edition_hash = self.manifest['edition_sha256']
        result = self.verify()
        self.assertEqual(result['evidence_status'], 'accepted_visuals_verified')
        self.assertEqual(result['evidence_visuals_verified'], 1)
        self.assertEqual(result['evidence_figures_verified'], 1)
        self.assertEqual(result['edition_sha256'], edition_hash)
        self.assertEqual(len(result['evidence_sha256']), 64)

    def test_editorial_counts_separate_published_work_from_intake(self):
        from verify_publication import review_counts
        def row(published, summary, visual):
            return dict(published=published, summary={'status': summary}, visual={'status': visual})
        register = {'articles': {
            'one': row(True, 'reviewed', 'ready'),
            'two': row(True, 'needs_review', 'text_only'),
            'three': row(True, 'prepared', 'needs_review'),
            'four': row(False, 'needs_review', 'needs_review'),
        }}
        self.assertEqual(review_counts(register),
                         dict(published=3, held=1, figures=1, prose=1,
                              introductions_pending=1, figures_pending=1))

    def test_nonfeatured_article_and_prose_are_checked_without_an_issue_figure(self):
        self.visual_fixture()
        figure = article(self.record)
        self.issue.pop('sources')
        self.issue.pop('signals')
        self.publish_fixture()
        self.publish_article(figure)
        self.manifest['library_pages'] = [figure]
        self.pages[BASE + 'data/public-library.json'] = encoded([figure])
        result = self.verify()
        self.assertEqual(result['library_visuals_verified'], 1)
        self.assertEqual(result['library_figures_opened'], [figure['visual']['id']])
        self.assertEqual(result['evidence_visuals_verified'], 0)

        prose = dict(figure, visual={'kind': 'illustration_only'})
        self.pages[BASE + 'data/public-library.json'] = encoded([prose])
        with self.assertRaisesRegex(ValueError, 'library_export_mismatch'):
            self.verify()
        self.manifest['library_pages'] = [prose]
        with self.assertRaisesRegex(ValueError, 'library_article_links_mismatch'):
            self.verify()
        self.publish_article(prose)
        self.assertEqual(self.verify()['library_visuals_verified'], 0)

    def test_damaged_nonfeatured_article_fails_even_when_export_matches(self):
        self.visual_fixture()
        page = article(self.record)
        self.manifest['library_pages'] = [page]
        self.pages[BASE + 'data/public-library.json'] = encoded([page])
        path = json.loads(self.pages[BASE + self.manifest['index_url']])[0]['article_payload']
        self.pages[BASE + path] = b'{}'
        with self.assertRaisesRegex(ValueError, 'articles_hash_mismatch'):
            self.verify()

    def test_same_edition_cannot_hide_a_missing_or_changed_visual_manifest(self):
        self.visual_fixture()
        for value in ({}, deepcopy(self.manifest['evidence_visuals'])):
            if value:
                value[self.record['doi']]['visual']['rows'][0][-1] = 'An old value'
            stale = dict(self.manifest, evidence_visuals=value)
            self.pages[BASE + 'data/reader-manifest.json'] = encoded(stale)
            with self.assertRaisesRegex(ValueError, 'evidence_manifest_mismatch'):
                self.verify()

    def test_static_pages_require_the_figure_and_exact_values_under_current_metadata(self):
        self.visual_fixture()
        for url in (self.url, BASE + 'newsletter.html'):
            original = self.pages[url]
            for fragment in ('', self.figure.replace('</td>', ' stale</td>', 1)):
                with self.subTest(url=url, missing=not fragment):
                    self.pages[url] = original.replace(self.figure.encode(), fragment.encode())
                    with self.assertRaisesRegex(ValueError, 'evidence_(count|content)_mismatch'):
                        self.verify()
            self.pages[url] = original

    def test_new_immutable_article_cannot_silently_drop_an_accepted_visual(self):
        self.visual_fixture()
        stale = article(self.record)
        stale['visual'] = {'kind': 'illustration_only'}
        # Even self-consistent immutable paths do not prove the expected visual survived.
        self.publish_article(stale)
        with self.assertRaisesRegex(ValueError, 'evidence_article_mismatch'):
            self.verify()

    def test_renderer_must_be_current_and_loaded_by_the_live_index(self):
        self.visual_fixture()
        assets = {'app.js': b'current weekly renderer', 'styles.css': b'current evidence styles'}
        self.manifest['evidence_renderer_sha256'] = {
            name: sha256(raw).hexdigest() for name, raw in assets.items()}
        self.pages[BASE] = b'<script src="app.js?v=current"></script><link rel="stylesheet" href="styles.css?v=current">'
        for name, raw in assets.items():
            self.pages[BASE + name + '?v=current'] = raw
        self.assertEqual(self.verify()['status'], 'live_verified')
        self.pages[BASE + 'app.js?v=current'] = b'older renderer without weekly figures'
        with self.assertRaisesRegex(ValueError, 'evidence_renderer_mismatch'):
            self.verify()
        self.pages[BASE] = b'<script src="old-app.js"></script>'
        with self.assertRaisesRegex(ValueError, 'evidence_renderer_not_loaded'):
            self.verify()

    def test_zero_accepted_visuals_does_not_become_a_publication_quota(self):
        self.issue['sources'] = [{'id': 'https://example.org/report', 'title': 'A reported account',
                                 'url': 'https://example.org/report', 'kind': 'nonacademic'}]
        self.publish_fixture()
        self.assertEqual(self.verify()['evidence_status'], 'no_accepted_visuals')
        self.assertEqual(self.verify()['evidence_visuals_verified'], 0)

    def test_expected_evidence_requires_current_records_but_allows_source_bound_withdrawal(self):
        self.visual_fixture()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'data').mkdir()
            with self.assertRaisesRegex(ValueError, 'library_missing'):
                evidence_expectations(self.issue, root)
            path = root / 'data/public-library.json'
            path.write_text('[]')
            with self.assertRaisesRegex(ValueError, 'source_missing_or_ambiguous'):
                evidence_expectations(self.issue, root)
            path.write_text(encoded([self.record]).decode())
            for name in ('app.js', 'styles.css'):
                (root / name).write_text('current renderer')
            expected = evidence_expectations(self.issue, root)
            self.assertEqual(expected['evidence_visuals'], self.manifest['evidence_visuals'])
            stale = deepcopy(self.record)
            stale['reading']['source_sha256'] = '0' * 64
            path.write_text(encoded([stale]).decode())
            withdrawn = evidence_expectations(self.issue, root)
            self.assertEqual(withdrawn['evidence_visuals'], {})
            self.assertEqual(withdrawn['evidence_renderer_sha256'], {})


    def weekly_fixture(self):
        self.visual_fixture()
        second = {'kind': 'nonacademic', 'url': 'https://example.org/checked-account',
                  'title': 'A checked reported account',
                  'reading': {'level': 'curated', 'source_url': 'https://example.org/checked-account',
                              'findings': 'The checked account describes a different question.'}}
        records = [self.record, second]
        self.weekly_records = records
        self.issue['sources'].append({'id': second['url'], 'title': second['title'],
                                      'url': second['url'], 'kind': 'nonacademic'})
        self.issue['signals'][0]['source_ids'].append(second['url'])
        spec = {'id': 'weekly-question', 'kind': 'weekly_comparison',
                'title': 'Which outcomes can these sources speak to?',
                'description': 'Different evidence informs different questions.',
                'headers': ['Question', 'Contribution', 'Limit'],
                'rows': [['Performance', 'A checked study.', 'A specific task.'],
                         ['Experience', 'A reported account.', 'A personal recollection.']],
                'caption': 'An editorial comparison, not a pooled effect.',
                'row_source_ids': [[self.record['doi']], [second['url']]],
                'sources': [{'id': row.get('doi') or row['url'], 'reading_sha256': weekly_reading_digest(row),
                             'locator': 'Findings and limits.', 'attribution': row['title']} for row in records]}
        spec['review'] = {'kind': 'source-checked-editorial', 'status': 'accepted',
                          'payload_sha256': weekly_visual_digest(spec)}
        self.issue['visual_selection'] = {'version': 1, 'overview': ['weekly:weekly-question'],
                                          'sections': {'signal-1': []}, 'visuals': [spec]}
        self.publish_fixture()
        self.manifest['evidence_visuals'] = edition_evidence_visuals(self.issue, records)
        plan = edition_visual_plan(self.issue, records)
        self.manifest['edition_visuals'] = plan
        self.weekly_figure = render_weekly_visual(plan['visuals']['weekly:weekly-question'])
        self.pages[self.url] += self.weekly_figure.encode()
        self.pages[BASE + 'newsletter.html'] = self.pages[self.url]
        cards = []
        for record in records:
            raw = encoded(article(record))
            path = 'data/reader/articles/' + sha256(raw).hexdigest() + '.json'
            self.pages[BASE + path] = raw
            cards.append({'doi': record.get('doi'), 'url': record['url'], 'article_payload': path})
        raw = encoded(cards)
        path = 'data/reader/indexes/' + sha256(raw).hexdigest() + '.json'
        self.pages[BASE + path] = raw
        self.manifest['index_url'] = path
        self.pages[BASE + 'data/reader-manifest.json'] = encoded(self.manifest)

    def test_weekly_selection_and_all_bound_readings_are_verified_separately(self):
        self.weekly_fixture()
        result = self.verify()
        self.assertEqual(result['evidence_visuals_verified'], 1)
        self.assertEqual(result['evidence_figures_verified'], 1)
        self.assertEqual(result['evidence_article_visuals_verified'], 1)
        self.assertEqual(result['evidence_weekly_sources_verified'], 2)
        self.assertNotIn(self.figure, self.pages[self.url].decode())

    def test_missing_weekly_plan_cannot_pass_because_article_visuals_exist(self):
        self.weekly_fixture()
        stale = deepcopy(self.manifest)
        stale.pop('edition_visuals')
        self.pages[BASE + 'data/reader-manifest.json'] = encoded(stale)
        with self.assertRaisesRegex(ValueError, 'weekly_visual_selection_mismatch'):
            self.verify()

    def test_weekly_cells_and_source_links_must_match_the_checked_comparison(self):
        self.weekly_fixture()
        for replacement in ('A different conclusion.', 'https://example.org/other'):
            original = self.pages[self.url]
            old = b'A specific task.' if replacement.startswith('A ') else b'https://example.org/checked-account'
            self.pages[self.url] = original.replace(old, replacement.encode())
            with self.assertRaisesRegex(ValueError, 'evidence_content_mismatch'):
                self.verify()
            self.pages[self.url] = original


    def test_withdrawn_intended_weekly_comparison_is_not_completed_prose(self):
        self.weekly_fixture()
        changed = deepcopy(self.weekly_records)
        changed[1]['reading']['findings'] = 'A corrected account requires another visual review.'
        held = edition_visual_plan(self.issue, changed)
        self.assertEqual(held['overview'], [])
        self.assertEqual(held['held'][0]['id'], 'weekly:weekly-question')
        self.manifest['edition_visuals'] = held
        self.pages[BASE + 'data/reader-manifest.json'] = encoded(self.manifest)
        self.pages[self.url] = self.pages[self.url].replace(self.weekly_figure.encode(), b'')
        self.pages[BASE + 'newsletter.html'] = self.pages[self.url]
        with self.assertRaisesRegex(ValueError, 'unresolved_weekly_visual_selection'):
            self.verify()
        # Restoring the checked reading restores the intended figure and completion.
        self.weekly_fixture()
        self.assertEqual(self.verify()['evidence_weekly_sources_verified'], 2)


    def test_new_unreviewed_empty_selection_cannot_be_reported_complete(self):
        self.weekly_fixture()
        self.issue['visual_selection'].update(overview=[], visuals=[], review={
            'status': 'needs_review', 'rationale': 'The weekly visual choice has not been made.'})
        pending = edition_visual_plan(self.issue, self.weekly_records)
        self.assertEqual(pending['held'][0]['id'], 'weekly:selection')
        # Exercise the live evidence boundary independently of changed edition metadata.
        from verify_publication import verify_evidence
        expected = {'evidence_visuals': self.manifest['evidence_visuals'], 'edition_visuals': pending}
        live = dict(self.manifest, edition_visuals=pending)
        with self.assertRaisesRegex(ValueError, 'unresolved_weekly_visual_selection'):
            verify_evidence(expected, live, self.issue, '', BASE, self.pages.__getitem__)
        self.issue['visual_selection']['review'] = {
            'status': 'accepted', 'rationale': 'The shared question is fully explained in concise prose.'}
        accepted = edition_visual_plan(self.issue, self.weekly_records)
        expected['edition_visuals'] = accepted
        live['edition_visuals'] = accepted
        self.pages[BASE + 'newsletter.html'] = b''
        result = verify_evidence(expected, live, self.issue, '', BASE, self.pages.__getitem__)
        self.assertEqual(result['evidence_visuals_verified'], 0)
        self.assertEqual(result['evidence_article_visuals_verified'], 1)


if __name__ == '__main__':
    unittest.main()
