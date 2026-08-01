#!/usr/bin/env python3
"""
phase4_tournament.py — Phase 4 round 1 dev-CV tournament (HYPOTHESES.md §9).

5-fold CV over dev physical sheets (deterministic stratified assignment, seed
string "MS408-cv5"). Per fold: learn canonical BPE segmentation on training sheets
(DL-optimal, cap 60 merges), fit all §9.1 models on train, score held-out sheets.
DEV ONLY — no vault file is read anywhere in this script.

Outputs results/phase4_cv.json: per-sheet per-model held-out bits, per-token bits,
pairwise Λ (total log10 LR) among registered families with 95% BCa bootstrap CIs
over sheets (10,000 draws), and fitted-parameter notes.

Run: .venv/bin/python analysis/phase4_tournament.py
"""

import csv
import hashlib
import json
import math
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import bootstrap

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from corpus import load_dev_clean_text  # noqa: E402
from tokenize_bpe import stats as bpe_stats  # noqa: E402
import phase4_models as M  # noqa: E402

N_FOLDS = 5
SEED = "MS408-cv5"
MERGE_CAP = 60


def physical_unit(folio):
    if folio == "fRos" or re.match(r"f8[56]", folio):
        return "f85-86"
    return "f" + re.match(r"f(\d+)", folio).group(1)


def load_sheets():
    """Dev clean text tokens grouped by physical sheet, in reading order."""
    dev = {r["folio"] for r in csv.DictReader(open(ROOT / "dev_folios.tsv"), delimiter="\t")}
    rows = list(csv.DictReader(open(ROOT / "words.tsv"), delimiter="\t"))
    EVA = re.compile(r"^[a-z]+$")
    sheets = defaultdict(list)
    meta = {}
    for w in rows:
        if (w["folio"] in dev and w["locus_type"][1:2] == "P"
                and w["flags"] == "" and EVA.match(w["word"])):
            u = physical_unit(w["folio"])
            sheets[u].append(w["word"])
            meta.setdefault(u, (w["illustration"], w["hand"]))
    return dict(sheets), meta


def assign_folds(sheets, meta):
    strata = defaultdict(list)
    for u in sheets:
        strata[meta[u]].append(u)
    folds = {}
    for stratum in sorted(strata):
        ranked = sorted(strata[stratum],
                        key=lambda u: hashlib.sha256(f"{SEED}:{u}".encode()).hexdigest())
        for i, u in enumerate(ranked):
            folds[u] = i % N_FOLDS
    return folds


def learn_segmentation(train_words):
    """Frequency-BPE (lexicographic ties) to the DL-optimal step, cap MERGE_CAP."""
    vocab = Counter(tuple(w) for w in train_words)
    merges = []
    trace = []
    codebook = 0.0
    best = (None, None)  # (DL, step)
    cur = vocab
    for step in range(MERGE_CAP + 1):
        m, pairs, _ = bpe_stats(cur)
        dl = m["data_bits"] + m["param_bits"] + codebook
        trace.append(dl)
        if best[0] is None or dl < best[0]:
            best = (dl, step)
        if step == MERGE_CAP or not pairs:
            break
        cnt = max(pairs.values())
        if cnt < 5:
            break
        a, b = min(p for p, c in pairs.items() if c == cnt)
        codebook += 2 * math.log2(max(2, m["V"]))
        merged = a + b
        merges.append((a, b, merged))
        nxt = Counter()
        for w, c in cur.items():
            out, i = [], 0
            while i < len(w):
                if i + 1 < len(w) and w[i] == a and w[i + 1] == b:
                    out.append(merged)
                    i += 2
                else:
                    out.append(w[i])
                    i += 1
            nxt[tuple(out)] += c
        cur = nxt
    return merges[:best[1]], best[1]


def segment(word, merges):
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
    return tuple(seq)


