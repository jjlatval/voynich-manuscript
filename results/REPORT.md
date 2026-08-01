# Phase 0 + Phase 2 foundation report

*2026-08-01. Corpus: ZL3b-n (Zandbergen–Landini 3b, basic EVA), parsed per README
conventions. Scopes: **full** = whole manuscript (closed literature-comparison list
only, HYPOTHESES.md §7.2); **dev** = full minus the 18 vaulted sheets (all goldens,
all fine-grained statistics, all future fitting). Freeze commit: `2ea22993`.*

## What was built

- `HYPOTHESES.md` v1.0 + **v1.1 addendum** (§7, adopted same-day after independent
  adversarial review): success tiers, testable falsification criteria (5-fold CV
  equivalence test, δ=5%, BCa bootstrap), 8-evaluation vault budget, multiple-
  comparisons rules (log₁₀ BF ≥ 2, Bonferroni), parameter accounting, posterior-
  predictive acceptance criteria, goldens change policy.
- `VAULT.md` + split TSVs — deterministic stratified hold-out at physical-sheet
  granularity (18/101 sheets, 40/227 folio sides, 15.9% of tokens), SHA256-
  checksummed, independently audited (6/6 checks pass), unsealing log opened.
- `analysis/` — `make_vault.py`, `battery.py` (invariant battery), `check_goldens.py`
  (regression gate; passes), `corpus.py` (dev-default loader; `load_full()` requires
  an unseal reason), `build_db.py` → `corpus.db` (SQLite + experiments table).
- `results/goldens_dev.json` — frozen dev goldens, sha256 `384e0038…`, recorded in
  VAULT.md and committed.

## Verification (all three layers passed)

1. **Blind recomputation** — three independent agents (pure stdlib, awk/shell,
   pandas), barred from reading `analysis/` or `results/`, re-derived 30+ statistics
   from the raw TSVs. **Every number agreed to the last digit** with the battery:
   counts, entropies, Zipf slope, Heaps β, word-length histogram, line-position
   means, m-rates, gallows rate (619/740).
2. **Vault audit** — disjointness/completeness, sheet integrity, proportions,
   stratification, determinism (byte-identical re-run), checksums: 6/6 pass.
