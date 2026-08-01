# Beinecke MS 408 — a pre-registered computational study

This repository is a **pre-registered, held-out-validated statistical study of the Voynich
manuscript's text** (Beinecke Rare Book & Manuscript Library, MS 408), using the
Zandbergen–Landini transliteration. It is **not a decipherment, and it contains no
candidate reading of any kind.** Its output is a set of reproducible constraints that any
future account of the manuscript — cipher, constructed language, or structured
meaninglessness — has to satisfy, plus an unusually complete record of the instruments that
were built to test those accounts and then destroyed by their own validation checks.

Everything below is computed by scripts in `analysis/`, run end-to-end, on a **development
split only**. A stratified 15.9% of the corpus has been sealed since before the first model
was written and has **never been evaluated** (0 of a lifetime budget of 8 evaluations used).

| | |
|---|---|
| Corpus | ZL3b-n (Zandbergen–Landini v3b, 2025-05-13), IVTFF 2.0, basic EVA |
| Parsed | 227 folio sides, 5,385 loci, 39,001 word tokens, 8,112 types (37,998 flag-free) |
| Development scope | 83 of 101 physical sheets; 32,793 tokens; 28,403 clean running-text tokens; 5,884 types |
| Vault (held out) | 18 of 101 sheets → 40 of 227 folio sides (17.6%), 6,208 tokens (15.9%) |
| Vault evaluations used | **0 of 8** |
| Rounds completed | Phases 0–9 (foundation, triangulation, tokenization, model tournament, cribs/labels, line structure, validation-first, layout, alternations) |
| Registered hypotheses | 17, with priors frozen before any scoring (`HYPOTHESES.md` §8/§8.0) |
| Instruments killed by their own validation gates | 6 |
| Hypothesis families that have won anything | **none** |

Protocol of record: `HYPOTHESES.md`. Split protocol and unsealing log: `VAULT.md`.
Full narrative results, round by round: `results/REPORT.md`.
The figures below are static exports; `results/dashboard.html` is the same set with hover
detail on every mark — open it locally in a browser.

---

## 1. Headline findings

### 1.1 The famous low conditional entropy is a tokenization artifact

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/alphabet-h2-dark.svg">
  <img alt="Conditional entropy h2 across three transliterations, against the medieval Latin band" src="docs/figures/alphabet-h2-light.svg" width="100%">
</picture>

<sub>The same manuscript, transliterated three ways. ZL and IT decompose glyphs and agree (2.05 / 2.08); GC's v101 composes them (v101 <code>m</code> = EVA <code>iin</code>) and reaches 2.61 with no modelling. Alphabet choice moves the anomaly.</sub>


Voynichese's second-order character entropy (h2 ≈ 2.05 bits within-word in basic EVA, versus
~3.1–3.3 for Latin) has been treated as a defining anomaly for fifty years. It is a property
of the *alphabet*, not of the text.

Running frequency-BPE with a two-part MDL criterion over within-word glyph streams, all three
independent transliterations converge on the same intrinsic granularity:

| transliteration | MDL-optimal vocabulary V | h2 at optimum | mean token length (symbols) |
|---|---|---|---|
| ZL (EVA) | 55 | 3.82 | 2.47 |
| IT (EVA, Takahashi) | 51 | 3.77 | 2.59 |
| GC (v101, Claston) | 88 | 3.85 | 2.57 |

Against Latin run through the identical pipeline, the h2-versus-V curves do not merely
narrow — they **cross at V = 58** (values from `results/bpe_ZL.json`, `results/bpe_latin.json`):

| V | Voynichese h2 | Latin h2 | Latin − Voynichese |
|---|---|---|---|
| 44 | 3.367 | 3.798 | +0.431 |
| 55 (ZL optimum) | 3.815 | 3.904 | +0.088 |
| 58 | 3.914 | 3.930 | **+0.016** |
| 59 | 3.943 | 3.936 | **−0.008** |
| 73 | 4.231 | 4.013 | −0.218 |

Corollaries: shuffling characters within words (h1 unchanged) lifts raw-EVA h2 from 2.05 to
3.56; and GC's 69-symbol alphabet, which composes glyph groups EVA decomposes (v101 `m` =
EVA `iin`), already gives h2 = 2.61 with no modelling at all. **Low h2 is not an invariant of
Voynichese; it is a statement about EVA-granularity segmentation.** Any argument that starts
"the entropy is too low for natural language" must first fix a tokenization and defend it.

### 1.2 The joint signature that no control reproduces

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/mdl-trajectories-dark.svg">
  <img alt="Description length versus learned BPE merges for Voynichese, Latin, and two ciphers" src="docs/figures/mdl-trajectories-light.svg" width="100%">
</picture>

<sub>Description length against learned merges. Latin keeps compressing for 400+ merges; a deterministic verbose cipher does too once the pipeline inverts it. Voynichese bottoms out at ~32 merges and rises. A homophonic cipher also turns upward — but pays for it with a 75% type/token ratio, which the manuscript does not have.</sub>


