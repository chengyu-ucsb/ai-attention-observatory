"""Verify the actual live manifest, permanent edition and feed after deployment."""
from __future__ import annotations
import argparse
from collections import Counter
from datetime import date
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import time
from urllib.request import Request,urlopen
from urllib.parse import urljoin, urlsplit
import re
import xml.etree.ElementTree as ET
from build_reader import encoded
from build_newsletter import ATOM, CONTENT, json_feed, rss_item
from edition_visuals import (edition_evidence_visuals, edition_visual_plan, public_visual_record,
                            render_evidence_visual, render_weekly_visual)

BASE='https://chengyu-ucsb.github.io/ai-attention-observatory/'


class LiveContentMismatch(ValueError):
    """A retrieved publication artifact differs from the expected edition."""


def fetch(url):
    request=Request(url,headers={'Cache-Control':'no-cache','User-Agent':'ObservatoryPublicationVerifier/1.0'})
    with urlopen(request,timeout=20) as response:return response.read(4_000_000)


def evidence_expectations(issue, root):
    """Use the freshly screened library, independently of the live manifest."""
    root = Path(root)
    sources = issue.get('sources') or []
    evidence = {}
    records = []
    if sources:
        path = root / 'data/public-library.json'
        if not path.is_file():
            raise ValueError('evidence_verification_library_missing')
        records = json.loads(path.read_text())
        if not isinstance(records, list) or any(not isinstance(row, dict) for row in records):
            raise ValueError('evidence_verification_library_invalid')
        counts = Counter(row.get('doi') or row.get('url') for row in records)
        missing = [source.get('id') for source in sources
                   if not source.get('id') or counts[source['id']] != 1]
        if missing:
            raise ValueError('evidence_verification_source_missing_or_ambiguous: ' + ', '.join(map(str, missing)))
        evidence = edition_evidence_visuals(issue, records)
    plan = edition_visual_plan(issue, records, evidence=evidence)
    assets = {}
    if evidence or plan['visuals']:
        for name in ('app.js', 'styles.css'):
            path = root / name
            if not path.is_file():
                raise ValueError('evidence_verification_renderer_missing: ' + name)
            assets[name] = sha256(path.read_bytes()).hexdigest()
    return {'evidence_visuals': evidence, 'edition_visuals': plan,
            'evidence_renderer_sha256': assets}


def evidence_digest(expected):
    """A repair identity separate from the unchanged source and edition hashes."""
    return sha256(encoded({key: expected.get(key, {}) for key in
                           ('evidence_visuals', 'edition_visuals', 'evidence_renderer_sha256')})).hexdigest()


class EvidencePage(HTMLParser):
    def __init__(self):
        super().__init__()
        self.figures = 0
        self.assets = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'figure' and 'edition-evidence' in (attrs.get('class') or '').split():
            self.figures += 1
        if tag == 'script' and attrs.get('src'):
            self.assets.append(attrs['src'])
        if tag == 'link' and 'stylesheet' in (attrs.get('rel') or '').split() and attrs.get('href'):
            self.assets.append(attrs['href'])


def check_evidence_html(content, issue, evidence, surface, plan=None):
    fragments = Counter()
    if plan is None:
        choices = [[identity for identity in dict.fromkeys(section.get('source_ids', []))
                    if identity in evidence]
                   for section in issue.get('signals', []) + issue.get('supplements', [])]
        visuals = evidence
    else:
        choices = list(plan['sections'].values())
        if plan['mode'] == 'editorial':
            choices = [plan['overview']] + choices
        visuals = plan['visuals']
    for keys in choices:
        for identity in keys:
            record = visuals[identity]
            fragment = (render_weekly_visual(record) if record.get('kind') == 'weekly_synthesis'
                        else render_evidence_visual(record))
            if not fragment:
                raise ValueError('invalid_expected_evidence_visual: ' + identity)
            fragments[fragment] += 1
    parsed = EvidencePage()
    parsed.feed(content)
    if parsed.figures != sum(fragments.values()):
        raise LiveContentMismatch(surface + '_evidence_count_mismatch')
    if any(content.count(fragment) != count for fragment, count in fragments.items()):
        raise LiveContentMismatch(surface + '_evidence_content_mismatch')
    return sum(fragments.values())

