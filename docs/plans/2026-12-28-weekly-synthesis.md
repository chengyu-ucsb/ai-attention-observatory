# Weekly synthesis and its own visuals — December 28, 2026

## Published result

The revised [December 28 edition, “What does AI leave you doing?”](https://chengyu-ucsb.github.io/ai-attention-observatory/issues/2026-12-28.html) is live. [PR #143](https://github.com/chengyu-ucsb/ai-attention-observatory/pull/143) merged as `9a292d4738c12687009c36ae073d4d49df51191e`.

The edition retains its six sources, original publication date, permanent URL and feed identity. The original approved JSON is preserved in [the revision snapshot](../../data/edition-revisions/2026-12-28-before-synthesis.json). The [editorial audit](../../data/edition-audits/2026-12-28-synthesis.json) records the source-bound copy and visual review.

The three questions now organize comparisons across sources:

| Question | Editorial contribution |
| --- | --- |
| What do we delegate? | Distinguish getting help, handing over judgment and checking an answer across the coursework, translation and classroom accounts. |
| What counts as learning? | Separate expected learning, unaided vocabulary recognition and recorded cognitive-task outcomes; preserve their different designs and limits. |
| When is the work finished? | Examine checking and revision after an output arrives, while treating reporting as an illustration of practice. |

The weekly overview has one source-bound comparison, “Three questions beyond getting an answer.” The three current study graphics remain on their article pages. The weekly comparison does not pool unlike samples or numerical outcomes.

## Why the workflow changed

The old compositor required public paragraphs for each source and appended a shorter comparison. That structure encouraged the weekly brief to repeat article accounts even when its general instructions asked for synthesis.

The compositor now plans an editorial question, source roles, relationships and comparison boundaries before writing integrated paragraphs. It allows one to four substantive themes and a justified single-source observation. Complete source-shelf coverage is separate from the sources selected for a particular argument.

Each generated sentence has an internal source binding. Source-specific factual sentences bind to one source; shared interpretation identifies its contributing sources. A separate editorial-added-value review asks whether the section adds understanding beyond the article pages. It can request a bounded theme revision as well as a framing revision. Source and citation checks remain mandatory after revision.

The [editorial contract](../weekly-editorial-quality.md) and [visual contract](../evidence-visuals.md) are the operational references. The [earlier visual-delivery audit](2026-12-28-evidence-visuals.md) records the recurring missing-figure problem and archive repair completed before this editorial revision.

## Visual decisions and completion

An explicit edition visual plan separates the weekly overview and section choices from accepted article figures. New automatic drafts start with an unresolved weekly visual decision. The existing evidence-visual task must record a useful source-grounded figure, a relevant selected article figure, or a deliberate prose decision with a specific rationale.

A selected figure whose source or display changes is withheld and retained as an unresolved item. It cannot silently turn into an accepted empty visual choice, and it cannot fall back to an unrelated article figure. Publication verification refuses to report the intended weekly experience complete while that decision is unresolved.

The existing preparation, evidence-visual and release-supervisor task prompts were updated in cloud storage and read back. Their schedules and enabled states are unchanged. They distinguish source fidelity, editorial added value, visual usefulness and actual delivery. No new scheduled tasks or paid services were introduced.

## Integrated verification

Final reviewed head: `24902882bcfa8c7dcb98d17c72ab73800651f43c`.

- [Full repository suite](https://github.com/chengyu-ucsb/ai-attention-observatory/actions/runs/52359764422): 1,559 Python tests passed, followed by article, weekly, reader-loading, database and job-recovery checks.
- [Chromium, Firefox and WebKit](https://github.com/chengyu-ucsb/ai-attention-observatory/actions/runs/52359764645): all browser checks passed at desktop, tablet and narrow phone widths. This included the unchanged fallback fixture, exact source links and archived citation navigation.
- [Evidence checks](https://github.com/chengyu-ucsb/ai-attention-observatory/actions/runs/52359765825): 96 focused Python tests and article/weekly UI checks passed. Figure-bearing readings and weekly/permanent figures were inspected at 1280, 390 and 320 pixels, including print behavior. The artifact contained nine screenshots and no outstanding generated-file differences.
- [Release checks](https://github.com/chengyu-ucsb/ai-attention-observatory/actions/runs/52359764335): passed with the updated manifest fixture and virtual recovery clock. Production verification and timeouts were preserved.

Integration exposed an outdated synthetic manifest fixture and an actual missing-manifest error in the newly added application helper. The fixture now includes the weekly plan, explicitly tests its omission, and advances a virtual clock. The application checks that the manifest exists before comparing edition IDs. Existing article-count and source-reading assertions were retained.

Desktop and narrow-phone screenshots were reviewed. Manual inspection of the live weekly overview, theme navigation, linked translation article and permanent edition confirmed the new comparison, readable headings and retained article procedure graphic.

## Deployment and cloud synchronization

[Pages run 52360826647](https://github.com/chengyu-ucsb/ai-attention-observatory/actions/runs/52360826647) deployed successfully. Its post-deployment verifier returned `live_verified` and `accepted_visuals_verified` at **2026-12-28 18:47:20 UTC**, confirming one weekly comparison, three article visuals and all six weekly source bindings.

- Edition SHA-256: `0dd1f3ce048ba8564a079a3785fcc5edcc1b303dcae17237059637368d271074`
- Evidence SHA-256: `c58e8f599fe967a5478c1b79dbc6b7f039c3166a64c5f4f45d1f1e0f518285ec`

The complete Pages ZIP matched GitHub's artifact digest. All 15 checked generated files—newsletter, RSS, JSON feed, archive index and 11 canonical edition pages—matched main exactly by content and Git blob hash. All original feed IDs, URLs and publication timestamps were preserved. No post-deployment synchronization commit was necessary.

All authored content remains in the existing GitHub project; its public site is the verified deployment. Artifact inspection used memory only, with no local files or clones.

A non-blocking Node `DEP0040` warning about `punycode` appeared within `actions/deploy-pages@v5.0.1`. Deployment and live verification succeeded; this is an upstream maintenance observation.

## What remains to observe

The current edition was reviewed against the existing checked source accounts and their saved publisher-review receipts. This revision did not repeat full publisher retrieval.

The new structured schemas passed the pinned model tooling's JSON-schema-to-GBNF conversion, and the offline protocol tests passed. A real unattended generation with the revised editorial protocol has not yet run. Its first result still needs editorial inspection; passing software tests does not establish future writing quality.
