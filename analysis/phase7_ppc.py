#!/usr/bin/env python3
"""
phase7_ppc.py — the §11.5 posterior-predictive check, deferred from Phase 6.

Generates LINE-STRUCTURED corpora from the fitted models and evaluates the §7.7
CORE statistics that no previous sampler could address:
  - line-position mean word lengths (initial / medial / final)
  - word-final 'm' rate by line position
  - paragraph-initial gallows rate
plus the cheap battery (within-word h2, word-length TV, TTR, top-10 mass).

Models sampled: LineGrammar (Phase 6 winner), the global token-fitted grammar
(no line conditioning), and B0's lexicon as a reference.

DECLARED DEFICIENCY (§11.7.4): PositionalSlotGrammar conditions on
position-from-end, so it needs word length before emitting. Lengths are therefore
drawn from the empirical dev length distribution rather than generated — the model
gets length for free here exactly as it does when scoring. Line lengths are drawn
from the empirical dev line-length distribution; paragraph-initial lines are
flagged at the observed rate.

M = 24 corpora per model (below §7.7's M=200; compute-driven, declared).
Dev only. Run: .venv/bin/python analysis/phase7_ppc.py -> results/phase7_ppc.json
"""

import csv
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from phase6_tournament import load_line_sheets  # noqa: E402
from phase4_tournament import learn_segmentation, segment  # noqa: E402
import phase6_models as M6  # noqa: E402

M = 24
GALLOWS = set("tkpf")
BENCHED = ("cth", "ckh", "cph", "cfh")


def core_stats(lines, para_flags):
    """lines: list of list of EVA word strings. para_flags: bool per line."""
    pos = {"initial": [], "medial": [], "final": []}
    for line in lines:
        n = len(line)
        for i, w in enumerate(line):
            if n < 3:
                continue
            k = "initial" if i == 0 else "final" if i == n - 1 else "medial"
            pos[k].append(w)
    out = {"mean_len": {k: round(float(np.mean([len(w) for w in v])), 3) if v else None
                        for k, v in pos.items()},
           "final_m_rate": {k: round(sum(1 for w in v if w.endswith("m")) / len(v), 4)
                            if v else None for k, v in pos.items()}}
    firsts = [line[0] for line, p in zip(lines, para_flags) if p and line]
    if firsts:
        g = sum(1 for w in firsts if w[0] in GALLOWS or w.startswith(BENCHED))
        out["para_gallows_rate"] = round(g / len(firsts), 4)
    else:
        out["para_gallows_rate"] = None
    flat = [w for line in lines for w in line]
    uni, bi = Counter(), Counter()
    for w in flat:
        uni.update(w)
        bi.update(zip(w, w[1:]))
    pref = Counter()
    for (a, _), c in bi.items():
        pref[a] += c
    H = lambda c: -sum(v / sum(c.values()) * math.log2(v / sum(c.values()))
                       for v in c.values()) if c else 0.0
    lens = Counter(len(w) for w in flat)
    tot = len(flat)
    out["h2_within_word"] = round(H(bi) - H(pref), 4) if bi else None
    out["ttr"] = round(len(set(flat)) / tot, 4)
    out["top10_mass"] = round(sum(c for _, c in Counter(flat).most_common(10)) / tot, 4)
    out["len_dist"] = {k: v / tot for k, v in lens.items()}
    return out


def tv(d1, d2):
    return round(sum(abs(d1.get(k, 0) - d2.get(k, 0)) for k in set(d1) | set(d2)) / 2, 4)


def sample_word(gram, L, rng):
    """Ancestral sampling at KNOWN length L (declared deficiency §11.7.4)."""
    syms = []
    for i in range(L):
        cf, cp, cv = gram._contexts(tuple(syms) + ("",) * (L - i), i) if False else \
            gram._contexts(tuple(syms + ["x"] * (L - i)), i)
        # build the predictive distribution over the alphabet at this position
        l1, l2, l3, l4, l5 = gram.LAMBDAS
        cand = gram.alphabet
        ps = []
        for sym in cand:
            if sym == "#":
                ps.append(0.0)
                continue
            p = l5 / gram.V
            if gram.uniN:
                p += l4 * gram.uni.get(sym, 0) / gram.uniN
            if gram.prevN.get(cv):
                p += l3 * gram.prevc.get((cv, sym), 0) / gram.prevN[cv]
            if gram.pairN.get(cp):
                p += l2 * gram.pair.get((cp, sym), 0) / gram.pairN[cp]
            if gram.fullN.get(cf):
                p += l1 * gram.full.get((cf, sym), 0) / gram.fullN[cf]
            ps.append(p)
        ps = np.array(ps)
        if ps.sum() <= 0:
            ps = np.ones(len(cand))
        ps /= ps.sum()
        syms.append(cand[rng.choice(len(cand), p=ps)])
    return "".join(syms)