The MDL trajectory shape is not by itself diagnostic — this was the round's own most
important negative result. A homophonic verbose cipher of Latin reproduces the interior
description-length minimum exactly. What it cannot reproduce is the rest of the profile.

| corpus | DL minimum | depth | rise | word length at optimum | type/token ratio |
|---|---|---|---|---|---|
| **ZL (Voynichese)** | **interior, step 32** | −7.5% | **+6.0%** | **2.47** | **21%** |
| IT | interior, step 30 | −7.6% | +6.1% | 2.59 | 22% |
| GC | interior, step 19 (shallow basin ~4–25) | −2.4% | +6.4% | 2.57 | 25% |
| Latin (Caesar) | none (step 400) | −28.8% | 0 | — | 28% |
| Italian (Dante) | none | −17.4% | 0 | — | 15% |
| Verbose cipher, deterministic | none | −48.3% | 0 | — | 28% |
| … size-matched to ZL | none | −45.6% | 0 | — | 34% |
| **Homophonic cipher (both seeds)** | **interior, step ~51** | −24% | +6.8% | **5.90** | **75%** |
| Null-inserting cipher | none | −33.1% | 0 | — | 52% |
| Shuffled null (per token) | flat (−0.4%) | −0.4% | +9.1% | — | 62% |
| Type-consistent shuffle | none | −20.5% | 0 | — | 21% |

**No control in the battery reproduces the conjunction: interior MDL minimum ∧ ~2.5-symbol
words at the optimum ∧ language-like 21% type/token ratio.** Homophony buys the interior
minimum only by exploding the vocabulary to 75% TTR and leaving words long.

The sharpest null is the type-consistent shuffle: it has ZL's exact word tokens (same types,
same counts, same Zipf curve) with scrambled spellings, and it compresses monotonically for
400 merges — whole-word memorization pays indefinitely. Real ZL turns upward after step 32
despite identical memorization opportunities. The constraint this states is precise:
**Voynichese's glyph-level grammar explains its own words so well that memorizing words
cannot beat the parameter cost.**

What the learned 55-symbol alphabet actually contains (audited in `results/merge_audit.json`,
32 merges): 9 documented paleographic recompositions (`ch`, `sh`, `ee`, `in`, `iin`, `ain`,
`aiin`, `cth`, `ckh`), 3 prefix stages, and 20 morph-like particles or whole words (`dy`,
`ok`, `ol`, `ot`, `ar`, `al`, `or`, `che`, `she`, `qok`, `qot`, the `e`/`edy` family, `chy`,
`chey`, `daiin`, `chedy`). It is not "the glyph inventory recovered": it is glyphs *plus* a
layer of high-frequency particles.

### 1.3 Every model fails the generative battery

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/tournament-bits-dark.svg">
  <img alt="Held-out bits per token for registered hypotheses, ablations and baselines" src="docs/figures/tournament-bits-light.svg" width="100%">
</picture>

<sub>Round-1 tournament, held-out bits/token. Both unregistered baselines beat every registered hypothesis, and the best model in the field is an ablation — which is why no family is described as leading.</sub>


Held-out likelihood and generative adequacy come apart sharply on this corpus, and the
protocol requires both to be reported.

Round-1 tournament (dev 5-fold CV over 81 physical sheets, 28,403 tokens; shared per-fold BPE
segmentation; `results/phase4_cv.json`):

| model | bits/token | class |
|---|---|---|
| H5ts_freq ablation (lexicon + edit-channel variation, no recency) | **10.72** | ablation |
| B0_cache (lexicon + within-sheet cache) | 11.41 | baseline |
| B0 (lexicon unigram + character backoff) | 11.49 | baseline |
| H5ts_cache ablation (whole-sheet cache copy) | 11.77 | ablation |
| B1 (symbol bigram) | 11.98 | baseline |
| H5-ts v0.1 (recency-weighted self-citation) | 11.99 | registered |
| H5-oth v0.1 (slot-HMM glossolalia) | 12.83 | registered |
| H2-lat v0.1 (verbose/homophonic channel, Latin) | 14.44 | registered |
| H1 (monoalphabetic, Latin) | 21.67 | registered |

The registered self-citation model's margin over its competitors **is not self-citation**: a
pre-registered ablation rule required recency-weighted copying to beat all three ablations,
and instead the no-recency frequency-source variant beats it by 1.27 bits/token. What is
doing the work is repetition plus edit-similarity structure — tokens as *morphic variations
on a core lexicon*.

A later round found the best predictive model so far by conditioning the word grammar (not
the lexicon) on line position: **LineGrammar at 9.8335 bits/token, +0.205 over the best base,
Λ = +1787, 95% BCa CI [1431, 2261]** (`results/phase6_cv.json`). Phase 6 bits/token are not
strictly comparable with the table above — a declared normalization defect, see §5.

Then the posterior-predictive check ran (M = 24 line-structured corpora per model,
`results/phase7_ppc.json`):

