# Repository maintenance rules for coding assistants

Before creating, copying, or editing GitHub Actions workflows:

1. **Verify current action releases**, runtime requirements, and runner compatibility against each action's official repository. Do not reuse remembered or template action versions blindly.
2. **Do not use actions that still target the deprecated Node.js 20 runtime.** As of October 2026, the verified Node.js 24-capable versions in use are `actions/checkout@v7`, `actions/setup-python@v7`, `actions/setup-node@v7`, `actions/configure-pages@v6`, `actions/upload-pages-artifact@v5`, and `actions/deploy-pages@v5`. Check for newer supported versions before writing workflows.
3. Treat GitHub Actions warnings as maintenance issues, even if a run is green. After changing a workflow, inspect the next actual run for errors, warnings, deployment status, and any unintended triggered jobs.
4. Keep `.github/dependabot.yml` enabled for weekly `github-actions` version-update proposals. Review and verify these updates rather than merging automatically.
5. Don't claim deployment or scheduled collection success based only on code changes; verify completed run status and relevant output artifacts.

This policy is stored in the repository so future assistants working on it can see and follow it. It does not override GitHub's documentation or substitute for checking current versions.

## Free operation

- The owner requires this website to incur no additional costs. Keep GitHub
  Pages, standard public-repository GitHub Actions runners, local open-model
  inference, and the existing database within free service limits.
- Do not add paid inference APIs, larger billed runners, paid provider plans,
  automatic upgrades, or billable storage as a repair or fallback.
- Respect provider quotas and bounded retries. If a free limit is reached,
  retain the checkpoint and report the delay rather than purchasing capacity.
- Verify actual account limits before enabling anything that could incur a
  charge. A public repository does not imply unlimited free artifact storage.

## Commentary extraction integrity (October 2026)

- RSS descriptions are discovery metadata (`source_preview`), not curated
  research readings. Do not promote based solely on word count or publisher
  reputation; the full argument must be independently examined.
- Check the article’s main argument for a specific use of AI by people or a mechanism of human attention. A topical feed, a brief example, a source check, or a suggested application does not establish that fit.
- Only include commentary in reading collections after a substantive verified
  analysis of its thesis, explanatory reasoning, specific examples, tension
  and qualifications. Keep original source URL canonical; if relying on an
  attributed, authorized republication, link the actual edition read and
  record the relationship and date. Do not copy a full syndicated article.
- Existing unreviewed links must resolve to an honest pending-source page,
  NOT a fabricated or duplicated essay. Do not include pending sources in
  public library/weekly/RSS counts.
- Distinguish source access failures from model-validation failures; never
  fabricate paragraphs to meet the quality threshold.
- Regression-test real and feed-only records at the entire
  discovery→reading→publication→article-UI boundary.

## Scholarly source screening and news fidelity (October 2026)

- Use `data/venue-standards.json` as a starting disciplinary venue watchlist,
  not a claim that its journals are uniformly excellent or that unlisted ones
  are invalid. Apply independent attention/AI topic screening per article.
- Reject obvious computational `cross-attention` architectures with no
  human attention outcomes; require article-level evidence for a subject match.
- Treat unresolved publisher fields, preprint-only deposits, and
  unverified peer-review status as *review needed*, not as automatically
  reputable research or automatically discredited work. Keep the full internal
  index for future scholarly checking.
- Never count Google News redirect metadata, or a headline repeated as the
  publisher description, as an actual article reading. Prefer verified
  canonical publisher URLs and source-checked analysis. Only store original
  concise paraphrases and lawful excerpts, observing robots, rights and paywalls.
- Verify that an article is peer-reviewed and methodologically adequate
  before describing an individual study as strong evidence; venue tiers cannot
  replace this check.

## Research-first source lineage (October 2026)

- When an identifiable article is a plain-language explanation of a scholarly work, index the original publication with its DOI, article type and available source text before featuring its derivative account.
- Use explicit source citations or editor-verified matching, never author/topic similarity alone, to connect commentary to a primary work. Record the source of relationship verification in `data/source-lineage.json`.
- Canonical readings, source counts, evidence atlas and weekly discovery treat a paired original and derivative explainer as one research contribution. Give each reviewed publication its own reading URL and link paired readings in both directions. Resolve an older URL to its registered owner only when it does not identify a current source directly.
- A conceptual/theoretical publication proposes a model; it does not itself supply new empirical effect estimates. Never fabricate sample sizes, tested effects or causal results, and visually distinguish proposals from measured findings. Differentiate systematic reviews from experiments when the source supports that distinction.
- Prefer accessible, legitimately reusable original article text over publisher snippets; if only an abstract or edited summary is available, label that depth and link directly to the original. Keep paired-publication regression tests up to date.

