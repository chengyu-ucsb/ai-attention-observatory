"""Reuse accepted article evidence in editions without copying editorial records.

Selection runs against the screened public library and the same source-binding
validator as article publication. This projection contains only the figure and
the minimal receipts needed by the browser renderer; edition copy stays frozen.
"""
from __future__ import annotations

from copy import deepcopy
import html
import json
import re
from hashlib import sha256
from original_readings import publication_digest

from build_visuals import (REVIEWED_KINDS, reviewed_visual, safe_source_url,
                           valid_visual_structure, visual_digest)

DISPLAY_FIELDS = (
    'id', 'kind', 'doi', 'record_url', 'reading_id', 'title', 'description',
    'caption', 'headers', 'rows', 'layout', 'chart', 'basis', 'steps', 'nodes',
    'edges', 'rights',
)
SOURCE_FIELDS = (
    'url', 'version', 'sha256', 'locator', 'attribution', 'notes_sha256',
    'indexed_url', 'extraction_sha256', 'checked_url', 'checked_bytes_sha256',
)
READING_FIELDS = (
    'level', 'original_summary', 'original_summary_id', 'source_url',
    'source_version', 'source_sha256',
)


def pick(value, fields):
    return {key: deepcopy(value[key]) for key in fields if key in value}


def public_visual_record(record, visual):
    """Keep display data and source receipts; omit article bodies and review notes."""
    spec = pick(visual, DISPLAY_FIELDS)
    spec['source'] = pick(visual.get('source') or {}, SOURCE_FIELDS)
    spec['review'] = pick(visual.get('review') or {}, ('kind', 'status', 'payload_sha256'))
    # Unknown non-display fields must not be smuggled into this public export.
    # Removing them changes the bound payload, so hold that figure for a schema update.
    if visual_digest(spec) != visual.get('review', {}).get('payload_sha256'):
        return None
    page = pick(record, ('title', 'doi', 'url', 'kind'))
    page['visual'] = spec
    page['reading'] = pick(record.get('reading') or {}, READING_FIELDS)
    if visual.get('reading_id') == 'verified-notes':
        page['verified_article_review'] = pick(record.get('verified_article_review') or {},
            ('fulltext_url', 'source_version', 'note_sha256', 'source_checked', 'original_paraphrases_only'))
    elif visual.get('reading_id') == 'editorial-notes':
        page['source_review'] = pick(record.get('source_review') or {},
            ('source_url', 'source_checked', 'note_sha256'))
    elif visual.get('reading_id') == 'checked-extraction':
        page['visual_extraction_receipt'] = pick(record.get('visual_extraction_receipt') or {},
            ('sha256', 'indexed_url', 'source_url'))
        page['analysis'] = pick(record.get('analysis') or {}, ('fulltext_url',))
    return page


def edition_evidence_visuals(issue, records):
    """Return current checked figures for exact identities in a published edition."""
    if issue.get('status') != 'published':
        return {}
    by_id = {}
    for record in records or []:
        identity = record.get('doi') or record.get('url')
        if identity:
            by_id.setdefault(identity, []).append(record)
    selected = {}
    for source in issue.get('sources', []):
        identity = source.get('id')
        matches = by_id.get(identity, [])
        if not identity or len(matches) != 1:
            continue
        record = matches[0]
        if (not source.get('title') or source['title'] != record.get('title')
                or (record.get('reading') or {}).get('level') in (None, 'citation_only')):
            continue
        displayed = record.get('visual') or {}
        if displayed.get('kind') not in REVIEWED_KINDS:
            continue
        checked = reviewed_visual(record)
        if checked is None or checked != displayed:
            continue
        page = public_visual_record(record, checked)
        if page is not None:
            selected[identity] = page
    return selected


WEEKLY_FIELDS = ('id', 'kind', 'title', 'description', 'headers', 'rows', 'caption',
                 'row_source_ids', 'sources')
WEEKLY_SOURCE_FIELDS = ('id', 'reading_sha256', 'locator', 'attribution')