def immutable_reader_json(path, folder, base, reader):
    match = re.fullmatch(r'data/reader/' + folder + r'/([0-9a-f]{64})[.]json', str(path))
    if not match:
        raise ValueError('unrecognized_live_reader_' + folder + '_url')
    raw = reader(urljoin(base, path))
    if sha256(raw).hexdigest() != match[1]:
        raise LiveContentMismatch('live_reader_' + folder + '_hash_mismatch')
    return json.loads(raw)


def verify_evidence(expected, live, issue, permanent_html, base, reader):
    evidence = expected.get('evidence_visuals', {})
    actual = live.get('evidence_visuals', {})
    if not isinstance(evidence, dict) or not isinstance(actual, dict):
        raise ValueError('unrecognized_evidence_manifest')
    if actual != evidence:
        raise LiveContentMismatch('deployed_evidence_manifest_mismatch')
    plan = expected.get('edition_visuals')
    if plan is not None and plan.get('held'):
        raise ValueError('unresolved_weekly_visual_selection: ' + ', '.join(
            entry['id'] for entry in plan['held']))
    if plan is not None and live.get('edition_visuals') != plan:
        raise LiveContentMismatch('deployed_weekly_visual_selection_mismatch')
    figure_count = check_evidence_html(permanent_html, issue, evidence, 'permanent_edition', plan)
    weekly_sources = {}
    if plan is not None:
        for record in plan['visuals'].values():
            if record.get('kind') == 'weekly_synthesis':
                for source in record['source_links']:
                    weekly_sources[source['id']] = source
    if evidence or (plan is not None and plan['visuals']):
        preview = reader(urljoin(base, 'newsletter.html')).decode('utf-8')
        check_evidence_html(preview, issue, evidence, 'newsletter', plan)

        cards = immutable_reader_json(live['index_url'], 'indexes', base, reader)
        if not isinstance(cards, list) or any(not isinstance(card, dict) for card in cards):
            raise ValueError('unrecognized_live_reader_index')
        for identity in set(evidence) | set(weekly_sources):
            matches = [card for card in cards if (card.get('doi') or card.get('url')) == identity]
            if len(matches) != 1:
                raise LiveContentMismatch('live_evidence_article_missing: ' + identity)
            page = immutable_reader_json(matches[0].get('article_payload'), 'articles', base, reader)
            if not isinstance(page, dict) or (page.get('doi') or page.get('url')) != identity:
                raise LiveContentMismatch('live_evidence_article_identity_mismatch: ' + identity)
            if identity in evidence:
                if not isinstance(page.get('visual'), dict):
                    raise LiveContentMismatch('live_evidence_article_visual_missing: ' + identity)
                if public_visual_record(page, page['visual']) != evidence[identity]:
                    raise LiveContentMismatch('live_evidence_article_mismatch: ' + identity)
            if identity in weekly_sources and page.get('title') != weekly_sources[identity]['title']:
                raise LiveContentMismatch('live_weekly_source_title_mismatch: ' + identity)

    assets = expected.get('evidence_renderer_sha256', {})
    if assets:
        page = EvidencePage()
        page.feed(reader(base).decode('utf-8'))
        for name, digest in assets.items():
            target = urljoin(base, name)
            matches = [urljoin(base, src) for src in page.assets
                       if urlsplit(urljoin(base, src))._replace(query='', fragment='').geturl() == target]
            if len(matches) != 1:
                raise LiveContentMismatch('live_evidence_renderer_not_loaded: ' + name)
            if sha256(reader(matches[0])).hexdigest() != digest:
                raise LiveContentMismatch('live_evidence_renderer_mismatch: ' + name)
    selected = plan['visuals'] if plan is not None else evidence
    return {'evidence_status': 'accepted_visuals_verified' if selected else 'no_accepted_visuals',
            'evidence_visuals_verified': len(selected), 'evidence_figures_verified': figure_count,
            'evidence_article_visuals_verified': len(evidence),
            'evidence_weekly_sources_verified': len(weekly_sources),
            'evidence_sha256': evidence_digest(expected)}


