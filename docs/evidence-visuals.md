# Useful visuals for Observatory readings

The website is the authoritative version. Evidence graphics are original,
source-grounded HTML/CSS components, driven by `data/reviewed-visuals.json`.
The same renderer serves existing articles and new admissions. Editorial
illustrations follow the separate [article-art procedure](article-art.md).

## Start with a reader's question

A visual earns its place when it makes a comparison, sequence, relationship,
or distinction easier to understand. Write that question before choosing a
layout. Do not turn a paragraph into boxes simply to satisfy a visual quota.
Store one accepted evidence visual per reading; duplicate entries for the same
article are rejected. A chart or comparison can provide both graphic and table
views of that one visual.

| What needs explaining? | Supported display | Evidence needed |
| --- | --- | --- |
| How do the reported values compare? | Bar chart or grouped bars | Actual values, common units, meaningful scale, group and denominator, time point |
| How do alternatives or perspectives differ? | Comparison cards or table | Attributed, comparable descriptions from the source |
| What did participants and researchers do? | Study procedure | A sequence explicitly described in the methods |
| How does the author suggest a process could work? | Proposed process | The author's described steps, with proposal status retained |
| How do ideas connect or loop back? | Proposed model | Explicitly supported connections, meaningful edge labels, and proposal status |
| Is the material too thin, incomparable, or clearer in a sentence? | Prose | For an editorial opt-out, record a source-bound reason; no decorative substitute |

Preserve mixed and null findings. A group average is not an adjusted estimate;
sessions are not unique participants; reported confidence is not measured
performance. A procedural arrow means order, and a conceptual connection means
the author's proposed relationship. Neither establishes an observed causal effect.

## One recurring process

1. **Rebuild from the current stored evidence.** Run `python scripts/build_public.py` on
   current main. Every source-eligible article is reassessed, including archive
   additions and companions. The build refreshes `data/reading-review.json`
   and `data/visual-work-queue.json` from the same source projection.
2. **Take a bounded batch.** Run `python scripts/visual_work_queue.py --limit 4`.
   Work on its `next` list. Current-week published readings come first. Within
   the weekly and archive groups, stale registered visuals come before other
   candidates, then newer source dates; canonical IDs break ties. Deferred
   candidates are skipped until their retry time or source fingerprint changes.
   Held articles are listed separately and remain subject to their existing
   publication gates.
3. **Inspect the source and decide.** Open the exact table, figure or passage.
   Check the question, values, labels, timing and interpretation-changing limit.
   A figure caption or queue hint identifies where to look; it is not permission
   to reconstruct unseen data. Adapt the facts in original language and artwork.
4. **Save a decision.** Complete one checked visual, record a source-bound
   `text_only` decision when prose is better, or defer an unavailable source
   with its actual blocker and retry time. Do not silently mark a blocker done.
5. **Validate and inspect.** Rebuild the public and reader payloads, run the
   relevant checks below, and inspect the actual article at desktop and narrow
   widths. Check values, source link, captions, wrapping, keyboard operation,
   reduced motion, and print/text equivalence.
6. **Publish and verify.** Reconcile current main, preserve concurrent source
   corrections, commit the authoritative files, and verify the remote commit
   and completed Pages deployment. Check the live reading before reporting it
   as finished. When an updated source receipt or checked account reaches the
   build, a visual bound to the old evidence is withdrawn and queued for review.
   The renderer does not monitor the publisher's page for changes.

The enabled cloud task **Create Observatory evidence visuals** is configured for
09:20 and 17:20 daily in `America/New_York`, starting with the scheduled
09:20 run on December 1, 2026. It is configured to follow this document,
attempt at most four published readings per run, and remain quiet when no action
is needed. Queue construction and structural checks use fixed rules; the next
batch also respects retry times.
Choosing and checking a new visual requires editorial judgment. A scheduled
task being enabled does not prove a future run or a particular source check
succeeded.

