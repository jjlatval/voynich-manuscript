# VAULT.md — Held-out corpus protocol

Created 2026-08-01 by `analysis/make_vault.py` (seed string `MS408-vault-v1`,
SHA256-ranked stratified sampling; see script for the exact algorithm). Rules of use
are pre-registered in `HYPOTHESES.md` §2: **no fitting, tuning, or exploratory
analysis touches vault folios.** The battery reports vault-inclusive numbers only for
literature comparison of corpus-level totals; all goldens are dev-set.

## Split summary

- Units: physical sheets (recto+verso; foldout panels together; f85/f86/fRos one sheet)
- 18 of 101 sheets vaulted → 40 of 227 folio sides (17.6%), 6,208 of 39,001 tokens (15.9%)
- Stratified by (section × scribe). Small-strata rule: strata with ≤2 sheets stay
  entirely in dev; n=3 strata contribute exactly 1 sheet (33%, above the 20% target —
  accepted for coverage); n≥4 strata contribute round(0.2n), capped at n−1.
- **Known coverage gaps** (HYPOTHESES.md §7.9): no hand-5 tokens; no text-only,
  cosmological, or astronomical sections; hand 4 only via f71 (~190 clean text tokens).
- Independently audited 2026-08-01: disjointness/completeness, sheet integrity,
  proportions, stratification, determinism, and checksums all verified by direct
  recomputation.

## Vault sheets

| Stratum | Sheets |
|---|---|
| biological / hand 2 | f81, f83 |
| herbal / hand 1 | f3, f6, f9, f10, f14, f20, f25, f29, f56 |
| herbal / hand 2 | f33, f39 |
| herbal / hand 3 | f95 |
| pharmaceutical / hand 1 | f102 |
| stars / hand 3 | f107, f108 |
| zodiac / hand 4 | f71 |

## Integrity checksums (SHA256)

```
vault_folios.tsv          f8520c20bd14abb7398e9d06e9e2c0dd1a9f7d77374a0a3a8c7cd226e059ed94
dev_folios.tsv            e5790f44fa1559ad964f558985c182fa61e5d2665e9b00b2fc8555e7e97c7edc
results/goldens_dev.json  f1b82e27ecd9e771bf16e4bc7733cceba271fdd30c3f16ab84a33b2fac63ce56
HYPOTHESES.md (v1.2)      8b52447826a25a330e845f7e046ba6147fa85dc9e50d6e5279c462803ee6c312
```

Goldens history: `384e0038…` (v1.1 freeze, commit 2ea22993) → `f1b82e27…`
(2026-08-01, commit da42543): purely additive — the §7.10-registered
`zandbergen_conditional` statistic was appended; every pre-existing golden value is
byte-identical (verified by check_goldens.py before commit). Prior versions remain
retrievable from git history per §7.8.

Verify with: `shasum -a 256 vault_folios.tsv dev_folios.tsv results/goldens_dev.json HYPOTHESES.md`

## Unsealing log

*(append-only; every vault evaluation gets an entry: date, hypothesis + registered
predictions (HYPOTHESES.md section), result. The count of entries is a reported
statistic. Lifetime budget: 8 evaluations — HYPOTHESES.md §7.4.)*

- **2026-08-01 — protocol note, not an evaluation:** before the closed-list
  restriction (HYPOTHESES.md §7.2) was adopted, one battery run stored fine-grained
  vault-inclusive statistics (per-scribe/section JSD matrices, line effects, Heaps)
  in `results/battery_full.json`, and full-scope values of those statistics were
  viewed during the same-day literature comparison. The file was regenerated
  restricted the same day. Recorded here as a one-time exposure.
- **2026-08-01 — protocol slip, not an evaluation:** the first versions of the
  Phase 3 scripts (`tokenize_bpe.py`, `make_controls.py`, `hmm_states.py`) read
  `words.tsv` directly with inline dev filters instead of going through
  `analysis/corpus.py` as §7.4 requires. An independent audit verified the inline
  filters reproduced `load_dev` semantics exactly (28,403 dev tokens throughout) —
  **no vault data was touched** — but the single-guardrail design was bypassed.
  Fixed the same day: `corpus.py` gained `load_dev_clean_text(corpus_dir, alphabet)`
  and all three scripts now use it.

## Phase 4 reference implementations (§8.0(d) register)