def weekly_visual_digest(spec):
    """Bind the editorial display and all source receipts, excluding review notes."""
    return sha256(json.dumps({k: v for k, v in spec.items() if k != 'review'},
                            ensure_ascii=False, sort_keys=True,
                            separators=(',', ':')).encode()).hexdigest()


def weekly_reading_digest(record):
    """Use the same reading identity as the reviewed-edition correction boundary."""
    note = record.get('original_reading')
    if note:
        return publication_digest(note)
    return sha256(json.dumps(record.get('reading'), ensure_ascii=False,
                             sort_keys=True).encode()).hexdigest()


def valid_weekly_visual_structure(spec):
    """A qualitative, attributed comparison; never a pooled scale or effect chart."""
    def text(value, maximum=600):
        return isinstance(value, str) and bool(value.strip()) and len(value) <= maximum
    if not isinstance(spec, dict) or set(spec) != set(WEEKLY_FIELDS) | {'review'}:
        return False
    if (spec.get('kind') != 'weekly_comparison'
            or not re.fullmatch(r'[a-z][a-z0-9-]{0,59}', str(spec.get('id', '')))
            or not all(text(spec.get(key)) for key in ('title', 'description', 'caption'))):
        return False
    headers, rows = spec.get('headers'), spec.get('rows')
    if (not isinstance(headers, list) or not 2 <= len(headers) <= 4
            or not all(text(value, 100) for value in headers)
            or not isinstance(rows, list) or not 2 <= len(rows) <= 6
            or not all(isinstance(row, list) and len(row) == len(headers)
                       and all(text(value, 300) for value in row) for row in rows)):
        return False
    sources = spec.get('sources')
    if (not isinstance(sources, list) or not 2 <= len(sources) <= 12
            or not all(isinstance(source, dict) and set(source) == set(WEEKLY_SOURCE_FIELDS)
                       and all(text(source.get(key)) for key in ('id', 'locator', 'attribution'))
                       and isinstance(source.get('reading_sha256'), str)
                       and re.fullmatch(r'[0-9a-f]{64}', source['reading_sha256'])
                       for source in sources)):
        return False
    ids = {source['id'] for source in sources}
    bindings = spec.get('row_source_ids')
    if (len(ids) != len(sources) or not isinstance(bindings, list) or len(bindings) != len(rows)
            or not all(isinstance(keys, list) and keys and all(isinstance(key, str) for key in keys)
                       and len(keys) == len(set(keys)) and set(keys) <= ids for keys in bindings)
            or set(key for keys in bindings for key in keys) != ids):
        return False
    review = spec.get('review') or {}
    return (isinstance(review, dict) and review.get('kind') == 'source-checked-editorial'
            and review.get('status') == 'accepted'
            and review.get('payload_sha256') == weekly_visual_digest(spec))


def weekly_visual_record(spec, issue, records):
    """A changed, ambiguous or withdrawn reading withdraws the weekly comparison."""
    if not valid_weekly_visual_structure(spec):
        return None
    shelf = {source.get('id'): source for source in issue.get('sources', [])}
    by_id = {}
    for record in records or []:
        by_id.setdefault(record.get('doi') or record.get('url'), []).append(record)
    links = []
    for source in spec['sources']:
        identity = source['id']
        matches = by_id.get(identity, [])
        if identity not in shelf or len(matches) != 1:
            return None
        record = matches[0]
        reading = record.get('reading') or {}
        if (record.get('title') != shelf[identity].get('title')
                or reading.get('level') in (None, 'citation_only')
                or weekly_reading_digest(record) != source['reading_sha256']):
            return None
        original = (record.get('original_reading') or {}).get('source') or {}
        url = original.get('url') or reading.get('source_url') or shelf[identity].get('source_url') or shelf[identity].get('url')
        if not safe_source_url(url):
            return None
        links.append({'id': identity, 'url': url, 'title': record['title'],
                      'attribution': source['attribution'], 'locator': source['locator']})
    public = pick(spec, WEEKLY_FIELDS)
    public['review'] = pick(spec['review'], ('kind', 'status', 'payload_sha256'))
    return {'kind': 'weekly_synthesis', 'visual': public, 'source_links': links}


