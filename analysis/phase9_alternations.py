#!/usr/bin/env python3
"""
phase9_alternations.py — productive-alternation discovery by attestation
(HYPOTHESES.md §14).

Asks whether Voynichese word-forms are related by a small set of productive edge
alternations. For every candidate rule (affix A -> affix B at the same word edge),
measure what share of applicable types land on an ATTESTED type, against two nulls:
the type-consistent shuffle (lexicon-density baseline) and the opposite-edge
placebo. Multiplicity is handled by a familywise max-statistic threshold taken from
the shuffled corpus, not per-rule p-values.

The §14.4 gate runs FIRST: the procedure must recover a planted alternation and
stay silent on a corpus with none.

Dev only; vault sealed. Run:
  .venv/bin/python analysis/phase9_alternations.py -> results/phase9_alternations.json
"""

import json
import random
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from corpus import load_dev_clean_text  # noqa: E402

TOP_K = 14          # affixes per edge
MIN_SUPPORT = 50    # applicable types
SEED = 408


def affixes(types, edge, k=TOP_K):
    """Most frequent word-initial / word-final substrings of length 1-3."""
    c = Counter()
    for w in types:
        for L in (1, 2, 3):
            if len(w) > L:
                c[w[:L] if edge == "prefix" else w[-L:]] += 1
    return [a for a, _ in c.most_common(k)]


def apply_rule(w, a, b, edge):
    if edge == "prefix":
        return b + w[len(a):] if w.startswith(a) and len(w) > len(a) else None
    return w[:-len(a)] + b if w.endswith(a) and len(w) > len(a) else None


def score_rules(types, freqs, edge, affs):
    """Attestation rate for every ordered affix pair at one edge."""
    T = set(types)
    out = {}
    for a in affs:
        applicable = [w for w in types if (w.startswith(a) if edge == "prefix"
                                           else w.endswith(a)) and len(w) > len(a)]
        if len(applicable) < MIN_SUPPORT:
            continue
        for b in affs:
            if a == b:
                continue
            hits = tw_hits = tw_tot = 0
            for w in applicable:
                v = apply_rule(w, a, b, edge)
                if v is None:
                    continue
                f = freqs.get(w, 1)
                tw_tot += f
                if v in T:
                    hits += 1
                    tw_hits += f
            if tw_tot:
                out[(edge, a, b)] = {
                    "support": len(applicable),
                    "attested": round(hits / len(applicable), 4),
                    "attested_token_weighted": round(tw_hits / tw_tot, 4),
                }
    return out


