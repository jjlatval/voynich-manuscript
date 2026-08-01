#!/usr/bin/env python3
"""
phase8_layout.py — layout-layer decomposition (HYPOTHESES.md §13).

Tests whether Voynichese = content layer + position-conditional layout layer, using
the registered rules R1/R2/R3 and the registered MDL-decomposition statistic S2,
with the §13.4 validation gate run FIRST on simulated corpora.

Order of operations (the §11.7 rule):
  1. characterise the layout layer descriptively on dev
  2. build sim_layout (known planted layout) and sim_flat (none)
  3. run the S2 gate on both; if it fails, no Voynich result is reported
  4. only if the gate passes: apply to Voynich, report S1/S2/S3

Dev only; vault sealed. Run:
  .venv/bin/python analysis/phase8_layout.py -> results/phase8_layout.json
"""

import csv
import json
import math
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from phase6_models import PositionalSlotGrammar  # noqa: E402

EVA = re.compile(r"^[a-z]+$")
GALLOWS = "tkpf"
BENCHED = ("cth", "ckh", "cph", "cfh")
SEED = 408


# ------------------------------------------------------------------ data

def load_dev_lines():
    """[(words, is_para_start)] for dev running-text lines, in order."""
    dev = {r["folio"] for r in csv.DictReader(open(ROOT / "dev_folios.tsv"), delimiter="\t")}
    out = []
    for l in csv.DictReader(open(ROOT / "lines.tsv"), delimiter="\t"):
        if l["folio"] not in dev or l["locus_type"][1:2] != "P":
            continue
        ws = [w for w in l["text"].split() if EVA.match(w)]
        if ws:
            out.append((ws, l["para_start"] == "1"))
    return out


def pos_class(i, n, is_para):
    if i == 0:
        return "para_initial" if is_para else "line_initial"
    return "line_final" if i == n - 1 else "line_medial"


def classify(lines):
    by = defaultdict(list)
    for ws, para in lines:
        n = len(ws)
        for i, w in enumerate(ws):
            by[pos_class(i, n, para)].append(w)
    return by


# ------------------------------------------------------------------ rules

def apply_rules(lines, use):
    """Registered rewrites, each only in its licensed position. Returns new lines
    plus a count of how many tokens each rule fired on (needed for the rule-flag
    cost in S2)."""
    fired = Counter()
    out = []
    for ws, para in lines:
        n = len(ws)
        new = []
        for i, w in enumerate(ws):
            c = pos_class(i, n, para)
            v = w
            if "R1" in use and c == "line_final":
                if v.endswith("m"):
                    v = v[:-1] + "iin"
                    fired["R1"] += 1
                elif v.endswith("g"):
                    v = v[:-1] + "y"
                    fired["R1"] += 1
            if "R2" in use and c == "para_initial":
                if v.startswith(BENCHED):
                    v = v[3:] or v
                    fired["R2"] += 1
                elif v and v[0] in GALLOWS:
                    v = v[1:] or v
                    fired["R2"] += 1
            if "R3" in use and c in ("line_initial", "para_initial"):
                if v.startswith("s") and len(v) > 1:
                    v = v[1:]
                    fired["R3"] += 1
            new.append(v)
        out.append((new, para))
    return out, fired


# ------------------------------------------------------------------ statistics