- **Full text vs reuse:** Open-access full text can be readable under a
  restrictive license such as CC BY-NC-ND. Distinguish checking the original
  article from copying protected passages into the public repository.
  `scripts/enrich_wiley_html.py` only records Wiley full-page access;
  `scripts/verified_full_article_notes.py` attaches individually verified
  original paraphrases. Neither is permission to redistribute source text.
- **Coverage counts:** An editorially synthesized full article is NOT a
  machine-extracted article. Label reviewed reading depth separately and do
  not inflate `full_text_extracted` when the underlying saved content is
  an original paraphrase.
- **Publication-year graphic:** Plot years vertically as readable rows with
  horizontal count bars. Counts reflect indexed AI-specific records only,
  never broad field publication rates.

## Full-text-first research integrity

- **Source priority:** For each research paper, first look for a lawful full text (publisher OA, Europe PMC, OpenAlex accessible licensed text). Use abstracts when full text is unavailable or extraction fails, and always label that limitation. An OA *link* does not establish that the paper's results were retrieved or reviewed.
- **Results are not Discussion:** Represent measured or directly stated results from the Results/Findings section. Keep Discussion as the authors' interpretation, and separate future research proposals from observed outcomes. Do not silently convert interpretations into findings.
- **Traceability:** Preserve DOI/source link, section provenance, license, and reading level; never infer sample sizes, effect sizes, figures or statistical claims from titles or topic labels.
- **Rights:** Do not copy full copyrighted papers or images into the public repo. Store only brief excerpts where licensing explicitly permits and link to source originals otherwise.
- **Operations:** Test a full-text retrieval backfill under API credit limits before reporting numerical improvements. Never rerun the entire external search solely to work around a git push race; rebase existing results where possible. Do not trigger full refreshes on every code edit.

## Public citation quarantine and research-first hierarchy (October 2026)

1. **Never publish or cite a citation-only record as substantive content.** Keep such metadata only in the internal acquisition index; do not include it in the Pages payload, RSS, recommendation logic, research visualizations, weekly highlights, or public counts. Enforce this via `scripts/build_public.py` and regression tests.
2. Public scholarly summaries require a real substantive abstract or permitted full-text extraction. Label abstract-derived claims and keep Results separate from Discussion and unverified conceptual interpretations.
3. **The research idea or reported finding is the primary visual headline** on the homepage, library cards, and each reading page. The original publication title is important attribution, but must not visually overpower the contribution.
4. Weekly discovery and full-text backlog processing are separate schedules. Catch up four times daily only when ready, pause after API quotas, and persist per-paper retry status; do not launch all weekly discovery jobs to catch up full texts.
5. Full-text acquisition is limited by actual available licensing, machine-readable access, and provider quotas. Report coverage honestly and do not promise that every citation can be transformed into a full-text review.

## Weekly editorial and visualization standards (October 2026)

- Treat the week's source-backed set as a corpus, not a list of blurbs. Lead the site and the newsletter with a concise cross-source thesis, a few carefully grounded themes, tensions and open questions. Every issue needs a complete linked source shelf so nothing is silently omitted.
- Keep the article and weekly edition's editorial roles distinct. An article explains its source; a weekly edition explains a worthwhile question or relationship across the available sources. Retain source-specific notes internally, and write the public sections around the comparison, qualification or open question. Do not require a public paragraph per source or invent a fixed number of themes. Review factual fidelity and the understanding added by the synthesis separately. A focused single-source observation is valid when a broader connection would be strained.
- Choose weekly visuals for the edition's question. Reuse checked facts and components, while recording the edition's explicit source-bound visual selection; a ready article chart need not appear in the newsletter. Preserve the article's full figure and use cross-source comparisons only when the dimensions are meaningful. Never pool unlike outcomes into an effect chart.
- Never manufacture cross-paper consensus or claim source completeness from a search result count. Canonical issue text lives in `data/issue-editorial.json`. The website-owned `Publish weekly edition` workflow composes automatic issues with source/citation validation and an explicit machine-synthesis label. It does not claim independent editorial review. Failed drafts leave the latest published issue visible. Manual source-checked edits remain supported.
- The website owns discovery, readings, synthesis, archival publication and RSS. Chat delivery consumes `issue-feed.xml`; do not make website updates depend on chat messages or generate a separate competing weekly edition there.
- Newsletter HTML is a public preview until an email provider and opt-in/unsubscribe workflow have actually been connected. Never claim readers are subscribed or that mail was sent from the static website.
- Use the short digest for cards. Write the research reading itself in original paragraphs in the checked article register’s method, results, discussion, and limitations fields. Ground the account in the source: who participated, what they did, what was compared, how the outcome was measured, and what the result means in that setting. Give counts or denominators where the article reports them. Identify a specific feature of the design and explain what it leaves unresolved. Attribute explanations to the authors and identify conceptual proposals as proposals. Let the available evidence set the length.
- Keep raw machine-extracted sections and their provenance in the optional source reader. When only an abstract supports a claim, identify that basis and use the details it provides.
- Prefer original, meaningful charts and diagrams to decorative filler. Show source figures/images only if reuse is permitted and the actual hosted image URL has been verified. Distinguish verified empirical charts, source figures, and illustrative concept graphics. Never reconstruct an effect size, prevalence or figure from a caption alone.
- Always inspect publication workflow logs after changes and keep automated tests for editorial citations, article views, extract cleanup and figure provenance.

