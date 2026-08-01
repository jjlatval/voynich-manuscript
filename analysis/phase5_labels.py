#!/usr/bin/env python3
"""
phase5_labels.py — Phase 5: label registers and the zodiac ordinal crib
(HYPOTHESES.md §10, registered before any statistic here was computed).

Dev scope only; the zodiac sheet f71 is vaulted and excluded automatically.

Tests:
  §10.2  T1 same-position similarity, T2 local sequential dependence,
         T3 inventory reuse, T4 positional character MI — all vs within-page
         permutation nulls (10,000 draws), Bonferroni alpha 0.0125.
  §10.3  label register battery per IVTFF subtype
  §10.4  label-text association (own-page overlap rank vs same-section pages)
  §10.5  cross-register lexicon overlap vs length-matched resampling null

Run: .venv/bin/python analysis/phase5_labels.py -> results/phase5_labels.json
"""

import csv
import json
import math
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
EVA = re.compile(r"^[a-z]+$")
N_PERM = 10_000
SUBTYPE_MEANING = {
    "z": "zodiac element", "0": "no clear drawing element",
    "f": "herb fragment (pharma)", "s": "star", "n": "nymph (biological)",
    "t": "tube/tub (biological)", "c": "container (pharma)",
    "a": "astronomical/cosmological element", "p": "large plant (herbal)",
    "x": "extraneous/marginal",
}
# Zodiac ring order (standard assignment; f71r/f71v vaulted and absent from dev)
ZODIAC_ORDER = ["f70v2", "f70v1", "f71r", "f71v", "f72r1", "f72r2", "f72r3",
                "f72v3", "f72v2", "f72v1", "f73r", "f73v"]


def load():
    dev = {r["folio"] for r in csv.DictReader(open(ROOT / "dev_folios.tsv"), delimiter="\t")}
    lines = [l for l in csv.DictReader(open(ROOT / "lines.tsv"), delimiter="\t")
             if l["folio"] in dev]
    for l in lines:
        lt = l["locus_type"]
        l["register"] = lt[1] if len(lt) > 1 else "?"
        l["subtype"] = lt[2] if len(lt) > 2 else "0"
    return lines


def clean_words(text):
    return [w for w in text.split() if EVA.match(w)]


def sim(a, b):
    """Normalized edit similarity in [0,1] between two strings."""
    if not a or not b:
        return 0.0
    m, n = len(a), len(b)
    prev = list(range(n + 1))
    for i in range(1, m + 1):
        cur = [i] + [0] * n
        for j in range(1, n + 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1,
                         prev[j - 1] + (a[i - 1] != b[j - 1]))
        prev = cur
    return 1.0 - prev[n] / max(m, n)


def mi_bits(pairs):
    """Mutual information (bits) between two discrete variables from pairs."""
    n = len(pairs)
    if not n:
        return 0.0
    jt, mx, my = Counter(pairs), Counter(x for x, _ in pairs), Counter(y for _, y in pairs)
    return sum(c / n * math.log2((c / n) / (mx[x] / n * my[y] / n))
               for (x, y), c in jt.items())


# ------------------------------------------------------------------ §10.2