def slot_grammar_lexicon(types, freqs, rng):
    """Null preserving POSITIONAL structure: sample a lexicon of the same size and
    length profile from a slot grammar fitted to the real types. Realistic prefixes
    and suffixes, but no PAIRED alternations."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from phase6_models import PositionalSlotGrammar
    g = PositionalSlotGrammar("types").fit((tuple(t), 1) for t in types)
    alpha = [c for c in g.alphabet if c != "#"]
    wl = Counter(len(t) for t in types)
    k = list(wl)
    pr = np.array([wl[i] for i in k], float)
    pr /= pr.sum()
    out, seen = [], set()
    guard = 0
    while len(out) < len(types) and guard < 40 * len(types):
        guard += 1
        L = int(rng.choice(k, p=pr))
        syms = []
        for i in range(L):
            cf, cp, cv = g._contexts(tuple(syms + ["x"] * (L - i)), i)
            l1, l2, l3, l4, l5 = g.LAMBDAS
            ps = []
            for sym in alpha:
                q = l5 / g.V + l4 * g.uni.get(sym, 0) / g.uniN
                if g.prevN.get(cv):
                    q += l3 * g.prevc.get((cv, sym), 0) / g.prevN[cv]
                if g.pairN.get(cp):
                    q += l2 * g.pair.get((cp, sym), 0) / g.pairN[cp]
                if g.fullN.get(cf):
                    q += l1 * g.full.get((cf, sym), 0) / g.fullN[cf]
                ps.append(q)
            ps = np.array(ps)
            ps /= ps.sum()
            syms.append(alpha[rng.choice(len(alpha), p=ps)])
        w = "".join(syms)
        if w not in seen:
            seen.add(w)
            out.append(w)
    return out


def bigram_lexicon(types, rng):
    """Null preserving character-transition statistics only (memoryless bigram)."""
    bi, start = Counter(), Counter()
    for t in types:
        start[t[0]] += 1
        for a, b in zip(t, t[1:]):
            bi[(a, b)] += 1
    ctx = Counter()
    for (a, _), c in bi.items():
        ctx[a] += c
    alpha = sorted({c for t in types for c in t})
    wl = Counter(len(t) for t in types)
    k = list(wl)
    pr = np.array([wl[i] for i in k], float)
    pr /= pr.sum()
    sk = list(start)
    sp = np.array([start[c] for c in sk], float)
    sp /= sp.sum()
    out, seen = [], set()
    guard = 0
    while len(out) < len(types) and guard < 40 * len(types):
        guard += 1
        L = int(rng.choice(k, p=pr))
        w = [sk[rng.choice(len(sk), p=sp)]]
        for _ in range(L - 1):
            prev = w[-1]
            ps = np.array([bi.get((prev, c), 0) + 1e-9 for c in alpha])
            ps /= ps.sum()
            w.append(alpha[rng.choice(len(alpha), p=ps)])
        v = "".join(w)
        if v not in seen:
            seen.add(v)
            out.append(v)
    return out


def type_shuffle(tokens, seed=SEED):
    r = random.Random(seed)
    perm, out = {}, []
    for w in tokens:
        if w not in perm:
            ch = list(w)
            r.shuffle(ch)
            perm[w] = "".join(ch)
        out.append(perm[w])
    return out


def analyse_multi_null(tokens, label, n_null=20):
    """§14.7: score the same rules against progressively stronger nulls.

    shuffle       anagram of each type — destroys ALL positional structure
    slot_grammar  positional slot grammar — realistic affixes, no paired alternations
    bigram        memoryless character bigram — transition density only
    swap          stem/affix recombination — the strongest available null

    A rule is reported only if it exceeds EVERY null's max-T threshold. The
    single-null count is not reported as the headline: the shuffle null is too weak
    because it destroys the very affix structure the rules operate on.
    """
    freqs = Counter(tokens)
    types = list(freqs)
    rng = np.random.default_rng(SEED)
    survivors = None
    per_null = {}
    for null_name in ("shuffle", "slot_grammar", "bigram", "swap"):
        passing = set()
        info = {}
        for edge in ("prefix", "suffix"):
            affs = affixes(types, edge)
            real = score_rules(types, freqs, edge, affs)
            maxes, runs = [], []
            for rep in range(n_null):
                if null_name == "shuffle":
                    lex = list(Counter(type_shuffle(tokens, seed=SEED + 977 * (rep + 1))))
                elif null_name == "slot_grammar":
                    lex = slot_grammar_lexicon(types, freqs, np.random.default_rng(SEED + rep))
                elif null_name == "bigram":
                    lex = bigram_lexicon(types, np.random.default_rng(SEED + rep))
                else:
                    r = random.Random(SEED + rep)
                    stems = [t[1:] for t in types if len(t) > 1]
                    heads = [t[0] for t in types]
                    r.shuffle(stems)
                    lex = list({h + st for h, st in zip(heads, stems)})
                lf = Counter({w: 1 for w in lex})
                nr = score_rules(lex, lf, edge, affs)
                runs.append(nr)
                maxes.append(max((v["attested"] for v in nr.values()), default=0.0))
            thr = float(np.percentile(maxes, 95)) if maxes else 0.0
            info[edge] = {"threshold": round(thr, 4)}
            for kk, v in real.items():
                vals = [r[kk]["attested"] for r in runs if kk in r]
                base = float(np.mean(vals)) if vals else 0.0
                v.setdefault("nulls", {})[null_name] = round(base, 4)
                if v["attested"] > thr:
                    passing.add(kk)
        per_null[null_name] = {"thresholds": info, "n_passing": len(passing)}
        survivors = passing if survivors is None else (survivors & passing)
    per_null["_survive_all_nulls"] = len(survivors)
    return per_null, survivors


def analyse(tokens, label, n_null=20):
    """Discovery with a proper max-T familywise threshold.

    The threshold is the 95th percentile of the MAX attestation attained by any rule
    across n_null independent shuffle replicates. An earlier version compared the
    observed max against a single null max — two noisy draws from the same
    distribution — which let ~8 rules cross by chance on a corpus with no planted
    alternation. Found by the §14.4 silence arm.
    """
    freqs = Counter(tokens)
    types = list(freqs)
    rules, thresholds = {}, {}
    for edge in ("prefix", "suffix"):
        # the SAME affix inventory is used for real and null, so every rule has an
        # exact matched null
        affs = affixes(types, edge)
        real = score_rules(types, freqs, edge, affs)
        null_runs, maxes = [], []
        for rep in range(n_null):
            shuf = type_shuffle(tokens, seed=SEED + 1000 * (rep + 1))
            sf = Counter(shuf)
            nr = score_rules(list(sf), sf, edge, affs)
            null_runs.append(nr)
            maxes.append(max((v["attested"] for v in nr.values()), default=0.0))
        thr = float(np.percentile(maxes, 95)) if maxes else 0.0
        for k, v in real.items():
            vals = [r[k]["attested"] for r in null_runs if k in r]
            base = float(np.mean(vals)) if vals else 0.0
            v["null_shuffle"] = round(base, 4)
            v["null_shuffle_sd"] = round(float(np.std(vals)), 4) if vals else None
            v["lift"] = round(v["attested"] - base, 4)
            v["edge"] = edge
        thresholds[edge] = round(thr, 4)
        rules[edge] = {"rules": real, "n_rules_screened": len(real),
                       "null_max_replicates": [round(m, 4) for m in maxes]}
    # opposite-edge placebo
    for edge in ("prefix", "suffix"):
        other = "suffix" if edge == "prefix" else "prefix"
        oaffs = affixes(types, other)
        for (e, a, b), v in rules[edge]["rules"].items():
            if a in oaffs and b in oaffs:
                pl = score_rules(types, freqs, other, [a, b]).get((other, a, b))
                v["edge_placebo"] = pl["attested"] if pl else None
            else:
                v["edge_placebo"] = None
    flat = []
    for edge in ("prefix", "suffix"):
        for (e, a, b), v in rules[edge]["rules"].items():
            flat.append({"edge": e, "from": a, "to": b, **v,
                         "passes_familywise": bool(v["attested"] > thresholds[edge])})
    flat.sort(key=lambda d: -d["lift"])
    return {"label": label, "n_types": len(types), "n_tokens": len(tokens),
            "familywise_threshold": thresholds,
            "n_null_replicates": n_null,
            "n_rules_screened": sum(rules[e]["n_rules_screened"] for e in rules),
            "top_rules": flat[:25], "all_rules": flat}


# ------------------------------------------------------------------ gate

def build_sims(tokens, rng):
    """Simulations built from the TYPE-SHUFFLED Voynich lexicon, so word lengths and
    character frequencies are realistic while form structure is destroyed. An
    earlier version used uniform random strings, whose shuffle is another uniform
    random string (making the null vacuous) and whose affix frequencies are flat
    (so a planted rule on a rare affix was never screened).

    sim_alt: that lexicon plus PLANTED partner forms under one edge rule.
    sim_noalt: the same lexicon with none."""
    freqs = Counter(tokens)
    types = list(freqs)
    r = random.Random(SEED)
    base, weights, seen = [], [], set()
    for w in types:
        ch = list(w)
        r.shuffle(ch)
        v = "".join(ch)
        if v in seen:
            continue
        seen.add(v)
        base.append(v)
        weights.append(freqs[w])

    def emit(lex, wts, n):
        p = np.array(wts, float)
        p /= p.sum()
        idx = rng.choice(len(lex), size=n, p=p)
        return [lex[i] for i in idx]

    noalt = emit(base, weights, len(tokens))
    # plant on a FREQUENT final character so the rule is inside the screened affix
    # inventory (top-K by frequency); planting on a rare affix makes the gate
    # untestable rather than failed
    fin = Counter(w[-1] for w in base).most_common(1)[0][0]
    lex2, w2 = list(base), list(weights)
    for w, wt in zip(base, weights):
        if w.endswith(fin) and len(w) > 2 and r.random() < 0.5:
            partner = w[:-1] + "d" + fin
            if partner not in seen:
                seen.add(partner)
                lex2.append(partner)
                w2.append(max(1, wt // 2))
    alt = emit(lex2, w2, len(tokens))
    return alt, noalt, {"planted_rule": f"suffix {fin} -> d{fin}",
                        "planted_partners": len(lex2) - len(base)}


def main():
    rng = np.random.default_rng(SEED)
    zl = load_dev_clean_text()
    out = {"protocol": "HYPOTHESES.md SS14; dev only; vault sealed"}

    sim_alt, sim_noalt, planted = build_sims(zl, rng)
    out["planted"] = planted
    ga = analyse(sim_alt, "sim_alt")
    gn = analyse(sim_noalt, "sim_noalt")
    want = planted["planted_rule"].replace("suffix ", "")
    src, dst = want.split(" -> ")
    top3 = [(d["from"], d["to"]) for d in ga["top_rules"][:3]]
    recovered = any(f == src and t == dst for f, t in top3)

    # §14.6 REGISTERED CRITERION (fixed in advance of this run, unaltered):
    #   silence passes if crossings <= 1% of rules screened, AND any Voynich rule
    #   reported must exceed the null maximum by MORE than the largest exceedance
    #   observed on the silence corpus.
    def exceedances(res):
        out_ = []
        for d in res["all_rules"]:
            thr = res["familywise_threshold"][d["edge"]]
            if d["attested"] > thr:
                out_.append(d["attested"] - thr)
        return out_
    sil_exc = exceedances(gn)
    n_screened = len(gn["all_rules"])
    crossing_rate = len(sil_exc) / n_screened if n_screened else 0.0
    max_sil_exc = max(sil_exc) if sil_exc else 0.0
    silent = bool(crossing_rate <= 0.01)
    passed = bool(recovered and silent)
    out["validation_gate"] = {
        "criterion": "SS14.6 as registered: crossings <= 1% of rules screened; "
                     "reported rules must exceed the null max by more than the "
                     "largest silence-corpus exceedance",
        "planted_rule": planted["planted_rule"],
        "sim_alt_top3": [f"{f}->{t}" for f, t in top3],
        "planted_rule_in_top3": recovered,
        "sim_noalt_rules_screened": n_screened,
        "sim_noalt_crossings": len(sil_exc),
        "sim_noalt_crossing_rate": round(crossing_rate, 5),
        "sim_noalt_max_exceedance": round(max_sil_exc, 5),
        "silence_arm_passes": silent,
        "PASSES_VALIDATION": passed,
    }
    print(f"GATE (SS14.6 as registered): planted {planted['planted_rule']} "
          f"({planted['planted_partners']} partner forms)")
    print(f"  recovery: top3 {[f'{f}->{t}' for f, t in top3]} -> {recovered}")
    print(f"  silence:  {len(sil_exc)}/{n_screened} crossings = "
          f"{crossing_rate:.3%} (criterion <= 1.000%) -> {silent}")
    print(f"  reporting margin: rules must exceed null max by > "
          f"{max_sil_exc:.5f}")
    print(f"  -> {'PASS' if passed else 'FAIL'}")

    if not passed:
        out["voynich"] = ("NOT COMPUTED — the discovery procedure failed its §14.4 "
                          "gate, so no Voynich result is reported.")
        with open(ROOT / "results" / "phase9_alternations.json", "w") as fh:
            json.dump(out, fh, indent=1)
        print("\\nGate FAILED — Voynich alternations deliberately not reported.")
        return

    v = analyse(zl, "voynich_dev")
    # §14.7: the shuffle null alone is too weak; require survival against all nulls
    multi, survivors = analyse_multi_null(zl, "voynich_dev")
    out["multi_null"] = multi
    for d in v["all_rules"]:
        d["survives_all_nulls"] = bool((d["edge"], d["from"], d["to"]) in survivors)
    margin = out["validation_gate"]["sim_noalt_max_exceedance"]
    for d in v["all_rules"]:
        thr = v["familywise_threshold"][d["edge"]]
        d["exceedance"] = round(d["attested"] - thr, 5)
        d["reportable"] = bool(d["exceedance"] > margin)
    v["reporting_margin"] = margin
    v["n_reportable"] = sum(1 for d in v["all_rules"] if d["reportable"])
    out["voynich"] = v
    print(f"\nVOYNICH: {v['n_types']} types, {v['n_rules_screened']} rules screened, "
          f"familywise thresholds {v['familywise_threshold']}")
    print("top productive alternations (attested share | shuffle null | lift | support):")
    for d in sorted(v["all_rules"], key=lambda x: -x["exceedance"])[:14]:
        flag = "*" if d.get("survives_all_nulls") else " "
        pl = f" placebo {d['edge_placebo']}" if d.get("edge_placebo") is not None else ""
        print(f" {flag} {d['edge'][:3]} {d['from']:>3s} -> {d['to']:<3s} "
              f"{d['attested']:.3f} | {d['null_shuffle']:.3f} | "
              f"{d['lift']:+.3f} | n={d['support']}{pl}")


    # §3.6 replication on IT
    from corpus import load_dev_clean_text as ldc
    it = ldc(ROOT / "parsed_it", "eva")
    vi = analyse(it, "IT_dev")
    out["IT_replication"] = {"n_types": vi["n_types"],
                             "top_rules": vi["top_rules"][:14]}
    zl_top = {(d["edge"], d["from"], d["to"]) for d in v["top_rules"][:14]}
    it_top = {(d["edge"], d["from"], d["to"]) for d in vi["top_rules"][:14]}
    out["IT_replication"]["overlap_with_ZL_top14"] = len(zl_top & it_top)
    print("\nnull-strength ladder (rules passing each null's max-T threshold):")
    for k in ("shuffle", "slot_grammar", "bigram", "swap"):
        print(f"  {k:14s} {multi[k]['n_passing']:4d} / {len(v['all_rules'])}")
    print(f"  SURVIVE ALL FOUR: {multi['_survive_all_nulls']} — the headline number "
          f"(* marks them above)")
    print(f"IT replication: {len(zl_top & it_top)}/14 of ZL's top rules also in "
          f"IT's top 14")

    with open(ROOT / "results" / "phase9_alternations.json", "w") as fh:
        json.dump(out, fh, indent=1)
    print("\\nwritten results/phase9_alternations.json")


if __name__ == "__main__":
    main()
