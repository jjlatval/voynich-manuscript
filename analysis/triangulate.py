#!/usr/bin/env python3
"""
triangulate.py — Phase 1: run the invariant battery's alphabet-sensitive statistics
on all three transliterations (ZL basic-EVA, IT Takahashi basic-EVA, GC Claston v101)
and report which conclusions are transliteration-robust.

Per HYPOTHESES.md §3.6/§7.5: ZL is primary, IT confirmatory, GC sensitivity-only
(v101 composes glyph groups ZL decomposes, e.g. v101 'm' = EVA 'iin', so character-
level statistics are EXPECTED to shift — the size and direction of that shift is the
Phase 3 signal). Dev scope everywhere (vault folios excluded by folio ID; folios
absent from a transliteration are reported, not silently ignored).

Word-cleanliness is alphabet-aware: EVA clean = flags-free + ^[a-z]+$; v101 clean =
flags-free (its alphabet legitimately uses digits/uppercase/symbols).

Run: .venv/bin/python analysis/triangulate.py   -> results/triangulation.json + stdout
"""

import csv
import json
import math
import re
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
EVA_WORD = re.compile(r"^[a-z]+$")
V101_WORD = re.compile(r"^[!-~]+$")  # any printable ASCII; flags carry ?/@/[ issues

CORPORA = {
    "ZL": {"dir": ROOT, "alphabet": "eva"},
    "IT": {"dir": ROOT / "parsed_it", "alphabet": "eva"},
    "GC": {"dir": ROOT / "parsed_gc", "alphabet": "v101"},
}


def entropy_bits(c):
    t = sum(c.values())
    return -sum(v / t * math.log2(v / t) for v in c.values())


def load(cdir):
    words = list(csv.DictReader(open(cdir / "words.tsv"), delimiter="\t"))
    lines = list(csv.DictReader(open(cdir / "lines.tsv"), delimiter="\t"))
    for w in words:
        w["register"] = w["locus_type"][1] if len(w["locus_type"]) > 1 else "?"
    for l in lines:
        l["register"] = l["locus_type"][1] if len(l["locus_type"]) > 1 else "?"
    return words, lines