def zodiac_tests(lines):
    """T1-T4 with within-page permutation nulls."""
    pages = defaultdict(list)
    for l in lines:
        if l["register"] == "L" and l["subtype"] == "z":
            ws = clean_words(l["text"])
            if ws:
                pages[l["folio"]].append("".join(ws))  # label as one string
    order = [f for f in ZODIAC_ORDER if f in pages]
    labels = {f: pages[f] for f in order}
    rng = random.Random(408)

    def t1(lab):
        """Mean same-position similarity across all page pairs."""
        vals = []
        for i, f in enumerate(order):
            for g in order[i + 1:]:
                a, b = lab[f], lab[g]
                k = min(len(a), len(b))
                vals += [sim(a[p], b[p]) for p in range(k)]
        return float(np.mean(vals)) if vals else 0.0

    def t2(lab):
        """Mean adjacent-label similarity within pages."""
        vals = []
        for f in order:
            a = lab[f]
            vals += [sim(a[i], a[i + 1]) for i in range(len(a) - 1)]
        return float(np.mean(vals)) if vals else 0.0

    def t4(lab):
        """MI between ordinal position and (first char, last char, length)."""
        out = {}
        for name, fn in (("first_char", lambda w: w[0]), ("last_char", lambda w: w[-1]),
                         ("length", len)):
            pairs = [(i, fn(w)) for f in order for i, w in enumerate(lab[f])]
            out[name] = mi_bits(pairs)
        return out

    obs = {"T1_same_position_sim": t1(labels), "T2_adjacent_sim": t2(labels),
           "T4_position_MI": t4(labels)}

    null = {"T1": [], "T2": [], "T4_first_char": [], "T4_last_char": [], "T4_length": []}
    for _ in range(N_PERM):
        perm = {f: rng.sample(labels[f], len(labels[f])) for f in order}
        null["T1"].append(t1(perm))
        null["T2"].append(t2(perm))
        m = t4(perm)
        for k, v in m.items():
            null[f"T4_{k}"].append(v)

    def pval(observed, draws, two_sided=True):
        draws = np.array(draws)
        p_hi = (np.sum(draws >= observed) + 1) / (len(draws) + 1)
        p_lo = (np.sum(draws <= observed) + 1) / (len(draws) + 1)
        return float(min(1.0, 2 * min(p_hi, p_lo))) if two_sided else float(p_hi)

    res = {
        "n_pages": len(order), "pages": order,
        "n_labels": sum(len(labels[f]) for f in order),
        "T1_same_position_sim": {"observed": round(obs["T1_same_position_sim"], 4),
                                 "null_mean": round(float(np.mean(null["T1"])), 4),
                                 "null_sd": round(float(np.std(null["T1"])), 4),
                                 "p_two_sided": pval(obs["T1_same_position_sim"], null["T1"])},
        "T2_adjacent_sim": {"observed": round(obs["T2_adjacent_sim"], 4),
                            "null_mean": round(float(np.mean(null["T2"])), 4),
                            "null_sd": round(float(np.std(null["T2"])), 4),
                            "p_two_sided": pval(obs["T2_adjacent_sim"], null["T2"])},
    }
    for k, v in obs["T4_position_MI"].items():
        d = null[f"T4_{k}"]
        res[f"T4_MI_{k}"] = {"observed_bits": round(v, 4),
                             "null_mean": round(float(np.mean(d)), 4),
                             "null_sd": round(float(np.std(d)), 4),
                             "p_two_sided": pval(v, d)}

    # T3 inventory reuse: pooled TTR + types on >=3 pages, vs page-independent draws
    pooled = [w for f in order for w in labels[f]]
    obs_ttr = len(set(pooled)) / len(pooled)
    page_of = defaultdict(set)
    for f in order:
        for w in labels[f]:
            page_of[w].add(f)
    obs_reuse = sum(1 for w, ps in page_of.items() if len(ps) >= 3)
    null_ttr, null_reuse = [], []
    sizes = [len(labels[f]) for f in order]
    for _ in range(N_PERM):
        draw = rng.choices(pooled, k=len(pooled))
        null_ttr.append(len(set(draw)) / len(draw))
        po = defaultdict(set)
        i = 0
        for pi, n in enumerate(sizes):
            for w in draw[i:i + n]:
                po[w].add(pi)
            i += n
        null_reuse.append(sum(1 for w, ps in po.items() if len(ps) >= 3))
    # Sharper supplementary null (added after inspection, declared as such): permute
    # the OBSERVED multiset across page slots, holding the type-frequency profile
    # fixed, and ask only whether repeated types cluster within pages. The registered
    # with-replacement null cannot answer that (it manufactures repeats).
    null_reuse_perm = []
    for _ in range(N_PERM):
        draw = pooled[:]
        rng.shuffle(draw)
        po = defaultdict(set)
        i = 0
        for pi, n in enumerate(sizes):
            for w in draw[i:i + n]:
                po[w].add(pi)
            i += n
        null_reuse_perm.append(sum(1 for w, ps in po.items() if len(ps) >= 3))
    freqs = Counter(pooled)
    res["T3_inventory_reuse"] = {
        "observed_pooled_ttr": round(obs_ttr, 4),
        "null_ttr_mean_iid": round(float(np.mean(null_ttr)), 4),
        "p_ttr_two_sided_iid": pval(obs_ttr, null_ttr),
        "observed_types_on_3plus_pages": obs_reuse,
        "null_types_on_3plus_mean_iid": round(float(np.mean(null_reuse)), 2),
        "p_reuse_two_sided_iid": pval(obs_reuse, null_reuse),
        "null_types_on_3plus_mean_multiset_perm": round(float(np.mean(null_reuse_perm)), 2),
        "p_reuse_two_sided_multiset_perm": pval(obs_reuse, null_reuse_perm),
        "n_label_types": len(set(pooled)), "n_label_tokens": len(pooled),
        "max_type_frequency": max(freqs.values()),
        "types_occurring_once": sum(1 for _, c in freqs.items() if c == 1),
        "note": "iid null resamples WITH replacement so its TTR comparison largely "
                "reflects resampling collisions; the multiset permutation null is the "
                "sharper test of cross-page reuse.",
    }
    res["_alpha_bonferroni"] = 0.0125
    return res


