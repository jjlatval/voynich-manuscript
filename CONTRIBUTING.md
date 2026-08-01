# Contributing

Contributions are welcome, with one condition that is unusual enough to state first.

**This repository is governed by a pre-registration protocol.** `HYPOTHESES.md` is the file of
record and it is append-only: nothing already registered is ever revised, only amended in a
new dated section. A pull request that adds analysis is a pull request that adds a
registration. Please read `HYPOTHESES.md` sections 1–3, 7 and 11.7 and `VAULT.md` before
writing code.

## Every analysis states its registered hypothesis

Open an issue with the registration text *before* you write the analysis. It must state:

1. **The hypothesis**, and where it sits in the register (§5, §8) — an existing row, or a new
   dated row with an explicit prior and reasoning that cites no scoring result.
2. **The test statistic**, its scope (dev only), and the corpus and cleaning configuration
   (ZL is canonical; IT is the mandatory replication under §3.6; GC is sensitivity-only and
   never adjudicates).
3. **The decision rule and threshold, fixed in advance** — including, for any model
   comparison, the parameter accounting under §7.6 and the Λ margin under §8.0.
4. **What outcome would count against the hypothesis.** A test that cannot come out badly is
   not a test.

Exploratory and descriptive work is welcome too — label it as such. Descriptive output is not
a hypothesis score, and it must not be written up as one.

## Directional tests must pass a validation gate before registration

This is binding (`HYPOTHESES.md` §11.7):

> *No directional test may be registered until it has been validated against a simulation of
> its own alternative — a test that cannot detect its alternative must not be registered.*

Concretely, before a directional statistic is registered you must ship, in the same PR:

- a **simulation of the alternative** the test claims to detect — a corpus generated under the
  rival story, matched to dev in size and in the properties the statistic is sensitive to
  (length distribution, frequency profile, affix inventory as applicable);
- a **null simulation** with the effect absent, so silence can be checked as well as recovery;
- a **pre-set numeric threshold** for the separation between them, written down before the
  simulations are run;
- the gate outcome, **reported whether it passes or fails.**

The rule exists because it keeps being needed. Six instruments have been killed by it — T5,
T7, S2, S4, S5 and the first form of the Phase 9 alternation screen — and in every case the
raw statistic looked publishable before the gate was applied. A failed gate is a result and
gets written up. What is not acceptable is loosening a criterion after seeing the outcome: if
a gate fails, register the corrected criterion first, in a dated amendment, and only then
re-run. Iterating a gate more than twice inside one round is already at the edge of
tuning-to-pass and must be disclosed in full, iteration by iteration.

## The vault rule

**Never fit, tune, or explore on vault folios.** 18 of 101 physical sheets (`vault_folios.tsv`)
are held out, stratified by section × scribe, and have never been evaluated: the budget is 8
lifetime evaluations and 0 have been used.

- Load data through `analysis/corpus.py`. `load_dev()` is the default and the only entry point
  exploratory code may use. `load_full()` raises unless given an explicit unseal reason.
  Reading `words.tsv`, `lines.tsv` or `ZL3b-n.txt` directly from analysis code is a protocol
  violation even if the inline filter happens to be correct — this has happened once and is
  logged in `VAULT.md`.
- The raw files necessarily contain vault text. The rule is about analysis scope, not file
  access.
- An unsealing requires, in this order: registered point predictions in `HYPOTHESES.md`, model
  code committed and its hash recorded, then the evaluation, then an append-only entry in
  `VAULT.md`'s unsealing log. There is no un-unsealing; the number of entries is itself a
  reported statistic. **Do not open a PR that unseals the vault** — propose it in an issue.
- Corpus-wide numbers are restricted to the closed literature-comparison list (§7.2,
  `LIT_FULL_KEYS` in `analysis/battery.py`). Do not extend that list.

## The golden-battery regression check

`results/goldens_dev.json` is the frozen validator battery, checksummed in `VAULT.md`. Run it
before and after every change:

```sh
.venv/bin/python analysis/battery.py
.venv/bin/python analysis/check_goldens.py     # must print: all goldens reproduce
```

A PR that changes any golden value will not be merged as a normal change. Under §7.8 it needs
a version-bumped goldens file with both versions retained, the diff published, and a written
justification that (a) references dev-set data quality only, (b) was written **before** the new
goldens were inspected, and (c) cites no vault result and no hypothesis score as motivation.
The battery has already caught a real bug this way — a paragraph-flag misalignment that
reported a dev gallows rate of 0.22 instead of 0.819 — which is exactly what it is for.

## Practical checklist

- Python 3.11+, `numpy` and `scipy`; run everything with `.venv/bin/python` from the repo root.
- All derived numbers come from scripts in `analysis/` run end-to-end. No hand-edited results,
  no numbers in prose that are not in a committed JSON.
- Commit result JSONs alongside the code that produced them, and cite the **scoring-time**
  commit hash in `VAULT.md` — not a pre-fix hash. This has gone wrong twice and both times it
  was recorded rather than quietly corrected.
- Any cleaning choice your result depends on must be reported as such (§6).
- Report bounded negatives, minimum detectable effects, and declared gaps. Under-claiming is
  the house style; "falsified" is reserved for what the design can actually falsify.
- Contributions are accepted under the MIT license in `LICENSE`.
