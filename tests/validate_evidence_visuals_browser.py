"""Check the rebuilt public readings and the decisions introduced by a visual review."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import quote

from playwright.sync_api import expect, sync_playwright
from validate_observatory_browser import ROOT, server

sys.path.insert(0, str(ROOT / 'scripts'))
from article_art import canonical_identity
from build_visuals import REVIEWED_KINDS, visual_digest


def data(name, ref=None):
    path = f'data/{name}.json'
    if ref:
        return json.loads(subprocess.check_output(['git', 'show', f'{ref}:{path}'], cwd=ROOT))
    return json.loads((ROOT / path).read_text())


def changed_decisions(base, public):
    """A new decision must survive the actual builder, including its receipt checks."""
    registry = data('reviewed-visuals')
    previous = data('reviewed-visuals', base)
    articles = data('reading-review')['articles']
    deferred = {row['id']: row for row in data('visual-work-queue')['deferred']}
    changed = set()
    for entry in registry['visuals']:
        if entry in previous['visuals']:
            continue
        key = canonical_identity({'doi': entry.get('doi'), 'url': entry.get('record_url')})
        expected = visual_digest(entry)
        assert entry.get('review', {}).get('payload_sha256') == expected, (
            f'{key}: verify these exact labels, numbers, caption and source before recording {expected}')
        assert public[key].get('visual') == entry, f'New visual failed source or display validation: {key}'
        changed.add(key)
    for key, entry in registry['text_only'].items():
        if entry != previous['text_only'].get(key):
            result = articles[key]['visual']
            assert result['reason'] == 'editor_selected_prose' and result['decision'] == entry['reason'], key
            changed.add(key)
    earlier_holds = data('visual-work-state', base)['holds']
    for key, hold in data('visual-work-state')['holds'].items():
        if hold != earlier_holds.get(key):
            assert key in deferred and deferred[key]['source_fingerprint'] == hold['source_fingerprint'], key
            changed.add(key)
    return changed


def check_figure(page, figure, visual):
    expect(figure.locator('h3')).to_have_text(visual['title'])
    expect(figure.locator('.figure-intro')).to_have_text(visual['description'])
    caption = figure.locator('figcaption')
    expect(caption).to_contain_text(visual['caption'])
    expect(caption.locator('a')).to_have_attribute('href', visual['source']['url'])
    if visual['kind'] == 'reviewed_comparison':
        chart = visual.get('chart')
        if chart:
            values = [value for row in visual['rows'] for value in row[1:]]
            expect(figure.locator('.evidence-bar-value')).to_have_text(values)
            expect(figure.locator('.evidence-axis-unit')).to_have_text(chart['unit'])
            ratios = figure.locator('.evidence-bar-track').evaluate_all(
                '(tracks) => tracks.map(t => t.firstElementChild.getBoundingClientRect().width / t.getBoundingClientRect().width)')
            assert len(ratios) == len(values)
            for ratio, value in zip(ratios, values):
                assert abs(ratio - float(value) / chart['maximum']) < .01, (visual['id'], value)
        table = figure.locator('.reviewed-comparison-table')
        buttons = figure.locator('.evidence-view-button')
        if chart or visual.get('layout') == 'cards':
            expect(table).to_be_hidden()
            buttons.nth(1).press('Enter')
            expect(buttons.nth(1)).to_have_attribute('aria-pressed', 'true')
        expect(table).to_be_visible()
        if len(visual['headers']) == 3 and page.viewport_size['width'] <= 600:
            fits = figure.locator('.reviewed-table-scroll').evaluate(
                '(region) => region.scrollWidth <= region.clientWidth + 1')
            assert fits, f"Comparison columns require horizontal scrolling: {visual['id']}"
        expect(table.locator('thead th')).to_have_text(visual['headers'])
        expect(table.locator('tbody tr')).to_have_count(len(visual['rows']))
        for index, row in enumerate(visual['rows']):
            expect(table.locator('tbody tr').nth(index).locator('th, td')).to_have_text(row)
        if chart or visual.get('layout') == 'cards':
            buttons.nth(0).press('Enter')
        page.emulate_media(media='print')
        expect(table).to_be_visible()
        expect(figure.locator('.evidence-view-choice')).to_be_hidden()
    elif visual['kind'] == 'reviewed_sequence':
        expect(figure.locator('.evidence-step h4')).to_have_text([s['title'] for s in visual['steps']])
        expect(figure.locator('.evidence-step p')).to_have_text([s['detail'] for s in visual['steps']])
    else:
        for index, node in enumerate(visual['nodes']):
            button = figure.locator('.evidence-model-node').nth(index)
            button.press('Enter')
            expect(button).to_have_attribute('aria-pressed', 'true')
            expect(figure.locator('.evidence-node-definition:visible p')).to_have_text(node['detail'])
        for edge in visual['edges']:
            expect(figure.locator('.evidence-model')).to_contain_text(edge['label'])
        page.emulate_media(media='print')
        expect(figure.locator('.evidence-node-definition:visible')).to_have_count(len(visual['nodes']))
    page.emulate_media(media='screen')


def check_weekly_figures(page, url, public, screenshots=None):
    """An accepted source visual must actually reach both weekly reading surfaces."""
    issue = data('public-featured-issue')
    if issue.get('status') != 'published':
        return
    manifest = json.loads((ROOT / 'data/reader-manifest.json').read_text())
    accepted = manifest.get('evidence_visuals', {})
    expected = {}
    for key, row in accepted.items():
        identity = canonical_identity(row)
        assert identity in public, f'Edition visual is outside the published library: {key}'
        assert visual_digest(row['visual']) == visual_digest(public[identity]['visual']), f'Duplicate or stale edition visual: {key}'
        expected[key] = row['visual']
    page.goto(url.rstrip('/') + '/#issue')
    expect(page.locator('#issue-section')).to_have_attribute('data-active-section', 'overview')
    cards = page.locator('#issue-takeaways .takeaway-card')
    expect(cards).to_have_count(len(issue.get('signals', [])))
    if cards.count():
        expect(cards.first.locator('.takeaway-summary')).to_be_visible()
        expect(cards.locator('.flip-toggle')).to_have_count(0)
    featured = next((key for signal in issue.get('signals', [])
                     for key in signal.get('source_ids', []) if key in expected), None)
    overview = page.locator('#issue-map .reviewed-evidence')
    if featured:
        expect(overview).to_have_count(1)
        expect(overview).to_be_visible()
        check_figure(page, overview, expected[featured])
        if screenshots:
            screenshots.mkdir(parents=True, exist_ok=True)
            overview.screenshot(path=screenshots / f'weekly-overview-{page.viewport_size["width"]}.png')
    else:
        expect(overview).to_have_count(0)
    if issue.get('signals'):
        page.locator('#issue-section [data-section="themes"]').click()
    for index, signal in enumerate(issue.get('signals', [])):
        page.locator(f'#issue-theme [data-section="{index}"]').click()
        panel = page.locator('#issue-signals > .issue-signal:visible')
        keys = [key for key in signal.get('source_ids', []) if key in expected]
        expect(panel.locator('.reviewed-evidence')).to_have_count(len(keys))
        for key in keys:
            figure = panel.locator(f'.reviewed-evidence[data-visual-id="{expected[key]["id"]}"]')
            expect(figure).to_be_visible()
            check_figure(page, figure, expected[key])
            if screenshots:
                name = hashlib.sha256(key.encode()).hexdigest()[:12]
                figure.screenshot(path=screenshots / f'weekly-theme-{index + 1}-{name}-{page.viewport_size["width"]}.png')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), ('weekly', index)
    if not expected:
        return
    page.goto(url.rstrip('/') + '/issues/' + issue['edition_date'] + '.html')
    sections = [('signal-' + str(index), section)
                for index, section in enumerate(issue.get('signals', []), 1)]
    sections += [('edition-supplement-' + str(index), section)
                 for index, section in enumerate(issue.get('supplements', []), 1)]
    for panel_id, section in sections:
        page.locator(f'#edition-section [data-edition-target="{panel_id}"]').press('Enter')
        panel = page.locator('#' + panel_id)
        expect(panel).to_be_visible()
        expect(page.locator('#edition-section')).to_have_attribute('data-active-section', panel_id)
        keys = list(dict.fromkeys(key for key in section.get('source_ids', []) if key in expected))
        expect(panel.locator('.edition-evidence')).to_have_count(len(keys))
        for key in keys:
            visual = expected[key]
            figure = panel.locator(f'[data-visual-id="{visual["id"]}"]')
            expect(figure).to_be_visible()
            expect(figure.locator('h3')).to_have_text(visual['title'])
            expect(figure.locator('.edition-evidence-intro')).to_have_text(visual['description'])
            expect(figure.locator('figcaption')).to_contain_text(visual['caption'])
            expect(figure.locator('figcaption a')).to_have_attribute('href', visual['source']['url'])
            if visual['kind'] == 'reviewed_comparison':
                if visual.get('chart'):
                    values = [value for row in visual['rows'] for value in row[1:]]
                    expect(figure.locator('.edition-evidence-value')).to_have_text(values)
                    figure.locator('.edition-evidence-values summary').press('Enter')
                if visual.get('layout') == 'cards' and not visual.get('chart'):
                    cards = figure.locator('.edition-evidence-card')
                    expect(cards).to_have_count(len(visual['rows']))
                    for index, row in enumerate(visual['rows']):
                        expect(cards.nth(index).locator('h4')).to_have_text(row[0])
                        expect(cards.nth(index).locator('dd')).to_have_text(row[1:])
                else:
                    table = figure.locator('table')
                    expect(table).to_be_visible()
                    expect(table.locator('thead th')).to_have_text(visual['headers'])
                    expect(table.locator('tbody tr')).to_have_count(len(visual['rows']))
                    for index, row in enumerate(visual['rows']):
                        expect(table.locator('tbody tr').nth(index).locator('th, td')).to_have_text(row)
            elif visual['kind'] == 'reviewed_sequence':
                expect(figure.locator('.edition-evidence-steps h4')).to_have_text([step['title'] for step in visual['steps']])
                expect(figure.locator('.edition-evidence-steps p')).to_have_text([step['detail'] for step in visual['steps']])
            else:
                expect(figure.locator('.edition-evidence-definitions dt')).to_have_text([node['title'] for node in visual['nodes']])
                expect(figure.locator('.edition-evidence-definitions dd')).to_have_text([node['detail'] for node in visual['nodes']])
                for edge in visual['edges']:
                    expect(figure.locator('table')).to_contain_text(edge['label'])
            assert figure.evaluate('(el) => el.scrollWidth <= el.clientWidth + 1'), ('permanent figure overflow', visual['id'])
            if screenshots:
                name = hashlib.sha256(key.encode()).hexdigest()[:12]
                figure.screenshot(path=screenshots / f'weekly-permanent-{panel_id}-{name}-{page.viewport_size["width"]}.png')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), ('permanent edition overflow', panel_id)
    if screenshots:
        if sections:
            page.locator(f'#edition-section [data-edition-target="{sections[0][0]}"]').click()
        page.screenshot(path=screenshots / f'weekly-permanent-{page.viewport_size["width"]}.png', full_page=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', help='PR base commit for validating new decisions and capturing changed figures')
    parser.add_argument('--screenshots', type=Path)
    parser.add_argument('--executable-path')
    parser.add_argument('--url', help='Optional deployed site with the same freshly built data')
    args = parser.parse_args()
    public = {canonical_identity(row): row for row in data('public-library')}
    # A PR event can retain a stale base SHA while checkout has the current
    # synthetic merge commit. Its first parent is the exact base of the tree
    # being tested (also available with the workflow's depth-two checkout).
    base = args.base
    ref = os.environ.get('GITHUB_REF', '')
    if base and ref.startswith('refs/pull/') and ref.endswith('/merge'):
        parents = subprocess.check_output(
            ['git', 'show', '-s', '--format=%P', 'HEAD'], cwd=ROOT, text=True).split()
        assert len(parents) == 2, 'Expected a synthetic two-parent PR merge checkout'
        if parents[0] != base:
            print(f'PR event base {base} differs from checked-out merge base {parents[0]}; '
                  'checking changes against the actual merge base')
            base = parents[0]
    changed = changed_decisions(base, public) if base else set()
    targets = {key: row for key, row in public.items()
               if (row.get('visual') or {}).get('kind') in REVIEWED_KINDS or key in changed}
    with server() as local_url, sync_playwright() as p:
        browser = p.chromium.launch(executable_path=args.executable_path)
        for width in (1280, 390, 320):
            page = browser.new_page(viewport={'width': width, 'height': 900},
                                    reduced_motion='reduce', has_touch=width < 600)
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            for key, row in targets.items():
                identifier = row.get('doi') or row['url']
                page.goto((args.url or local_url).rstrip('/') + '/#paper/' + quote(identifier, safe=''))
                expect(page.locator('#paper-content .rv-source-title')).to_have_text(row['title'].strip())
                figure = page.locator('#paper-content .reviewed-evidence')
                visual = row.get('visual') or {}
                if visual.get('kind') in REVIEWED_KINDS:
                    expect(figure).to_be_visible()
                    if args.screenshots and key in changed:
                        args.screenshots.mkdir(parents=True, exist_ok=True)
                        name = hashlib.sha256(key.encode()).hexdigest()[:12]
                        figure.screenshot(path=args.screenshots / f'{name}-{width}.png')
                    check_figure(page, figure, visual)
                else:
                    expect(figure).to_have_count(0)
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), (key, width)
            check_weekly_figures(page, args.url or local_url, public, args.screenshots)
            assert not errors, errors
            print(f'{width}px: checked {len(targets)} public readings. Changed decisions: {sorted(changed)}')
            page.close()
        browser.close()


if __name__ == '__main__':
    main()
