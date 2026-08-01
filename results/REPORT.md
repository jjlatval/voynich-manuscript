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

## Next session (Phase 1/2 continuation)

- Pull IT and GC transliterations from voynich.nu; parity goldens across
  transliterations (conclusions that flip = transcription artifacts).
- Replicate Zandbergen's exact entropy pipeline (closes §7.10).
- Register per-hypothesis priors table (§7.5) before any Phase 4 scoring.
