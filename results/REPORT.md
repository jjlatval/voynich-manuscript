# Phase 0 + Phase 2 foundation report

*2026-08-01. Corpus: ZL3b-n (Zandbergen–Landini 3b, basic EVA), parsed per README
conventions. Scopes: **full** = whole manuscript (literature comparison only);
**dev** = full minus the 18 vaulted sheets (all goldens and future fitting).*

## What was built

- `HYPOTHESES.md` — pre-registered success tiers, falsification criteria, hypothesis
  register H1–H5, analysis hygiene rules.
- `VAULT.md` + `vault_folios.tsv`/`dev_folios.tsv` — deterministic stratified 20%
  hold-out at physical-sheet granularity (18/101 sheets, 40/227 folio sides, 15.9% of
  tokens), SHA256-checksummed, with an append-only unsealing log.
- `analysis/battery.py` — the invariant battery; `results/goldens_dev.json` — frozen
  dev-scope goldens (sha256 `b93a1e6e…`).
- `analysis/build_db.py` → `corpus.db` — SQLite mirror of the corpus (with
  register/clean/in_dev derived columns) + append-only `experiments` table.

## Headline invariants (dev scope unless noted)

| Invariant | Value | Published target | Status |
|---|---|---|---|
| Tokens / types (full) | 39,001 / 8,112 | ~38–39k / 8,112 | ✓ exact |
| Most frequent word (full) | daiin 848 (847 clean + 1 flagged) | daiin 847 | ✓ |
| Currier A / B tokens (full) | 11,605 / 24,061 | ≈11.6k / 24.1k | ✓ |
| Zipf slope, ranks 1–1000 (clean text) | −1.03 (R²=0.98) | ≈ −1 (natural-language-like) | ✓ |
| Zipf slope, ranks 1–100 | −0.64 | flat head reported in literature | ✓ |
| Heaps β (clean text) | 0.72 | high vocabulary growth | check vs lit |
| h1 char entropy (with space) | 3.89 bits | ~3.8–3.9 | ✓ |
| **h2 conditional entropy (with space)** | **2.10 bits** | famously low, ~2.1–2.3 | ✓ |
| h2 conditional (within-word) | 2.05 bits | — | golden |
| Word length mean / mode (clean text) | 4.96 / 5 | ≈5 / 5, binomial-like (Stolfi) | ✓ |
| Word-length binomial fit (len−1 ~ B(n,p)) | n=19, p=0.21, max pmf err 4.6% | binomial-like | ✓ shape |
| Line-initial / medial / final mean length | 5.42 / 4.93 / 4.72 | initial longer, final shorter | ✓ |
| Word-final `m` rate: final vs medial position | 16.1% vs 0.9% | `m` is line-final phenomenon | ✓ |
| Paragraph-initial gallows rate | 82.5% (dev), 83.7% (full) | high; `p` dominant | ✓ |
| `p`+`f` char rate: para-initial vs other lines | 4.16% vs 0.28% (15×) | strong concentration | ✓ |
| A vs B lexical JSD (equalized) | 0.48 vs self-split noise floor 0.19–0.26 | A/B split is real | ✓ |
| herbal-A vs herbal-B JSD (equalized) | 0.58 | split survives within-section | ✓ |
| Labelese vs text JSD (equalized); label h2 | 0.73; 2.46 vs 2.05 | labels are a distinct register | ✓ |

## Scribe-conditional structure (the discriminator scaffold)

Clean text tokens per hand (dev): H1 8,283 · H2 9,108 · H3 9,192 · H4 526 · H5 838.
Hand↔language confound (dev): H1 is pure Currier A; H2, H3, H5 are (almost) pure B;
H4 is mostly unassigned-language zodiac/cosmological pages **and is data-poor in
running text — treat H4 results as weak**.

- **The low-entropy anomaly survives every hand:** within-word h2 by hand (dev):
  H1 2.07 · H2 1.85 · H3 1.96 · H4 2.18 · H5 2.01 — all far below natural-language
  values, in each of five different physical hands. Structure is not one scribe's tic.
- **Hands 2 vs 3 are lexically indistinguishable** (equalized JSD 0.28 ≈ the 0.19–0.26
  self-split noise floor) despite being distinct physical hands — consistent with two
  scribes producing the *same* underlying system. Hand 1 vs any B-hand: 0.51–0.67,
  i.e. the A/B language split, not scribal identity, drives the lexicon.
- Caveat for Phase 4: hand, language, and section are confounded (e.g. H2 ≈ biological+
  herbal-B, H3 ≈ stars). The clean discriminator test must compare hands *within* a
  language/section cell (H2 vs H3 within B is the first such cell, and it already
  shows convergence).

## Section structure

Closest section pair by equalized JSD: biological|stars 0.35 (both Language B —
the known Quire-13/Quire-20 affinity); farthest: astronomical|biological 0.85.
Herbal|pharmaceutical 0.46 (both A-dominated). Full matrix in `battery_full.json`.

## Notes and open flags

1. **README's `daiin` 847 = clean count;** raw count is 848 (one flagged token).
2. Heaps β ≈ 0.71 is above typical natural-language 0.4–0.6 — worth a literature
   check (high type growth is consistent with the known "many rare words" property).
3. Binomial ML prefers n≈19 (near-Poisson regime), not Stolfi's classic n≈9 — the
   empirical variance (sd 1.79 in full scope) exceeds what B(9,·) allows. The
   *shape* claim (unimodal, near-symmetric, mode 5) reproduces regardless.
4. All character-level numbers are EVA-alphabet-dependent (pre-registered caveat;
   Phase 3 treats tokenization as latent).
5. Equalized JSD is still sample-size-dependent in absolute terms; self-split
   controls give the noise floor at each comparison's size.

## Verification

*(filled in after the blind-recomputation + literature workflow completes)*
