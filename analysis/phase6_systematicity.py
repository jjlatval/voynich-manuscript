#!/usr/bin/env python3
"""
phase6_systematicity.py — T6 form-context systematicity (HYPOTHESES.md §11.4).

In a systematically organised nomenclator, formally similar codewords are adjacent
codebook entries and therefore semantically related, so they should occur in
similar contexts. In slot-generated pseudo-text, form similarity is arbitrary with
respect to context.

Statistic: Spearman correlation between pairwise form similarity (normalised edit)
and pairwise context similarity (cosine over +/-2-word co-occurrence vectors) over
the top-K dev types. Null: 10,000 permutations of the type->context-vector
assignment (holds both marginal distributions fixed, breaks only the pairing).

REGISTERED CAVEAT (§11.4): natural language also yields positive systematicity via
morphology, so a positive result discriminates *organised code or language* from
*arbitrary generation* — not H4 from H2/H3.

Controls run through the identical pipeline: Latin, and the Phase 3 type-consistent
shuffle of Voynichese (same tokens, scrambled spellings — form similarity destroyed,
contexts preserved, so it must come out null).

Run: .venv/bin/python analysis/phase6_systematicity.py
     -> results/phase6_systematicity.json
"""

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from corpus import load_dev_clean_text  # noqa: E402

TOP_K = 300
WINDOW = 2
N_PERM = 10_000


def edit_sim(a, b):
    m, n = len(a), len(b)
    prev = list(range(n + 1))
    for i in range(1, m + 1):
        cur = [i] + [0] * n
        for j in range(1, n + 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1,
                         prev[j - 1] + (a[i - 1] != b[j - 1]))
        prev = cur
    return 1.0 - prev[n] / max(m, n)


def analyse(name, tokens, rng):
    freq = Counter(tokens)
    types = [w for w, _ in freq.most_common(TOP_K)]
    idx = {w: i for i, w in enumerate(types)}
    # context vectors over the same type inventory
    vecs = np.zeros((len(types), len(types)))
    for i, w in enumerate(tokens):
        if w not in idx:
            continue
        for j in range(max(0, i - WINDOW), min(len(tokens), i + WINDOW + 1)):
            if j != i and tokens[j] in idx:
                vecs[idx[w], idx[tokens[j]]] += 1
    norms = np.linalg.norm(vecs, axis=1)
    keep = norms > 0
    types = [t for t, k in zip(types, keep) if k]
    vecs, norms = vecs[keep], norms[keep]
    unit = vecs / norms[:, None]
    ctx = unit @ unit.T

    n = len(types)
    iu = np.triu_indices(n, 1)
    form = np.zeros((n, n))
    for i in range(n):
        for j in range(i + 1, n):
            form[i, j] = form[j, i] = edit_sim(types[i], types[j])
    f_flat, c_flat = form[iu], ctx[iu]
    obs = float(spearmanr(f_flat, c_flat).statistic)

    null = []
    for _ in range(N_PERM):
        p = rng.permutation(n)
        null.append(float(spearmanr(f_flat, ctx[np.ix_(p, p)][iu]).statistic))
    null = np.array(null)
    p_two = float(min(1.0, 2 * min((np.sum(null >= obs) + 1) / (len(null) + 1),
                                   (np.sum(null <= obs) + 1) / (len(null) + 1))))
    return {"corpus": name, "n_types": n, "n_tokens": len(tokens),
            "spearman_form_vs_context": round(obs, 4),
            "null_mean": round(float(null.mean()), 4),
            "null_sd": round(float(null.std()), 4),
            "z": round(float((obs - null.mean()) / null.std()), 2) if null.std() else None,
            "p_two_sided": round(p_two, 5)}


def main():
    rng = np.random.default_rng(408)
    out = {"protocol": "HYPOTHESES.md SS11.4 T6; dev only",
           "caveat": "positive systematicity is also produced by natural-language "
                     "morphology; this test separates organised code OR language "
                     "from arbitrary generation, not H4 from H2/H3.",
           "results": []}
    zl = load_dev_clean_text()
    out["results"].append(analyse("voynich_ZL_dev", zl, rng))
    lat = (ROOT / "data" / "controls" / "latin.txt").read_text().split()
    out["results"].append(analyse("latin_control", lat, rng))
    ts = (ROOT / "data" / "controls" / "zl_typeshuffle.txt").read_text().split()
    out["results"].append(analyse("zl_typeshuffle_null", ts, rng))
    hom = (ROOT / "data" / "controls" / "latin_homo_s408.txt").read_text().split()
    out["results"].append(analyse("latin_homophonic_cipher", hom, rng))

    with open(ROOT / "results" / "phase6_systematicity.json", "w") as fh:
        json.dump(out, fh, indent=1)
    for r in out["results"]:
        print(f"  {r['corpus']:26s} rho={r['spearman_form_vs_context']:+.4f} "
              f"null {r['null_mean']:+.4f}+-{r['null_sd']:.4f} z={r['z']} "
              f"p={r['p_two_sided']} (n={r['n_types']})")


if __name__ == "__main__":
    main()
