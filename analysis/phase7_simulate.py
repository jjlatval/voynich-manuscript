#!/usr/bin/env python3
"""
phase7_simulate.py — build H4 simulation corpora and VALIDATE candidate tests
against them, before anything is registered (§11.7 binding rule).

Simulations (all matched to Voynich dev token count):
  h4sim_random      codebook of slot-generated codewords, plaintext (Latin) token
                    frequencies, codeword<->rank assignment RANDOM
  h4sim_systematic  same, but assignment SYSTEMATIC: short/simple codewords go to
                    frequent entries (what a competent nomenclator designer does)
  h4sim_uniform     same inventory, uniform token frequencies (degenerate control)

Candidate test under validation:
  T7 form->frequency predictability. Fit a slot grammar on TYPES only (so it never
  sees frequency), score every type's form probability, and correlate that with the
  type's actual log frequency (Spearman). A systematic codebook predicts a strong
  positive correlation; a random-assignment codebook predicts ~0. Natural language
  also predicts positive (Zipf's law of abbreviation), so T7 separates
  *systematic assignment* from *arbitrary assignment* — that is what it is for.

VALIDATION GATE: T7 may only be registered if it separates h4sim_systematic from
h4sim_random by a wide margin. If it cannot detect its own alternative, it is not a
test and must not be registered.

Run: .venv/bin/python analysis/phase7_simulate.py -> results/phase7_validation.json
"""

import json
import math
import random
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from corpus import load_dev_clean_text  # noqa: E402
from phase6_models import PositionalSlotGrammar  # noqa: E402

SEED = 408


def build_codebook(rng, n_entries, alphabet, len_dist):
    """Slot-generated codewords: onset? core coda? over the given alphabet."""
    onsets = alphabet[:6]
    cores = alphabet[6:11]
    codas = alphabet[11:18]
    seen, out = set(), []
    lens = list(len_dist.keys())
    probs = np.array([len_dist[k] for k in lens], float)
    probs /= probs.sum()
    while len(out) < n_entries:
        L = int(rng.choice(lens, p=probs))
        w = ""
        for i in range(L):
            pool = onsets if i == 0 else (codas if i == L - 1 else cores)
            w += pool[rng.integers(len(pool))]
        if w not in seen:
            seen.add(w)
            out.append(w)
    return out


def simulate(name, codebook, plain_freqs, n_tokens, assignment, rng):
    """plain_freqs: descending list of plaintext token counts (the frequency law)."""
    n = min(len(codebook), len(plain_freqs))
    cb = list(codebook[:n])
    freqs = np.array(plain_freqs[:n], float)
    if assignment == "random":
        order = list(rng.permutation(n))
    elif assignment == "systematic":
        # length-based systematicity only (Zipf's law of abbreviation analogue)
        order = sorted(range(n), key=lambda i: (len(cb[i]), cb[i]))
    elif assignment == "systematic_form":
        # FORM-FAMILY systematicity: onset letter determines frequency band, as a
        # category-organised nomenclator would. A type-shuffle destroys this (it
        # scrambles which letter sits in which position) but preserves length, so
        # this is the assignment the excess statistic must be able to detect.
        onset_rank = {c: k for k, c in enumerate(sorted({w[0] for w in cb}))}
        order = sorted(range(n), key=lambda i: (onset_rank[cb[i][0]], cb[i]))
    elif assignment == "uniform":
        order = list(range(n))
        freqs = np.ones(n)
    p = freqs / freqs.sum()
    words = [cb[order[i]] for i in range(n)]
    draw = rng.choice(n, size=n_tokens, p=p)
    return [words[i] for i in draw]


def t7_form_frequency(tokens):
    """Spearman(form logprob under a TYPE-fitted grammar, actual log frequency)."""
    freq = Counter(tokens)
    types = list(freq)
    if len(types) < 50:
        return None
    gram = PositionalSlotGrammar("types").fit((tuple(t), 1) for t in types)
    form_lp = np.array([gram.logp_word(tuple(t)) for t in types])
    logf = np.log(np.array([freq[t] for t in types], float))
    return float(spearmanr(form_lp, logf).statistic)


