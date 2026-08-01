#!/usr/bin/env python3
"""
classify_merges.py — Phase 3 audit utilities, added after adversarial review.

1. Classifies each early ZL/IT BPE merge against a documented paleographic
   composition list (Cuva/v101 conventions per voynich.nu — approximate, cited in
   REF_NOTE): in-reference / prefix-stage-of-reference / other. Replaces curated
   example lists in the report with counts.
2. Scores cipher recovery on latin_vc as boundary segmentation precision/recall/F1
   against the true group segmentation (not "group string appears among merges").
3. Documents the q-fusion mechanism: merges that cross true group boundaries.

Run: .venv/bin/python analysis/classify_merges.py
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

REF_NOTE = ("Reference composed units per Cuva/v101 conventions (voynich.nu): "
            "benches, benched gallows, e/i-series, q-ligature. Approximate list, "
            "declared before counting.")
REFERENCE = {"ch", "sh", "cth", "ckh", "cph", "cfh", "ee", "eee", "in", "iin",
             "iiin", "ir", "iir", "il", "im", "ain", "aiin", "aiiin", "air",
             "aiir", "qo"}
PREFIX_STAGES = {"ct", "ck", "cp", "cf", "ii", "ai", "ei"}


def classify(merge_str):
    if merge_str in REFERENCE:
        return "in_reference"
    if merge_str in PREFIX_STAGES or any(r.startswith(merge_str) for r in REFERENCE):
        return "prefix_stage"
    return "other"


def merge_classification():
    out = {}
    for name in ("ZL", "IT"):
        d = json.load(open(ROOT / "results" / f"bpe_{name}.json"))
        n_opt = d["mdl_optimum"]["step"]
        rows = []
        counts = {"in_reference": 0, "prefix_stage": 0, "other": 0}
        for m in d["merges_first_80"]:
            cls = classify(m["new"])
            rows.append({"step": m["step"], "new": m["new"], "class": cls})
            if m["step"] <= n_opt:
                counts[cls] += 1
        out[name] = {
            "n_opt": n_opt, "counts_to_optimum": counts,
            "other_merges_to_optimum": [r["new"] for r in rows
                                        if r["step"] <= n_opt and r["class"] == "other"],
            "first_80": rows,
        }
    return out


def true_segmentation(word, table_by_letter, plain_word):
    """Boundary positions (after char i) of the true cipher groups in a vc word."""
    bounds = set()
    pos = 0
    for ch in plain_word:
        pos += len(table_by_letter[ch])
        bounds.add(pos)
    bounds.discard(len(word))
    return bounds


def bpe_segmentation(word, merges):
    """Apply merge list to a word; return internal boundary set of final symbols."""
    seq = list(word)
    for a, b, new in merges:
        out, i = [], 0
        while i < len(seq):
            if i + 1 < len(seq) and seq[i] == a and seq[i + 1] == b:
                out.append(new)
                i += 2
            else:
                out.append(seq[i])
                i += 1
        seq = out
    bounds = set()
    pos = 0
    for s in seq[:-1]:
        pos += len(s)
        bounds.add(pos)
    return bounds


def vc_segmentation_score():
    table = dict(l.split(" -> ") for l in
                 open(ROOT / "data" / "controls" / "cipher_table.txt").read().splitlines())
    latin = open(ROOT / "data" / "controls" / "latin.txt").read().split()
    vc = open(ROOT / "data" / "controls" / "latin_vc.txt").read().split()
    d = json.load(open(ROOT / "results" / "bpe_latin_vc.json"))
    merges = [(m["pair"][0], m["pair"][1], m["new"]) for m in d["merges_first_80"]]
    tp = fp = fn = 0
    crossers = set()
    for pw, cw in zip(latin, vc):
        true_b = true_segmentation(cw, table, pw)
        pred_b = bpe_segmentation(cw, merges)
        tp += len(true_b & pred_b)
        fp += len(pred_b - true_b)
        fn += len(true_b - pred_b)
    # classify each merge result: group-concat (whole groups), partial (whole
    # groups + a proper prefix of one group), or true boundary-crosser
    groups = set(table.values())
    from functools import lru_cache
    @lru_cache(maxsize=None)
    def tails(s):
        """All possible remainders after stripping any sequence of whole groups."""
        out = {s}
        for g in groups:
            if s.startswith(g):
                out |= tails(s[len(g):])
        return frozenset(out)
    partials = set()
    for _, _, new in merges:
        ts = tails(new)
        if "" in ts:
            continue  # clean concatenation of whole groups
        if any(any(g.startswith(t) for g in groups) for t in ts if t):
            partials.add(new)
        else:
            crossers.add(new)
    prec = tp / (tp + fp) if tp + fp else 0
    rec = tp / (tp + fn) if tp + fn else 0
    return {
        "boundary_precision": round(prec, 4), "boundary_recall": round(rec, 4),
        "boundary_f1": round(2 * prec * rec / (prec + rec), 4) if prec + rec else 0,
        "n_merges_scored": len(merges),
        "group_boundary_crossing_merges": sorted(crossers),
        "partial_group_merges": sorted(partials),
        "note": "crossing merges fuse across true cipher-group boundaries "
                "(deterministic contexts, e.g. Latin q->u); the same mechanism may "
                "make ZL units like qok fusions rather than atomic units.",
    }


def main():
    out = {"reference_note": REF_NOTE,
           "merge_classification": merge_classification(),
           "vc_segmentation": vc_segmentation_score()}
    with open(ROOT / "results" / "merge_audit.json", "w") as fh:
        json.dump(out, fh, indent=1)
    for name in ("ZL", "IT"):
        mc = out["merge_classification"][name]
        print(f"{name} (to optimum step {mc['n_opt']}): {mc['counts_to_optimum']}")
        print(f"  'other' merges: {mc['other_merges_to_optimum']}")
    print("vc segmentation:", {k: v for k, v in out["vc_segmentation"].items()
                               if not k.startswith(("group_", "note"))})
    print("crossing merges:", out["vc_segmentation"]["group_boundary_crossing_merges"][:12])


if __name__ == "__main__":
    main()
