#!/usr/bin/env python3
"""
tokenize_bpe.py — Phase 3: learn the alphabet. BPE merge trajectory over a glyph
stream with full statistics + two-part MDL tracked at every step.

The transliteration alphabet is a convention, not the cipher's unit inventory.
This script treats tokenization as a latent variable: starting from single
transliteration characters, repeatedly merge the most frequent within-word symbol
pair (frequency-BPE gives a canonical, replicable trajectory), and at every step
record:
  - alphabet size in use, stream length, h1, h2 (within-word, bigram-prefix-
    marginal conditional — the battery convention),
  - mean token/type word length (in symbols),
  - two-part description length: DL = data + params + codebook, where
      data     = -sum log2 p(sym | prev) over the boundary-augmented within-word
                 stream (ML bigram; '#' marks word starts AND every word pays an
                 explicit end-of-word transition (last -> '#'), so the code
                 terminates. Ties in pair frequency break lexicographically.),
      params   = (K/2) * log2(N)  [BIC-style, K = nonzero bigram entries],
      codebook = sum over merges of 2*log2(V_at_merge)  [naming the merged pair].
    The DL minimum over the trajectory is the MDL-optimal alphabet.

Word boundaries are taken as given (they carry line-effect structure; space
re-segmentation is a separate declared experiment). Fitting is dev-scope only for
Voynich corpora (HYPOTHESES.md §2). Zipf over words is invariant under within-word
merging and is not re-measured here.

Usage:
  .venv/bin/python analysis/tokenize_bpe.py <name> <source> [--merges N]
  <source> = corpus dir with words.tsv (ZL: repo root, IT: parsed_it, GC: parsed_gc)
             or a .txt file of preprocessed plaintext (one long text, spaces only)
Writes results/bpe_<name>.json
"""

import argparse
import csv
import json
import math
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVA_WORD = re.compile(r"^[a-z]+$")
V101_WORD = re.compile(r"^[!-~]+$")
SNAPSHOT_STEPS = {0, 5, 10, 15, 20, 30, 40, 60, 80, 120, 160, 240, 320, 400}


def load_stream(source, name):
    """Return list of words, each a tuple of single-character symbols."""
    src = Path(source)
    if src.is_file():
        text = src.read_text(encoding="utf-8")
        return [tuple(w) for w in text.split()]
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from corpus import load_dev_clean_text
    alphabet = "v101" if "gc" in name.lower() else "eva"
    return [tuple(w) for w in load_dev_clean_text(src, alphabet)]


def entropy_bits(c):
    t = sum(c.values())
    return -sum(v / t * math.log2(v / t) for v in c.values())


def stats(vocab):
    """vocab: dict word-tuple -> token count. Returns metric dict + pair counts."""
    uni, bi, pairs = Counter(), Counter(), Counter()
    n_tok = tot_len_tok = 0
    boundary_bi = Counter()  # bigram incl. '#' start context, for DL
    for w, c in vocab.items():
        n_tok += c
        tot_len_tok += len(w) * c
        for s in w:
            uni[s] += c
        prev = "#"
        for s in w:
            boundary_bi[(prev, s)] += c
            prev = s
        boundary_bi[(prev, "#")] += c   # end-of-word event: the code must pay to stop
        for a, b in zip(w, w[1:]):
            bi[(a, b)] += c
            pairs[(a, b)] += c
    pref = Counter()
    for (a, _), c in bi.items():
        pref[a] += c
    h1 = entropy_bits(uni)
    h2 = entropy_bits(bi) - entropy_bits(pref) if bi else 0.0
    # data bits: -sum log2 p(next|prev) over boundary-augmented stream (ML)
    ctx = Counter()
    for (a, _), c in boundary_bi.items():
        ctx[a] += c
    data_bits = 0.0
    for (a, b), c in boundary_bi.items():
        data_bits += -c * math.log2(c / ctx[a])
    N = sum(uni.values())
    K = len(boundary_bi)
    param_bits = K / 2 * math.log2(max(2, N))
    return {
        "V": len(uni), "N": N, "h1": round(h1, 4), "h2": round(h2, 4),
        "mean_len_tok": round(tot_len_tok / n_tok, 4),
        "mean_len_type": round(sum(len(w) for w in vocab) / len(vocab), 4),
        "data_bits": round(data_bits, 1), "param_bits": round(param_bits, 1),
        "K_bigrams": K,
    }, pairs, uni