| §7.7 core statistic | dev | LineGrammar | GlobalGrammar |
|---|---|---|---|
| paragraph-initial gallows | **0.819** | 0.088–0.149 ✗ | 0.060–0.098 ✗ |
| word-final `m`, line-final | **0.160** | 0.032–0.044 ✗ | 0.009–0.017 ✗ |
| mean length, line-initial | 5.414 | 5.10–5.28 ✗ | 5.15–5.32 ✗ |
| mean length, line-medial | 4.930 | 5.28–5.35 ✗ | 5.20–5.27 ✗ |
| mean length, line-final | 4.715 | 4.80–4.95 ✗ | 5.16–5.30 ✗ |
| type/token ratio | 0.211 | 0.394–0.402 ✗ | 0.391–0.403 ✗ |
| h2 within word | 2.058 | 2.178–2.196 ✗ | 2.178–2.201 ✗ |

**Both models fail every core statistic.** The model that wins on held-out bits/token
generates text that is not Voynichese: it under-produces paragraph-initial gallows about
sevenfold, under-produces line-final `m` by 4–16×, inverts the line-initial/medial length
gradient, and generates roughly twice too many distinct word types. The earlier round's four
registered families likewise fail every cheap-statistic band (h2, TTR, top-10 mass); the
closest, H5-oth, gives h2 2.31 against 2.05 and TTR 0.30 against 0.21.

Consequence, recorded in the protocol: the "none of the registered models is adequate" clause
(§8.0(c)) **stays live**, now demonstrated generatively rather than merely unaddressed. The
four numbers any future model must hit are **paragraph-initial gallows 0.82, line-final `m`
0.16, TTR 0.21, and the line-initial > medial > final length gradient**.

### 1.4 A large productive edge-alternation inventory

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/alternations-dark.svg">
  <img alt="Attestation rate of the leading word-edge alternations against the strongest null" src="docs/figures/alternations-light.svg" width="100%">
</picture>

<sub>Each rule's share of applications landing on a word the manuscript actually uses, against the strongest of four nulls. The ladder at right shows the count collapsing from 186 under the weakest null to 38 that survive all four.</sub>


The one instrument that never needed an information-theoretic gate — *does a rewrite land on
word forms the text actually uses elsewhere?* — turned out to be the most informative one
built. Generalized from three literature rules to a discovery screen over ~180 affixes at
both word edges (364 candidate rules, minimum support 50 applicable types, familywise max-T
threshold over 20 null replicates against a type-consistent shuffle):

| rule | edge | support (types) | attested | shuffle null | exceedance |
|---|---|---|---|---|---|
| `ol` → `y` | suffix | 361 | 0.706 | 0.075 ± 0.031 | 0.559 |
| `or` → `y` | suffix | 303 | 0.696 | 0.093 ± 0.021 | 0.549 |
| `ar` → `y` | suffix | 373 | 0.676 | 0.068 ± 0.016 | 0.528 |
| `edy` → `y` | suffix | 329 | 0.596 | 0.000 | 0.448 |
| `edy` → `ey` | suffix | 329 | 0.593 | 0.000 | 0.445 |
| `sh` → `ch` | prefix | 425 | 0.569 | 0.016 ± 0.019 | 0.461 |
| `che` → `ch` | prefix | 302 | 0.566 | 0.000 | 0.458 |
| `qo` → `o` | prefix | 614 | 0.557 | 0.000 | 0.449 |
| `ey` → `y` | suffix | 516 | 0.556 | 0.051 ± 0.028 | 0.408 |
| `iin` → `r` | suffix | 459 | 0.471 | 0.000 | 0.323 |

(The "null" column above is the weakest — type-shuffle — null; see the ladder below.)

Of 364 rules screened, 186 exceed the shuffle null's familywise threshold — but that null is
too weak, because a type-shuffle destroys the very affixes the rules operate on. Against
progressively stronger nulls the count collapses, and every stronger survivor set is a strict
subset of the weaker one:

| null | what it preserves | rules passing (of 364) |
|---|---|---|
| type shuffle | lengths, character frequencies | 186 |
| positional slot grammar | realistic affixes, no paired alternations | 168 |
| character bigram | transition density only | 59 |
| stem/affix recombination | attested stems on attested heads | **38** |

**38 rules survive all four nulls.** That is the headline number. The nine rules tabulated
above are all survivors, and each exceeds every null's per-rule maximum over 20 replicates at
z = 15–38. Replication on the independent Takahashi transliteration: **13 of ZL's top 14 rules
are also in IT's top 14**, satisfying the two-transliteration requirement (§3.6).

Two limits are declared rather than buried. The rules are not independent — `ol`/`or`/`ar` →
`y` share a target and may be one phenomenon counted three times — so 38 is an **upper bound**
on the number of distinct alternations. And direction is not established: A→B and B→A are both
screened and the statistic is symmetric.

This is a *descriptive* result about the lexicon, not a hypothesis score: `chedy`/`shedy` and
`qokedy`/`qokeedy` are instances of general edge alternations, and roughly two thirds of a
typical rule's applicable types land on attested forms where lexicon density alone predicts
under 10%. Productive alternation is produced by morphology (H2/H3) *and* by systematic
code-space generators (H4/H5); the inventory constrains all of them and adjudicates none.