def edition_visual_plan(issue, records, *, evidence=None):
    """Separate a newsletter's editorial visual choices from its article figures.

    Old editions keep their published selection behavior. An explicit plan never
    falls back to unrelated article figures when a chosen comparison is held.
    """
    article = edition_evidence_visuals(issue, records) if evidence is None else evidence
    sections = [('signal-' + str(index), section)
                for index, section in enumerate(issue.get('signals', []), 1)]
    sections += [('edition-supplement-' + str(index), section)
                 for index, section in enumerate(issue.get('supplements', []), 1)]
    selection = issue.get('visual_selection')
    if issue.get('status') != 'published':
        return {'version': 1, 'mode': 'editorial' if selection is not None else 'article_legacy',
                'overview': [], 'sections': {name: [] for name, _ in sections}, 'visuals': {}, 'held': []}
    if selection is None:
        grouped = {name: list(dict.fromkeys(key for key in section.get('source_ids', [])
                                           if key in article)) for name, section in sections}
        first = next((keys[0] for keys in grouped.values() if keys), None)
        return {'version': 1, 'mode': 'article_legacy', 'overview': [first] if first else [],
                'sections': grouped, 'visuals': article, 'held': []}
    if (not isinstance(selection, dict) or not {'version', 'overview', 'sections', 'visuals'} <= set(selection)
            or set(selection) - {'version', 'overview', 'sections', 'visuals', 'review'}
            or selection.get('version') != 1 or not isinstance(selection.get('sections'), dict)
            or set(selection['sections']) != {name for name, _ in sections}
            or not isinstance(selection.get('visuals'), list)):
        raise ValueError('Invalid weekly visual selection contract')
    decision = selection.get('review')
    if 'review' in selection and (not isinstance(decision, dict)
            or set(decision) != {'status', 'rationale'}
            or decision.get('status') not in ('needs_review', 'accepted')
            or not isinstance(decision.get('rationale'), str)
            or not decision['rationale'].strip() or len(decision['rationale']) > 1000):
        raise ValueError('Weekly visual choice needs a review status and specific rationale')
    selection_holds = ([{'id': 'weekly:selection', 'reason': 'editorial_selection_review_pending'}]
                       if decision and decision['status'] == 'needs_review' else [])
    known = {source.get('id') for source in issue.get('sources', [])}
    declared = set()
    accepted = dict(article)
    for spec in selection['visuals']:
        if not isinstance(spec, dict) or not isinstance(spec.get('id'), str):
            raise ValueError('Weekly comparison requires a stable visual ID')
        key = 'weekly:' + spec['id']
        if key in declared or key in known:
            raise ValueError('Duplicate weekly visual ID')
        declared.add(key)
        projected = weekly_visual_record(spec, issue, records)
        if projected is not None:
            accepted[key] = projected
    known |= declared
    choices = [selection.get('overview')] + list(selection['sections'].values())
    if not all(isinstance(keys, list) and len(keys) <= 3
               and all(isinstance(key, str) and key in known for key in keys)
               and len(keys) == len(set(keys)) for keys in choices):
        raise ValueError('Weekly visual selection names an unknown or duplicate figure')
    used = set(key for keys in choices for key in keys)
    if declared - used:
        raise ValueError('Weekly visual selection contains an unused comparison')
    return {'version': 1, 'mode': 'editorial',
            'overview': [key for key in selection['overview'] if key in accepted],
            'sections': {name: [key for key in keys if key in accepted]
                         for name, keys in selection['sections'].items()},
            'visuals': {key: accepted[key] for key in sorted(used) if key in accepted},
            'held': selection_holds + [{'id': key, 'reason': ('weekly_comparison_requires_source_or_display_review'
                                          if key in declared else 'selected_article_figure_requires_review')}
                     for key in sorted(used - accepted.keys())]}


