# HYPOTHESES.md — Pre-registered epistemic ground rules

**Version 1.0 — frozen 2026-08-01, before any decoding work.**
Any edit to this file after this date must be additive (new dated section), never a
revision of the rules below. This file is the taste file: posterior updates happen only
via the frozen validators, never via how exciting a candidate reading looks.

## 1. Success tiers

- **(a) Moonshot** — full decipherment: a mapping producing coherent plaintext in an
  identifiable language, meeting *all* falsification criteria in §3.
- **(b) Publishable** — strong quantitative evidence discriminating "enciphered natural
  language" vs. "structured pseudo-text": a Bayesian model comparison where one
  hypothesis family beats the others by a decisive margin on held-out data, robust
  across transliterations, scribes, and Currier languages.
- **(c) Realistic floor** — novel reproducible constraints: learned-tokenization results
  (which glyph alphabet minimizes description length), scribe-conditional statistics
  (does structure survive across five hands), and a frozen, reproducible validator
  battery others can run.

## 2. Corpus split protocol (the vault)

- ~20% of folios, stratified by **section (illustration type) × scribe (hand)**, frozen
  as the **vault** before any model fitting. The split unit is the **physical sheet**
  (recto+verso together, foldout panels together, f85/f86/fRos as one sheet) so that no
  physical writing surface straddles the dev/vault boundary.
- The split is deterministic: units are ranked within each stratum by
  `SHA256("MS408-vault-v1:" + unit)` and the top ~20% (by count, never an entire
  stratum) are vaulted. Seed string and algorithm live in `analysis/make_vault.py`;
  the resulting lists are checksummed in `VAULT.md`.
- **All exploration, fitting, and tuning happens on the dev set only.**
- **Vault unsealing:** the vault may be scored against a hypothesis only after that
  hypothesis and its point predictions are written into this file (dated section
  below). Every unsealing event is logged in `VAULT.md` (date, hypothesis, predictions,
  outcome). There is no un-unsealing: repeated peeks are repeated entries, and the
  number of entries is itself a reported statistic.

## 3. Falsification criteria for any candidate solution

A candidate mapping/decipherment is **dead on arrival** unless it:

1. **Generalizes to the vault** — held-out perplexity / reading quality on vault folios
   must be statistically indistinguishable from dev-set performance (no drop beyond
   sampling noise).
2. **Works across both Currier languages** — one system, with at most explicitly
   parameterized dialect differences declared *before* scoring. Not two unrelated
   systems glued together.
3. **Works across all five scribes** — statistical structure attributed to "the cipher"
   must survive hand-conditioning; a solution that only works for Scribe 1's pages is a
   solution to Scribe 1's habits, not to the manuscript.
4. **Requires zero per-word ad-hoc choices** — the mapping is a fixed function (or a
   fixed probabilistic model) applied uniformly. Any "this word is an exception /
   abbreviation / proper name" escape hatch is counted; the allowed budget is **zero**
   at scoring time. (This is where Cheshire-style proto-Romance claims die: infinite
   degrees of freedom applied page by page.)
5. **Beats the strong null (H5)** — must exceed a properly fitted structured-
   pseudo-text generator (self-citation / grille family) on held-out likelihood, not
   just "look linguistic". Gaskell & Bowern's result sets the bar: human-produced
   meaningless text mimics most Voynichese statistics.
6. **Is transliteration-robust** — conclusions must hold on at least two independent
   transliterations (ZL + at least one of IT/GC). Anything that flips between them is a
   transcription artifact, not a manuscript fact.
7. **Reproduces the frozen invariant battery** (§4) generatively — a decipherment
   implies a generative story; sampling from that story must reproduce the fingerprint.

## 4. Frozen validator battery (Phase 2 goldens)

Computed on the **dev set**, frozen in `results/goldens_dev.json` with checksum.
Every future pipeline change must reproduce these within stated tolerances; every
hypothesis must explain them:

