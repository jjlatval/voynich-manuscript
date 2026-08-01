#!/usr/bin/env python3
"""
phase5_zodiac_rings.py — Phase 5 corrected zodiac crib (HYPOTHESES.md §10.7).

The first pass (phase5_labels.py) indexed zodiac labels by concatenated
transcription order, flattening the 2-3 concentric label RINGS each page carries.
An independent review showed this invalidates T1/T4 (same-index labels are not
same drawn positions) and that T1 was not rotation-invariant — a genuine name
cycle with page-specific ring start points would null out exactly as observed.

This script re-derives the tests from ZL3b-n.txt directly, using structure the
parsed TSVs had discarded:
  - ring segmentation from the locus prefix ('@' starts a group, '&' continues),
  - true angular position from the <!hh:mm> clock annotations
    (angle = ((hh mod 12) * 60 + mm) / 720 * 360 degrees).

Corrected tests (dev only; f71 vaulted and excluded):
  T1r  rotation-invariant same-position similarity between matched rings:
       max over circular offsets of mean similarity; the SAME max statistic is
       recomputed inside the permutation null, so the maximization is not free.
  T2r  adjacent-label similarity WITHIN rings only (no cross-ring junctions).
  T4r  MI between angular sector (12 sectors of 30 degrees) and label features,
       computed within rings.
  T3   unchanged from the first pass (alignment-free; reported for completeness).

Run: .venv/bin/python analysis/phase5_zodiac_rings.py
     -> results/phase5_zodiac_rings.json
"""

import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
N_PERM = 10_000
LOCUS = re.compile(r"^<(f[^.>]+)\.(\d+),([@&+=*~])(L)(z)>\s*(.*)$")
CLOCK = re.compile(r"<!(\d{1,2}):(\d{2})[^>]*>")
EVA = re.compile(r"^[a-z]+$")


def clean(raw):
    t = re.sub(r"<![^>]*>", "", raw)
    t = re.sub(r"\{[^}]*\}", "", t)
    t = re.sub(r"<@[^>]*>", "", t)
    t = t.replace("<->", ".")
    t = re.sub(r"<[^>]*>", "", t)
    t = t.replace("!", "")
    t = re.sub(r"\[([^:\]]*)(?::[^\]]*)*\]", r"\1", t)
    words = [w for w in re.split(r"[.,\s]+", t) if w and EVA.match(w)]
    return "".join(words)


def load_rings():
    """Returns {folio: [ring, ...]}, ring = [(angle_deg, label_str), ...]."""
    dev = set()
    import csv
    for r in csv.DictReader(open(ROOT / "dev_folios.tsv"), delimiter="\t"):
        dev.add(r["folio"])
    pages = defaultdict(list)
    cur = None
    for raw in (ROOT / "ZL3b-n.txt").read_text(encoding="utf-8", errors="replace").splitlines():
        m = LOCUS.match(raw.strip())
        if not m:
            continue
        folio, _, prefix, _, _, text = m.groups()
        if folio not in dev:
            continue
        cm = CLOCK.search(text)
        angle = None
        if cm:
            hh, mm = int(cm.group(1)), int(cm.group(2))
            angle = ((hh % 12) * 60 + mm) / 720.0 * 360.0
        lab = clean(text)
        if not lab:
            continue
        if prefix == "@" or cur is None or cur[0] != folio:
            cur = (folio, [])
            pages[folio].append(cur[1])
        pages[folio][-1].append((angle, lab))
    return {f: [r for r in rings if r] for f, rings in pages.items()}


def sim(a, b):
    if not a or not b:
        return 0.0
    m, n = len(a), len(b)
    prev = list(range(n + 1))
    for i in range(1, m + 1):
        curr = [i] + [0] * n
        for j in range(1, n + 1):
            curr[j] = min(prev[j] + 1, curr[j - 1] + 1,
                          prev[j - 1] + (a[i - 1] != b[j - 1]))
        prev = curr
    return 1.0 - prev[n] / max(m, n)


def mi_bits(pairs):
    n = len(pairs)
    if not n:
        return 0.0
    import math
    jt, mx, my = Counter(pairs), Counter(x for x, _ in pairs), Counter(y for _, y in pairs)
    return sum(c / n * math.log2((c / n) / (mx[x] / n * my[y] / n))
               for (x, y), c in jt.items())