Gate record (this is the point of the round): the screen **failed** its registered gate in
three successive iterations, and no Voynich result was reported. The corrected criterion was
then registered in `HYPOTHESES.md` §14.6 *before* the rerun, and the rerun passed it — planted
rule recovered at rank #2 of 364, false positives 2/364 = 0.549% against a ≤1% criterion
(`results/phase9_alternations.json`, commit `fa08e50`). The stronger-null correction is
recorded in `HYPOTHESES.md` §14.7 and written up in `results/REPORT.md`.


<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/generative-failure-dark.svg">
  <img alt="Observed core statistics versus the ranges generated by the best models" src="docs/figures/generative-failure-light.svg" width="100%">
</picture>

<sub>The posterior-predictive check. Blue is the manuscript; the bars are what the best models generate across 24 corpora each. Nothing overlaps — the model that wins on held-out likelihood cannot write Voynichese.</sub>

### 1.5 Constraints from the negative rounds

Negative results here are bounded quantitatively, not asserted.

- **No repeating name cycle in the zodiac labels.** 10 dev zodiac pages carry 264 nymph
  labels: 230 distinct types, 205 occurring exactly once, maximum frequency 5, only 4 types on
  3+ pages. A ~30-name day cycle reused across signs predicts a type/token ratio near 0.11;
  observed is **0.87**. Ring membership and clock angles were recovered from the raw IVTFF so
  the test is rotation-invariant; no positional statistic approaches its Bonferroni threshold
  (best p = 0.12). This excludes a repeating cycle; it says nothing about distinct-name
  readings, which this design cannot address.
- **Label vocabulary is partly disjoint from running-text vocabulary.** Share of label tokens
  occurring anywhere in dev running text, against a held-out coverage baseline: container
  labels **0.11** versus baseline 0.61 [0.44, 0.78] — 89% of pharmaceutical container labels
  are strings that never occur in running text. Six of seven label subtypes fall below
  baseline. All subtypes are heavily `o`-initial (0.40–0.70 versus 0.205 in running text),
  verified not to be a transcription-drop or positional artifact.
- **No detectable link between a page's labels and its own text**: mean percentile 0.529
  versus a permutation null of 0.501 ± 0.044, p = 0.26, minimum detectable effect 0.574. This
  rules out a strong association, not a modest one.
- **Line-final `m` behaves like a rewrite of `iin`; line-initial `s` does not.** Share of
  rewritten tokens attested as line-medial types, against the 0.7012 baseline for line-final
  tokens: `m` → `iin` moves 0.538 → **0.701** (lands exactly on baseline), gallows-stripping
  0.325 → 0.693, `g` → `y` 0.200 → 0.563, but line-initial `s`-stripping moves the *wrong way*,
  0.733 → 0.615. And a hard ceiling: line-final `m` occurs at 15.80% while line-medial
  `iin`-final occurs at 10.88%, so any `iin` → `m` account explains at most **68.8%** of
  line-final `m`.
- **The structure is not one scribe's habit.** Within-word h2 by hand: H1 2.07, H2 1.85,
  H3 1.96, H4 2.18, H5 2.01 — all about a bit below natural languages, in five distinct
  physical hands. Hands 2 and 3 are lexically indistinguishable (equalized JSD 0.28 against a
  self-split noise floor of 0.19–0.26) while H1 versus any B-hand runs 0.51–0.67: language
  (Currier A/B), not scribal identity, drives the lexicon.

### 1.6 The frozen invariant battery

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/currier-ab-signature-dark.svg">
  <img alt="Signature vocabulary rates per 1,000 tokens in Currier A versus Currier B" src="docs/figures/currier-ab-signature-light.svg" width="100%">
</picture>

<sub>The Currier A/B split. The two 'languages' share a grammar but swap lexicons — <code>daiin</code>, <code>chol</code>, <code>chor</code> carry A; <code>chedy</code>, <code>shedy</code> and the <code>qok-</code> words carry B, and <code>qokeedy</code> never occurs in A at all.</sub>


<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/scribe-entropy-dark.svg">
  <img alt="Conditional character entropy by scribal hand against the medieval Latin band" src="docs/figures/scribe-entropy-light.svg" width="100%">
</picture>

<sub>The low-entropy anomaly survives every one of Lisa Fagin Davis's five hands (1.85–2.18 bits), so it is not one scribe's habit. Hand 4 is data-poor — read with care.</sub>


Every number below is a regression golden (`results/goldens_dev.json`, SHA256 `f1b82e27…`),
independently re-derived by three blind implementations from the raw TSVs, agreeing to the
last digit.