def type_shuffle(tokens, seed=SEED):
    """One fixed permutation per TYPE: preserves lengths, frequencies and token
    identity structure while destroying form regularity. This is the length-and-
    frequency-only baseline for T7 (frequent words are short under Zipf's law of
    abbreviation, which inflates raw T7 on ANY corpus)."""
    r = random.Random(seed)
    perm = {}
    out = []
    for w in tokens:
        if w not in perm:
            ch = list(w)
            r.shuffle(ch)
            perm[w] = "".join(ch)
        out.append(perm[w])
    return out


def t7_excess(tokens):
    """T7 minus its own length/frequency-matched shuffle baseline."""
    raw = t7_form_frequency(tokens)
    base = t7_form_frequency(type_shuffle(tokens))
    if raw is None or base is None:
        return None, None, None
    return raw, base, raw - base


def main():
    rng = np.random.default_rng(SEED)
    zl = load_dev_clean_text()
    n_tokens = len(zl)
    zl_len = Counter(len(w) for w in zl)
    tot = sum(zl_len.values())
    len_dist = {k: v / tot for k, v in zl_len.items() if k <= 10}
    alphabet = list("abcdefghijklmnopqrstuvwxyz")

    latin = (ROOT / "data" / "controls" / "latin.txt").read_text().split()
    plain_freqs = [c for _, c in Counter(latin).most_common()]
    n_entries = min(len(plain_freqs), 6000)

    cb = build_codebook(rng, n_entries, alphabet, len_dist)
    sims = {}
    for assign in ("random", "systematic", "systematic_form", "uniform"):
        sims[f"h4sim_{assign}"] = simulate(f"h4sim_{assign}", cb, plain_freqs,
                                           n_tokens, assign, np.random.default_rng(SEED))
        out = ROOT / "data" / "controls" / f"h4sim_{assign}.txt"
        out.write_text(" ".join(sims[f"h4sim_{assign}"]))

    corpora = dict(sims)
    corpora["voynich_dev"] = zl
    corpora["latin"] = latin
    corpora["italian"] = (ROOT / "data" / "controls" / "italian.txt").read_text().split()
    corpora["latin_homophonic"] = (ROOT / "data" / "controls"
                                   / "latin_homo_s408.txt").read_text().split()
    corpora["zl_typeshuffle"] = (ROOT / "data" / "controls"
                                 / "zl_typeshuffle.txt").read_text().split()

    res = {}
    for name, toks in corpora.items():
        raw, base, exc = t7_excess(toks)
        res[name] = {"n_tokens": len(toks), "n_types": len(set(toks)),
                     "T7_raw": round(raw, 4), "T7_shuffle_baseline": round(base, 4),
                     "T7_excess": round(exc, 4)}
        print(f"  {name:22s} raw={raw:+.4f}  shuffle-base={base:+.4f}  "
              f"EXCESS={exc:+.4f}")

    sysr = res["h4sim_systematic_form"]["T7_excess"]
    ranr = res["h4sim_random"]["T7_excess"]
    gap = abs(sysr - ranr)
    gate = {
        "statistic": "T7 EXCESS form->frequency Spearman (over type-shuffle baseline)",
        "h4sim_systematic_form": sysr, "h4sim_random": ranr,
        "h4sim_systematic_LENGTH_only": res["h4sim_systematic"]["T7_excess"],
        "note_length_variant": "length-based systematicity is INVISIBLE to the "
            "excess statistic by construction (the shuffle preserves length); the "
            "form-family variant is the one the gate is run on.",
        "separation": round(gap, 4),
        "gate_threshold": 0.20,
        "PASSES_VALIDATION": bool(gap >= 0.20),
        "rule": "SS11.7: a test may only be registered if it detects its own "
                "alternative. T7 must separate systematic from random assignment.",
    }
    out = {"protocol": "SS11.7 pre-registration validation; no Voynich hypothesis "
                       "is scored here", "corpora": res, "validation_gate": gate}
    (ROOT / "results").mkdir(exist_ok=True)
    with open(ROOT / "results" / "phase7_validation.json", "w") as fh:
        json.dump(out, fh, indent=1)
    print(f"\nVALIDATION GATE: systematic {sysr:+.4f} vs random {ranr:+.4f} "
          f"-> separation {gap:.4f} -> "
          f"{'PASS — T7 may be registered' if gap >= 0.20 else 'FAIL — T7 must NOT be registered'}")


if __name__ == "__main__":
    main()