1. Zipf rank–frequency curve (slope, curvature) and Heaps' law exponent.
2. Character entropies h0, h1, and the famously low conditional entropy h2 (both
   with-space and within-word variants; EVA basic alphabet — with the explicit caveat
   that entropy is alphabet-dependent, which is what Phase 3 attacks).
3. Word-length distribution (binomial-like, mode ≈ 5, near-symmetric).
4. Line-position effects — line-initial and line-final words differ from medial words
   (length, boundary characters, e.g. line-final EVA `m`). "Line as a functional unit."
5. Paragraph-initial gallows enrichment (incl. `p`/`f` concentration in paragraph-
   initial lines).
6. Currier A/B lexical split (signature-word rates, divergence measures), including a
   within-section control (herbal-A vs herbal-B) to decouple topic from language.
7. Section-level vocabulary clustering (divergence matrix across illustration types).
8. Labelese ≠ running text: labels are their own register and are always analyzed
   separately (locus type `P` vs `L` vs `R`/`C`).

## 5. Hypothesis register (to be scored in Phase 4, priors set before scoring)

- **H1** — monoalphabetic substitution of a natural language (expected: re-killed;
  serves as pipeline test).
- **H2** — verbose/homophonic cipher of a natural language (candidate plaintexts:
  medieval Latin incl. abbreviated Latin, Italian/Venetian, Occitan, Middle High
  German, Hebrew, Arabic, Turkic).
- **H3** — Latin abbreviation/shorthand system with expansion model.
- **H4** — constructed language / nomenclator / numbering system.
- **H5** — structured meaninglessness (Timm & Schinner self-citation; Rugg grille),
  **implemented seriously and fitted properly** — this is the null every "it's
  language" claim must beat.

Scoring: held-out (vault) perplexity + generative reproduction of §4. No hypothesis is
scored on the vault before its predictions are registered here.

## 6. Analysis hygiene

- Every cleaning choice (comma-spaces, `<->` drawing gaps, alternate readings) is a
  switchable parser option; results that depend on a cleaning choice are reported as
  such, not as facts.
- Analyses run on ≥2 transliterations before a conclusion is claimed (§3.6).
- All derived numbers come from scripts in `analysis/` run end-to-end; no hand-edited
  results.

---

## 7. Addendum v1.1 — 2026-08-01 (same day, pre-modeling), after adversarial review

An independent adversarial review of v1.0 found loopholes. All fixes below are
additive tightenings adopted **before any decoding or hypothesis-scoring work**.

### 7.1 Enforcement of the freeze

The repository is under git as of today; this file, `VAULT.md`, the split lists, and
`results/goldens_dev.json` are committed, and `VAULT.md` records the SHA256 of the
goldens and of this file. Any published claim cites the commit hash. External
timestamping (OSF/Zenodo/OpenTimestamps) is to be added before the first vault
unsealing; until then the freeze is evidenced by the git history.

### 7.2 Closed list of vault-inclusive statistics

`battery_full.json` is restricted to a closed list of corpus-total statistics kept
solely for literature comparison (counts/top frequencies, Zipf fit, character
entropies, word-length distribution, paragraph-gallows rate, Currier A/B token counts
and signature rates — see `LIT_FULL_KEYS` in `analysis/battery.py`). **No other
statistic conditioned on vault text may be computed or stored before a registered
unsealing event.** Protocol note: on 2026-08-01, before this restriction was adopted,
one fine-grained full-scope battery run existed briefly; this one-time exposure is
recorded in `VAULT.md`'s unsealing log. The corpus-wide figures in `README.md`'s
verification section are part of this closed list and will not be extended.

### 7.3 §3.1 made testable (replaces its vague wording)