def main():
    t0 = time.time()
    sheets, meta = load_sheets()
    folds = assign_folds(sheets, meta)
    order = sorted(sheets)
    print(f"{len(order)} dev sheets, {sum(len(v) for v in sheets.values())} tokens; "
          f"fold sizes: {Counter(folds.values())}")

    model_names = ["B1_bigram", "B0_lexicon", "B0_cache", "H1_mono", "H2lat_v01",
                   "H5oth_hmm", "H5ts_selfcite", "H5ts_cache_abl", "H5ts_freq_abl"]
    per_sheet = {m: {} for m in model_names}
    fold_info = {}

    for f in range(N_FOLDS):
        train_units = [u for u in order if folds[u] != f]
        test_units = [u for u in order if folds[u] == f]
        train_words = [w for u in train_units for w in sheets[u]]
        merges, n_opt = learn_segmentation(train_words)
        seg_cache = {}
        def seg(w):
            if w not in seg_cache:
                seg_cache[w] = segment(w, merges)
            return seg_cache[w]
        train_sheets = [(u, [seg(w) for w in sheets[u]]) for u in train_units]
        test_sheets = [(u, [seg(w) for w in sheets[u]]) for u in test_units]
        fold_info[f] = {"n_merges": n_opt, "train_tokens": len(train_words),
                        "test_tokens": sum(len(ws) for _, ws in test_sheets)}
        print(f"fold {f}: merges={n_opt} train={len(train_words)} "
              f"test={fold_info[f]['test_tokens']}")

        models = {}
        b1 = M.SymbolBigram(); b1.fit(train_sheets); models["B1_bigram"] = b1
        b0 = M.LexiconUnigram(); b0.fit(train_sheets); models["B0_lexicon"] = b0
        b0c = M.LexiconCache(); b0c.fit(train_sheets); models["B0_cache"] = b0c
        h1 = M.MonoSubstitution(); h1.fit(train_sheets); models["H1_mono"] = h1
        h2 = M.VerboseCipherLatin(); h2.fit(train_sheets); models["H2lat_v01"] = h2
        h5o = M.SlotHMM(); h5o.fit(train_sheets); models["H5oth_hmm"] = h5o
        h5t = M.SelfCitation(h5o); h5t.fit(train_sheets); models["H5ts_selfcite"] = h5t
        h5c = M.SelfCitationCache(h5o); h5c.fit(train_sheets); models["H5ts_cache_abl"] = h5c
        h5f = M.SelfCitationFreq(h5o); h5f.fit(train_sheets); models["H5ts_freq_abl"] = h5f
        fold_info[f]["param_counts"] = {n: M.param_count(m) for n, m in models.items()}

        for name, model in models.items():
            for u, ws in test_sheets:
                per_sheet[name][u] = model.logp_sheet(ws)
            print(f"  {name}: {sum(per_sheet[name][u] for u, _ in test_sheets):.0f} bits "
                  f"({time.time()-t0:.0f}s)")

    n_tokens = {u: len(sheets[u]) for u in order}
    N = sum(n_tokens.values())
    summary = {}
    for name in model_names:
        total = sum(per_sheet[name][u] for u in order)
        summary[name] = {"total_bits": round(total, 1),
                         "bits_per_token": round(-total / N, 4)}

    registered = ["H1_mono", "H2lat_v01", "H5oth_hmm", "H5ts_selfcite"]
    lambdas = {}
    rng = np.random.default_rng(408)
    for i, a in enumerate(registered):
        for b in registered[i + 1:]:
            diffs = np.array([per_sheet[a][u] - per_sheet[b][u] for u in order])
            lam_log10 = diffs.sum() / math.log2(10)  # bits -> log10
            res = bootstrap((diffs,), np.sum, n_resamples=10_000, method="BCa",
                            random_state=rng, confidence_level=0.95)
            lo, hi = res.confidence_interval
            lambdas[f"{a}_vs_{b}"] = {
                "lambda_log10": round(lam_log10, 1),
                "ci95_log10": [round(lo / math.log2(10), 1), round(hi / math.log2(10), 1)],
                "per_token_bits": round(diffs.sum() / N, 4),
            }

    out = {"protocol": "HYPOTHESES.md SS9 + SS9.6; dev 5-fold CV; no vault access",
           "floor_hits": {"H2lat": M.VerboseCipherLatin.floor_hits,
                          "SlotHMM": M.SlotHMM.floor_hits},
           "n_sheets": len(order), "n_tokens": N, "folds": fold_info,
           "summary_bits_per_token": summary, "lambda_pairs_log10": lambdas,
           "per_sheet_bits": {m: {u: round(v, 2) for u, v in d.items()}
                              for m, d in per_sheet.items()}}
    with open(ROOT / "results" / "phase4_cv.json", "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps({"summary": summary, "lambda": lambdas}, indent=1))
    print(f"done in {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
