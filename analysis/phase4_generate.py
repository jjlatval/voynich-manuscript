#!/usr/bin/env python3
"""
phase4_generate.py — §9.4 posterior-predictive battery for Phase 4 round 1.

Fits each registered family on ALL dev sheets (single canonical segmentation),
generates M=24 corpora matched to dev token count for cheap statistics (within-word
h2 on raw EVA characters, word-length TV distance vs dev, type/token ratio, top-10
token mass) and M=6 corpora for the Phase 3 trajectory-shape test (150 merges;
interior minimum := DL min before step 130 and DL(150) > 1.005 * DL(min)).

Sampling notes (declared): H1 samples the Latin LM and renders via the inverse map,
rejection-sampling words containing unmapped letters (= conditioning, matching the
sub-distribution semantics of scoring). H5-ts generation uses the full copy channel
(the edit<=2 truncation is a scoring-time approximation only).

Run: .venv/bin/python analysis/phase4_generate.py -> results/phase4_ppc.json
"""

import json
import math
import random
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from phase4_tournament import load_sheets, learn_segmentation, segment  # noqa: E402
from tokenize_bpe import stats as bpe_stats  # noqa: E402
import phase4_models as M  # noqa: E402

M_CHEAP = 24
M_TRAJ = 6
TRAJ_STEPS = 150


def h2_within(words):
    uni, bi = Counter(), Counter()
    for w in words:
        s = "".join(w) if not isinstance(w, str) else w
        uni.update(s)
        bi.update(zip(s, s[1:]))
    pref = Counter()
    for (a, _), c in bi.items():
        pref[a] += c
    H = lambda c: -sum(v / sum(c.values()) * math.log2(v / sum(c.values()))
                       for v in c.values())
    return H(bi) - H(pref) if bi else 0.0


def cheap_stats(words):
    strs = ["".join(w) if not isinstance(w, str) else w for w in words]
    lens = Counter(len(s) for s in strs)
    n = len(strs)
    cnt = Counter(strs)
    return {
        "h2_within_word": round(h2_within(strs), 4),
        "len_dist": {k: v / n for k, v in lens.items()},
        "ttr": round(len(cnt) / n, 4),
        "top10_mass": round(sum(c for _, c in cnt.most_common(10)) / n, 4),
    }


def tv(d1, d2):
    keys = set(d1) | set(d2)
    return round(sum(abs(d1.get(k, 0) - d2.get(k, 0)) for k in keys) / 2, 4)


def trajectory_shape(words):
    vocab = Counter(tuple("".join(w) if not isinstance(w, str) else w) for w in words)
    codebook = 0.0
    dls = []
    cur = vocab
    for step in range(TRAJ_STEPS + 1):
        m, pairs, _ = bpe_stats(cur)
        dls.append(m["data_bits"] + m["param_bits"] + codebook)
        if step == TRAJ_STEPS or not pairs:
            break
        cnt = max(pairs.values())
        if cnt < 5:
            break
        a, b = min(p for p, c in pairs.items() if c == cnt)
        codebook += 2 * math.log2(max(2, m["V"]))
        nxt = Counter()
        for w, c in cur.items():
            out, i = [], 0
            while i < len(w):
                if i + 1 < len(w) and w[i] == a and w[i + 1] == b:
                    out.append(a + b)
                    i += 2
                else:
                    out.append(w[i])
                    i += 1
            nxt[tuple(out)] += c
        cur = nxt
    mn = min(dls)
    mstep = dls.index(mn)
    interior = mstep < min(130, len(dls) - 10) and dls[-1] > 1.005 * mn
    return {"min_step": mstep, "depth": round(mn / dls[0] - 1, 4),
            "rise": round(dls[-1] / mn - 1, 4), "interior_minimum": bool(interior),
            "n_steps": len(dls) - 1}


# ---------------------------------------------------------------- samplers

def sample_h1(model, n, rng):
    states, idx, T = model.states, model.idx, model.T
    inv = {v: k for k, v in model.map.items()}
    b = idx["#"]
    out = []
    while len(out) < n:
        prev = b
        word = []
        while True:
            cur = rng.choice(len(states), p=T[prev])
            if cur == b:
                break
            word.append(states[cur])
            prev = cur
            if len(word) > 25:
                break
        if word and all(c in inv for c in word):
            out.append("".join(inv[c] for c in word))
    return out


def sample_h2(model, n, rng):
    b = model.idx["#"]
    E = model.E[:, :model.nS]
    E = E / E.sum(1, keepdims=True)
    out = []
    while len(out) < n:
        prev = b
        syms = []
        while True:
            cur = rng.choice(model.nL, p=model.T[prev])
            if cur == b:
                break
            syms.append(model.symbols[rng.choice(model.nS, p=E[cur])])
            prev = cur
            if len(syms) > 25:
                break
        if syms:
            out.append("".join(syms))
    return out