Generalization is assessed by a pre-specified equivalence test: estimate the expected
generalization gap by **5-fold cross-validation over dev physical sheets** (folds
stratified like the vault). A candidate **passes** iff vault per-token log-loss
exceeds dev cross-validated per-token log-loss by less than **δ = 5% relative**, with
the 95% CI of the gap (BCa bootstrap over physical sheets, 10,000 resamples) entirely
below δ. The phrase "reading quality" in §3.1 is **struck** as a criterion; if any
human-readability claim is ever made, it must use a blinded decoy protocol
(independent readers distinguishing genuine vault decodings from matched scrambled
decoys above a pre-set threshold), declared before unsealing.

### 7.4 Vault access budget and mechanics

- Lifetime unsealing budget: **8 evaluations**, allocated in the register before use;
  decision thresholds are Bonferroni-corrected for the budgeted count.
- Each unsealing entry must cite the git commit hash of the frozen model code that
  generated its predictions, committed **before** the vault is read.
- Exploratory code loads the corpus via `analysis/corpus.py::load_dev()`;
  `load_full()` demands an explicit unseal reason. Direct reads of full-corpus files
  outside parser/battery/unsealing code are protocol violations.

### 7.5 Multiple comparisons across the register

Each (hypothesis family × candidate language) pair is a separately registered
hypothesis with an explicit prior, to be tabled in a dated section before Phase 4
scoring. "Decisive margin" (§1b) is defined now: **log₁₀ Bayes factor ≥ 2 on
held-out likelihood after correction for the number of registered hypotheses.**
Confirmatory scoring uses one canonical configuration: **ZL transliteration, the
cleaning settings documented in README.md**. **IT is the confirmatory transliteration
for all claims; GC is a pre-declared sensitivity analysis whose disagreements are
reported but do not adjudicate.** Cleaning-option variants are pre-declared
sensitivity analyses that must agree in sign.

### 7.6 Parameter accounting (closes the fitted-lexicon loophole)

All fitted structure — including any word-level lexicon, exception table, or
"dialect" parameter block (§3.2) — counts as model parameters in the held-out
comparison, and its size is reported. Vault tokens outside a mapping's domain are
scored at the model's worst-case per-token cost, never excluded. A solution whose
per-dialect parameters exceed 20% of its base parameters is reported as two systems,
not one.

### 7.7 Generative reproduction acceptance criteria (§3.7/§4)

Posterior-predictive check per golden statistic: generate M = 200 corpora matched to
dev size from the candidate's generative story; a statistic passes iff the dev value
falls within the central 99% of the generated distribution. **Core statistics — h2
within-word, word-length distribution, line-position effects (mean lengths + final-m
rates), paragraph-initial gallows rate, equalized A/B JSD — must all pass;** overall
pass additionally requires ≥ 75% of the remaining battery statistics.

### 7.8 Goldens change policy (replaces the amnesty clause)

A deviating parser/battery change requires a version-bumped goldens file; old and new
goldens are both retained and the diff published. The justification must reference
dev-set data quality only and must be written **before** the new goldens are
inspected. Parser/battery changes may never cite vault results or hypothesis scores
as motivation.

### 7.9 Acknowledged vault coverage gaps

The vault contains **no hand-5 tokens** and **no text-only, cosmological, or
astronomical sections**; hand 4 is represented only by sheet f71 (~190 clean text
tokens). Criteria §3.2–3.3 are therefore evaluated on the vault **where strata
exist**; for hand 5 and the three unvaulted sections, evaluation uses pre-registered
leave-those-folios-out refits on dev, declared as secondary evidence. A dev-only
power analysis is to be registered before the first unsealing.

### 7.10 Known measurement-convention gap (logged, not hidden)

Our h2 conventions (within-word 2.05; with-space 2.10; no-space cross-boundary 2.27,
full scope) all sit in the published "anomalously low" band, and our h1 = 3.863
matches Zandbergen's ZL-EVA 3.862 exactly, but his spaces-excluded h2 = 1.836 is not
yet reproduced — his exact IVTT processing options differ from our parser. Open item:
obtain/replicate his pipeline before treating any h2 comparison across studies as
exact rather than band-level.