# ------------------------------------------------------------------ §10.3

def entropy(c):
    t = sum(c.values())
    return -sum(v / t * math.log2(v / t) for v in c.values()) if t else 0.0


def h2_within(words):
    uni, bi = Counter(), Counter()
    for w in words:
        uni.update(w)
        bi.update(zip(w, w[1:]))
    pref = Counter()
    for (a, _), c in bi.items():
        pref[a] += c
    return entropy(bi) - entropy(pref) if bi else None


def jsd_eq(t1, t2, rng):
    m = min(len(t1), len(t2))
    if m < 20:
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


def register_battery(lines):
    text = [w for l in lines if l["register"] == "P" for w in clean_words(l["text"])]
    by_sub = defaultdict(list)
    for l in lines:
        if l["register"] == "L":
            by_sub[l["subtype"]] += clean_words(l["text"])
    rng = random.Random(408)
    out = {"running_text": {"tokens": len(text), "types": len(set(text)),
                            "mean_len": round(float(np.mean([len(w) for w in text])), 3),
                            "h2_within_word": round(h2_within(text), 4),
                            "first_char_top": Counter(w[0] for w in text).most_common(5)}}
    subs = {s: v for s, v in by_sub.items() if len(v) >= 25}
    for s, ws in sorted(subs.items(), key=lambda kv: -len(kv[1])):
        h2 = h2_within(ws)
        out[f"L{s}"] = {
            "meaning": SUBTYPE_MEANING.get(s, "?"),
            "tokens": len(ws), "types": len(set(ws)),
            "ttr": round(len(set(ws)) / len(ws), 4),
            "mean_len": round(float(np.mean([len(w) for w in ws])), 3),
            "h2_within_word": round(h2, 4) if h2 else None,
            "hapax_rate": round(sum(1 for w, c in Counter(ws).items() if c == 1) / len(set(ws)), 4),
            "first_char_top": Counter(w[0] for w in ws).most_common(5),
            "o_initial_rate": round(sum(1 for w in ws if w[0] == "o") / len(ws), 4),
            "jsd_eq_vs_running_text": jsd_eq(ws, text, rng),
        }
    keys = sorted(subs, key=lambda s: -len(subs[s]))
    out["_subtype_jsd_matrix"] = {f"L{a}|L{b}": jsd_eq(subs[a], subs[b], rng)
                                  for i, a in enumerate(keys) for b in keys[i + 1:]}
    # Size-equalized JSD saturates at small n: two disjoint samples of the SAME
    # register already score high. Report the within-running-text baseline at each
    # subtype's size so the numbers are interpretable (added after review).
    base = {}
    for s_, ws in subs.items():
        n = len(ws)
        vals = []
        for _ in range(200):
            idx = rng.sample(range(len(text)), min(2 * n, len(text)))
            a = [text[i] for i in idx[:n]]
            b = [text[i] for i in idx[n:2 * n]]
            v = jsd_eq(a, b, rng)
            if v is not None:
                vals.append(v)
        base[f"L{s_}"] = round(float(np.mean(vals)), 4) if vals else None
    out["_same_size_within_text_jsd_baseline"] = base
    for s_ in subs:
        k = f"L{s_}"
        if out[k]["jsd_eq_vs_running_text"] is not None and base.get(k) is not None:
            out[k]["jsd_excess_over_same_size_baseline"] = round(
                out[k]["jsd_eq_vs_running_text"] - base[k], 4)
    out["_running_text_o_initial_rate"] = round(
        sum(1 for w in text if w[0] == "o") / len(text), 4)
    # Zodiac pages carry no P-register text; their running text is the circular
    # register, which is itself o-enriched — the fair baseline for Lz (per review).
    circ = [w for l in lines if l["register"] == "C" for w in clean_words(l["text"])]
    if circ:
        out["_circular_register_o_initial_rate"] = round(
            sum(1 for w in circ if w[0] == "o") / len(circ), 4)
        out["_circular_register_tokens"] = len(circ)
    return out