def sample_hmm_word(model, rng):
    k, V = model.k, model.V
    st = rng.choice(k, p=model.pi / model.pi.sum())
    syms = []
    for _ in range(25):
        o = rng.choice(V, p=model.B[st] / model.B[st].sum())
        sym = model.symbols[o]
        if sym == "#":
            break
        syms.append(sym)
        st = rng.choice(k, p=model.A[st] / model.A[st].sum())
    return "".join(syms)


def sample_h5oth(model, n, rng):
    out = []
    while len(out) < n:
        w = sample_hmm_word(model, rng)
        if w:
            out.append(w)
    return out


def sample_edit(source, a, b, eta, alphabet, rng):
    out = []
    for ch in source:
        while rng.random() < a:
            out.append(alphabet[rng.integers(len(alphabet))])
        if rng.random() < b:
            continue
        if rng.random() < eta:
            out.append(alphabet[rng.integers(len(alphabet))])
        else:
            out.append(ch)
    while rng.random() < a:
        out.append(alphabet[rng.integers(len(alphabet))])
    return tuple(out)


def sample_h5ts(model, n, rng):
    p = model.params
    alphabet = sorted({s for w in model.nb for s in w}) or ["a"]
    out_seg = []
    window = []
    pyrng = random.Random(int(rng.integers(2 ** 31)))  # per-replicate seed
    while len(out_seg) < n:
        if window and pyrng.random() < p["lam"]:
            weights = [p["delta"] ** d for d in range(len(window))]
            tot = sum(weights)
            r = pyrng.random() * tot
            acc = 0.0
            src = window[-1]
            for wgt, s in zip(weights, reversed(window)):
                acc += wgt
                if acc >= r:
                    src = s
                    break
            w = sample_edit(src, p["a"], p["b"], p["eta"], alphabet, rng)
        else:
            w = tuple()
            while not w:
                w = tuple(sample_hmm_word(model.bg, rng))
        if w:
            out_seg.append(w)
            window.append(w)
            if len(window) > model.W:
                window.pop(0)
    return ["".join(w) for w in out_seg]


def main():
    sheets, meta = load_sheets()
    order = sorted(sheets)
    all_words = [w for u in order for w in sheets[u]]
    N = len(all_words)
    merges, n_opt = learn_segmentation(all_words)
    seg = {w: segment(w, merges) for w in set(all_words)}
    dev_sheets = [(u, [seg[w] for w in sheets[u]]) for u in order]
    dev_stats = cheap_stats(all_words)
    print(f"dev: {N} tokens, {n_opt} merges; dev stats {dev_stats['h2_within_word']}, "
          f"ttr {dev_stats['ttr']}")

    h1 = M.MonoSubstitution(); h1.fit(dev_sheets)
    h2m = M.VerboseCipherLatin(); h2m.fit(dev_sheets)
    h5o = M.SlotHMM(); h5o.fit(dev_sheets)
    h5t = M.SelfCitation(h5o); h5t.fit(dev_sheets)
    samplers = {"H1_mono": lambda n, r: sample_h1(h1, n, r),
                "H2lat_v01": lambda n, r: sample_h2(h2m, n, r),
                "H5oth_hmm": lambda n, r: sample_h5oth(h5o, n, r),
                "H5ts_selfcite": lambda n, r: sample_h5ts(h5t, n, r)}

    out = {"dev": dev_stats | {"n_tokens": N},
           "criteria_note": "central-band check per SS9.4; M below SS7.7 spec, declared",
           "families": {}}
    for name, fn in samplers.items():
        cheap, trajs = [], []
        for m in range(M_CHEAP):
            rng = np.random.default_rng(1000 + m)
            corpus = fn(N, rng)
            st = cheap_stats(corpus)
            st["len_tv_vs_dev"] = tv(st.pop("len_dist"), dev_stats["len_dist"])
            cheap.append(st)
            if m < M_TRAJ:
                trajs.append(trajectory_shape(corpus))
        fam = {}
        for key in ("h2_within_word", "ttr", "top10_mass", "len_tv_vs_dev"):
            vals = sorted(c[key] for c in cheap)
            fam[key] = {"median": vals[len(vals) // 2], "min": vals[0], "max": vals[-1]}
        fam["dev_inside_band"] = {
            "h2": bool(fam["h2_within_word"]["min"] <= dev_stats["h2_within_word"]
                       <= fam["h2_within_word"]["max"]),
            "ttr": bool(fam["ttr"]["min"] <= dev_stats["ttr"] <= fam["ttr"]["max"]),
            "top10": bool(fam["top10_mass"]["min"] <= dev_stats["top10_mass"]
                          <= fam["top10_mass"]["max"]),
        }
        fam["trajectory"] = {"interior_minimum_count": sum(t["interior_minimum"] for t in trajs),
                             "of": len(trajs), "runs": trajs}
        out["families"][name] = fam
        print(name, json.dumps(fam["dev_inside_band"]),
              "traj interior:", fam["trajectory"]["interior_minimum_count"], "/", len(trajs))

    with open(ROOT / "results" / "phase4_ppc.json", "w") as fh:
        json.dump(out, fh, indent=1)
    print("written results/phase4_ppc.json")


if __name__ == "__main__":
    main()
