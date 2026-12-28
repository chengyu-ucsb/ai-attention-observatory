# Weekly brief: readable claims and visible evidence

## November 8 correction

The November 7 issue had internal evidence anchors but its public paragraphs
called papers "the survey" and "the classroom account." The renderer put links
below them as "Reading 1" and "Reading 2." Generation also demanded the same
preprint and causality disclaimer in every comparison. The result was cautious
but difficult to understand, and the first sentence often said nothing useful.

The corrected edition uses named sources, concrete populations, methods and
outcomes, source links in the relevant sentences, and source-specific limits.
The three pinned arXiv originals and both EFF articles were checked in a separate
AI review. That is not human expert review or replication. For the math study,
the p-value discrepancy is described without falsely claiming that it reverses
the authors' conclusion. The prototype's illustrated sign error is an example,
not an accuracy estimate. The review requested and checked revisions before
publication.

## Article and weekly editorial roles

An article page explains its source: the relevant design, findings or argument,
examples, qualifications and a source-specific visual. The weekly edition
explains what the available sources clarify, complicate or leave unresolved
about a worthwhile reader question. A reader who has read every article should
still gain an interpretation or useful distinction from the edition.

## Future composition

- **Plan the relationship before writing.** Name the question, how the sources
  complement, qualify, challenge or distinguish one another, each source's role,
  the understanding gained, and the boundary preventing a stronger conclusion.
  A justified single-source observation is allowed. Choose one to four
  substantial themes according to the evidence; do not fill three containers
  or create new source pairings just to vary the combinations. A short edition
  can develop one strong comparison. Other eligible sources remain in the
  complete linked shelf without being forced into the argument. Selecting two
  sources for one argument does not mark a larger, fully prepared source shelf
  as partial coverage. The compact contingency still records actual held work
  or a small available packet, not a short editorial choice.
- **Keep source notes internal.** The evidence packet retains source-specific
  findings, interpretation, methods and limitations. It supplies authors,
  original URLs and reading depth. Public paragraphs are organized around the
  editorial point, not a separate required account of every source. Use only
  details that help the reader understand the comparison; the article provides
  the fuller source account.
- **Bind integrated prose precisely.** New drafts use ordered paragraphs of
  sentences. Every sentence has its exact text, a kind (`evidence`,
  `synthesis` or `question`), and explicit source keys. A factual evidence
  sentence belongs to one source. A shared interpretation may name several
  sources, but cannot turn different populations or outcomes into a pooled
  finding. The resolver preserves the authored order and stores exact
  `claim_bindings` for review. Missing, changed, foreign or partial bindings
  fail. Public citation spans must remain exact, unique and nonoverlapping.
  The published output keeps the existing text/citation contract; internal
  bindings, evidence quotes and planning notes remain in the audit.
- **Give the conclusion its own job.** Identify what is unresolved, what
  evidence would change the interpretation, or what decision follows from the
  distinction. Do not recap every source again. The opening and title describe
  the question actually supported by the chosen sources; one account's speed
  claim must not become a result attributed to the whole collection.
- **Choose the weekly visual for the weekly question.** Article visuals explain
  individual sources. An edition's lead visual should help compare the source
  contributions or organize its argument. Reuse verified facts and accessible
  components while making the editorial choice separately. Unlike outcomes
  can share a labeled evidence matrix, not a misleading numerical axis.
  Every newly auto-composed draft starts with explicit empty selections and
  `visual_selection.review.status: needs_review`. This prevents automatic
  reuse of article figures without pretending an editor chose prose. The
  weekly visual task must save a source-grounded graphic or a reasoned prose
  decision; release supervision checks that review before publication.
  Existing approved/manual editions and older archives are unchanged by this
  initialization. The compositor never approves factual graphics it generated.
- **Review fidelity and added value separately.** The critic checks source
  identification, concrete detail, useful comparison, plain language and
  factual fidelity, then explicitly explains what the integrated section adds
  beyond the article accounts and where that interpretation must stop.
  Shared subject matter, consecutive summaries or a catalogue of caveats do
  not establish added value. The critic must cite a real draft passage and
  actual source evidence, not a generic approval phrase.