| invariant | this repository | published | status |
|---|---|---|---|
| tokens / types (full corpus) | 39,001 / 8,112 | Reddy & Knight 2011: 37,919 / 8,114 (Takahashi corpus) | consistent |
| most frequent word | `daiin`, 847 clean (4.53% of A tokens) | Bowern & Lindemann: 4.5% of A | exact |
| h1, no-space stream (full) | 3.865 | Zandbergen ZL-EVA 3.862 | exact |
| h2 within-word / with-space / no-space | 2.05 / 2.10 / 2.27 | Latin ~3.13–3.27; below all 250 languages in B&L's sample | band |
| Zandbergen-convention conditional entropy (full) | 1.8425 | Zandbergen 1.836 | Δ ≤ 0.007 bits |
| Zipf slope, ranks 1–1000 (dev) | −1.03 (R² = 0.98) | no published numeric value | **novel** |
| Heaps β (dev) | 0.72 | no published value | **novel** |
| word length, mean / mode (dev tokens) | 4.96 / 5 | R&K: narrow binomial, mode 4–5 | consistent |
| paragraph-initial gallows | 82.5% dev / 83.7% full | ~85% (B&L) | consistent |
| `m`-final tokens that are line-final (dev) | 71.3% (baseline 11%) | Currier: 85% (his transliteration) | band |
| Currier A/B lexical JSD, equalized (dev) | 0.48 (noise floor 0.19–0.26) | A/B split confirmed independently | consistent |

The h1 = 3.862 replication and the recovery of Zandbergen's exact conditional-entropy
convention (H(pairs) − H(unigrams), within-word pairs, spaces uncounted) closed the last
known measurement-convention gap between this pipeline and the reference literature.

---

## 2. What makes this different from most Voynich work

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/t5-nondiagnostic-dark.svg">
  <img alt="A registered test that returns the same answer on every corpus, including a simulation of its own alternative" src="docs/figures/t5-nondiagnostic-light.svg" width="100%">
</picture>

<sub>Why the validation gates exist. This registered test compared two fitting regimes and looked decisive on Voynichese — until the same statistic was run on a corpus generated under the hypothesis it was meant to test (orange), where it gave the same answer. Every bar is positive, so the test discriminates nothing. It was withdrawn.</sub>


The manuscript's literature is dominated by results that look decisive and do not replicate.
Four design choices, all made before any modelling, are the point of the repository.

**Pre-registration.** `HYPOTHESES.md` was frozen before any decoding work and is
append-only: success tiers, seven falsification criteria any candidate solution must meet, 17
registered hypotheses with numeric priors (H5 structured meaninglessness 0.35 as the family
to beat, H2 verbose cipher 0.25 across eight languages, H1 monoalphabetic 0.005 as a pipeline
test, and an explicit 0.080 "none of the above" honesty reserve), and a decision statistic
defined in advance — Λ, a total held-out log₁₀ likelihood ratio, with a win requiring both a
95% BCa bootstrap lower bound above `2 + log₁₀ K` *and* a practical margin of ≥ 0.01
bits/token. Every registered round names its commit hash. No hypothesis has met that bar.

**A frozen validator battery.** Eight families of invariants — Zipf/Heaps, character
entropies, word-length distribution, line-position effects, paragraph-gallows enrichment,
Currier A/B split with a within-section control, section clustering, and labelese as a
separate register — are frozen with checksums in `results/goldens_dev.json`. Any pipeline
change must reproduce them; changes require a version bump, both files retained, the diff
published, and a justification written *before* the new goldens are inspected. Parser changes
may never cite hypothesis scores as motivation. The battery has already earned this: it
caught a paragraph-flag misalignment mid-round that had reported a dev gallows rate of 0.22
instead of 0.819.

**A stratified sheet-level hold-out that has never been touched.** 18 of 101 physical sheets
(recto+verso together, foldout panels together) were vaulted by deterministic SHA256-ranked
stratified sampling over section × scribe, so no physical writing surface straddles the
boundary. The split is checksummed and was independently audited (disjointness, completeness,
sheet integrity, proportions, stratification, byte-identical determinism: 6/6 pass). The
canonical loader defaults to dev; `load_full()` raises unless given an explicit unseal reason.
The lifetime budget is 8 evaluations, each requiring registered point predictions and a
pre-committed model hash. **The count stands at 0.** Two protocol slips (a fine-grained
vault-inclusive battery file that briefly existed; three scripts reading `words.tsv` directly
rather than through the loader, verified to have reproduced dev semantics exactly) are logged
in `VAULT.md` rather than quietly fixed. Known coverage gaps — no hand 5, no text-only,
cosmological or astronomical sections in the vault — are declared in §7.9.

**Validation gates that killed six of the authors' own instruments.** The binding rule
(§11.7): *no directional test may be registered until it has been validated against a
simulation of its own alternative.* It was adopted after a registered test produced a clean,
publishable-looking result that turned out to be mathematically incapable of failing.

