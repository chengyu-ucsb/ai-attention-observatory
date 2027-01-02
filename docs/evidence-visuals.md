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
For large generated JSON files, apply the hosted recovery patches only to
the matching input blobs and check both merge parents. Save each rebuilt file
as a separate UTF-8 Git blob. Require its exact recorded output SHA before
referencing all blobs in one tree on the review branch. Check the branch head
before advancing it. A fresh run must show no outstanding generated changes.
This keeps runner access read-only and avoids sending the library and both
weekly exports in one oversized request.

After merging, verify the Pages deployment and the live articles. The deploy
check compares the entire public export with the screened reader pages and
checks every content-addressed link in the live index. It also opens the
twelve most recently checked figures directly and logs their IDs. A missing
or changed week or archive entry fails the check. Review any affected reading
outside that sample individually. If an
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

Article figures keep their own source-bound specifications. A weekly edition
makes a separate editorial choice about which visual explains its shared
question. Existing editions without an explicit selection keep their accepted
article figures. Editions with `visual_selection` show only those chosen
figures, including a source-bound comparison across readings when useful.
The same selected content reaches the weekly view and permanent edition as
accessible HTML. Article pages retain their full study-specific figures.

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


## Choose the weekly visual after the editorial argument

An article explains its own source; an edition explains what becomes clearer,
more complicated or newly worth asking when sources are read together. Reuse
verified facts and display components, but choose the newsletter's visual for
its own question. Do not automatically make the first article chart the lead.
Do not put unlike effect estimates, scores or recalled hours on a common scale.

The approved issue may carry a `visual_selection` object:

- `version: 1`.
- `overview`: zero to three selected keys.
- `sections`: every current `signal-N` and `edition-supplement-N`, mapped to
  zero to three selected keys. Empty arrays are a valid prose choice.
- Optional `review`: `{status: needs_review | accepted, rationale: ...}` records
  the edition-level visual choice. New automatically composed editions start
  with an empty selection marked `needs_review`; that is a pending decision,
  not a prose approval. A source-grounded editorial choice changes the status
  to `accepted` with a specific rationale, even when prose is the best choice.
  Existing explicitly reviewed editions remain compatible without this field.
- `visuals`: the checked weekly comparison specifications. Article figures are
  selected by their existing source ID; a weekly comparison is selected by
  `weekly:` followed by its stable visual ID.

A `weekly_comparison` contains a question/title, short description, two to four
headers, two to six qualitative rows, a caption explaining the comparison's
scope, and `row_source_ids` identifying each row's evidence. Its `sources`
list supplies exact edition source IDs, their `reading_sha256`, the passage
locator, and a recognizable attribution. Every declared source must be used
and every row must have support. The record must include at least two sources.
There is no shared numeric scale, chart specification or inferred pooled effect.

The editorial check must ask what readers understand from this comparison
beyond the individual articles. Keep empirical results, reported experiences,
conceptual proposals and editorial interpretation distinct. Explain the limit
that changes the conclusion; do not reduce every row to generic caution.

A checked specification records `review.kind: source-checked-editorial`,
`review.status: accepted` and `review.payload_sha256`. The weekly display digest
is SHA-256 of all specification fields except `review`, serialized as sorted
UTF-8 JSON with `ensure_ascii=False` and compact comma/colon separators,
without a trailing newline. Source reading digests use the existing reviewed
correction rule: `original_readings.publication_digest(original_reading)` when
present, otherwise SHA-256 of `json.dumps(reading, sort_keys=True,
ensure_ascii=False)` with its default separators and no trailing newline.
These hashes bind an actual editorial check; they are not a substitute for one.

`edition_visual_plan()` resolves the approved choice against the freshly
screened public library. A changed, missing, ambiguous or withdrawn reading,
wrong source title or changed display withdraws the comparison. An explicit
selection never falls back to unrelated article charts. A held selected key and
its reason remain in the plan, and release verification reports an unresolved
selection rather than calling its absence a completed prose choice. Re-review
and bind the corrected source, or explicitly record a new editorial choice.
Unknown selected keys,
duplicate keys and unused weekly specifications fail validation. The checked
record stays in the issue for a deliberate re-review rather than being
silently replaced by another illustration.

The reader manifest keeps two separate projections: `evidence_visuals` retains
the article receipts, while `edition_visuals` carries the intended weekly
locations and selected figures. Publication verification checks both: exact
weekly content and source links on the permanent page/newsletter, the selected
manifest, immutable source reading payloads, and the article figures that should
still be available on their own pages. Browser checks inspect the weekly
comparison at desktop and narrow widths, including its row attributions,
source links, printed table and absence of accidental article-chart repetition.
The comparison shows compact attributed source links. Detailed section/table
locators remain bound in the metadata and source-link titles, so the higher-level
newsletter does not repeat the article pages' methods detail.