def render_weekly_visual(record):
    spec = record.get('visual') or {}
    links = record.get('source_links') or []
    if (record.get('kind') != 'weekly_synthesis' or not valid_weekly_visual_structure(spec)
            or {source.get('id') for source in links} != {source['id'] for source in spec['sources']}
            or not all(safe_source_url(source.get('url')) for source in links)):
        return ''
    numbered = {source['id']: index for index, source in enumerate(links, 1)}
    head = ''.join('<th scope="col">' + esc(value) + '</th>' for value in spec['headers'])
    rows = []
    for row, keys in zip(spec['rows'], spec['row_source_ids']):
        references = ', '.join(str(numbered[key]) for key in keys)
        cells = '<th scope="row"><span class="weekly-cell-value">' + esc(row[0]) + '</span><span class="weekly-row-sources">Sources ' + references + '</span></th>'
        cells += ''.join('<td data-label="' + esc(label) + '">' + esc(value) + '</td>'
                         for label, value in zip(spec['headers'][1:], row[1:]))
        rows.append('<tr>' + cells + '</tr>')
    sources = ''.join('<li><a href="' + esc(source['url']) + '" title="' + esc(source['title'])
                      + '">' + esc(source['attribution']) + '</a><span> · '
                      + esc(source['locator']) + '</span></li>' for source in links)
    return ('<figure class="edition-evidence weekly-synthesis-visual" data-visual-id="' + esc(spec['id'])
            + '" data-weekly-visual="true"><p class="edition-evidence-kind">Across this week’s readings</p><h3>'
            + esc(spec['title']) + '</h3><p class="edition-evidence-intro">' + esc(spec['description'])
            + '</p><div class="edition-evidence-table"><table><thead><tr>' + head
            + '</tr></thead><tbody>' + ''.join(rows) + '</tbody></table></div><figcaption><p>'
            + esc(spec['caption']) + '</p><ol class="weekly-visual-sources">' + sources
            + '</ol></figcaption></figure>')


def plan_visual_html(plan, location):
    keys = plan.get('overview', []) if location == 'overview' else plan.get('sections', {}).get(location, [])
    return ''.join(render_weekly_visual(plan['visuals'][key])
                   if plan['visuals'][key].get('kind') == 'weekly_synthesis'
                   else render_evidence_visual(plan['visuals'][key]) for key in keys)


def esc(value):
    return html.escape(str(value), quote=True)


def comparison_table(headers, rows, caption=''):
    head = ''.join('<th scope="col">' + esc(value) + '</th>' for value in headers)
    body = []
    for row in rows:
        cells = '<th scope="row">' + esc(row[0]) + '</th>'
        cells += ''.join('<td data-label="' + esc(label) + '">' + esc(value) + '</td>'
                         for label, value in zip(headers[1:], row[1:]))
        body.append('<tr>' + cells + '</tr>')
    return ('<div class="edition-evidence-table"><table>'
            + ('<caption>' + esc(caption) + '</caption>' if caption else '')
            + '<thead><tr>' + head + '</tr></thead><tbody>'
            + ''.join(body) + '</tbody></table></div>')