| instrument | round | what it was for | why it died |
|---|---|---|---|
| **T5** | Phase 6 | type-fitting vs token-fitting as a test of H4 (codebook) | token-fitting is the MLE for a frequency-weighted test set, so it wins for *any* non-uniform text: Latin +0.693, Italian +0.911, **a corpus generated exactly under H4's own story +0.658/+0.704**, Voynichese +0.954. The prediction was unsatisfiable. |
| **T7** | Phase 7 | does word form predict word frequency (systematic codebook)? | raw statistic separated simulations beautifully (+0.642 vs +0.005) but is confounded by Zipf's law of abbreviation; against a length- and frequency-preserving shuffle the separation collapses to 0.064 against a pre-set gate of 0.20 |
| **S2** | Phase 8 | MDL, flat vs normalised+flags, for a layout overlay | could not detect a *planted* overlay: +0.41% against a 1.0% threshold. MDL over characters can essentially never reward an expansion rewrite — near-zero power against its own hypothesis |
| **S4** | Phase 8 | in-sample per-class grammars vs shared+rewrite | favoured "overlay" on all three corpora *including the flat control*: k grammars cost k× the parameters, so it measured parsimony |
| **S5** | Phase 8 | the same comparison, scored held-out | passed a two-sided gate and returned a clean Voynich verdict of −0.2928 — then review found model B was not a decodable code (a stripped gallows charged only a binary flag; the decoder cannot know which of `p/t/k/f/cph` to restore). Charging the required ~1.63 bits per firing moves the planted arm to −0.0119. **Verdict withdrawn.** |
| **alternation screen v1** | Phase 9 | discovery of productive alternations | failed recovery, then failed silence twice (8, then 2 false positives against a registered criterion of zero). Rather than loosen the criterion after seeing the result, the corrected criterion was registered in §14.6 and only then re-run — where it passed (§1.4) |

Two further interpretations were withdrawn on the same grounds: a "the lexicon tunes to weight
zero, so words are generated rather than selected" result that a simulated nomenclator
reproduces exactly, and a "line conditioning adds nothing" null that was an artifact of
bolting a class-conditional lexicon onto a base whose lexicon term had already tuned to zero
(the difference vector was identically zero and the bootstrap CI was NaN).

The rate is the finding: **statistics that look decisive on Voynichese routinely turn out to
be non-diagnostic when run against a simulation of their own alternative.** Every round also
ran blind recomputation by an independent agent barred from `analysis/` and `results/`, plus
an adversarial methodology review whose findings were adopted as dated amendments — in one
case overturning the round's provisional headline before publication.

---

## 3. Reproducing the results

Python 3.11 or newer. The dependency set is small: **numpy** (throughout) and **scipy**
(bootstrap CIs, Spearman correlations). The parser and the BPE/MDL code are pure standard
library. There is no `requirements.txt` in the repository yet; the two lines below are the
whole environment.

```sh
git clone https://github.com/jjlatval/voynich-manuscript
cd voynich-manuscript
python3 -m venv .venv
.venv/bin/pip install numpy scipy
```

All analysis scripts assume they are run with `.venv/bin/python` from the repository root.
The parsed TSVs are committed, so step 1 is only needed to verify the parse.

```sh
# 1. Parse (optional; regenerates the committed TSVs)
.venv/bin/python parse_ivtff.py ZL3b-n.txt .          # ZL -> pages/lines/words.tsv at root
.venv/bin/python parse_ivtff.py data/IT2a-n.txt parsed_it
.venv/bin/python parse_ivtff.py data/GC2a-n.txt parsed_gc

# 2. Split and freeze (deterministic; re-running must be byte-identical)
.venv/bin/python analysis/make_vault.py

# 3. Invariant battery and regression gate  -- run this before and after any change
.venv/bin/python analysis/battery.py                  # results/battery_{dev,full}.json, goldens
.venv/bin/python analysis/check_goldens.py            # must print "all goldens reproduce"
.venv/bin/python analysis/build_db.py                 # optional SQLite mirror (corpus.db)

# 4. Triangulation across transliterations
.venv/bin/python analysis/triangulate.py              # results/triangulation.json

# 5. Learned tokenization (Phase 3): controls first, then one BPE run per corpus
.venv/bin/python analysis/make_controls.py            # data/controls/*.txt
.venv/bin/python analysis/tokenize_bpe.py ZL .
.venv/bin/python analysis/tokenize_bpe.py IT parsed_it
.venv/bin/python analysis/tokenize_bpe.py GC parsed_gc
.venv/bin/python analysis/tokenize_bpe.py latin data/controls/latin.txt
.venv/bin/python analysis/tokenize_bpe.py italian data/controls/italian.txt
# ... and likewise latin_vc, latin_vc_matched, latin_homo_s408, latin_homo_s409,
#     latin_null, zl_shuffled, zl_typeshuffle
.venv/bin/python analysis/classify_merges.py          # results/merge_audit.json
.venv/bin/python analysis/hmm_states.py               # results/hmm_states.json

# 6. Hypothesis rounds (each writes its own results/phase*.json)
.venv/bin/python analysis/phase4_tournament.py        # model tournament + ablations
.venv/bin/python analysis/phase4_generate.py          # posterior-predictive samples
.venv/bin/python analysis/phase5_labels.py
.venv/bin/python analysis/phase5_zodiac_rings.py
.venv/bin/python analysis/phase6_tournament.py
.venv/bin/python analysis/phase6_systematicity.py
.venv/bin/python analysis/phase7_simulate.py          # validation-gate simulations
.venv/bin/python analysis/phase7_ppc.py
.venv/bin/python analysis/phase8_layout.py
.venv/bin/python analysis/phase9_alternations.py
```

