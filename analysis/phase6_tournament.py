#!/usr/bin/env python3
"""
phase6_tournament.py — Phase 6 dev-CV tournament (HYPOTHESES.md §11).

Line-structured sheets: a sheet is a list of lines, each line a list of segmented
word tuples. Folds use the §9.6.6 hash-offset round-robin (registered correction to
Phase 4's start-at-0 imbalance). Canonical per-fold BPE segmentation as in §9.2.

Field: B0 lexicon baseline, H4 codebook (type-fitted), H4 token-fitted variant,
H5-oth slot-HMM carried over, plus line-conditioned versions of each, and the T5
word-form-only pair.

DEV ONLY — no vault file is read. Run:
  .venv/bin/python analysis/phase6_tournament.py -> results/phase6_cv.json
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
from tokenize_bpe import stats as bpe_stats  # noqa: E402
from phase4_tournament import learn_segmentation, segment, physical_unit  # noqa: E402
import phase4_models as M4  # noqa: E402
import phase6_models as M6  # noqa: E402

N_FOLDS = 5
SEED = "MS408-cv5"
EVA = re.compile(r"^[a-z]+$")


def load_line_sheets():
    """{unit: [line, ...]} where line = [raw word, ...]; plus per-unit metadata."""
    dev = {r["folio"] for r in csv.DictReader(open(ROOT / "dev_folios.tsv"), delimiter="\t")}
    rows = list(csv.DictReader(open(ROOT / "lines.tsv"), delimiter="\t"))
    sheets, meta = defaultdict(list), {}
    for l in rows:
        if l["folio"] not in dev or l["locus_type"][1:2] != "P":
            continue
        ws = [w for w in l["text"].split() if EVA.match(w)]
        if not ws:
            continue
        u = physical_unit(l["folio"])
        sheets[u].append(ws)
        meta.setdefault(u, (l["illustration"], l["hand"]))
    return dict(sheets), meta


def assign_folds(sheets, meta):
    """§9.6.6: per-stratum round-robin offset by a hash of the stratum name."""
    strata = defaultdict(list)
    for u in sheets:
        strata[meta[u]].append(u)
    folds = {}
    for stratum in sorted(strata):
        ranked = sorted(strata[stratum],
                        key=lambda u: hashlib.sha256(f"{SEED}:{u}".encode()).hexdigest())
        off = int(hashlib.sha256(f"{SEED}:stratum:{stratum}".encode()).hexdigest(), 16)
        for i, u in enumerate(ranked):
            folds[u] = (i + off) % N_FOLDS
    return folds


def main():
    t0 = time.time()
    sheets, meta = load_line_sheets()
    folds = assign_folds(sheets, meta)
    order = sorted(sheets)
    n_tok = {u: sum(len(l) for l in sheets[u]) for u in order}
    N = sum(n_tok.values())
    print(f"{len(order)} sheets, {sum(len(v) for v in sheets.values())} lines, {N} tokens")
    print(f"fold sizes (sheets): {dict(Counter(folds.values()))}")

    names = ["B0_lexicon", "H4_codebook", "H4_tokenfit", "H5oth_hmm",
             "B0_lexicon+line", "H4_codebook+line", "H5oth_hmm+line",
             "T5_form_typefit", "T5_form_tokenfit", "LineGrammar"]
    per_sheet = {m: {} for m in names}
    fold_info = {}

    for f in range(N_FOLDS):
        tr_u = [u for u in order if folds[u] != f]
        te_u = [u for u in order if folds[u] == f]
        tr_words = [w for u in tr_u for line in sheets[u] for w in line]
        merges, n_opt = learn_segmentation(tr_words)
        cache = {}
        def seg(w):
            if w not in cache:
                cache[w] = segment(w, merges)
            return cache[w]
        mk = lambda us: [(u, [[seg(w) for w in line] for line in sheets[u]]) for u in us]
        train, test = mk(tr_u), mk(te_u)
        fold_info[f] = {"n_merges": n_opt, "train_tokens": len(tr_words),
                        "test_tokens": sum(n_tok[u] for u in te_u),
                        "test_sheets": len(te_u)}
        print(f"fold {f}: merges={n_opt} train={len(tr_words)} "
              f"test={fold_info[f]['test_tokens']} ({time.time()-t0:.0f}s)")

        models = {}
        models["B0_lexicon"] = M6.LexiconBaseline().fit(train)
        models["H4_codebook"] = M6.CodebookH4("types").fit(train)
        models["H4_tokenfit"] = M6.CodebookH4("tokens").fit(train)
        models["T5_form_typefit"] = M6.WordFormOnly("types").fit(train)
        models["T5_form_tokenfit"] = M6.WordFormOnly("tokens").fit(train)
        # H5-oth carried over from Phase 4 (flat-token model; wrap for line sheets)
        flat_train = [(u, [w for line in lines for w in line]) for u, lines in train]
        h5 = M4.SlotHMM()
        h5.fit(flat_train)
        models["H5oth_hmm"] = h5
        # line-conditioned variants (fresh base instances)
        models["B0_lexicon+line"] = M6.LineConditioned(M6.LexiconBaseline()).fit(train)
        models["H4_codebook+line"] = M6.LineConditioned(M6.CodebookH4("types")).fit(train)
        class _H5Word:
            def __init__(self, m): self.m = m
            def fit(self, ts): return self
            def logp_word(self, w): return self.m.logp_word(w)
            def n_params(self): return {"hmm": "see H5oth_hmm"}
        models["H5oth_hmm+line"] = M6.LineConditioned(_H5Word(h5)).fit(train)
        models["LineGrammar"] = M6.LineConditionedGrammar().fit(train)

        fold_info[f]["params"] = {n: (m.n_params() if hasattr(m, "n_params") else {})
                                  for n, m in models.items()}
        for name, model in models.items():
            for u, lines in test:
                if name == "H5oth_hmm":
                    per_sheet[name][u] = model.logp_sheet([w for line in lines for w in line])
                else:
                    per_sheet[name][u] = model.logp_sheet(lines)
        print(f"   scored {len(models)} models ({time.time()-t0:.0f}s)")

    summary = {}
    for name in names:
        tot = sum(per_sheet[name][u] for u in order)
        summary[name] = {"total_bits": round(tot, 1),
                         "bits_per_token": round(-tot / N, 4)}

    rng = np.random.default_rng(408)
    def contrast(a, b, label):
        d = np.array([per_sheet[a][u] - per_sheet[b][u] for u in order])
        if not np.any(d):   # identical fitted objects -> bootstrap undefined
            return {"label": label, "delta_bits_per_token": 0.0,
                    "lambda_log10": 0.0, "ci95_log10": None,
                    "favours": "DEGENERATE: models are bit-identical"}
        res = bootstrap((d,), np.sum, n_resamples=10_000, method="BCa",
                        random_state=rng, confidence_level=0.95)
        lo, hi = res.confidence_interval
        return {"label": label, "delta_bits_per_token": round(float(d.sum() / N), 4),
                "lambda_log10": round(float(d.sum() / math.log2(10)), 1),
                "ci95_log10": [round(float(lo / math.log2(10)), 1),
                               round(float(hi / math.log2(10)), 1)],
                "favours": a if d.sum() > 0 else b}

    contrasts = {
        "T5_type_vs_token_wordform": contrast(
            "T5_form_typefit", "T5_form_tokenfit",
            "H4 predicts type-fitting wins; H5 predicts token-fitting wins"),
        "H4_vs_B0": contrast("H4_codebook", "B0_lexicon",
                             "codebook slot-grammar vs plain lexicon baseline"),
        "H4_vs_H5oth": contrast("H4_codebook", "H5oth_hmm",
                                "explicit slot grammar vs latent-state HMM"),
        "line_gain_B0": contrast("B0_lexicon+line", "B0_lexicon",
                                 "line-position conditioning gain, baseline"),
        "line_gain_H4": contrast("H4_codebook+line", "H4_codebook",
                                 "line-position conditioning gain, H4"),
        "line_gain_H5": contrast("H5oth_hmm+line", "H5oth_hmm",
                                 "line-position conditioning gain, H5-oth"),
        "line_GRAMMAR_gain": contrast("LineGrammar", "B0_lexicon",
                                      "SS11.7: line-conditioned GRAMMAR vs best base"),
    }

    out = {"protocol": "HYPOTHESES.md SS11; dev 5-fold CV (hash-offset folds); "
                       "no vault access",
           "n_sheets": len(order), "n_tokens": N, "folds": fold_info,
           "summary_bits_per_token": summary, "contrasts": contrasts,
           "per_sheet_bits": {m: {u: round(v, 2) for u, v in d.items()}
                              for m, d in per_sheet.items()}}
    with open(ROOT / "results" / "phase6_cv.json", "w") as fh:
        json.dump(out, fh, indent=1)

    print("\nbits/token (lower better):")
    for n, s in sorted(summary.items(), key=lambda kv: kv[1]["bits_per_token"]):
        print(f"  {n:20s} {s['bits_per_token']:8.4f}")
    print("\ncontrasts:")
    for k, c in contrasts.items():
        print(f"  {k:26s} {c['delta_bits_per_token']:+.4f} b/tok  "
              f"Lambda {c['lambda_log10']:+.0f} CI{c['ci95_log10']}  -> {c['favours']}")
    print(f"done in {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