# ------------------------------------------------------------------ §10.4

def label_text_association(lines):
    """Registered null (SS10.4): permute label-set-to-page assignment WITHIN section.
    Corrected after review: the first pass used iid uniform ranks, which ignores the
    shared peer structure. Running text now includes the circular register (Cc/Ri/Ro)
    so zodiac and cosmological pages are covered, not silently dropped."""
    by_page = defaultdict(lambda: {"lab": [], "txt": [], "sec": None})
    for l in lines:
        p_ = by_page[l["folio"]]
        p_["sec"] = p_["sec"] or l["illustration"]
        if l["register"] == "L":
            p_["lab"] += clean_words(l["text"])
        elif l["register"] in ("P", "C", "R"):
            p_["txt"] += clean_words(l["text"])
    pages = {f: d for f, d in by_page.items() if len(d["lab"]) >= 5 and len(d["txt"]) >= 20}
    by_sec = defaultdict(list)
    for f, d in pages.items():
        by_sec[d["sec"]].append(f)
    sections = {s_: fs for s_, fs in by_sec.items() if len(fs) >= 4}

    def overlap(lab, txt):
        ts = set(txt)
        return sum(1 for w in lab if w in ts) / len(lab)

    def mean_rank(assignment):
        """assignment: folio -> label list (may be permuted within section)."""
        rs = []
        for s_, fs in sections.items():
            for f in fs:
                lab = assignment[f]
                own = overlap(lab, by_page[f]["txt"])
                others = [overlap(lab, by_page[g]["txt"]) for g in fs if g != f]
                r = (sum(1 for o in others if o < own)
                     + 0.5 * sum(1 for o in others if o == own)) / len(others)
                rs.append(r)
        return float(np.mean(rs)), rs

    base = {f: pages[f]["lab"] for s_, fs in sections.items() for f in fs}
    obs, per = mean_rank(base)
    rng = random.Random(408)
    null = []
    for _ in range(N_PERM):
        perm = dict(base)
        for s_, fs in sections.items():
            labs = [base[f] for f in fs]
            rng.shuffle(labs)
            perm.update(dict(zip(fs, labs)))
        null.append(mean_rank(perm)[0])
    null = np.array(null)
    p_one = float((np.sum(null >= obs) + 1) / (len(null) + 1))
    detail = []
    for s_, fs in sections.items():
        for f in fs:
            lab = base[f]
            own = overlap(lab, by_page[f]["txt"])
            others = [overlap(lab, by_page[g]["txt"]) for g in fs if g != f]
            detail.append({"folio": f, "section": s_, "n_labels": len(lab),
                           "n_text_tokens": len(by_page[f]["txt"]),
                           "own_overlap": round(own, 4),
                           "mean_other_overlap": round(float(np.mean(others)), 4)})
    return {
        "n_pages": len(per), "sections": {s_: len(fs) for s_, fs in sections.items()},
        "mean_percentile": round(obs, 4),
        "null_mean": round(float(null.mean()), 4),
        "null_sd": round(float(null.std()), 4),
        "p_one_sided_permutation": round(p_one, 4),
        "min_detectable_effect_alpha05": round(float(null.mean() + 1.645 * null.std()), 4),
        "interpretation": "1.0 = a page's labels always overlap its own text most; "
                          "null permutes label sets across pages within section",
        "registers_as_text": "P, C (circular), R (radial) — zodiac/cosmo now covered",
        "per_page": detail,
    }


# ------------------------------------------------------------------ §10.5