3. **Adversarial pre-registration review** — 3 critical + 6 major + 5 minor
   loopholes found (no enforcement of the freeze; fine-grained vault-inclusive
   battery on disk; statistically undefined primary criterion; unlimited vault
   peeks; no multiple-comparisons rule; vault coverage gaps; subjective "reading
   quality" escape hatch; goldens amnesty clause; post-hoc transliteration choice).
   **All fixed same-day** via §7 addendum + code changes (closed `LIT_FULL_KEYS`
   list, dev-default loader, git freeze commit) — before any modeling.

## Headline invariants vs published values

| Invariant | Ours | Published | Verdict |
|---|---|---|---|
| Tokens / types (full) | 39,001 / 8,112 | Reddy & Knight 2011: 37,919 / 8,114 (Currier transcr., 225 pp.) | ✓ consistent |
| Most frequent word | daiin 847 clean (+1 flagged) | daiin; 4.5% of A tokens (B&L 2021) — ours: 4.53% of A | ✓ exact |
| Currier A / B tokens (full) | 11,605 / 24,061 | B > A ~2:1; ZL-based 2026 arXiv splits agree | ✓ |
| chedy in A / in B (per 1000) | 0.09 / 21.5 | "does not occur at all in A" (Zandbergen); 2.1% of B (B&L) — ours 2.15% | ✓ |
| h1 char entropy (no-space stream, full) | **3.865** | **Zandbergen ZL-EVA: 3.862**; Voynich transliterations 3.83±0.04 vs plaintexts 4.01±0.02 | ✓ exact |
| h2 conditional (within-word / with-space / no-space) | 2.05 / 2.10 / 2.27 | Bennett 1976: 2.22 (own alphabet); Zandbergen ZL-EVA spaces-excluded: 1.836; Latin ~3.13–3.27; lower than all 250 languages in B&L's sample | ✓ band; exact-convention replication is an open item (§7.10) |
| Zipf slope, ranks 1–1000 (dev, clean text) | −1.03 (R²=0.98) | no numeric value published; "~inverse" (Landini 2001) | **novel number** |
| Zipf slope, ranks 1–100 | −0.64 | flat head (known) | ✓ |
| Heaps β (dev, clean text) | 0.72 | **no published value**; hapax ≈ half of types; TTR at high end of natural languages (Turkic-like) | **novel number** |
| Word length mean / mode (dev tokens) | 4.96 / 5 | R&K 2011: narrow binomial, most common 4–5 | ✓ |
| Word length, types (mean) | 6.35 | Stolfi: types = 1+Binom(9,½), mean 5.5 — **under his glyphification**, not raw EVA | consistent w/ caveat |
| Paragraph-initial gallows | 82.5% dev / 83.7% full | ~85% (B&L 2021) | ✓ |
| p/f rate: para-initial vs other lines | 4.16% vs 0.28% (15×) | "90–95% of p/f in first lines" (Currier) — ours: p dominant para-initially (333/740 first chars) | ✓ |
| `m`-final tokens that are line-final (dev) | 71.3% (vs 11% baseline, 6.3×) | Currier: 85% (his transliteration) | ✓ band |
| `g`-final line-final share | 80.2% | m and g line-final variants (B&L) | ✓ |
| Line-initial words longer | 5.42 vs 4.93 (medial) vs 4.72 (final) | "line is a functional entity" (Currier) | ✓ |
| A vs B lexical JSD (equalized, dev) | 0.48 (noise floor 0.19–0.26) | A/B split confirmed quantitatively (arXiv 2604.25979, 89.2% held-out accuracy) | ✓ |
| herbal-A vs herbal-B JSD (dev) | 0.58 | split survives within-section | ✓ |
| Labelese vs text (dev) | JSD 0.73; label h2 2.46 vs 2.05 | labelese a known distinct register | ✓ |

## Scribe-conditional structure (the discriminator scaffold — dev scope)

Clean text tokens per hand: H1 8,283 · H2 9,108 · H3 9,192 · H4 526 · H5 838.
Davis 2020: five scribes; B&L 2021: scribe 1 writes A, scribes 2–5 write B —
our metadata agrees (H1 pure A; H2/H3/H5 ≈ pure B; H4 mostly unassigned zodiac
pages, data-poor: treat H4 as weak).

- **The low-entropy anomaly survives every hand:** within-word h2 by hand:
  H1 2.07 · H2 1.85 · H3 1.96 · H4 2.18 · H5 2.01 — all ~1 bit below natural
  languages, in five different physical hands. Structure is not one scribe's tic.
- **Hands 2 vs 3 are lexically indistinguishable** (equalized JSD 0.28 ≈ self-split
  noise floor 0.19–0.26) despite distinct physical hands — two scribes, one system.
  H1 vs any B-hand: 0.51–0.67 → language (A/B), not scribal identity, drives lexicon.
- Phase 4 caveat: hand × language × section are confounded; the clean discriminator
  compares hands within a language/section cell (H2 vs H3 within B is the first
  such cell and already shows convergence).

## Section structure (dev)

Closest pair: biological|stars (both Language B; the known Quire-13/20 affinity);
farthest: astronomical|biological. Full matrix in `battery_dev.json`.

## Open flags

1. **h2 convention gap** (§7.10): Zandbergen's ZL-EVA 1.836 not yet reproduced —
   replicate his IVTT options before treating cross-study h2 as exact.
2. **Zipf slope and Heaps β are novel numbers** — nothing published to replicate
   against; they are goldens, and β is sensitive to section ordering (B&L note B is
   a Zipf outlier unless chedy/shedy merge — a Phase 3 tokenization hook).
3. Binomial ML on token lengths picks n≈19 (variance too high for Stolfi's n=9);
   Stolfi's fit is over *types* in his glyphification — reconcile in Phase 3, where
   alphabet choice is the variable under study.
4. Vault coverage gaps acknowledged in §7.9 (no H5, three sections dev-only).
5. All character-level statistics are EVA-alphabet-dependent (pre-registered caveat).

---

# Phase 1 addendum — corpus triangulation (2026-08-01, second session)

## 1. The h2 = 1.836 gap is closed (§7.10 resolved)

Zandbergen's convention, recovered from voynich.nu/extra/sol_ent.html: all registers
and all words (with `?` and `@nnn;` *characters* stripped, not whole words dropped),
within-word pairs, spaces uncounted, and "conditional entropy" defined as
H(pairs) − H(all-character unigrams) — not the bigram-prefix-marginal conditional our
h2 uses. Under his convention, our ZL3b full corpus gives **h1 = 3.8654 /
conditional = 1.8425** vs his published **3.862 / 1.836** (Δ ≤ 0.007 bits; residual
consistent with his older ZL file: 188,862 vs our 193,118 characters). The
convention is now a battery statistic and dev golden (`zandbergen_conditional`,
dev = 1.8525).

## 2. Three-transliteration triangulation (dev scope)

| Statistic | ZL (EVA) | IT (EVA, Takahashi) | GC (v101, Claston) |
|---|---|---|---|
| Folio sides present | 227 | 225 (no f116v, fRos) | 226 (no f116v) |
| Tokens, all (full corpus) | 39,001 | 37,919 | 40,700 |
| Alphabet size (dev clean text) | 24 | 21 | **69** |
| h1 within-word | 3.864 | 3.864 | 4.156 |
| h2 within-word | 2.045 | 2.084 | **2.606** |
| Zandbergen conditional | 1.853 | 1.880 | 2.362 |
| Word length mean / mode | 4.96 / 5 | 5.07 / 5 | **3.88 / 4** |
| Zipf slope r1–1000 | −1.032 | −1.014 | −0.994 |
| Line mean length init/med/final | 5.42/4.93/4.72 | 5.51/5.05/4.72 | 4.29/3.82/3.87 |
| Paragraph-initial gallows | 82.5% | 81.7% | n/a (v101 glyph names) |
| A/B JSD (equalized) / self-floor | 0.480 / 0.286 | 0.493 / 0.306 | 0.499 / 0.331 |
| Scribe h2 ordering | 2 < 3 < 5 < 1 < 4 | 2 < 3 < 5 < 1 < 4 | 2 < 5 < 3 < 1 < 4 |

Note: IT's full-corpus token count (37,919) matches Reddy & Knight 2011's published
count *exactly*, confirming their corpus was Takahashi's.

**Conclusions robust across transliterations (manuscript facts, not transcription
artifacts):** every word-level invariant — Zipf slope, word-length shape,
line-position effects, paragraph gallows, the A/B lexical split (far above its noise
floor in all three), and the scribe structure (hand 2 minimal-entropy, hand 4
maximal, in all three; hands 2/3 lexical convergence in both EVA files).

**Alphabet-dependent, as pre-registered:** all character-level entropies. GC's
69-symbol alphabet — which composes glyph groups EVA decomposes (v101 `m` = EVA
`iin`) — raises h2 from 2.05 to 2.61, closing roughly half the gap to Latin (~3.2)
while shortening words (mean 3.88, mode 4). Direction and size are exactly what the
verbose-cipher family (H2/H3) predicts, and this is the motivating observation for
Phase 3's learned tokenization: *the alphabet is the experiment.*

## 3. Priors registered (HYPOTHESES.md §8)

17 hypotheses registered with explicit priors before any Phase 4 scoring: H5
structured-meaninglessness family at 0.35 (T&S self-citation 0.20 as the strong
null), H2 verbose-cipher family at 0.25 across 8 language variants, H3 Latin
abbreviation 0.12, H6 meaningful/filler mixture 0.10, H4 constructed language 0.08,
H0 honesty reserve 0.095, H1 monoalphabetic 0.005 (pipeline test).

## 4. Verification

- **Blind recomputation (IT):** an independent agent, barred from `analysis/` and
  `results/`, re-derived every dev-scope IT statistic from the raw TSVs: h1
  3.864405, h2 2.084120, word length 5.070755/mode 5, Zipf −1.013641, gallows
  0.817323 (519/635), missing folios {f116v, fRos} — all match the triangulation
  exactly. (Its one deviating value, `zandbergen_conditional`, is a documented
  formula misread in the agent's own method notes — it subtracted both marginals.)
- **Blind recomputation (GC):** full agreement to 4+ decimals on all v101 numbers:
  h1 4.155789, h2 2.606046, alphabet 69, word length 3.879349/mode 4, Zipf
  −0.993586, A/B JSD 0.498802 (A=9,331 vs B=20,278 subsampled). Full-corpus type
  counts (IT 8,151; GC 9,876) supplement the dev-scope table above.
- **Priors review:** an adversarial Bayesian-methods critic found the §8 decision
  procedure under-specified in 4 critical ways (Λ undefined in unit/kind; correction
  mechanics absent; H0 unscoreable yet mass-bearing; H5-oth unfalsifiably broad)
  plus 8 further issues. All adopted as the §8.0 amendment **before any scoring**:
  Λ is now a defined total log₁₀ likelihood-ratio with CI + effect-size
  requirements, threshold 2 + log₁₀K, three named outcomes, implementation-required
  scoring (incl. the H5-ts approximation registration), family disjointness fixes,
  an H2-nonrom row, explicit exclusions, daggered double-counting priors with a
  mandatory uniform-prior sensitivity report, and commit-time prior freezing.