## Source discovery scope and long-form processing

- Use the founding themes as starting points for reproducible searches. Follow questions and vocabulary that emerge from sources, including work that spans themes or calls for a new one. Maintain a **2023+ generative-AI core** and separately labeled adjacent digital-attention and earlier foundation records. The 2008 interruptions paper is historical evidence about interruptions, never AI-specific evidence. Keep early foundations accessible, but exclude them from AI-specific year charts.
- Don't confuse the number of indexed items with publication trends or comprehensive literature coverage. Historical backfill must be distinguishable from genuinely newly published material and must not distort the weekly issue.
- Use DOI and source metadata to check early anchor literature, but never invent an abstract or full-text interpretation when only metadata is available. Bibliographic-only records stay out of the public collection.
- Full-text processing should try Europe PMC and licensed machine-readable OpenAlex articles, retain substantial Methods, Results, Discussion, and Limitations sections when lawfully accessible, and track the extraction version/depth. Keep Results and author interpretation distinct. Never silently treat an OA link, a short diagnostic excerpt, or an abstract as a complete paper analysis.
- After editing a discovery or full-text workflow, inspect the real scheduled/push-triggered run, quota/pause information, resulting year mix, and changes in full-text coverage. Report measured gains, not projected ones.

## Reader-facing headings and evidence labels

- Keep article headings separate from result excerpts. Maintain concise source-grounded display headlines in `data/reading-headlines.json` using a stable DOI or canonical URL. Use a specific topic or question when a finding needs more room for qualifications. For new readings, add a headline during source review. When a new publication title is too long, follow the headline review queue policy. Archived references retain their canonical links. Keep the original bibliographic title and authors together in the Source panel. Never promote a raw results sentence, first thesis sentence, statistical fragment, or clipped qualifier into a heading, even when it fits a character limit.
- Home cards, the library, related readings, and article pages must use the same headline policy. Regeneration must repair stale automatic headings without changing body findings or source passages.
- Use the common source genre throughout the homepage, library, readings, weekly editions, archives, and feeds. Classify a journal editorial as opinion and a news story about a study as reporting. Reserve research counts for scholarship. Put reading depth in source metadata rather than a prominent process label. An abstract-derived finding remains abstract-based even if other full-text sections are available.
- Keep substantive limits beside the claim they qualify. Review receipts, verification logs, and repeated section locators belong in the editorial records. Omit empty or generic interpretations.
- Test current-corpus and future-record headings, conceptual/commentary distinctions, mixed source depth, and keyboard/mobile rendering.

## Typography maintenance

- Follow [the Observatory typography guide](docs/typography.md). Reuse the reading,
  editorial, and interface roles in `assets/typography.css`; do not add component-local
  font stacks or shrink substantive copy into caption text.
- Keep font licenses, provenance, and asset sizes with the self-hosted files. New
  families need a clear role and the same mobile, zoom, fallback, and cross-page checks.
- Edit newsletter typography in `scripts/build_newsletter.py` and regenerate its HTML.
  Preserve frozen issue content and feed identity. Verify new font assets and stylesheets
  are included in the Pages package, including nested archive paths.

## Monday edition identity

- Follow [the edition calendar](docs/editions.md). Derive a normal weekly edition's
  Monday from its completed UTC source-publication window, never its retry day.
- Preserve the canonical Monday date, URL, and feed identity during revisions or
  coverage-to-full upgrades. Record actual publication and update times separately.
- Keep the launch collections explicitly historical; do not relabel older sources
  as newly published. Preserve immutable originals and the consolidation lineage.
- Verify source preservation, one active edition per Monday, retired links, and
  live RSS/JSON output when changing archive or publication behavior.

## Interaction and Lab design

- Follow [the interaction guide](docs/interaction-design.md). Reuse section
  selectors, theme decks, bounded two-sided cards, and accessible dialogs;
  do not turn every reading into an accordion or a long stacked page.
- Keep one short AI notice while preserving claim-specific evidence limits and
  complete source context. Visuals must not invent data or causal relationships.
- Extend the Lab through its versioned catalog and retain earlier activities.
  Verify keyboard/touch, reset, hidden-activity timing, responsive layout, source
  fidelity, and the actual deployment when changing these patterns.