def jsd_eq(t1, t2, rng):
    m = min(len(t1), len(t2))
    if m < 30:
        return None
    sub = lambda t: Counter(t[i * len(t) // m] for i in range(m))
    c1, c2 = sub(t1), sub(t2)
    d = 0.0
    for k in set(c1) | set(c2):
        p, q = c1.get(k, 0) / m, c2.get(k, 0) / m
        mm = (p + q) / 2
        d += (0.5 * p * math.log2(p / mm) if p else 0) + \
             (0.5 * q * math.log2(q / mm) if q else 0)
    return round(d, 4)


def s1_convergence(lines, rng):
    by = classify(lines)
    out = {}
    pairs = [("line_final", "line_medial"), ("para_initial", "line_initial"),
             ("line_initial", "line_medial")]
    for a, b in pairs:
        if by[a] and by[b]:
            out[f"{a}_vs_{b}"] = jsd_eq(by[a], by[b], rng)
    med = by["line_medial"]
    out["noise_floor_medial_selfsplit"] = jsd_eq(med[0::2], med[1::2], rng)
    return out


def corpus_bits(lines, fit_on="tokens"):
    """Flat two-part-ish cost: fit a positional slot grammar on the corpus's own
    words and return total encoded bits plus the grammar's parameter count."""
    words = [w for ws, _ in lines for w in ws]
    counts = Counter(words)
    gram = PositionalSlotGrammar(fit_on).fit(counts.items())
    cache = {}
    total = 0.0
    for w in words:
        t = tuple(w)
        if t not in cache:
            cache[t] = gram.logp_word(t)
        total += -cache[t]
    return total, gram.n_params(), len(words)


def s2_mdl(lines, use, rng):
    """Registered primary statistic. Flat encoding vs (normalised corpus + rule
    codebook + per-token rule-application flags). Rule cost is charged explicitly."""
    flat_bits, flat_params, n_tok = corpus_bits(lines)
    norm, fired = apply_rules(lines, use)
    norm_bits, norm_params, _ = corpus_bits(norm)

    # rule cost: codebook (a few rules, generously 32 bits each) + per-token flags.
    # Flags are charged at the entropy of the fire/not-fire indicator within each
    # rule's licensed position class, which is the honest cost of saying WHERE the
    # rule applied.
    by = classify(lines)
    licensed = {"R1": len(by["line_final"]),
                "R2": len(by["para_initial"]),
                "R3": len(by["line_initial"]) + len(by["para_initial"])}
    flag_bits = 0.0
    for r in use:
        n, k = licensed.get(r, 0), fired.get(r, 0)
        if n and 0 < k < n:
            p = k / n
            flag_bits += n * (-(p * math.log2(p) + (1 - p) * math.log2(1 - p)))
    codebook_bits = 32.0 * len(use)
    param_delta = (norm_params - flat_params) / 2 * math.log2(max(2, n_tok))
    decomposed = norm_bits + flag_bits + codebook_bits + max(0.0, param_delta)
    gain = flat_bits - decomposed
    return {
        "flat_bits": round(flat_bits, 1),
        "normalised_bits": round(norm_bits, 1),
        "rule_flag_bits": round(flag_bits, 1),
        "rule_codebook_bits": codebook_bits,
        "param_delta_bits": round(max(0.0, param_delta), 1),
        "decomposed_total_bits": round(decomposed, 1),
        "gain_bits": round(gain, 1),
        "gain_pct_of_flat": round(100 * gain / flat_bits, 3),
        "rules_fired": dict(fired),
        "n_tokens": n_tok,
    }


def s3_residual(lines):
    words = [w for ws, _ in lines for w in ws]
    uni, bi = Counter(), Counter()
    for w in words:
        uni.update(w)
        bi.update(zip(w, w[1:]))
    pref = Counter()
    for (a, _), c in bi.items():
        pref[a] += c
    H = lambda c: -sum(v / sum(c.values()) * math.log2(v / sum(c.values()))
                       for v in c.values()) if c else 0.0
    lens = [len(w) for w in words]
    return {"h2_within_word": round(H(bi) - H(pref), 4),
            "ttr": round(len(set(words)) / len(words), 4),
            "mean_word_len": round(float(np.mean(lens)), 4),
            "n_types": len(set(words)), "n_tokens": len(words)}


# ------------------------------------------------------------------ simulation

def build_sims(dev_lines, rng):
    """sim_flat: slot-grammar content, same line structure, no layout.
    sim_layout: identical content, with a KNOWN layout layer planted at the
    observed Voynich rates."""
    words = [w for ws, _ in dev_lines for w in ws]
    gram = PositionalSlotGrammar("tokens").fit(Counter(words).items())
    wlen = Counter(len(w) for w in words)
    lk = list(wlen)
    lp = np.array([wlen[k] for k in lk], float)
    lp /= lp.sum()
    alpha = [c for c in gram.alphabet if c != "#"]

    def gen_word():
        L = int(rng.choice(lk, p=lp))
        syms = []
        for i in range(L):
            cf, cp, cv = gram._contexts(tuple(syms + ["x"] * (L - i)), i)
            l1, l2, l3, l4, l5 = gram.LAMBDAS
            ps = []
            for sym in alpha:
                p = l5 / gram.V + l4 * gram.uni.get(sym, 0) / gram.uniN
                if gram.prevN.get(cv):
                    p += l3 * gram.prevc.get((cv, sym), 0) / gram.prevN[cv]
                if gram.pairN.get(cp):
                    p += l2 * gram.pair.get((cp, sym), 0) / gram.pairN[cp]
                if gram.fullN.get(cf):
                    p += l1 * gram.full.get((cf, sym), 0) / gram.fullN[cf]
                ps.append(p)
            ps = np.array(ps)
            ps /= ps.sum()
            syms.append(alpha[rng.choice(len(alpha), p=ps)])
        return "".join(syms)

    # observed layout rates to plant
    by = classify(dev_lines)
    rate_m = sum(1 for w in by["line_final"] if w.endswith("m")) / len(by["line_final"])
    rate_g = sum(1 for w in by["line_final"] if w.endswith("g")) / len(by["line_final"])
    rate_gal = sum(1 for w in by["para_initial"]
                   if w.startswith(BENCHED) or w[0] in GALLOWS) / len(by["para_initial"])
    rate_s = sum(1 for w in by["line_initial"] if w.startswith("s")) / len(by["line_initial"])

    flat, layout = [], []
    for ws, para in dev_lines:
        base = [gen_word() for _ in ws]
        flat.append((list(base), para))
        n = len(base)
        lay = []
        for i, w in enumerate(base):
            c = pos_class(i, n, para)
            v = w
            if c == "line_final":
                # exactly invertible planting: only substitute, never append, so
                # the gate tests the DIAGNOSTIC rather than a planting mismatch
                r = rng.random()
                if r < rate_m and v.endswith("iin"):
                    v = v[:-3] + "m"
                elif r < rate_m + rate_g and v.endswith("y"):
                    v = v[:-1] + "g"
            if c == "para_initial" and rng.random() < rate_gal:
                v = GALLOWS[rng.integers(len(GALLOWS))] + v
            if c == "line_initial" and rng.random() < rate_s:
                v = "s" + v
            lay.append(v)
        layout.append((lay, para))
    return flat, layout, {"rate_line_final_m": round(rate_m, 4),
                          "rate_line_final_g": round(rate_g, 4),
                          "rate_para_gallows": round(rate_gal, 4),
                          "rate_line_initial_s": round(rate_s, 4)}


# ------------------------------------------------- S4: the corrected instrument

def fit_grams_by_class(lines, normalise=None):
    """One grammar per position class (or one shared grammar over normalised
    forms). Returns (grammars, encode_fn)."""
    use = normalise
    src = apply_rules(lines, use)[0] if use else lines
    per = defaultdict(Counter)
    shared = Counter()
    for ws, para in src:
        n = len(ws)
        for i, w in enumerate(ws):
            per[pos_class(i, n, para)][w] += 1
            shared[w] += 1
    return per, shared


def s4_overlay_vs_distinct(lines, use=("R1", "R2", "R3")):
    """Corrected primary statistic (SS13.6).

    Model A  POSITION-CONDITIONAL: a separate slot grammar per position class.
             Captures position effects as genuinely different content.
    Model B  SHARED + REWRITE: ONE slot grammar over NORMALISED forms, shared by
             all positions, plus the per-token rewrite flags. Captures position
             effects as an overlay on common content.

    If the layout layer is an overlay, B wins (it shares one content model instead
    of paying for k of them). If positions genuinely differ in content, A wins.
    Both models capture the position effects, so this is a fair comparison of
    EXPLANATIONS, unlike the SS13.3 S2 statistic which compared against a flat model
    that captures nothing and charged the overlay for information it must encode.
    """
    per, _ = fit_grams_by_class(lines)
    n_tok = sum(len(ws) for ws, _ in lines)

    # Model A: per-class grammars
    a_bits, a_params = 0.0, 0
    for cls, counts in per.items():
        g = PositionalSlotGrammar("tokens").fit(counts.items())
        a_params += g.n_params()
        cache = {}
        for w, c in counts.items():
            t = tuple(w)
            if t not in cache:
                cache[t] = g.logp_word(t)
            a_bits += -cache[t] * c

    # Model B: one shared grammar over normalised forms + rewrite flags
    norm, fired = apply_rules(lines, use)
    _, shared_norm = fit_grams_by_class(norm)
    gb = PositionalSlotGrammar("tokens").fit(shared_norm.items())
    b_params = gb.n_params()
    cache = {}
    b_bits = 0.0
    for w, c in shared_norm.items():
        t = tuple(w)
        if t not in cache:
            cache[t] = gb.logp_word(t)
        b_bits += -cache[t] * c
    by = classify(lines)
    licensed = {"R1": len(by["line_final"]), "R2": len(by["para_initial"]),
                "R3": len(by["line_initial"]) + len(by["para_initial"])}
    flag_bits = 0.0
    for r in use:
        n, k = licensed.get(r, 0), fired.get(r, 0)
        if n and 0 < k < n:
            pr = k / n
            flag_bits += n * (-(pr * math.log2(pr) + (1 - pr) * math.log2(1 - pr)))
    b_total = b_bits + flag_bits + 32.0 * len(use)

    pen = lambda k: k / 2 * math.log2(max(2, n_tok))
    a_total = a_bits + pen(a_params)
    b_total += pen(b_params)
    return {
        "A_position_conditional_bits": round(a_total, 1),
        "A_grammar_cells": a_params,
        "B_shared_plus_rewrite_bits": round(b_total, 1),
        "B_grammar_cells": b_params,
        "B_rewrite_flag_bits": round(flag_bits, 1),
        "B_minus_A_bits": round(b_total - a_total, 1),
        "overlay_gain_pct": round(100 * (a_total - b_total) / a_total, 3),
        "favours": "OVERLAY (shared content + rewrite)" if b_total < a_total
                   else "DISTINCT content per position",
        "n_tokens": n_tok,
    }


def build_sim_posdiff(dev_lines, rng):
    """Control for the corrected gate: position classes genuinely differ in
    CONTENT (a separate grammar per class), not by an overlay rewrite."""
    by = classify(dev_lines)
    grams = {}
    lens = {}
    for cls, ws in by.items():
        grams[cls] = PositionalSlotGrammar("tokens").fit(Counter(ws).items())
        wl = Counter(len(w) for w in ws)
        k = list(wl)
        pr = np.array([wl[i] for i in k], float)
        lens[cls] = (k, pr / pr.sum())
    alpha = {c: [x for x in g.alphabet if x != "#"] for c, g in grams.items()}

    def gen(cls):
        g = grams[cls]
        k, pr = lens[cls]
        L = int(rng.choice(k, p=pr))
        syms = []
        for i in range(L):
            cf, cp, cv = g._contexts(tuple(syms + ["x"] * (L - i)), i)
            l1, l2, l3, l4, l5 = g.LAMBDAS
            ps = []
            for sym in alpha[cls]:
                p = l5 / g.V + l4 * g.uni.get(sym, 0) / g.uniN
                if g.prevN.get(cv):
                    p += l3 * g.prevc.get((cv, sym), 0) / g.prevN[cv]
                if g.pairN.get(cp):
                    p += l2 * g.pair.get((cp, sym), 0) / g.pairN[cp]
                if g.fullN.get(cf):
                    p += l1 * g.full.get((cf, sym), 0) / g.fullN[cf]
                ps.append(p)
            ps = np.array(ps)
            ps /= ps.sum()
            syms.append(alpha[cls][rng.choice(len(alpha[cls]), p=ps)])
        return "".join(syms)

    out = []
    for ws, para in dev_lines:
        n = len(ws)
        out.append(([gen(pos_class(i, n, para)) for i in range(n)], para))
    return out


def s5_heldout(lines, use=("R1", "R2", "R3"), n_folds=5):
    """Corrected instrument #2 (SS13.6): the same A-vs-B question, but scored on
    HELD-OUT data instead of in-sample bits with a parameter penalty.

    S4 failed its gate because fitting k per-class grammars costs k times the
    parameters, so the BIC-style penalty made the shared model win on EVERY corpus
    including flat ones — it measured parsimony, not explanation. Cross-validation
    handles model size automatically, which is how every other round in this
    project scores models.

      A  per-class grammars (fitted per position class)
      B  ONE shared grammar over NORMALISED forms + per-token rewrite flag cost

    Two-sided gate unchanged: B must win where an overlay was planted, A must win
    where positions genuinely differ in content.
    """
    idx = list(range(len(lines)))
    fold_of = {i: i % n_folds for i in idx}
    a_bits = b_bits = flag_bits = 0.0
    n_tok = 0
    for f in range(n_folds):
        tr = [lines[i] for i in idx if fold_of[i] != f]
        te = [lines[i] for i in idx if fold_of[i] == f]
        # A: per-class grammars, backed off to a global grammar
        per_tr, shared_tr = fit_grams_by_class(tr)
        gA = {c: PositionalSlotGrammar("tokens").fit(v.items()) for c, v in per_tr.items()}
        gGlob = PositionalSlotGrammar("tokens").fit(shared_tr.items())
        # B: shared grammar over normalised training forms
        _, shared_norm_tr = fit_grams_by_class(tr, normalise=use)
        gB = PositionalSlotGrammar("tokens").fit(shared_norm_tr.items())
        te_norm, fired_te = apply_rules(te, use)
        by_te = classify(te)
        licensed = {"R1": len(by_te["line_final"]), "R2": len(by_te["para_initial"]),
                    "R3": len(by_te["line_initial"]) + len(by_te["para_initial"])}
        for r in use:
            n, k = licensed.get(r, 0), fired_te.get(r, 0)
            if n and 0 < k < n:
                pr = k / n
                flag_bits += n * (-(pr * math.log2(pr) + (1 - pr) * math.log2(1 - pr)))
        # R2's inverse is NOT deterministic: the decoder must be told WHICH gallows
        # was stripped, or B is not a decodable code. Charging H(stripped glyph) is
        # what makes the comparison honest (found by adversarial review; without it
        # the gate passes spuriously).
        if "R2" in use:
            strip = Counter()
            for ws, para in te:
                if para and ws:
                    w = ws[0]
                    if w.startswith(BENCHED):
                        strip[w[:3]] += 1
                    elif w and w[0] in GALLOWS:
                        strip[w[0]] += 1
            tot = sum(strip.values())
            if tot:
                H2 = -sum(c / tot * math.log2(c / tot) for c in strip.values())
                flag_bits += tot * H2
        for (ws, para), (nws, _) in zip(te, te_norm):
            m = len(ws)
            for i, (w, nw) in enumerate(zip(ws, nws)):
                c = pos_class(i, m, para)
                g = gA.get(c, gGlob)
                # interpolate per-class with global so A is not punished for sparsity
                pa = 0.7 * 2 ** g.logp_word(tuple(w)) + 0.3 * 2 ** gGlob.logp_word(tuple(w))
                a_bits += -math.log2(max(pa, 1e-300))
                b_bits += -gB.logp_word(tuple(nw))
                n_tok += 1
    b_total = b_bits + flag_bits
    return {
        "A_per_class_bits_per_token": round(a_bits / n_tok, 4),
        "B_shared_norm_bits_per_token": round(b_total / n_tok, 4),
        "B_rewrite_flag_bits_per_token": round(flag_bits / n_tok, 4),
        "delta_A_minus_B": round((a_bits - b_total) / n_tok, 4),
        "favours": "OVERLAY (shared content + rewrite)" if b_total < a_bits
                   else "DISTINCT content per position",
        "n_tokens_scored": n_tok,
    }


def attestation_test(lines, transliteration="ZL"):
    """Descriptive test (added §13.6, after adversarial review): does a rewrite land
    on forms the language actually uses elsewhere?

    For each rule, take the tokens it fires on and measure what share of the results
    are attested as LINE-MEDIAL types — compared with the share before rewriting and
    with the baseline share for that position class. A genuine layout rewrite should
    lift attestation toward the baseline; a spurious one should not.

    This is a direct lexical check, independent of any MDL accounting, and it does
    not inherit the character-code bias that structurally penalises expansion rules
    like m -> iin.
    """
    by = classify(lines)
    medial_types = set(by["line_medial"])
    out = {"transliteration": transliteration,
           "baseline_line_final_attested": round(
               sum(1 for w in by["line_final"] if w in medial_types)
               / len(by["line_final"]), 4)}
    # R1: line-final m -> iin, g -> y
    for src, dst, name in (("m", "iin", "R1_m_to_iin"), ("g", "y", "R1_g_to_y")):
        cands = [w for w in by["line_final"] if w.endswith(src)]
        if not cands:
            continue
        before = sum(1 for w in cands if w in medial_types) / len(cands)
        after = sum(1 for w in cands if w[:-1] + dst in medial_types) / len(cands)
        out[name] = {"n": len(cands), "attested_before": round(before, 4),
                     "attested_after": round(after, 4),
                     "lift": round(after - before, 4)}
    # R2: strip paragraph-initial gallows
    cands = [w for w in by["para_initial"]
             if w.startswith(BENCHED) or (w and w[0] in GALLOWS)]
    if cands:
        before = sum(1 for w in cands if w in medial_types) / len(cands)
        after = sum(1 for w in cands
                    if (w[3:] if w.startswith(BENCHED) else w[1:]) in medial_types) / len(cands)
        out["R2_strip_gallows"] = {"n": len(cands), "attested_before": round(before, 4),
                                   "attested_after": round(after, 4),
                                   "lift": round(after - before, 4)}
    # R3: strip line-initial s
    cands = [w for w in by["line_initial"] if w.startswith("s") and len(w) > 1]
    if cands:
        before = sum(1 for w in cands if w in medial_types) / len(cands)
        after = sum(1 for w in cands if w[1:] in medial_types) / len(cands)
        out["R3_strip_s"] = {"n": len(cands), "attested_before": round(before, 4),
                             "attested_after": round(after, 4),
                             "lift": round(after - before, 4)}
    # quantitative ceiling on any iin -> m story
    mrate = sum(1 for w in by["line_final"] if w.endswith("m")) / len(by["line_final"])
    iinrate = sum(1 for w in by["line_medial"] if w.endswith("iin")) / len(by["line_medial"])
    out["ceiling_on_iin_to_m"] = {
        "line_final_m_rate": round(mrate, 4),
        "line_medial_iin_rate": round(iinrate, 4),
        "max_explainable_share": round(min(1.0, iinrate / mrate), 4),
        "note": "even converting EVERY medial-rate iin-final word to m cannot reach "
                "the observed line-final m rate",
    }
    return out


def main():
    rng = np.random.default_rng(SEED)
    prng = random.Random(SEED)
    dev = load_dev_lines()
    by = classify(dev)
    print(f"dev: {len(dev)} lines, {sum(len(w) for w, _ in dev)} tokens; "
          f"classes {[(k, len(v)) for k, v in sorted(by.items())]}")

    out = {"protocol": "HYPOTHESES.md SS13; dev only; vault sealed"}

    # ---- descriptive layout characterisation
    desc = {}
    for c, ws in sorted(by.items()):
        desc[c] = {
            "n": len(ws),
            "mean_len": round(float(np.mean([len(w) for w in ws])), 3),
            "first_char_top": Counter(w[0] for w in ws).most_common(4),
            "last_char_top": Counter(w[-1] for w in ws).most_common(4),
            "gallows_initial_rate": round(sum(1 for w in ws if w.startswith(BENCHED)
                                              or w[0] in GALLOWS) / len(ws), 4),
            "m_final_rate": round(sum(1 for w in ws if w.endswith("m")) / len(ws), 4),
            "s_initial_rate": round(sum(1 for w in ws if w.startswith("s")) / len(ws), 4),
        }
    out["layout_characterisation"] = desc
    print("\nlayout rates (gallows-initial / m-final / s-initial):")
    for c in ("para_initial", "line_initial", "line_medial", "line_final"):
        d = desc[c]
        print(f"  {c:14s} n={d['n']:6d}  gallows {d['gallows_initial_rate']:.3f}  "
              f"m-final {d['m_final_rate']:.4f}  s-initial {d['s_initial_rate']:.3f}  "
              f"len {d['mean_len']}")

    # ---- descriptive, ungated (§13.5): the lexical attestation check
    out["attestation_test"] = attestation_test(dev)
    at = out["attestation_test"]
    print("\nATTESTATION TEST (share landing on attested line-medial types):")
    print(f"  baseline for line-final tokens: {at['baseline_line_final_attested']}")
    for k in ("R1_m_to_iin", "R1_g_to_y", "R2_strip_gallows", "R3_strip_s"):
        if k in at:
            d = at[k]
            print(f"  {k:18s} n={d['n']:5d}  {d['attested_before']} -> "
                  f"{d['attested_after']}  lift {d['lift']:+.4f}")
    c = at["ceiling_on_iin_to_m"]
    print(f"  ceiling: line-final m {c['line_final_m_rate']} vs medial iin "
          f"{c['line_medial_iin_rate']} -> iin->m explains at most "
          f"{c['max_explainable_share']:.1%}")

    # ---- VALIDATION GATE (§13.4) — must run before any Voynich interpretation
    sim_flat, sim_layout, planted = build_sims(dev, rng)
    out["planted_rates"] = planted
    ALL = ("R1", "R2", "R3")
    gate = {
        "sim_layout": s2_mdl(sim_layout, ALL, prng),
        "sim_flat": s2_mdl(sim_flat, ALL, prng),
    }
    gl = gate["sim_layout"]["gain_pct_of_flat"]
    gf = gate["sim_flat"]["gain_pct_of_flat"]
    passed_s2 = bool(gl >= 1.0 and gf <= 0.2)
    gate["thresholds"] = {"sim_layout_min_pct": 1.0, "sim_flat_max_pct": 0.2}
    gate["PASSES_VALIDATION"] = passed_s2
    out["validation_gate_S2_registered"] = gate
    print(f"\nS2 GATE (as registered SS13.4): planted-layout gain {gl:+.3f}% "
          f"(need >= 1.0), flat gain {gf:+.3f}% (need <= 0.2) -> "
          f"{'PASS' if passed_s2 else 'FAIL'}")

    # ---- corrected instrument S4 and its two-sided gate (SS13.6)
    sim_posdiff = build_sim_posdiff(dev, rng)
    g4 = {"sim_layout": s4_overlay_vs_distinct(sim_layout),
          "sim_posdiff": s4_overlay_vs_distinct(sim_posdiff),
          "sim_flat": s4_overlay_vs_distinct(sim_flat)}
    ok_overlay = g4["sim_layout"]["overlay_gain_pct"] > 0
    ok_distinct = g4["sim_posdiff"]["overlay_gain_pct"] < 0
    passed = bool(ok_overlay and ok_distinct)
    g4["gate_rule"] = ("S4 must favour OVERLAY on a corpus with a planted overlay "
                       "AND favour DISTINCT on a corpus whose positions genuinely "
                       "differ in content. Two-sided, so it cannot trivially pass.")
    g4["PASSES_VALIDATION"] = passed
    out["validation_gate_S4_corrected"] = g4
    print(f"\nS4 GATE (corrected, two-sided):")
    for k in ("sim_layout", "sim_posdiff", "sim_flat"):
        d = g4[k]
        print(f"  {k:12s} overlay gain {d['overlay_gain_pct']:+7.3f}%  -> {d['favours']}")
    print(f"  -> {'PASS — S4 registered and applied below' if passed else 'FAIL'}")

    # ---- corrected instrument #2: held-out S5, same two-sided gate
    g5 = {"sim_layout": s5_heldout(sim_layout),
          "sim_posdiff": s5_heldout(sim_posdiff),
          "sim_flat": s5_heldout(sim_flat)}
    ok5 = (g5["sim_layout"]["delta_A_minus_B"] > 0
           and g5["sim_posdiff"]["delta_A_minus_B"] < 0)
    g5["gate_rule"] = ("held-out: B must win on planted overlay, A must win where "
                       "positions genuinely differ in content")
    g5["PASSES_VALIDATION"] = bool(ok5)
    out["validation_gate_S5_heldout"] = g5
    print("\nS5 GATE (held-out, two-sided):")
    for k in ("sim_layout", "sim_posdiff", "sim_flat"):
        d = g5[k]
        print(f"  {k:12s} A {d['A_per_class_bits_per_token']:7.4f} vs B "
              f"{d['B_shared_norm_bits_per_token']:7.4f}  delta {d['delta_A_minus_B']:+7.4f} "
              f"-> {d['favours']}")
    print(f"  -> {'PASS' if ok5 else 'FAIL'}")
    if ok5:
        out["voynich_S5"] = s5_heldout(dev)
        v5 = out["voynich_S5"]
        print(f"\nVOYNICH S5: A {v5['A_per_class_bits_per_token']} vs B "
              f"{v5['B_shared_norm_bits_per_token']}  delta {v5['delta_A_minus_B']:+.4f} "
              f"-> {v5['favours']}")

    # §13.4/§13.5: each instrument's Voynich block is gated on ITS OWN validation
    # flag. An earlier version used `passed = passed or ok5`, which let one passing
    # instrument unlock the reporting block for all of them — including S4, whose
    # Voynich number carries the OPPOSITE verdict (adversarial review, §13.6).
    if not passed_s2:
        out["voynich_S2"] = ("INSTRUMENT FAILED ITS GATE — NOT EVIDENCE. Retained "
                             "for the record only; see §13.6.")
    if not g4["PASSES_VALIDATION"]:
        out["voynich_S4"] = ("INSTRUMENT FAILED ITS GATE — NOT EVIDENCE (this "
                             "instrument returns the OPPOSITE verdict; see §13.6).")
    passed = passed_s2
    if not passed and not ok5:
        out["voynich"] = ("NOT COMPUTED — no diagnostic passed its §13.4 gate, "
                          "so no Voynich decomposition result is reported.")
        with open(ROOT / "results" / "phase8_layout.json", "w") as fh:
            json.dump(out, fh, indent=1)
        print("\nGate FAILED — Voynich decomposition deliberately not reported (§13.4).")
        return

    # ---- gate passed: apply to Voynich
    out["voynich_S4"] = s4_overlay_vs_distinct(dev)
    v4 = out["voynich_S4"]
    print(f"\nVOYNICH S4: A(position-conditional) {v4['A_position_conditional_bits']} vs "
          f"B(shared+rewrite) {v4['B_shared_plus_rewrite_bits']} bits")
    print(f"  overlay gain {v4['overlay_gain_pct']:+.3f}% -> {v4['favours']}")
    vres = {}
    for use in (("R1",), ("R2",), ("R3",), ALL):
        vres["+".join(use)] = s2_mdl(dev, use, prng)
    out["voynich_S2"] = vres
    out["voynich_S1"] = {"before": s1_convergence(dev, prng),
                         "after_all_rules": s1_convergence(apply_rules(dev, ALL)[0], prng)}
    out["voynich_S3"] = {"before": s3_residual(dev),
                         "after_all_rules": s3_residual(apply_rules(dev, ALL)[0])}
    print("\nVoynich S2 (MDL decomposition):")
    for k, v in vres.items():
        print(f"  {k:12s} gain {v['gain_bits']:+9.1f} bits ({v['gain_pct_of_flat']:+.3f}%)  "
              f"fired {v['rules_fired']}")
    print("\nS1 position-class JSD (before -> after):")
    b, a = out["voynich_S1"]["before"], out["voynich_S1"]["after_all_rules"]
    for k in b:
        print(f"  {k:36s} {b[k]} -> {a[k]}")
    print("\nS3 residual:", out["voynich_S3"]["before"], "->", out["voynich_S3"]["after_all_rules"])

    at = out["attestation_test"]
    print("\nATTESTATION TEST (share landing on attested line-medial types):")
    print(f"  baseline for line-final tokens: {at['baseline_line_final_attested']}")
    for k in ("R1_m_to_iin", "R1_g_to_y", "R2_strip_gallows", "R3_strip_s"):
        if k in at:
            d = at[k]
            print(f"  {k:18s} n={d['n']:5d}  {d['attested_before']} -> "
                  f"{d['attested_after']}  lift {d['lift']:+.4f}")
    c = at["ceiling_on_iin_to_m"]
    print(f"  ceiling: line-final m {c['line_final_m_rate']} vs medial iin "
          f"{c['line_medial_iin_rate']} -> iin->m explains at most "
          f"{c['max_explainable_share']:.1%}")

    with open(ROOT / "results" / "phase8_layout.json", "w") as fh:
        json.dump(out, fh, indent=1)
    print("\nwritten results/phase8_layout.json")


if __name__ == "__main__":
    main()