The CLI reads the current review register; it does not fetch sources or rebuild
the register. `--limit` accepts 1–12 and defaults to four. Without `--write`, it
prints the work packet without saving a new queue. `--write` refreshes the queue
file. The `--defer` operation writes its checkpoint whether or not `--write` is
also supplied. Queue suggestions include `grouped_bar_chart`; they identify
supported options, not a verified choice of chart or permission to publish.

### Run the same checks when the scheduled session lacks a checkout or browser

Use the GitHub connection to read `main`, the bounded queue, and the source
receipts. A fresh clone of the public GitHub URL only needs read access.
A shell without GitHub credentials can still use the authenticated GitHub
connection to save the reviewed changes. Keep each batch on one branch in
this repository.

If a local rebuild is unavailable, open a review branch and pull request
with the checked registry or retry-state changes. Read the input fingerprints
from current main and recheck the original sources before saving any decision.
The **Check reading evidence visuals** job rebuilds the public and reader
data against the PR merge candidate. It tests the source bindings and all
currently displayed evidence figures in Chromium at 320, 390 and 1280 pixels,
compares displayed values with the registry, and checks keyboard controls
and print tables. Inspect the affected screenshots and check results in the
Actions run. The job also records the next four candidates in its log.
If you cannot compute a new visual's display digest in the session, the check
on the review branch reports the expected digest for that exact entry. Compare
the entry with the source, then record the digest and rerun the check.

When the job rebuilds tracked data that is missing from the branch, its
one-day artifact includes those files under `projection/data/`. Save the
regenerated files back to the same branch and check the resulting run before
merging. A source-only submission must not leave the repository queue stale.
After merging, verify the Pages deployment and the live articles. If an
individual source is unavailable, save its retry and continue the batch. If
the runner is temporarily unavailable, keep the PR and its review state for
the next run. Leave the recurring schedule enabled.

### Resume blocked work without starving the queue

`data/visual-work-state.json` records a deferred attempt against the candidate's
current source fingerprint. For example, after observing an inaccessible table:

```bash
python scripts/visual_work_queue.py --defer 'doi:10.example/article' \
  --reason 'The linked full text is unavailable; the abstract omits the values.' \
  --write
```

Use the real canonical ID; the example is not a source. The default cooldown is
three days. To set another time, pass `--retry-after` with an explicit timezone;
the time must be in the future and no more than 30 days away.
Deferred candidates retain their `needs_review` status. Other candidates can
proceed, and a changed source fingerprint reopens the item immediately. Do not
use deferral to hide a checked visual's known factual error: first ensure the
obsolete graphic is withdrawn by the normal source/version check.

Before starting an item, check current overrides, active work branches and
recent commits for that ID. Resume an existing commission rather than creating
a second visual. Check the current source and registry again before merging.

## Stored visual contract

All accepted visuals retain a stable `id`, article DOI or canonical `record_url`,
`reading_id`, concise question/title, description, caption, source URL/version
and exact source receipt, rights declaration, and AI source-check record.
`review.payload_sha256` binds the displayed content and source locator. Hashing
detects later changes; it does not establish that an independent reviewer read
the source. Keep the actual check scope in the editorial record.

For a scholarly reading based on indexed full text, open the original article
and check the passage or table. A `checked-extraction` entry links to the checked article in
`source.url`. When another representation of the same article was examined,
`source.checked_url` records it. The entry retains the indexed URL in
`source.indexed_url` and binds the extracted sections and reading with
`source.extraction_sha256`. Compute it
with `extracted_reading_digest(record)`. A correction to the indexed text,
a downgrade to abstract-only access, or new verified article notes sends the
figure back for review. Record the section, source version and scope of the
actual check. The extraction digest alone establishes no finding.

The three supported kinds are:

- **`reviewed_comparison`**: two to four headers and one to six rows. The default
  is a table. `layout: "cards"` supports two to four qualitative rows, using
  the first column as the card title. Charts use `chart.kind: "bar"` with two
  columns or `"grouped_bar"` with three columns, a positive common `maximum`,
  and a readable `unit`. Both chart types require at least two rows and start
  at zero. Numeric cells are decimal strings
  representing nonnegative finite values within the scale. Negative effects,
  uncertainty intervals and incomparable units require another supported
  display or an honest table, never forced bars.
