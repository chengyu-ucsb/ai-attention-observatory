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

The combined change merged through [PR #142](https://github.com/chengyu-ucsb/ai-attention-observatory/pull/142) as `fc32e39251c62bb2f6dfa1a0e750de886428618f`. PR #140 is also closed and merged; its source work is included.

### Checks and live result

- The final combined head `a785b571c2092310f5ed578d7316f15634cef66d` passed the [evidence and visual check](https://github.com/chengyu-ucsb/ai-attention-observatory/actions/runs/52348582315), with no regenerated-data differences. The check covered 90 public readings and weekly/permanent figures at 320, 390 and 1280 pixels.
- The [full application suite](https://github.com/chengyu-ucsb/ai-attention-observatory/actions/runs/52348582323) passed 1,535 Python tests and the Node reading/weekly checks.
- [Chromium, Firefox and WebKit browser checks](https://github.com/chengyu-ucsb/ai-attention-observatory/actions/runs/52348582345) passed at desktop, tablet and narrow phone widths. Twenty-four screenshots of current overview, theme and permanent-edition figures were reviewed for complete labels, values, sources, caveats and layout.
- [Pages run 52350153186](https://github.com/chengyu-ucsb/ai-attention-observatory/actions/runs/52350153186) deployed successfully on December 28 at 17:47 UTC. Its post-deployment verifier returned `live_verified`, `accepted_visuals_verified`, three distinct accepted visuals and three permanent-edition figures.
- The independent [Monday release check](https://github.com/chengyu-ucsb/ai-attention-observatory/actions/runs/52350153245) also succeeded and returned `live_synthesis_verified` with the same evidence digest.
- Manual inspection of the public weekly overview and its three illustrated themes confirmed the figures were present and their headings visible. The current permanent edition and the December 7 archive were also opened and inspected; the older edition's comparison chart rendered with values, scale, caveat and source.
- The live verifier additionally checked the immutable article payloads and loaded renderer assets against the expected repository inputs.

The current edition has a recorded decision for all six sources: three accepted figures and three prose decisions. Across the published reading register, 85 readings have ready visuals, 68 have prose decisions, and four older readings still await visual review. Those four are remaining backlog, not completed work.

Verified edition SHA-256: `edd0b1ff31f8efcbd7d05219b1d5db5d96fff51b6a056f2830b87a2be811f1c7`.
Verified evidence SHA-256: `2e4f2cb61513a36d51d8fa95b3d437c00c2ec9e2b2704cc6ad12850e4bc2943b`.

### Saved archive matches the deployment

[Commit 673808ed](https://github.com/chengyu-ucsb/ai-attention-observatory/commit/673808ed2cd708e132c6f3e517a34d49f47d9162) saved the exact deployed `newsletter.html` and 11 canonical approved edition HTML files back to main. The Pages artifact was read in memory; no local files were created. Its ZIP digest matched GitHub's artifact digest, all 12 saved Git blob IDs matched hashes calculated from the deployed bytes, and each edition's embedded hash matched its approved JSON. The remaining 1,058 repository blobs, including history pages, aliases and the archive index, were unchanged.

Artifact: `github-pages`, ID `18073645994`, from run `52350153186`.
Artifact ZIP SHA-256: `450afaab784bb2fdc861242dad49bb039e9c9d1201d620fbe5551cdae1f37976`.

| Canonical edition | Distinct explanatory visuals now rendered |
| --- | ---: |
| October 19 | 1 |
| October 26 | 2 |
| November 2 | 4 |
| November 9 | 3 |
| November 16 | 7 |
| November 23 | 7 |
| November 30 | 3 |
| December 7 | 4 |
| December 14 | 1 |
| December 21 | 1 |
| December 28 | 3 |

These are the regenerated archive's current counts, not a claim about what each edition showed on its original publication date. Across the 11 canonical editions there are 36 distinct visual IDs and 37 figure occurrences; one November 2 visual appears in two themes.

The existing evidence-visual and release-supervisor task prompts were updated in cloud storage and read back successfully. Both remain enabled on their existing schedules. Their completion rules now require merger, successful deployment and live verification. The authoritative source, generated archive and audit remain in this GitHub project; the public site is its verified deployment.
