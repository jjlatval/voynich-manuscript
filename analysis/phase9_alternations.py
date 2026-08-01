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
    margin = out["validation_gate"]["sim_noalt_max_exceedance"]
    for d in v["all_rules"]:
        thr = v["familywise_threshold"][d["edge"]]
        d["exceedance"] = round(d["attested"] - thr, 5)
        d["reportable"] = bool(d["exceedance"] > margin)
    v["reporting_margin"] = margin
    v["n_reportable"] = sum(1 for d in v["all_rules"] if d["reportable"])
    out["voynich"] = v
    print(f"\\nVOYNICH: {v['n_types']} types, {v['n_rules_screened']} rules screened, "
          f"familywise thresholds {v['familywise_threshold']}")
    print("top productive alternations (attested share | shuffle null | lift | support):")
    for d in sorted(v["all_rules"], key=lambda x: -x["exceedance"])[:14]:
        flag = "*" if d.get("reportable") else " "
        pl = f" placebo {d['edge_placebo']}" if d.get("edge_placebo") is not None else ""
        print(f" {flag} {d['edge'][:3]} {d['from']:>3s} -> {d['to']:<3s} "
              f"{d['attested']:.3f} | {d['null_shuffle']:.3f} | "
              f"{d['lift']:+.3f} | n={d['support']}{pl}")
    n_pass = sum(1 for d in v["all_rules"] if d["passes_familywise"])
    print(f"\\n{n_pass} of {len(v['all_rules'])} rules pass the familywise threshold")

    # §3.6 replication on IT
    from corpus import load_dev_clean_text as ldc
    it = ldc(ROOT / "parsed_it", "eva")
    vi = analyse(it, "IT_dev")
    out["IT_replication"] = {"n_types": vi["n_types"],
                             "top_rules": vi["top_rules"][:14]}
    zl_top = {(d["edge"], d["from"], d["to"]) for d in v["top_rules"][:14]}
    it_top = {(d["edge"], d["from"], d["to"]) for d in vi["top_rules"][:14]}
    out["IT_replication"]["overlap_with_ZL_top14"] = len(zl_top & it_top)
    print(f"IT replication: {len(zl_top & it_top)}/14 of ZL's top rules also in "
          f"IT's top 14")

    with open(ROOT / "results" / "phase9_alternations.json", "w") as fh:
        json.dump(out, fh, indent=1)
    print("\\nwritten results/phase9_alternations.json")


if __name__ == "__main__":
    main()
