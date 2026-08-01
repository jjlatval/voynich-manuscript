# Voynich Manuscript — Machine-Readable Corpus (ZL3b)

## What this is

- `ZL3b-n.txt` — the **Zandbergen–Landini transliteration, version 3b (2025-05-13)**, in
  IVTFF 2.0 format, basic EVA alphabet. This is the reference-grade, complete
  transliteration of Beinecke MS 408. Canonical home: https://www.voynich.nu/transcr.html
  (data files at https://www.voynich.nu/data/ — e.g. `ZL_ivtff_2b.txt`, `ZL3b-n.txt`).
  This copy was obtained from the GitHub mirror `newtfire/voynichTEI`.
- `parse_ivtff.py` — parser producing the three tables below. Run:
  `python3 parse_ivtff.py ZL3b-n.txt parsed/`
- `pages.tsv` — 227 folio sides with decoded IVTFF page variables:
  quire ($Q), page-in-quire ($P), illustration type ($I), Currier language ($L),
  scribe ($H = Lisa Fagin Davis hands 1–5).
- `lines.tsv` — 5,385 loci (lines/labels) with cleaned EVA text and paragraph-start flags.
- `words.tsv` — 39,001 word tokens with folio, locus, position-in-line, line-initial/final
  flags, quality flags, and full page metadata. 37,998 tokens are flag-free ("clean").

## Verification against literature

Parsed numbers match published statistics: ~38–39k tokens, 8,112 distinct word types,
`daiin` most frequent (847 clean + 1 flagged = 848 raw), then `ol`, `aiin`/`chedy`
(tied 507), `shedy`; Currier B ≈ 24.1k tokens vs A ≈ 11.6k (plus ~3.3k on unassigned
pages); sections: herbal ≈ 11.6k, stars ≈ 11.6k, biological ≈ 6.4k, pharmaceutical
≈ 2.6k, etc. Independently re-derived by three blind implementations on 2026-08-01.
The corpus-wide figures in this section are part of the complete, closed list of
vault-inclusive numbers computed pre-unsealing (HYPOTHESES.md §7.2); they exist only
to verify the parse against published literature and will not be extended.

## Cleaning conventions (first pass — revisit deliberately)

`{...}` comments removed; `<%>`/`<$>`/`<~>` markers removed (paragraph start kept as a
flag); `<->` drawing gaps treated as word separators; `[a:b]` alternate readings → first
option, flagged; `@nnn;` extended "weirdo" glyphs kept literally, flagged; `?` illegible
kept, flagged; `,` uncertain spaces treated as spaces, flagged at line level. Every one of
these choices is a modeling decision — especially comma-spaces and `<->` — and should be
a switchable parser option when results start depending on them.

## Project structure (added 2026-08-01)

- `HYPOTHESES.md` — pre-registered ground rules: success tiers, falsification
  criteria, hypothesis register. Read this before any analysis.
- `VAULT.md`, `vault_folios.tsv`, `dev_folios.tsv` — frozen ~20% hold-out
  (stratified by section × scribe, physical-sheet granularity). **Never fit on vault
  folios.** Note: `ZL3b-n.txt` and the TSVs necessarily contain vault text; the rule
  is about analysis scope, not file access.
- `analysis/` — `make_vault.py` (split), `battery.py` (Phase 2 invariant battery),
  `build_db.py` (SQLite). Run with `.venv/bin/python`.
- `results/` — battery outputs; `goldens_dev.json` is the frozen regression target;
  `REPORT.md` is the human-readable summary.
- `corpus.db` — SQLite mirror (pages/lines/words + experiments log), rebuildable.

## Companion resources

- Other transliterations for triangulation (same IVTFF format, voynich.nu/data/):
  `IT` (Takahashi), `GC` (Claston v101 — finer glyph distinctions), `RF` (reference,
  auto-combined ZL+GC). IVTFF spec + IVTT filter tool: voynich.nu/software/ivtt/
- High-resolution scans: Beinecke Library digital collections (MS 408), and the 2024
  multispectral images of 10 folios via Lisa Fagin Davis's "Manuscript Road Trip" blog.
- License/courtesy: Zandbergen's files are freely available for research; cite
  R. Zandbergen (voynich.nu) and the EVMT project in anything published.