- **2026-08-01, commit `5a109d0`** — round 1 implementations committed before the
  first scoring run: H1 (`analysis/phase4_models.py::MonoSubstitution`),
  H2-lat v0.1 (`VerboseCipherLatin`), H5-ts v0.1 (`SelfCitation`), H5-oth v0.1
  (`SlotHMM`), baselines B0/B1, harness (`analysis/phase4_tournament.py`).
  Protocol: HYPOTHESES.md §9. Scope: dev 5-fold CV only; the vault remains sealed
  (0 of 8 evaluations used).
- **2026-08-01, commit `a6d8f6b`** — scoring-time hash for the corrected round-1
  rerun (per §9.6.8: supersedes 5a109d0, which predated the H5-ts perf change, the
  a-z Latin LM fix, the H2 normalization fix, ablation models, and the Latin corpus
  cleanup). The first run's results (H2 improper-likelihood variant) are retained in
  git history only; results/phase4_cv.json from this commit forward is canonical.
- **2026-08-01, commit `20576a3`** — Phase 6 implementations committed before the
  first scoring run (§11): H4 codebook (`phase6_models.py::CodebookH4`), positional
  slot grammar, line-conditioning wrapper, T5 word-form harness, T6 systematicity
  test. Dev 5-fold CV only; vault remains sealed (0 of 8 evaluations used).
- **2026-08-01, commit `a8ed626`** — Phase 6 scoring-time hash (supersedes
  20576a3 per §11.7.6, repeating the §9.6.8 correction): includes the LAM_GRID and
  line-tuner fairness fixes and the §11.7 `LineConditionedGrammar`. Result JSONs
  committed with it. Vault remains sealed (0 of 8 evaluations used).
- **2026-08-01, commit `ba4851b`** — Phase 8 scoring-time hash (§13.6). Three
  instruments, three failed gates, no verdict; vault sealed (0 of 8 used).
- **2026-08-01, commit `d0a32df`** — Phase 9 (§14). Discovery screen failed its
  §14.4 gate; no Voynich result reported. Vault sealed (0 of 8 used).


---

## History rewrite — 2026-08-01

The git history was rewritten once, after publication, for two reasons:

1. `data/vulgate_raw.txt` (6 MB, unreferenced by any script, staged only for a
   registered future round) was purged from every commit. Repository size fell from
   8.0 MB to 3.3 MB.
2. One commit message stated an alternation count of 189 that §14.7 later corrected
   to 38; the message now says so.

**No file content other than that one deletion was altered, and no result changed.**
Because this project cites scoring-time commit hashes as provenance, the full
old → new mapping is recorded here so every citation elsewhere in the repository
remains checkable.

| pre-rewrite | post-rewrite |
|---|---|
| `2ea22993` | `2ea2299` |
| `fff4226` | `fff4226` |
| `da42543` | `da42543` |
| `7293cf6` | `7293cf6` |
| `994db60` | `b15de44` |
| `5a109d0` | `31a07c4` |
| `11f9c87` | `cbb6a44` |
| `75146b5` | `4aff34d` |
| `7adcf87` | `4f58671` |
| `a6d8f6b` | `1344146` |
| `02bebcc` | `b761a70` |
| `d8c3b57` | `f4b23a9` |
| `fdb46d0` | `0004ede` |
| `19be5a3` | `cbd6ac1` |
| `7c54cba` | `c36cc77` |
| `4fc37a3` | `a5a1660` |
| `20576a3` | `54da02c` |
| `c4d5fbb` | `a112166` |
| `2f4d834` | `13abe6f` |
| `a8ed626` | `12d79bb` |
| `817cbec` | `15758d4` |
| `76a2164` | `7e89a54` |
| `134185b` | `5d3efcc` |
| `3d14fc3` | `40f7d7c` |
| `4ac9c76` | `835008e` |
| `ba4851b` | `92c5677` |
| `cf9e507` | `7cb9cf2` |
| `0d03dba` | `5e6f406` |
| `71d749f` | `f262df6` |
| `d0a32df` | `ec42b08` |
| `b1f95ce` | `68e206d` |
| `f8eccd1` | `7c5abe4` |
| `fa08e50` | `34055dc` |
| `789cb7e` | `b1954cb` |
| `e2613ed` | `cb5832e` |
| `3c79e12` | `6308dac` |
| `3399d85` | `de7295a` |

Hashes cited in `HYPOTHESES.md`, `README.md` and `results/REPORT.md` are
**pre-rewrite** hashes; use this table to resolve them.