The cross-validation and simulation rounds (steps 5–6) are the expensive ones; the battery and
triangulation run in seconds. Verify the freeze at any point with:

```sh
shasum -a 256 vault_folios.tsv dev_folios.tsv results/goldens_dev.json HYPOTHESES.md
```

and compare against the checksums recorded in `VAULT.md`.

---

## 4. Repository layout

| path | contents |
|---|---|
| `HYPOTHESES.md` | the pre-registration: success tiers, falsification criteria, hypothesis register and priors, every dated amendment. **Read this before any analysis.** |
| `VAULT.md` | split protocol, vault sheet list, integrity checksums, append-only unsealing log, per-round scoring-time commit hashes |
| `ZL3b-n.txt` | the Zandbergen–Landini transliteration v3b, IVTFF 2.0, basic EVA |
| `parse_ivtff.py` | IVTFF parser producing the three tables below |
| `pages.tsv` | 227 folio sides with decoded page variables: quire, page-in-quire, illustration type, Currier language, scribal hand |
| `lines.tsv` | 5,385 loci with cleaned EVA text and paragraph-start flags |
| `words.tsv` | 39,001 tokens with folio, locus, position-in-line, line-initial/final flags, quality flags, page metadata |
| `parsed_it/`, `parsed_gc/` | the same three tables for the Takahashi (EVA) and Claston (v101) transliterations |
| `dev_folios.tsv`, `vault_folios.tsv` | the frozen split |
| `data/` | IT and GC source transliterations, Project Gutenberg control plaintexts, and `data/controls/` — the generated cipher, shuffle and codebook-simulation corpora |
| `docs/figures/` | the README figures as standalone SVGs, light and dark, extracted from `results/dashboard.html` |
| `analysis/corpus.py` | **the canonical loader.** `load_dev()` is the default; `load_full()` refuses without an explicit unseal reason |
| `analysis/battery.py`, `check_goldens.py` | invariant battery and the regression gate |
| `analysis/make_vault.py`, `build_db.py` | deterministic split; SQLite mirror |
| `analysis/tokenize_bpe.py`, `make_controls.py`, `classify_merges.py`, `hmm_states.py` | learned tokenization and its controls |
| `analysis/phase4_*.py` … `phase9_*.py` | one module set per registered round: models, harness, simulations, gates |
| `results/goldens_dev.json` | the frozen regression target (checksummed in `VAULT.md`) |
| `results/REPORT.md` | round-by-round narrative report — the long form of section 1 above |
| `results/*.json` | every number in this README, as produced by the scripts |
| `corpus.db` | SQLite mirror of pages/lines/words plus an experiments log (git-ignored, rebuildable) |

Cleaning conventions used by the parser (each is a modelling decision, and results that depend
on one are reported as such): `{...}` comments removed; `<%>`/`<$>`/`<~>` markers removed with
paragraph start kept as a flag; `<->` drawing gaps treated as word separators; `[a:b]`
alternate readings resolved to the first option and flagged; extended `@nnn;` glyphs and `?`
kept literally and flagged; uncertain comma-spaces treated as spaces and flagged at line level.

---

## 5. Declared limitations

Stated here rather than buried, because several affect how the numbers above may be read.

- **All character-level statistics are alphabet-dependent.** This is pre-registered, and
  section 1.1 is what happens when the alphabet is treated as the variable under study.
- **The Phase 6 slot grammar is not a properly normalised distribution over strings.** It
  conditions on position-from-end, so it receives word length for free; every Phase 6
  bits/token figure carries an unpaid length-coding cost and is not strictly comparable with
  the lexicon models of Phase 4.
- **Model-order censoring.** HMM state analysis has BIC still falling at k = 16 on both
  alphabets; EM restarts hit the 80-iteration cap unconverged. The reported slot grammar is a
  compute-budget-limited view.
- **Posterior-predictive M is below protocol.** §7.7 specifies M = 200 generated corpora;
  Phase 7 ran M = 24, compute-driven and declared. The failures are large enough that this does
  not change the verdict.
- **No image data.** Nothing in this repository analyses the drawings. The label taxonomy used
  in Phase 5 is the transcribers' record of what kind of drawn object each label attaches to,
  not an image analysis. The Romance-script month names and the 2024 multispectral f1r column
  are excluded from the transliteration by IVTFF rule and are treated as context, not data.
- **The confound-corrected form/frequency observation (+0.206, versus +0.060 for the strongest
  codebook simulation, +0.013 Latin, +0.036 Italian, +0.005 homophonic cipher) is a conjecture,
  not a finding.** The instrument that would have tested it failed its gate.
- **Vault coverage gaps**: no hand 5, and no text-only, cosmological or astronomical sections
  are represented in the hold-out; hand 4 appears only via sheet f71.