def cross_register_lexicon(lines):
    text = [w for l in lines if l["register"] == "P" for w in clean_words(l["text"])]
    tset, tcount = set(text), Counter(text)
    by_len = defaultdict(list)
    for w in text:
        by_len[len(w)].append(w)
    by_sub = defaultdict(list)
    for l in lines:
        if l["register"] == "L":
            by_sub[l["subtype"]] += clean_words(l["text"])
    rng = random.Random(408)
    # Held-out coverage baseline (replaces a degenerate null that was 1.0 by
    # construction): split running text in half by stride; ask what share of
    # length-matched tokens drawn from half A also occur in half B. That is the
    # coverage a same-register sample achieves given lexicon size and frequency.
    # Labels are scored against ALL running text, so this baseline favours labels.
    halfA, halfB = text[0::2], text[1::2]
    setB = set(halfB)
    lenA = defaultdict(list)
    for w in halfA:
        lenA[len(w)].append(w)
    out = {}
    for s, ws in sorted(by_sub.items(), key=lambda kv: -len(kv[1])):
        if len(ws) < 25:
            continue
        obs = sum(1 for w in ws if w in tset) / len(ws)
        null = []
        for _ in range(1000):
            draw = [rng.choice(lenA[len(w)]) for w in ws if lenA[len(w)]]
            null.append(sum(1 for w in draw if w in setB) / len(draw))
        nm = float(np.mean(null))
        lo, hi = float(np.percentile(null, 2.5)), float(np.percentile(null, 97.5))
        out[f"L{s}"] = {
            "meaning": SUBTYPE_MEANING.get(s, "?"), "tokens": len(ws),
            "share_in_running_text": round(obs, 4),
            "heldout_coverage_baseline": round(nm, 4),
            "baseline_ci95": [round(lo, 4), round(hi, 4)],
            "below_baseline": bool(obs < lo),
        }
    out["_running_text_types"] = len(tset)
    return out


def main():
    lines = load()
    results = {
        "protocol": "HYPOTHESES.md SS10; dev scope only; vault sealed (0/8)",
        "zodiac_ordinal_crib": zodiac_tests(lines),
        "label_register_battery": register_battery(lines),
        "label_text_association": label_text_association(lines),
        "cross_register_lexicon": cross_register_lexicon(lines),
    }
    (ROOT / "results").mkdir(exist_ok=True)
    with open(ROOT / "results" / "phase5_labels.json", "w") as fh:
        json.dump(results, fh, indent=1)
    z = results["zodiac_ordinal_crib"]
    print(f"ZODIAC ({z['n_pages']} dev pages, {z['n_labels']} labels), alpha=0.0125:")
    for k in ("T1_same_position_sim", "T2_adjacent_sim", "T4_MI_first_char",
              "T4_MI_last_char", "T4_MI_length"):
        d = z[k]
        val = d.get("observed", d.get("observed_bits"))
        print(f"  {k:22s} obs {val} null {d['null_mean']}±{d['null_sd']} p={d['p_two_sided']}")
    t3 = z["T3_inventory_reuse"]
    print(f"  T3 pooled TTR {t3['observed_pooled_ttr']} ({t3['n_label_types']} types / "
          f"{t3['n_label_tokens']} tokens; {t3['types_occurring_once']} occur once, "
          f"max freq {t3['max_type_frequency']})")
    print(f"     types on 3+ pages: {t3['observed_types_on_3plus_pages']} vs iid null "
          f"{t3['null_types_on_3plus_mean_iid']} (p={t3['p_reuse_two_sided_iid']:.4f}), "
          f"multiset-perm null {t3['null_types_on_3plus_mean_multiset_perm']} "
          f"(p={t3['p_reuse_two_sided_multiset_perm']:.4f})")
    print(f"\nLABEL-TEXT ASSOC: {results['label_text_association'].get('mean_percentile')} "
          f"(null 0.5, p={results['label_text_association'].get('p_one_sided')})")
    b = results["label_register_battery"]
    print("\nREGISTER BATTERY (o-initial rate, running text "
          f"{b['_running_text_o_initial_rate']}):")
    for k, v in b.items():
        if k.startswith(("_", "running")):
            continue
        print(f"  {k} ({v['meaning'][:24]:24s}) n={v['tokens']:4d} ttr={v['ttr']} "
              f"len={v['mean_len']} h2={v['h2_within_word']} o-init={v['o_initial_rate']} "
              f"jsd_vs_text={v['jsd_eq_vs_running_text']}")
    print("\nCROSS-REGISTER LEXICON (share of label tokens present in running text):")
    for k, v in results["cross_register_lexicon"].items():
        if k.startswith("_"):
            continue
        print(f"  {k}: {v['share_in_running_text']} vs held-out baseline "
              f"{v['heldout_coverage_baseline']} {v['baseline_ci95']} "
              f"{'BELOW' if v['below_baseline'] else 'within/above'}")


if __name__ == "__main__":
    main()