- **Allow a bounded final correction.** Each theme is checked in its own
  context. The final critic can identify the frame or a particular theme that
  needs a synthesis edit. A changed theme re-enters its existing two-attempt
  budget and must pass the same binding and factual gates plus a fresh source
  review. Unaffected work is retained. Failed or malformed reviews withhold
  publication; a final rewrite does not inherit the old prose's approval.
- **Preserve the existing evidence safeguards.** Distinguish measured outcomes,
  self-reports, proposals, reporting and opinion. Identify abstract-only claims.
  Keep material design limits with their claims and common status disclosures
  in the source note. The older paragraph-based draft formats remain readable
  and retain conservative source checks.

The writer and automated critic use the same local model in separate contexts.
This is an additional check, not independent expertise. Deterministic tests
verify the protocol, source assignments, citation safety and failure behavior;
they do not establish that an interpretation is insightful or a study is valid.
The first unattended edition using this revised contract still needs inspection
of its actual prose. A hand-reviewed current edition and passing protocol
tests do not establish future automatic editorial quality.

## Citations and terms

The archive, newsletter, RSS and homepage render the same citation spans.
Paragraph breaks remain visible. Source shelf links show recognizable titles.
Optional `glossary: [{term, definition}]` entries create native links and visible
definitions, with hover text as a supplement. Keyboard and touch users do not
need hover. Citations take priority if a glossary term overlaps a source name.
Avoid jargon simply because a definition can be added.

## Correct an already published edition

A current discovery shelf can legitimately differ from a frozen published one.
Use the archived source shelf when correcting that edition, rather than silently
adding or dropping its sources:

```sh
python scripts/build_issue.py --edition-date 2026-11-07 --use-published-sources
python scripts/build_newsletter.py
python scripts/build_issue.py
```

The correction path still revalidates every original-reading approval, source
identity and original publication date. It cannot resurrect revoked readings or
bypass the weekly date gate. The ordinary queue path remains unchanged.

### Add late-reviewed sources to the same issue

A dated supplement in `data/edition-corrections/YYYY-MM-DD.json` records
an editorial decision to expand that Monday's issue. Keep the original
`baseline_source_ids` and list each addition under `reviewed_additions`.
Each entry identifies its public `source` by id, title, kind, URL and publication
day, records its `source_locator` and source-specific `checks`, and binds the
reading that was checked in `reading_sha256` (`build_issue.correction_reading_digest`).
The packet's `editorial_sha256` binds the reviewed copy in
`data/issue-editorial.json` (`build_issue.correction_digest`). Save both checks
after reviewing the new evidence and its use in the issue.

For the November 16 edition, rebuild the current public reading library, check the
supplement, and publish on the existing archive and feed entry.

```sh
python scripts/build_public.py
python scripts/build_issue.py --edition-date 2026-11-16 --reviewed-correction --check-only
python scripts/build_issue.py --edition-date 2026-11-16 --reviewed-correction
python scripts/build_newsletter.py
python scripts/build_issue.py
node tests/validate_weekly_issue.cjs
```

The final issue build restores the ordinary rolling source shelf. Later
discovery runs may replace that shelf. The accepted issue and its supplement
remain available independently. The read-only check reports changed source
readings or copy for editorial review. Reapplying the same approved correction
keeps its previous revision timestamp. Dates, citations and source approvals
are still checked on every invocation.

## Tests

```sh
python -m unittest discover -s tests -v
node tests/validate_issue_citations.cjs
node tests/validate_weekly_issue.cjs
node tests/validate_article_ui.cjs
node tests/browser_issue_citations.cjs
```

The last command requires a functioning browser. Local Chromium was blocked by
socket restrictions in the editing environment, so DOM checks passed but real
browser keyboard/touch behavior was not verified there. Inspect it on the
published site or a permitted browser preview before reporting visual QA as done.