def main():
    rings = load_rings()
    order = sorted(rings)
    struct = {f: [len(r) for r in rings[f]] for f in order}
    # main ring per page = the largest; matched-ring comparisons use these
    main = {f: max(rings[f], key=len) for f in order}
    angles_present = {f: sum(1 for a, _ in main[f] if a is not None) for f in order}
    rng = random.Random(408)

    def t1r(mains):
        """Rotation-invariant: for each page pair, max over circular offsets of the
        mean same-position similarity; averaged over pairs."""
        vals = []
        fs = list(mains)
        for i, f in enumerate(fs):
            for g in fs[i + 1:]:
                a = [l for _, l in mains[f]]
                b = [l for _, l in mains[g]]
                k = min(len(a), len(b))
                if k < 8:
                    continue
                best = max(np.mean([sim(a[p], b[(p + off) % len(b)]) for p in range(k)])
                           for off in range(len(b)))
                vals.append(best)
        return float(np.mean(vals)) if vals else 0.0

    def t2r(all_rings):
        vals = []
        for f in order:
            for ring in all_rings[f]:
                labs = [l for _, l in ring]
                vals += [sim(labs[i], labs[i + 1]) for i in range(len(labs) - 1)]
        return float(np.mean(vals)) if vals else 0.0

    def t4r(all_rings):
        out = {}
        for name, fn in (("first_char", lambda w: w[0]), ("last_char", lambda w: w[-1]),
                         ("length", len)):
            pairs = []
            for f in order:
                for ring in all_rings[f]:
                    for a, l in ring:
                        if a is not None:
                            pairs.append((int(a // 30), fn(l)))
            out[name] = mi_bits(pairs)
        return out

    obs_t1 = t1r(main)
    obs_t2 = t2r(rings)
    obs_t4 = t4r(rings)

    null_t1, null_t2, null_t4 = [], [], defaultdict(list)
    for _ in range(N_PERM // 10):   # T1r is O(n^2 * offsets); 1000 draws
        perm_main = {f: [(a, l) for (a, _), l in
                         zip(main[f], rng.sample([x[1] for x in main[f]], len(main[f])))]
                     for f in order}
        null_t1.append(t1r(perm_main))
    for _ in range(N_PERM):
        perm_rings = {}
        for f in order:
            perm_rings[f] = []
            for ring in rings[f]:
                labs = [l for _, l in ring]
                sh = rng.sample(labs, len(labs))
                perm_rings[f].append([(a, s) for (a, _), s in zip(ring, sh)])
        null_t2.append(t2r(perm_rings))
        for k, v in t4r(perm_rings).items():
            null_t4[k].append(v)

    def pval(o, draws):
        d = np.array(draws)
        hi = (np.sum(d >= o) + 1) / (len(d) + 1)
        lo = (np.sum(d <= o) + 1) / (len(d) + 1)
        return float(min(1.0, 2 * min(hi, lo)))

    res = {
        "protocol": "HYPOTHESES.md SS10.7 (ring-aware correction); dev only, f71 vaulted",
        "ring_structure": struct,
        "n_pages": len(order),
        "n_labels": sum(sum(s) for s in struct.values()),
        "labels_with_clock_angle": sum(angles_present.values()),
        "T1r_rotation_invariant_same_position": {
            "observed": round(obs_t1, 4),
            "null_mean": round(float(np.mean(null_t1)), 4),
            "null_sd": round(float(np.std(null_t1)), 4),
            "n_perm": len(null_t1), "p_two_sided": pval(obs_t1, null_t1),
            "note": "max over circular offsets, recomputed inside the null",
        },
        "T2r_within_ring_adjacent": {
            "observed": round(obs_t2, 4),
            "null_mean": round(float(np.mean(null_t2)), 4),
            "null_sd": round(float(np.std(null_t2)), 4),
            "p_two_sided": pval(obs_t2, null_t2),
        },
    }
    for k, v in obs_t4.items():
        res[f"T4r_MI_sector_{k}"] = {
            "observed_bits": round(v, 4),
            "null_mean": round(float(np.mean(null_t4[k])), 4),
            "null_sd": round(float(np.std(null_t4[k])), 4),
            "p_two_sided": pval(v, null_t4[k]),
        }
    res["_alpha_bonferroni"] = 0.0125

    # minimum detectable effect at alpha=0.0125 (two-sided ~2.5 sd)
    res["_min_detectable_effect_2p5sd"] = {
        "T1r": round(2.5 * float(np.std(null_t1)), 4),
        "T2r": round(2.5 * float(np.std(null_t2)), 4),
        **{f"T4r_{k}": round(2.5 * float(np.std(null_t4[k])), 4) for k in obs_t4},
    }

    with open(ROOT / "results" / "phase5_zodiac_rings.json", "w") as fh:
        json.dump(res, fh, indent=1)
    print(f"pages {res['n_pages']}, labels {res['n_labels']}, "
          f"with clock angle {res['labels_with_clock_angle']}")
    print("ring structure:", struct)
    for k in ("T1r_rotation_invariant_same_position", "T2r_within_ring_adjacent",
              "T4r_MI_sector_first_char", "T4r_MI_sector_last_char",
              "T4r_MI_sector_length"):
        d = res[k]
        val = d.get("observed", d.get("observed_bits"))
        print(f"  {k:38s} obs {val} null {d['null_mean']}±{d['null_sd']} p={d['p_two_sided']:.4f}")
    print("  min detectable (2.5sd):", res["_min_detectable_effect_2p5sd"])


if __name__ == "__main__":
    main()
