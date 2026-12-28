# Evidence visuals and weekly publication — December 28, 2026

## What failed

The explanatory visuals were not generally deleted. At main commit `bdd955ce0b7df1ccc8cb0b6417a115b8e564d6f4`, 82 of 157 published readings had ready evidence visuals, 63 had prose dispositions and 12 awaited review. None of the six sources in the December 28 edition had an accepted evidence figure in the featured edition's main-branch projection. Three current study graphics were prepared in [PR #140](https://github.com/chengyu-ucsb/ai-attention-observatory/pull/140), but had not reached readers.

The article renderer consumed accepted figures. The weekly overview, theme renderer and permanent edition builder did not. Passing article checks therefore did not establish that an edition contained useful visuals.

### Earlier editions

The saved permanent pages for November 30, December 7, December 14 and December 21 contained no explanatory figure, SVG, image or table elements when audited. The following availability counts describe the article register at the time of this audit, not what was available on each original publication date.

| Edition | Cited sources | Accepted article visuals available at audit | Evidence visuals in saved edition before repair |
| --- | ---: | ---: | ---: |
| November 30 | 4 | 3 | 0 |
| December 7 | 4 | 4 | 0 |
| December 14 | 5 | 1 | 0 |
| December 21 | 2 | 1 | 0 |
| December 28 | 6 | 0 on main; 3 prepared in PR #140 | 0 |

The publication handoff also recurred: [PR #133](https://github.com/chengyu-ucsb/ai-attention-observatory/pull/133) opened December 7 and merged December 9; [PR #136](https://github.com/chengyu-ucsb/ai-attention-observatory/pull/136) opened December 14 and merged December 24. The latter had successful visual checks before its eventual merge. A successful test was being treated as progress without a reliable owner for the remaining publication steps.

## Repairs in the combined release

[PR #142](https://github.com/chengyu-ucsb/ai-attention-observatory/pull/142) includes the source work from PR #140 and the presentation/workflow repairs.

- Reuse one accepted, source-bound visual specification in the article, weekly theme, weekly overview and permanent edition. Keep frozen edition copy and feed identity intact.
- Show takeaway summaries immediately. Replace the generic overview graphic with a checked evidence figure when one is available.
- Add the adaptive-practice comparison, translation-study procedure and reliance/procrastination comparison. Retain exact values, null results, uncertainty, source links and interpretation-changing limits.
- Preserve a checked prose choice when a graphic would add little or group unlike evidence. The current Hechinger feature's classroom examples and separate teacher initiative do not form a common measured comparison.
- Prioritize sources actually cited by the featured edition before unrelated rolling discoveries.
- Trigger the evidence checks for generated projection changes and all renderer/queue dependencies. Include all legitimate generated files in the bounded recovery export.
- Correct conceptual article rendering so an approved central argument remains visible under a conceptual heading.
- Test visible figures and keyboard navigation in weekly themes and permanent editions at 320, 390 and 1280 pixels, alongside the existing article, source-binding and print checks.
- Verify the published evidence, immutable article payloads and renderer assets independently of the edition/feed text hashes.

## Ongoing ownership and completion

The existing evidence-visual task resumes an unfinished reviewed change before starting another batch. The existing Monday release supervisor owns the complete public reading experience. Their schedules remain unchanged.

A source is eligible for a visual only when the specific relationship or comparison adds understanding and the original supports it. Prose is a valid completed decision; decorative output is not an evidence requirement. A source change may correctly invalidate an old visual. Preserve that safeguard and resume review against the changed source.

A finished visual update requires all of the following:

1. The source, visual or prose decision, and exact supporting receipt are saved.
2. Generated projections match the checked inputs.
3. The final combined change passes the relevant application and browser checks.
4. The change is merged and the Pages deployment finishes.
5. The live weekly page, permanent edition and article show the expected evidence and renderer.

A failed or delayed stage remains a saved checkpoint. Do not call it delivered, restart completed source research, create a duplicate edition or substitute a new unrelated batch.

## Release verification

Final combined-run, deployment and live-inspection results will be recorded after completion. The audit and repair work remain in the authoritative GitHub project.