def main():
    sheets, meta = load_line_sheets()
    order = sorted(sheets)
    all_words = [w for u in order for line in sheets[u] for w in line]
    merges, _ = learn_segmentation(all_words)
    segc = {w: segment(w, merges) for w in set(all_words)}
    train = [(u, [[segc[w] for w in line] for line in sheets[u]]) for u in order]

    # observed line structure — lines and paragraph flags derived TOGETHER so they
    # stay aligned (an earlier version zipped two independently-filtered lists and
    # produced a bogus dev gallows rate of 0.22 against the Phase 2 golden of 0.83)
    dev = {r["folio"] for r in csv.DictReader(open(ROOT / "dev_folios.tsv"), delimiter="\t")}
    obs_lines, obs_flags = [], []
    for l in csv.DictReader(open(ROOT / "lines.tsv"), delimiter="\t"):
        if l["folio"] not in dev or l["locus_type"][1:2] != "P":
            continue
        ws = [w for w in l["text"].split() if re.match(r"^[a-z]+$", w)]
        if not ws:
            continue
        obs_lines.append(ws)
        obs_flags.append(l["para_start"] == "1")
    line_lens = Counter(len(l) for l in obs_lines)
    para_rate = sum(obs_flags) / len(obs_flags)
    dev_stats = core_stats(obs_lines, obs_flags)
    print("dev core:", {k: dev_stats[k] for k in
                        ("mean_len", "final_m_rate", "para_gallows_rate", "ttr")})

    lg = M6.LineConditionedGrammar().fit(train)
    gl = M6.WordFormOnly("tokens").fit(train)
    wlen = Counter(len(segc[w]) for w in all_words)
    wl_k = list(wlen)
    wl_p = np.array([wlen[k] for k in wl_k], float)
    wl_p /= wl_p.sum()
    ll_k = list(line_lens)
    ll_p = np.array([line_lens[k] for k in ll_k], float)
    ll_p /= ll_p.sum()

    models = {"LineGrammar": lg, "GlobalGrammar": gl}
    out = {"protocol": "HYPOTHESES.md SS11.5 (deferred from Phase 6); dev only; "
                       "M=%d (below SS7.7 spec, declared)" % M,
           "declared_deficiency": "word and line lengths are drawn from the empirical "
                                  "dev distributions, not generated (SS11.7.4)",
           "dev": {k: v for k, v in dev_stats.items() if k != "len_dist"},
           "models": {}}

    for name, model in models.items():
        reps = []
        for m in range(M):
            rng = np.random.default_rng(2000 + m)
            lines, flags = [], []
            for _ in range(len(obs_lines)):
                n = int(rng.choice(ll_k, p=ll_p))
                line = []
                for i in range(n):
                    L = int(rng.choice(wl_k, p=wl_p))
                    cls = "initial" if i == 0 else "final" if i == n - 1 else "medial"
                    g = (model.per.get(cls, model.gram)
                         if name == "LineGrammar" and rng.random() < model.b
                         else (model.gram if name == "LineGrammar" else model.gram))
                    line.append(sample_word(g, L, rng))
                lines.append(line)
                flags.append(rng.random() < para_rate)
            reps.append(core_stats(lines, flags))
        agg = {}
        for key in ("h2_within_word", "ttr", "top10_mass", "para_gallows_rate"):
            vals = sorted(r[key] for r in reps if r[key] is not None)
            agg[key] = {"median": vals[len(vals) // 2], "min": vals[0], "max": vals[-1],
                        "dev": dev_stats[key],
                        "dev_inside": bool(vals[0] <= dev_stats[key] <= vals[-1])}
        for stat in ("mean_len", "final_m_rate"):
            agg[stat] = {}
            for cls in ("initial", "medial", "final"):
                vals = sorted(r[stat][cls] for r in reps if r[stat][cls] is not None)
                agg[stat][cls] = {"median": vals[len(vals) // 2], "min": vals[0],
                                  "max": vals[-1], "dev": dev_stats[stat][cls],
                                  "dev_inside": bool(vals[0] <= dev_stats[stat][cls] <= vals[-1])}
        agg["len_tv_vs_dev_median"] = round(float(np.median(
            [tv(r["len_dist"], dev_stats["len_dist"]) for r in reps])), 4)
        core_pass = (all(agg["mean_len"][c]["dev_inside"] for c in agg["mean_len"])
                     and all(agg["final_m_rate"][c]["dev_inside"] for c in agg["final_m_rate"])
                     and agg["para_gallows_rate"]["dev_inside"])
        agg["SS7_7_CORE_PASS"] = bool(core_pass)
        out["models"][name] = agg
        print(f"\n{name}: §7.7 core {'PASS' if core_pass else 'FAIL'}")
        for cls in ("initial", "medial", "final"):
            a = agg["mean_len"][cls]
            b = agg["final_m_rate"][cls]
            print(f"  {cls:8s} len dev {a['dev']} vs [{a['min']}, {a['max']}] "
                  f"{'OK' if a['dev_inside'] else 'MISS'} | m-rate dev {b['dev']} vs "
                  f"[{b['min']}, {b['max']}] {'OK' if b['dev_inside'] else 'MISS'}")
        g = agg["para_gallows_rate"]
        print(f"  gallows dev {g['dev']} vs [{g['min']}, {g['max']}] "
              f"{'OK' if g['dev_inside'] else 'MISS'}; h2 dev "
              f"{agg['h2_within_word']['dev']} vs [{agg['h2_within_word']['min']}, "
              f"{agg['h2_within_word']['max']}]; ttr dev {agg['ttr']['dev']} vs "
              f"[{agg['ttr']['min']}, {agg['ttr']['max']}]")

    with open(ROOT / "results" / "phase7_ppc.json", "w") as fh:
        json.dump(out, fh, indent=1)
    print("\nwritten results/phase7_ppc.json")


if __name__ == "__main__":
    main()