def stats_for(words, lines, alphabet):
    word_re = EVA_WORD if alphabet == "eva" else V101_WORD
    clean = lambda w: w["flags"] == "" and bool(word_re.match(w["word"]))
    tc = [w for w in words if w["register"] == "P" and clean(w)]

    R = {"tokens_all": len(words), "types_all": len({w["word"] for w in words}),
         "tokens_text_clean": len(tc), "types_text_clean": len({w["word"] for w in tc})}

    # entropies, within-word (our convention: conditional on bigram-prefix marginal)
    uni, bi = Counter(), Counter()
    for w in tc:
        s = w["word"]
        uni.update(s)
        bi.update(zip(s, s[1:]))
    pref = Counter()
    for (a, _), c in bi.items():
        pref[a] += c
    R["h1_within_word"] = round(entropy_bits(uni), 4)
    R["h2_within_word"] = round(entropy_bits(bi) - entropy_bits(pref), 4)
    R["alphabet_size"] = len(uni)

    # Zandbergen convention (all registers, all words, strip ?/@nnn;)
    uz, bz = Counter(), Counter()
    for w in words:
        s = re.sub(r"@\d+;", "", w["word"]).replace("?", "")
        uz.update(s)
        bz.update(zip(s, s[1:]))
    R["zandbergen_h1"] = round(entropy_bits(uz), 4)
    R["zandbergen_conditional"] = round(entropy_bits(bz) - entropy_bits(uz), 4)

    # word length (clean text tokens)
    lens = [len(w["word"]) for w in tc]
    R["word_len_mean"] = round(float(np.mean(lens)), 3)
    R["word_len_mode"] = Counter(lens).most_common(1)[0][0]

    # Zipf slope r1-1000
    f = np.array(sorted(Counter(w["word"] for w in tc).values(), reverse=True), float)
    hi = min(1000, len(f))
    slope = np.polyfit(np.log10(np.arange(1, hi + 1)), np.log10(f[:hi]), 1)[0]
    R["zipf_slope_r1_1000"] = round(float(slope), 4)

    # line effects (clean text, line_len >= 3)
    pos = {"initial": [], "medial": [], "final": []}
    for w in tc:
        if int(w["line_len"]) < 3:
            continue
        k = ("initial" if w["line_initial"] == "1"
             else "final" if w["line_final"] == "1" else "medial")
        pos[k].append(w["word"])
    R["line_mean_len"] = {k: round(float(np.mean([len(x) for x in v])), 3)
                          for k, v in pos.items()}

    # paragraph-initial gallows (EVA only — v101 has its own glyph names)
    if alphabet == "eva":
        para = [l["text"].split()[0] for l in lines
                if l["register"] == "P" and l["para_start"] == "1" and l["text"]]
        gall = sum(1 for w in para if w[0] in "tkpf"
                   or w.startswith(("cth", "ckh", "cph", "cfh")))
        R["para_gallows_rate"] = round(gall / len(para), 4) if para else None

    # Currier A/B lexical JSD, equalized by stride-subsampling
    def jsd_eq(t1, t2):
        m = min(len(t1), len(t2))
        if m == 0:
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
    A = [w["word"] for w in tc if w["language"] == "A"]
    B = [w["word"] for w in tc if w["language"] == "B"]
    R["jsd_eq_A_vs_B"] = jsd_eq(A, B)
    R["jsd_eq_selfsplit_A"] = jsd_eq(A[0::2], A[1::2])

    # per-scribe h2 (within-word, conditional on prefix marginal)
    R["scribe_h2"] = {}
    for h in "12345":
        hw = [w["word"] for w in tc if w["hand"] == h]
        if len(hw) < 300:
            R["scribe_h2"][h] = None
            continue
        u2, b2 = Counter(), Counter()
        for s in hw:
            u2.update(s)
            b2.update(zip(s, s[1:]))
        p2 = Counter()
        for (a, _), c in b2.items():
            p2[a] += c
        R["scribe_h2"][h] = round(entropy_bits(b2) - entropy_bits(p2), 4)
    return R


def main():
    dev = {r["folio"] for r in csv.DictReader(open(ROOT / "dev_folios.tsv"), delimiter="\t")}
    all_folios = {}
    out = {}
    for name, cfg in CORPORA.items():
        words, lines = load(cfg["dir"])
        folios = {w["folio"] for w in words}
        all_folios[name] = folios
        dw = [w for w in words if w["folio"] in dev]
        dl = [l for l in lines if l["folio"] in dev]
        out[name] = stats_for(dw, dl, cfg["alphabet"])
        out[name]["folios_present"] = len(folios)

    zl = all_folios["ZL"]
    out["_alignment"] = {
        f"missing_vs_ZL_{n}": sorted(zl - all_folios[n]) for n in ("IT", "GC")
    } | {
        f"extra_vs_ZL_{n}": sorted(all_folios[n] - zl) for n in ("IT", "GC")
    }

    # per-folio token-count agreement ZL vs IT (both EVA, same word-break rules)
    zw, _ = load(CORPORA["ZL"]["dir"])
    iw, _ = load(CORPORA["IT"]["dir"])
    zc, ic = Counter(w["folio"] for w in zw), Counter(w["folio"] for w in iw)
    shared = sorted((zl & all_folios["IT"]))
    diffs = sorted(shared, key=lambda f: -abs(zc[f] - ic[f]))
    r = np.corrcoef([zc[f] for f in shared], [ic[f] for f in shared])[0, 1]
    out["_alignment"]["ZL_IT_folio_token_corr"] = round(float(r), 4)
    out["_alignment"]["largest_folio_diffs"] = [
        {"folio": f, "ZL": zc[f], "IT": ic[f]} for f in diffs[:5]]

    (ROOT / "results").mkdir(exist_ok=True)
    with open(ROOT / "results" / "triangulation.json", "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
