"""Reuse accepted article evidence in editions without copying editorial records.

Selection runs against the screened public library and the same source-binding
validator as article publication. This projection contains only the figure and
the minimal receipts needed by the browser renderer; edition copy stays frozen.
"""
from __future__ import annotations

from copy import deepcopy
import html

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