def verify(expected,base=BASE,reader=fetch,*,approved_issue=None):
    live=json.loads(reader(urljoin(base,'data/reader-manifest.json')))
    if not isinstance(live, dict) or not all(live.get(key) for key in ('edition_id', 'edition_sha256', 'reader_sha256', 'index_url')):
        raise ValueError('unrecognized_live_manifest')
    if live.get('edition_id')!=expected.get('edition_id') or live.get('edition_sha256')!=expected.get('edition_sha256') or live.get('index_url')!=expected.get('index_url'):
        raise LiveContentMismatch('deployed_manifest_mismatch')
    reader_hash = sha256(encoded(live.get('issue', {}))).hexdigest()
    if (reader_hash != live.get('reader_sha256') or reader_hash != expected.get('reader_sha256')):
        raise LiveContentMismatch('deployed_reader_hash_invalid')
    edition=live.get('edition_id')
    if not edition:raise ValueError('no_published_edition')
    permanent=urljoin(base,'issues/'+edition+'.html')
    html=reader(permanent).decode('utf-8')
    if '<meta name="observatory-edition-sha256" content="' not in html:
        raise ValueError('unrecognized_live_edition_page')
    import html as html_tools
    if live['issue'].get('headline','') not in html_tools.unescape(html):
        raise LiveContentMismatch('permanent_edition_mismatch')
    if '<meta name="observatory-edition-sha256" content="'+live['edition_sha256']+'">' not in html:
        raise LiveContentMismatch('permanent_edition_hash_mismatch')
    if approved_issue is None:
        archive = Path(__file__).resolve().parents[1] / 'data' / 'approved-issues'
        approved_issue = json.loads((archive / (date.fromisoformat(edition).isoformat()+'.json')).read_text())
    if sha256(encoded(approved_issue)).hexdigest() != live['edition_sha256']:
        raise ValueError('approved_edition_hash_mismatch')

    expected_rss = rss_item(approved_issue)
    feed = ET.fromstring(reader(urljoin(base, 'issue-feed.xml')))
    if feed.tag != 'rss' or feed.find('channel') is None:
        raise ValueError('unrecognized_live_rss_feed')
    first = feed.find('./channel/item')
    if first is None or any(first.findtext(key) != expected_rss.findtext(key) for key in ('guid', 'link')):
        raise LiveContentMismatch('published_feed_entry_missing_or_not_first')
    fields = ('title', 'description', 'pubDate', f'{{{ATOM}}}updated', f'{{{CONTENT}}}encoded')
    if any(first.findtext(key) != expected_rss.findtext(key) for key in fields):
        raise LiveContentMismatch('published_rss_feed_content_mismatch')

    structured = json.loads(reader(urljoin(base, 'data/issue-feed.json')))
    if not isinstance(structured, dict) or not isinstance(structured.get('items'), list):
        raise ValueError('unrecognized_live_json_feed')
    items = structured['items']
    expected_json = json_feed([approved_issue])['items'][0]
    if not items or items[0] != expected_json or expected_json['_observatory'] != live['issue']:
        raise LiveContentMismatch('published_feed_content_mismatch')
    evidence_result = verify_evidence(expected, live, approved_issue, html, base, reader)
    return {'status':'live_verified','edition_id':edition,'permanent_url':permanent,
            'edition_sha256':live['edition_sha256'],
            'publication_window':live['issue'].get('publication_window'), **evidence_result}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--manifest',type=Path,required=True)
    parser.add_argument('--base-url',default=BASE)
    args=parser.parse_args();expected=json.loads(args.manifest.read_text())
    root = Path(__file__).resolve().parents[1]
    approved = json.loads((root / 'data/approved-issues' / (expected['edition_id'] + '.json')).read_text())
    expected.update(evidence_expectations(approved, root))
    for attempt in range(6):
        try:
            print(json.dumps(verify(expected,args.base_url,approved_issue=approved)));return
        except Exception:
            if attempt==5:raise SystemExit('Live publication could not be verified against the deployed artifact.')
            time.sleep(10)


if __name__=='__main__':main()
