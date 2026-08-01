#!/usr/bin/env python3
"""
battery.py — Phase 2 invariant battery for the Voynich corpus (ZL3b, basic EVA).

Computes the known statistical fingerprint as a reproducible validator battery:
counts, Zipf, Heaps, character entropies (h0/h1/h2/h3, within-word and with-space),
word-length distribution + binomial fit, line-position effects, paragraph-initial
gallows, Currier A/B split, per-scribe statistics, section vocabulary divergence.

Runs on two scopes: 'full' (literature comparison) and 'dev' (excludes vault sheets;
source of frozen goldens). Registers are kept separate per HYPOTHESES.md §4.8:
'P' = running paragraph text, 'L' = labels, 'R'/'C' = radial/circular.

Entropy caveat (pre-registered): all character statistics are EVA-alphabet-dependent;
Phase 3 treats the alphabet as a latent variable.

Run: .venv/bin/python analysis/battery.py
Outputs: results/battery_full.json, results/battery_dev.json, results/goldens_dev.json
"""

import csv
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results"
GALLOWS = set("tkpf")
BENCHED = ("cth", "ckh", "cph", "cfh")
EVA_WORD = re.compile(r"^[a-z]+$")


# ---------------------------------------------------------------- data loading

def load():
    words = list(csv.DictReader(open(ROOT / "words.tsv"), delimiter="\t"))
    lines = list(csv.DictReader(open(ROOT / "lines.tsv"), delimiter="\t"))
    for w in words:
        w["register"] = w["locus_type"][1] if len(w["locus_type"]) > 1 else "?"
        w["clean"] = w["flags"] == "" and bool(EVA_WORD.match(w["word"]))
    for l in lines:
        l["register"] = l["locus_type"][1] if len(l["locus_type"]) > 1 else "?"
    dev = {r["folio"] for r in csv.DictReader(open(ROOT / "dev_folios.tsv"), delimiter="\t")}
    return words, lines, dev


def entropy_bits(counter):
    tot = sum(counter.values())
    return -sum(c / tot * math.log2(c / tot) for c in counter.values())


def cond_entropies(streams):
    """streams: iterable of symbol sequences (n-grams never cross a stream boundary).
    Returns h1, h2, h3 and alphabet size over the streams."""
    uni, bi, tri = Counter(), Counter(), Counter()
    for s in streams:
        uni.update(s)
        bi.update(zip(s, s[1:]))
        tri.update(zip(s, s[1:], s[2:]))
    h1 = entropy_bits(uni)
    # conditional entropies from n-gram tables: h_k = H(k-gram) - H(prefix marginal)
    bi_prefix = Counter()
    for (a, _), c in bi.items():
        bi_prefix[a] += c
    h2 = entropy_bits(bi) - entropy_bits(bi_prefix) if bi else None
    tri_prefix = Counter()
    for (a, b, _), c in tri.items():
        tri_prefix[(a, b)] += c
    h3 = entropy_bits(tri) - entropy_bits(tri_prefix) if tri else None
    return {"alphabet_size": len(uni), "h0": math.log2(len(uni)) if uni else None,
            "h1": round(h1, 4), "h2": round(h2, 4) if h2 else None,
            "h3": round(h3, 4) if h3 else None,
            "n_chars": sum(uni.values())}


def jsd(c1, c2):
    """Jensen-Shannon divergence (base 2) between two Counters."""
    t1, t2 = sum(c1.values()), sum(c2.values())
    if not t1 or not t2:
        return None
    keys = set(c1) | set(c2)
    d = 0.0
    for k in keys:
        p, q = c1.get(k, 0) / t1, c2.get(k, 0) / t2
        m = (p + q) / 2
        if p:
            d += 0.5 * p * math.log2(p / m)
        if q:
            d += 0.5 * q * math.log2(q / m)
    return round(d, 4)