def comparison_content(spec):
    headers, rows = spec['headers'], spec['rows']
    if spec.get('chart'):
        chart = spec['chart']
        bars = []
        for row in rows:
            series = []
            for index, value in enumerate(row[1:], 1):
                width = float(value) / chart['maximum'] * 100
                series.append(
                    '<div class="edition-evidence-bar">'
                    + '<span class="edition-evidence-series">' + esc(headers[index]) + '</span>'
                    + '<span class="edition-evidence-track" aria-hidden="true"><span class="edition-evidence-fill series-'
                    + str(index) + '" style="width:' + format(width, '.4f') + '%"></span></span>'
                    + '<strong class="edition-evidence-value">' + esc(value) + '</strong></div>')
            bars.append('<div class="edition-evidence-group"><h4>' + esc(row[0])
                        + '</h4>' + ''.join(series) + '</div>')
        scale = 'Scale: 0–' + str(chart['maximum']) + ' ' + chart['unit']
        return ('<div class="edition-evidence-bars">' + ''.join(bars) + '</div>'
                + '<p class="edition-evidence-scale">' + esc(scale) + '</p>'
                + '<details class="edition-evidence-values"><summary>Read exact values</summary>'
                + comparison_table(headers, rows, 'Reported values · ' + chart['unit']) + '</details>')
    if spec.get('layout') == 'cards':
        cards = []
        for row in rows:
            details = ''.join('<dt>' + esc(label) + '</dt><dd>' + esc(value) + '</dd>'
                              for label, value in zip(headers[1:], row[1:]))
            cards.append('<div class="edition-evidence-card"><h4>' + esc(row[0])
                         + '</h4><dl>' + details + '</dl></div>')
        return '<div class="edition-evidence-cards">' + ''.join(cards) + '</div>'
    return comparison_table(headers, rows)


def render_evidence_visual(record):
    """Render the accepted specification as native, responsive, printable HTML."""
    spec = record.get('visual') or {}
    source = spec.get('source') or {}
    if (spec.get('kind') not in REVIEWED_KINDS or not valid_visual_structure(spec)
            or not safe_source_url(source.get('url'))
            or spec.get('review', {}).get('payload_sha256') != visual_digest(spec)):
        return ''
    if spec['kind'] == 'reviewed_comparison':
        label = 'Reported values' if spec.get('chart') else 'A closer comparison'
        content = comparison_content(spec)
    elif spec['kind'] == 'reviewed_sequence':
        label = 'Study procedure' if spec['basis'] == 'study_procedure' else 'Proposed process'
        content = '<ol class="edition-evidence-steps">' + ''.join(
            '<li><h4>' + esc(step['title']) + '</h4><p>' + esc(step['detail']) + '</p></li>'
            for step in spec['steps']) + '</ol>'
    else:
        label = 'Proposed relationships'
        nodes = {node['id']: node for node in spec['nodes']}
        definitions = '<dl class="edition-evidence-definitions">' + ''.join(
            '<dt>' + esc(node['title']) + '</dt><dd>' + esc(node['detail']) + '</dd>'
            for node in spec['nodes']) + '</dl>'
        rows = [[nodes[edge['from']]['title'], edge['label'], nodes[edge['to']]['title']]
                for edge in spec['edges']]
        content = definitions + comparison_table(['From', 'Proposed connection', 'To'], rows)
    identity = record.get('doi') or record.get('url')
    attribution = source['attribution'] + ' · ' + source['locator']
    return ('<figure class="edition-evidence" data-visual-id="' + esc(spec['id'])
            + '" data-source-id="' + esc(identity) + '"><p class="edition-evidence-kind">' + esc(label)
            + '</p><h3>' + esc(spec['title']) + '</h3><p class="edition-evidence-intro">'
            + esc(spec['description']) + '</p>' + content
            + '<figcaption><p>' + esc(spec['caption']) + '</p><a href="' + esc(source['url'])
            + '">' + esc(attribution) + '</a></figcaption></figure>')


def section_evidence_visuals(section, evidence=None):
    evidence = evidence or {}
    seen = set()
    output = []
    for identity in section.get('source_ids', []):
        if identity in evidence and identity not in seen:
            seen.add(identity)
            output.append(render_evidence_visual(evidence[identity]))
    return ''.join(output)