def type_len_snapshot(vocab):
    lens = Counter(len(w) for w in vocab)
    tot = sum(lens.values())
    mean = sum(k * v for k, v in lens.items()) / tot
    # distance to Stolfi's 1 + Binomial(9, 1/2) over types
    from scipy.stats import binom
    dist = sum(abs(lens.get(k, 0) / tot - binom.pmf(k - 1, 9, 0.5))
               for k in range(1, max(lens) + 1)) / 2  # total variation
    return {"mean": round(mean, 3),
            "hist": {str(k): lens[k] for k in sorted(lens)},
            "tv_vs_stolfi_binom9": round(dist, 4)}


def run(name, source, max_merges):
    words = load_stream(source, name)
    vocab = Counter(words)
    print(f"{name}: {sum(vocab.values())} tokens, {len(vocab)} types, "
          f"{sum(len(w)*c for w, c in vocab.items())} symbols")

    merges = []
    codebook_bits = 0.0
    trajectory = []
    snapshots = {}
    dl_min = None

    for step in range(max_merges + 1):
        m, pairs, uni = stats(vocab)
        m["step"] = step
        m["codebook_bits"] = round(codebook_bits, 1)
        m["DL"] = round(m["data_bits"] + m["param_bits"] + codebook_bits, 1)
        trajectory.append(m)
        if dl_min is None or m["DL"] < dl_min["DL"]:
            dl_min = dict(m)
        if step in SNAPSHOT_STEPS:
            snapshots[str(step)] = {
                "type_lengths": type_len_snapshot(vocab),
                "top_symbols": ["".join(s) if isinstance(s, tuple) else s
                                for s, _ in uni.most_common(12)],
            }
        if step == max_merges or not pairs:
            break
        cnt = max(pairs.values())
        if cnt < 5:
            break
        # ties broken lexicographically (declared rule; Counter order is arbitrary)
        a, b = min(p for p, c in pairs.items() if c == cnt)
        codebook_bits += 2 * math.log2(max(2, m["V"]))
        merged = a + b if isinstance(a, str) and isinstance(b, str) else \
            ("".join(a) if isinstance(a, tuple) else a) + \
            ("".join(b) if isinstance(b, tuple) else b)
        merges.append({"step": step + 1, "pair": [a, b], "new": merged, "count": cnt})
        new_vocab = Counter()
        for w, c in vocab.items():
            out, i = [], 0
            while i < len(w):
                if i + 1 < len(w) and w[i] == a and w[i + 1] == b:
                    out.append(merged)
                    i += 2
                else:
                    out.append(w[i])
                    i += 1
            new_vocab[tuple(out)] += c
        vocab = new_vocab

    # snapshot at the MDL optimum
    out = {
        "name": name, "n_merges_run": len(merges),
        "start": trajectory[0], "mdl_optimum": dl_min,
        "trajectory": trajectory,
        "merges_first_80": merges[:80],
        "snapshots": snapshots,
    }
    (ROOT / "results").mkdir(exist_ok=True)
    with open(ROOT / "results" / f"bpe_{name}.json", "w") as fh:
        json.dump(out, fh, indent=1)
    o = dict(dl_min)
    print(f"  start: V={trajectory[0]['V']} h2={trajectory[0]['h2']} DL={trajectory[0]['DL']}")
    print(f"  MDL optimum at step {o['step']}: V={o['V']} h1={o['h1']} h2={o['h2']} "
          f"meanlen={o['mean_len_tok']} DL={o['DL']}")
    print(f"  first merges: {[m['new'] for m in merges[:15]]}")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("source")
    ap.add_argument("--merges", type=int, default=400)
    args = ap.parse_args()
    run(args.name, args.source, args.merges)