def jsd_eq(tokens1, tokens2):
    """JSD after deterministic stride-subsampling both sides to equal size.
    Raw JSD is biased upward for small/unequal samples; this makes values comparable
    across pairs of different sizes (still sample-size-dependent in absolute terms)."""
    m = min(len(tokens1), len(tokens2))
    if m == 0:
        return None
    sub = lambda t: Counter(t[i * len(t) // m] for i in range(m))
    return jsd(sub(tokens1), sub(tokens2))


def zipf_slopes(freqs):
    f = np.array(sorted(freqs, reverse=True), dtype=float)
    ranks = np.arange(1, len(f) + 1, dtype=float)
    out = {}
    for name, hi in (("r1_100", 100), ("r1_1000", 1000), ("all_freq_ge2", None)):
        if hi is None:
            mask = f >= 2
            x, y = np.log10(ranks[mask]), np.log10(f[mask])
        else:
            hi = min(hi, len(f))
            x, y = np.log10(ranks[:hi]), np.log10(f[:hi])
        slope, intercept = np.polyfit(x, y, 1)
        r2 = 1 - np.sum((y - (slope * x + intercept)) ** 2) / np.sum((y - y.mean()) ** 2)
        out[name] = {"slope": round(float(slope), 4), "r2": round(float(r2), 4),
                     "n_points": int(len(x))}
    return out


def heaps(token_seq, step=500):
    seen, curve = set(), []
    for i, w in enumerate(token_seq, 1):
        seen.add(w)
        if i % step == 0 or i == len(token_seq):
            curve.append((i, len(seen)))
    pts = [(n, v) for n, v in curve if n >= 1000]
    x = np.log10([n for n, _ in pts])
    y = np.log10([v for _, v in pts])
    beta, logk = np.polyfit(x, y, 1)
    return {"beta": round(float(beta), 4), "k": round(float(10 ** logk), 2),
            "curve_every_2500": [c for c in curve if c[0] % 2500 == 0]}


def binom_fit(lengths):
    """Fit (length-1) ~ Binomial(n, p) by ML over n grid; p = MLE given n."""
    arr = np.array(lengths) - 1
    mean = arr.mean()
    best = None
    hist = Counter(arr.tolist())
    from scipy.stats import binom
    for n in range(max(2, int(arr.max())), 21):
        p = mean / n
        if not 0 < p < 1:
            continue
        ll = sum(c * binom.logpmf(k, n, p) for k, c in hist.items())
        if best is None or ll > best["loglik"]:
            best = {"n": n, "p": round(float(p), 4), "loglik": round(float(ll), 1)}
    tot = len(arr)
    emp = {k: c / tot for k, c in hist.items()}
    fit = {k: float(binom.pmf(k, best["n"], best["p"])) for k in hist}
    best["max_abs_pmf_err"] = round(max(abs(emp[k] - fit[k]) for k in hist), 4)
    return best


# ---------------------------------------------------------------- battery scope

def run_scope(words, lines, scope_name):
    R = {"scope": scope_name}
    text_clean = [w for w in words if w["register"] == "P" and w["clean"]]
    all_tokens = [w["word"] for w in words]
    R["counts"] = {
        "tokens_all": len(words),
        "types_all": len(set(all_tokens)),
        "tokens_clean": sum(1 for w in words if w["clean"]),
        "tokens_text_clean": len(text_clean),
        "types_text_clean": len({w["word"] for w in text_clean}),
        "tokens_by_register": dict(Counter(w["register"] for w in words)),
        "tokens_by_language": dict(Counter(w["language"] or "unassigned" for w in words)),
        "tokens_by_hand": dict(Counter(w["hand"] or "?" for w in words)),
        "tokens_by_section": dict(Counter(w["illustration"] for w in words)),
        "top20_words": Counter(all_tokens).most_common(20),
    }

    freqs_all = Counter(all_tokens)
    R["zipf"] = {"all_tokens": zipf_slopes(freqs_all.values()),
                 "text_clean": zipf_slopes(Counter(w["word"] for w in text_clean).values())}
    R["heaps"] = heaps([w["word"] for w in text_clean])

    # --- entropy: within-word (n-grams never cross word boundary)
    word_streams = [w["word"] for w in text_clean]
    R["entropy_within_word"] = cond_entropies(word_streams)
    # --- entropy: with space symbol, per line (n-grams never cross line boundary)
    line_ok = [l for l in lines if l["register"] == "P"]
    space_streams = []
    for l in line_ok:
        toks = l["text"].split()
        if toks and all(EVA_WORD.match(t) for t in toks):
            space_streams.append(" ".join(toks))
    R["entropy_with_space"] = cond_entropies(space_streams)
    R["entropy_with_space"]["n_lines"] = len(space_streams)
    # --- entropy: spaces removed, bigrams cross word boundaries within a line
    R["entropy_stream_nospace"] = cond_entropies([s.replace(" ", "") for s in space_streams])
    # --- entropy: Zandbergen convention (voynich.nu/extra/sol_ent.html), the
    # HYPOTHESES.md §7.10 replication: ALL registers, ALL words (flagged included,
    # with '?' and '@nnn;' characters stripped), pairs within words only, and
    # "conditional entropy" = H(pairs) - H(all unigrams) — NOT the bigram-prefix
    # marginal used by our h2. Reproduces his ZL-EVA 3.862 / 1.836 to ~0.007 bits
    # (residual = his older ZL file version).
    uni_z, bi_z = Counter(), Counter()
    for w in words:
        s = re.sub(r"@\d+;", "", w["word"]).replace("?", "")
        uni_z.update(s)
        bi_z.update(zip(s, s[1:]))
    R["entropy_zandbergen_convention"] = {
        "n_chars": sum(uni_z.values()),
        "h1": round(entropy_bits(uni_z), 4),
        "conditional": round(entropy_bits(bi_z) - entropy_bits(uni_z), 4),
        "published_target": {"n_chars": 188862, "h1": 3.862, "conditional": 1.836},
    }

    # --- word length
    lengths = [len(w["word"]) for w in text_clean]
    lc = Counter(lengths)
    R["word_length"] = {
        "mean": round(float(np.mean(lengths)), 4),
        "sd": round(float(np.std(lengths)), 4),
        "mode": lc.most_common(1)[0][0],
        "histogram": {str(k): lc[k] for k in sorted(lc)},
        "binomial_fit_shifted": binom_fit(lengths),
        "types_mean": round(float(np.mean([len(t) for t in {w['word'] for w in text_clean}])), 4),
    }

    # --- line-position effects (only lines with >=3 words so medial exists)
    pos = {"initial": [], "medial": [], "final": []}
    for w in text_clean:
        if int(w["line_len"]) < 3:
            continue
        k = ("initial" if w["line_initial"] == "1"
             else "final" if w["line_final"] == "1" else "medial")
        pos[k].append(w["word"])
    def last_char_rate(ws, ch):
        return round(sum(1 for x in ws if x.endswith(ch)) / len(ws), 4) if ws else None
    def first_char_dist(ws):
        return Counter(x[0] for x in ws)
    R["line_effects"] = {
        "mean_len": {k: round(float(np.mean([len(x) for x in v])), 3) for k, v in pos.items()},
        "final_char_m_rate": {k: last_char_rate(v, "m") for k, v in pos.items()},
        "final_char_g_rate": {k: last_char_rate(v, "g") for k, v in pos.items()},
        "first_char_jsd_initial_vs_medial": jsd(first_char_dist(pos["initial"]),
                                                first_char_dist(pos["medial"])),
        "word_jsd_initial_vs_medial": jsd(Counter(pos["initial"]), Counter(pos["medial"])),
        "word_jsd_final_vs_medial": jsd(Counter(pos["final"]), Counter(pos["medial"])),
        "n_words": {k: len(v) for k, v in pos.items()},
    }

    # --- paragraph effects
    para_lines = [l for l in line_ok if l["para_start"] == "1" and l["text"]]
    other_lines = [l for l in line_ok if l["para_start"] == "0" and l["text"]]
    def starts_gallows(word):
        return word[0] in GALLOWS or word.startswith(BENCHED)
    first_words = [l["text"].split()[0] for l in para_lines]
    def pf_rate(ls):
        chars = "".join(l["text"].replace(" ", "") for l in ls)
        return round((chars.count("p") + chars.count("f")) / len(chars), 5) if chars else None
    R["paragraph_effects"] = {
        "n_paragraphs": len(para_lines),
        "first_word_gallows_rate": round(
            sum(1 for w in first_words if starts_gallows(w)) / len(first_words), 4),
        "first_word_first_char_top": Counter(w[0] for w in first_words).most_common(8),
        "pf_char_rate_para_initial_lines": pf_rate(para_lines),
        "pf_char_rate_other_lines": pf_rate(other_lines),
    }

    # --- Currier A/B split
    ab = {lg: [w for w in text_clean if w["language"] == lg] for lg in ("A", "B")}
    ca, cb = Counter(w["word"] for w in ab["A"]), Counter(w["word"] for w in ab["B"])
    signatures = ["daiin", "chedy", "shedy", "ol", "aiin", "chol", "chor", "qokeedy",
                  "qokedy", "qokaiin", "dain", "shol", "cthy", "qokain", "dy", "s"]
    per1k = lambda c, w: round(1000 * c.get(w, 0) / max(1, sum(c.values())), 2)
    herbA = [w["word"] for w in ab["A"] if w["illustration"] == "herbal"]
    herbB = [w["word"] for w in ab["B"] if w["illustration"] == "herbal"]
    pharA = [w["word"] for w in ab["A"] if w["illustration"] == "pharmaceutical"]
    toksA, toksB = [w["word"] for w in ab["A"]], [w["word"] for w in ab["B"]]
    R["currier_ab"] = {
        "tokens": {"A": len(ab["A"]), "B": len(ab["B"])},
        "signature_per_1000": {w: {"A": per1k(ca, w), "B": per1k(cb, w)} for w in signatures},
        "jsd_A_vs_B": jsd(ca, cb),
        "jsd_eq_A_vs_B": jsd_eq(toksA, toksB),
        "jsd_eq_herbalA_vs_herbalB": jsd_eq(herbA, herbB),
        "jsd_eq_herbalA_vs_pharmA_control": jsd_eq(herbA, pharA),
        "jsd_eq_selfsplit_A_control": jsd_eq(toksA[0::2], toksA[1::2]),
        "jsd_eq_selfsplit_B_control": jsd_eq(toksB[0::2], toksB[1::2]),
    }

    # --- per-scribe
    hands = sorted({w["hand"] for w in text_clean if w["hand"] in "12345"})
    hw = {h: [w for w in text_clean if w["hand"] == h] for h in hands}
    hc = {h: Counter(w["word"] for w in hw[h]) for h in hands}
    scribe = {"tokens": {h: len(hw[h]) for h in hands},
              "mean_word_len": {h: round(float(np.mean([len(w["word"]) for w in hw[h]])), 3)
                                for h in hands},
              "top10_words": {h: hc[h].most_common(10) for h in hands},
              "jsd_matrix": {f"{a}_vs_{b}": jsd(hc[a], hc[b])
                             for i, a in enumerate(hands) for b in hands[i + 1:]},
              "jsd_eq_matrix": {f"{a}_vs_{b}": jsd_eq([w["word"] for w in hw[a]],
                                                      [w["word"] for w in hw[b]])
                                for i, a in enumerate(hands) for b in hands[i + 1:]},
              "language_of_hand": {h: sorted(Counter(
                  w["language"] or "?" for w in hw[h]).items(),
                  key=lambda kv: -kv[1]) for h in hands}}
    for h in hands:
        e = cond_entropies([w["word"] for w in hw[h]])
        scribe.setdefault("h2_within_word", {})[h] = e["h2"]
        scribe.setdefault("h1_within_word", {})[h] = e["h1"]
    R["scribes"] = scribe

    # --- sections
    secs = sorted({w["illustration"] for w in text_clean if w["illustration"]})
    st = {s: [w["word"] for w in text_clean if w["illustration"] == s] for s in secs}
    R["sections"] = {"tokens": {s: len(st[s]) for s in secs},
                     "jsd_eq_matrix": {f"{a}|{b}": jsd_eq(st[a], st[b])
                                       for i, a in enumerate(secs) for b in secs[i + 1:]}}

    # --- labelese vs text register comparison
    label_clean = [w for w in words if w["register"] == "L" and w["clean"]]
    lb = Counter(w["word"] for w in label_clean)
    tx = Counter(w["word"] for w in text_clean)
    R["labelese"] = {
        "tokens": len(label_clean),
        "mean_word_len": round(float(np.mean([len(w["word"]) for w in label_clean])), 3)
        if label_clean else None,
        "jsd_labels_vs_text": jsd(lb, tx),
        "jsd_eq_labels_vs_text": jsd_eq([w["word"] for w in label_clean],
                                        [w["word"] for w in text_clean]),
        "entropy_within_word": cond_entropies([w["word"] for w in label_clean]),
    }
    return R


# Closed list of full-scope (vault-inclusive) outputs, kept only because they
# duplicate or directly compare against already-published literature values
# (HYPOTHESES.md §7.2). Everything else is dev-only to prevent vault leakage via
# full-minus-dev subtraction.
LIT_FULL_KEYS = ("scope", "counts", "zipf", "entropy_within_word", "entropy_with_space",
                 "entropy_stream_nospace", "entropy_zandbergen_convention",
                 "word_length", "paragraph_effects", "currier_ab")


def main():
    OUT.mkdir(exist_ok=True)
    words, lines, dev = load()
    scopes = {
        "full": (words, lines),
        "dev": ([w for w in words if w["folio"] in dev],
                [l for l in lines if l["folio"] in dev]),
    }
    results = {}
    for name, (w, l) in scopes.items():
        results[name] = run_scope(w, l, name)
        out = results[name]
        if name == "full":
            out = {k: out[k] for k in LIT_FULL_KEYS}
            out["currier_ab"] = {k: v for k, v in out["currier_ab"].items()
                                 if not k.startswith("jsd")}
        with open(OUT / f"battery_{name}.json", "w") as fh:
            json.dump(out, fh, indent=1)

    d = results["dev"]
    goldens = {
        "_frozen": "2026-08-01",
        "_policy": "regression tolerance: counts exact; entropies ±0.02 bits; "
                   "slopes/JSD ±0.02; rates ±0.01. Any deviation must be explained "
                   "by a documented, deliberate parser/battery change (HYPOTHESES.md §6).",
        "counts": d["counts"] | {"top20_words": d["counts"]["top20_words"][:10]},
        "zipf_slope_text_clean_r1_1000": d["zipf"]["text_clean"]["r1_1000"]["slope"],
        "heaps_beta": d["heaps"]["beta"],
        "h1_within_word": d["entropy_within_word"]["h1"],
        "h2_within_word": d["entropy_within_word"]["h2"],
        "h1_with_space": d["entropy_with_space"]["h1"],
        "h2_with_space": d["entropy_with_space"]["h2"],
        "h2_stream_nospace": d["entropy_stream_nospace"]["h2"],
        "h3_stream_nospace": d["entropy_stream_nospace"]["h3"],
        "zandbergen_conditional": d["entropy_zandbergen_convention"]["conditional"],
        "word_length_mean": d["word_length"]["mean"],
        "word_length_mode": d["word_length"]["mode"],
        "line_mean_len": d["line_effects"]["mean_len"],
        "final_char_m_rate": d["line_effects"]["final_char_m_rate"],
        "para_first_word_gallows_rate": d["paragraph_effects"]["first_word_gallows_rate"],
        "pf_rate_para_vs_other": [d["paragraph_effects"]["pf_char_rate_para_initial_lines"],
                                  d["paragraph_effects"]["pf_char_rate_other_lines"]],
        "jsd_eq_A_vs_B": d["currier_ab"]["jsd_eq_A_vs_B"],
        "jsd_eq_herbalA_vs_herbalB": d["currier_ab"]["jsd_eq_herbalA_vs_herbalB"],
        "jsd_eq_selfsplit_controls": [d["currier_ab"]["jsd_eq_selfsplit_A_control"],
                                      d["currier_ab"]["jsd_eq_selfsplit_B_control"]],
        "scribe_h2_within_word": d["scribes"]["h2_within_word"],
        "scribe_jsd_eq_matrix": d["scribes"]["jsd_eq_matrix"],
        "labelese_jsd_eq_vs_text": d["labelese"]["jsd_eq_labels_vs_text"],
    }
    gpath = OUT / "goldens_dev.json"
    with open(gpath, "w") as fh:
        json.dump(goldens, fh, indent=1)
    print(f"goldens sha256: {hashlib.sha256(gpath.read_bytes()).hexdigest()}")
    print(json.dumps({k: v for k, v in goldens.items() if k != "counts"}, indent=1))


if __name__ == "__main__":
    main()