EVIDENCE_STYLE = '''
.edition-evidence{margin:22px 0 28px;padding:24px;border:1px solid #dcc8cc;border-top:4px solid #b6001c;background:#fbf5f1;min-width:0}
.edition-evidence h3{font-size:var(--type-card);margin:0 0 12px}
.edition-evidence h4{font:600 var(--type-body)/1.4 var(--font-interface);margin:0 0 8px;overflow-wrap:break-word}
.edition-evidence-kind{font:600 var(--type-caption)/1.4 var(--font-interface);color:#a8001a;margin:0 0 8px}
.edition-evidence-intro{margin:0 0 20px}
.edition-evidence figcaption{margin-top:20px;padding-top:16px;border-top:1px solid #dcc8cc;font-size:var(--type-small);overflow-wrap:anywhere}
.edition-evidence figcaption p{margin:0 0 8px}
.edition-evidence-table{max-width:100%;overflow-x:auto}
.edition-evidence table{border-collapse:collapse;width:100%;table-layout:fixed;font-size:var(--type-body)}
.edition-evidence caption{text-align:left;margin-bottom:10px;font-size:var(--type-small)}
.edition-evidence :is(th,td){padding:12px 10px;text-align:left;vertical-align:top;border-bottom:1px solid #dcc8cc;overflow-wrap:break-word}
.edition-evidence thead th{background:#f0e3e4;font-weight:600}
.edition-evidence tbody th{font-weight:600}
.edition-evidence-cards{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}
.edition-evidence-card{background:#fffefa;border:1px solid #dcc8cc;padding:16px;min-width:0}
.edition-evidence-card dl{margin:0}.edition-evidence :is(dt){font-weight:600;margin:14px 0 4px}.edition-evidence :is(dd){margin:0}
.edition-evidence-steps{padding-left:26px;margin:0;display:grid;gap:18px}.edition-evidence-steps li{padding-left:8px}.edition-evidence-steps p{margin:0}
.edition-evidence-definitions{margin:0 0 20px}
.edition-evidence-bars{display:grid;gap:18px}.edition-evidence-group{min-width:0}
.edition-evidence-bar{display:grid;grid-template-columns:minmax(100px,1fr) minmax(80px,2fr) minmax(3ch,auto);align-items:center;gap:12px;margin:8px 0}
.edition-evidence-series{font-size:var(--type-body);overflow-wrap:break-word}
.edition-evidence-track{display:block;width:100%;height:18px;background:#e9dddd}
.edition-evidence-fill{display:block;height:100%;background:#b6001c}.edition-evidence-fill.series-2{background:#65585d}
.edition-evidence-value{font:600 var(--type-body)/1.4 var(--font-interface);font-variant-numeric:tabular-nums}
.edition-evidence-scale{font-size:var(--type-small);margin:16px 0 0}
.weekly-row-sources{display:block;margin-top:8px;font-weight:400;font-size:var(--type-small);color:#65585d}
.weekly-visual-sources{padding-left:24px;margin:12px 0 0}.weekly-visual-sources li{margin:8px 0}
.edition-evidence-values{margin:14px 0 0}.edition-evidence-values summary{padding-bottom:0}
@media(max-width:600px){
 .edition-evidence{padding:18px 14px;margin-inline:0}
 .edition-evidence-cards{grid-template-columns:minmax(0,1fr)}
 .edition-evidence-bar{grid-template-columns:minmax(0,1fr) auto;gap:6px 10px}
 .edition-evidence-series{grid-column:1/-1}.edition-evidence-track{min-width:0}
 .edition-evidence table,.edition-evidence tbody,.edition-evidence tr,.edition-evidence tbody :is(th,td){display:block}
 .edition-evidence thead{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
 .edition-evidence tbody tr{margin:12px 0;background:#fffefa;border:1px solid #dcc8cc}
 .edition-evidence tbody :is(th,td){border:0;padding:9px 12px}
 .edition-evidence tbody th{background:#f0e3e4}
 .edition-evidence [data-label]::before{content:attr(data-label);display:block;font-weight:600;margin-bottom:4px}
}
@media print{.edition-evidence{break-inside:avoid;background:white}.edition-evidence-values>*{display:block!important}.edition-evidence-fill{-webkit-print-color-adjust:exact;print-color-adjust:exact}}
'''