- **`results/REPORT.md` is current as of the Phase 9 rerun (§14.7).

---

## 6. What this project does NOT claim

- **No decipherment, no translation, no candidate plaintext, no proposed mapping.** Nothing in
  this repository reads a single word of the manuscript, and no reading is in preparation.
- **No hypothesis has won.** Zero of 17 registered hypotheses has met the pre-registered
  decision threshold. The tournament ordering by held-out bits/token is *not* a verdict:
  every registered family also fails the generative battery, which is precisely why the
  "none of the registered models is adequate" reserve remains live.
- **No claim that the manuscript is meaningless.** The structured-meaninglessness family is
  the strong null every other account must beat; it has not itself been established, and its
  registered self-citation member was beaten by its own ablations.
- **No claim that the manuscript is meaningful, or in any particular language.** The verbose
  cipher of Latin scored worst of the non-degenerate registered models, but under a declared
  structural handicap, so that loss is explicitly not usable as evidence against the family.
- **H4 (constructed language / nomenclator) is untested, not refuted.** The registered test
  for it was mathematically incapable of failing, and a fair implementation was deliberately
  not built because the statistic that would make it testable did not pass its gate.
- **The low h2 anomaly is not "explained away" as evidence for anything.** Section 1.1 shows
  it is a function of tokenization granularity. That removes an argument from circulation; it
  does not supply a replacement conclusion.
- **The zodiac result excludes a repeating name cycle only.** It does not exclude distinct
  star names, degree names, or any other all-distinct naming scheme — that design cannot speak
  to those.
- **Phase 8 issues no verdict on a layout layer.** A corpus that provably contains such a
  layer is indistinguishable from the manuscript under the instrument that was built, so
  "distinct content per position" could never have meant "no layout layer", and the number
  that said so is withdrawn.
- **The alternation inventory is not evidence of morphology.** Productive alternation is
  produced by natural-language morphology and by systematic generators alike; the inventory
  constrains both and adjudicates neither.
- **No claim of authorship, date, provenance, or purpose** of MS 408.
- **No claim of priority.** Several results replicate long-known properties (labelese as a
  distinct register, `o`-initial labels, line-final `m`, paragraph-initial gallows). Where a
  number appears to be novel — the Zipf slope over ranks 1–1000, Heaps β — it is flagged as
  novel precisely because there is nothing published to replicate against.

---

## 7. Data provenance and citation

**The transliterations are not this project's work.** `ZL3b-n.txt` is the Zandbergen–Landini
transliteration, version 3b (2025-05-13), in IVTFF 2.0 format using the basic EVA alphabet —
the reference-grade complete transliteration of Beinecke MS 408. Its canonical home is
https://www.voynich.nu/transcr.html with data files at https://www.voynich.nu/data/; this copy
was obtained from the GitHub mirror `newtfire/voynichTEI`. `data/IT2a-n.txt` (Takeshi
Takahashi, basic EVA) and `data/GC2a-n.txt` (Glen Claston's v101) come from the same voynich.nu
data directory. The scribal-hand page variable `$H` encodes Lisa Fagin Davis's hands 1–5.

**If you use this repository, cite the underlying data as well as the code.** Zandbergen's
files are freely available for research on the condition that they be credited: cite
**René Zandbergen and Gabriel Landini** and the **EVMT (European Voynich Alphabet and
Morphology / transliteration) project**, per the terms stated at https://www.voynich.nu/.
The MIT license in `LICENSE` covers **the code and the analysis in this repository only**; it
does not extend to the transliteration files, which remain the work of their authors under
their own terms.

Control corpora: Latin (Caesar, *De Bello Gallico* I–IV, ~123k characters as used) and Italian
(Dante, *Divina Commedia*, ~239k) from Project Gutenberg; the Vulgate text is staged for a
future round. Derived cipher, shuffle and codebook-simulation corpora in `data/controls/` are
generated by `analysis/make_controls.py` and `analysis/phase7_simulate.py`.

High-resolution images of MS 408 are available from the Beinecke Library digital collections;
the 2024 multispectral images of ten folios are discussed on Lisa Fagin Davis's *Manuscript
Road Trip*. Neither is used here.

To cite this repository, see `CITATION.cff`.

Literature this work compares itself against, in the form in which it is cited in
`results/REPORT.md`: Reddy & Knight (2011) on corpus statistics; Bowern & Lindemann (2021) on
the linguistic profile and the cross-language entropy comparison; Zandbergen (voynich.nu) on
transliteration and entropy conventions; Davis (2020) on the five scribal hands; Currier on
line structure and the A/B languages; Stolfi on word-length laws and core–mantle–crust
structure; Landini (2001) on Zipf behaviour; Bennett (1976) on entropy; Timm & Schinner on
self-citation; Rugg on grille generation; Gaskell & Bowern on human-produced pseudo-text.

## 8. License

MIT — see `LICENSE`. Copyright 2026 Joni Latvala. Code and analysis only; see section 7 for
the transliteration data.