- **`reviewed_sequence`**: `basis` is `study_procedure` or `proposed_process`.
  Supply two to six steps with unique `id`, short `title`, and concrete `detail`.
  The schema rejects `chart`, `rows` and `edges` fields in a sequence. Its text
  can include checked counts. Keep a proposed process distinct from an observed
  procedure; a valid schema alone cannot establish that the wording is accurate.
- **`reviewed_model`**: `basis: "proposed_model"`. Supply three to five uniquely
  identified nodes and two to six labeled edges. Every node must belong to the
  connected map; self loops, duplicate edges and unknown endpoints are rejected.
  Describe what a connection means without adding an unsupported causal claim.

These checks validate structure and source-receipt matching. Whether a visual
faithfully represents its source, uses a useful format, or implies causation
still requires editorial review.

Examples are stored in the registry: `discussion-test-predictions` (grouped
bars), `writing-and-handling-complaints` (cards), `grad-fading-support` (proposed
process), `critical-thinking-survey-procedure` (study procedure), and
`unblooms-reflective-loop` (proposed model).

An accepted visual must match the exact current reading or checked-note receipt.
Changing the bound evidence or display reopens review on rebuild. Duplicate
identities, invalid shapes, stale receipts and missing source bindings fail
closed. A withdrawn
registered visual must not expose an older hardcoded illustration of its claim.
Decisions to use prose likewise expire when the supporting evidence changes.
An invalid review-register status or batch limit stops queue construction with
an error; the queue never converts malformed input into an accepted visual.

## Presentation and verification

Use the Observatory's shared type roles and crimson palette. Keep substantive
labels readable at normal body size, allow them to wrap, and retain the full
caption and direct source link. Put the main visual near the start of Findings.
Provide the exact values as an accessible table. A small labeled control may
switch views; the key finding must not depend on hover or opening every card.
Do not add decorative animation, automatically cycling steps or fake sliders.

Run these existing publication checks after changing visual content or code:

```bash
python scripts/build_public.py
python scripts/build_reader.py
python -m unittest discover -s tests -p 'test_reviewed_visuals.py'
python -m unittest discover -s tests -p 'test_evidence_visual_types.py'
python -m unittest discover -s tests -p 'test_visual_work_queue.py'
node tests/validate_article_ui.cjs
```

The normal Pages workflow also runs the complete Python suite and the shared
reader checks. Tests protect source binding, changed/withdrawn evidence,
malformed content, exact values and reader rendering. Use actual screenshots and
keyboard checks to assess whether the resulting graphic is readable. Verify
the deployed payload and layout, not just a green local build.

Keep the queue, decisions, source provenance, component code and operational
checkpoints in the existing GitHub repository. Preserve article URLs, edition
identities and feed contents. No paid inference service is required.


## Weekly edition delivery

Article graphics and weekly pages use the same accepted visual specification.
The publication manifest carries only the current edition's matched source
identities and required visual receipts. The weekly overview shows a checked
comparison immediately; each theme shows its accepted figures before the
longer explanation. The permanent edition renders those same checked values
as accessible HTML. The canonical issue prose, source membership and RSS
identity remain unchanged.

The visual queue prioritizes sources cited by the featured published edition,
then other available work. A newer discovery does not displace an unfinished
comparison required by the reading people are seeing. A prose decision remains
a valid outcome; this is not a quota for graphics.

A successful visual test is a review checkpoint, not a completed publication.
Resume the existing review branch before starting another batch. Import its
current regenerated projections, reconcile the current source receipts,
complete the merge and verify the actual Pages deployment and live reading.
The hosted check now exercises the weekly overview, every theme containing an
accepted figure, and the permanent edition at 320, 390 and 1280 pixels. It also
checks that the takeaway text is visible without turning cards.

When recovering projections from job logs, the bounded allowlist includes the
generated artwork state, headline queue and source-quality audit alongside the
public projections. Unexpected paths still require inspecting the artifact;
never add unreviewed source inputs to the allowlist. Keep evidence-visual
publication distinct from cover-image approval and source-reading acceptance.
