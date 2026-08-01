#!/usr/bin/env python3
"""
check_goldens.py — Golden regression test: recompute the dev-scope battery and diff
against the frozen results/goldens_dev.json under the pre-registered tolerance policy
(counts exact; entropies ±0.02 bits; slopes/JSD ±0.02; rates ±0.01).

Exit code 0 = all goldens reproduce; 1 = regression (explain or revert, per
HYPOTHESES.md §6). Run: .venv/bin/python analysis/check_goldens.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from battery import load, run_scope  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent

TOL = {
    "zipf_slope_text_clean_r1_1000": 0.02, "heaps_beta": 0.02,
    "h1_within_word": 0.02, "h2_within_word": 0.02,
    "h1_with_space": 0.02, "h2_with_space": 0.02,
    "h2_stream_nospace": 0.02, "h3_stream_nospace": 0.02,
    "zandbergen_conditional": 0.02,
    "word_length_mean": 0.02, "word_length_mode": 0,
    "line_mean_len": 0.02, "final_char_m_rate": 0.01,
    "para_first_word_gallows_rate": 0.01, "pf_rate_para_vs_other": 0.01,
    "jsd_eq_A_vs_B": 0.02, "jsd_eq_herbalA_vs_herbalB": 0.02,
    "jsd_eq_selfsplit_controls": 0.02, "scribe_h2_within_word": 0.02,
    "scribe_jsd_eq_matrix": 0.02, "labelese_jsd_eq_vs_text": 0.02,
}


def flatten(x, prefix=""):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from flatten(v, f"{prefix}{k}.")
    elif isinstance(x, (list, tuple)):
        for i, v in enumerate(x):
            yield from flatten(v, f"{prefix}{i}.")
    else:
        yield prefix.rstrip("."), x


def main():
    goldens = json.load(open(ROOT / "results" / "goldens_dev.json"))
    words, lines, dev = load()
    d = run_scope([w for w in words if w["folio"] in dev],
                  [l for l in lines if l["folio"] in dev], "dev")

    current = {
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

    failures = []
    for top_key, tol in [("counts", 0)] + list(TOL.items()):
        gold_flat = dict(flatten(goldens[top_key], f"{top_key}."))
        cur_flat = dict(flatten(current[top_key], f"{top_key}."))
        for k in gold_flat:
            g, c = gold_flat[k], cur_flat.get(k)
            if isinstance(g, (int, float)) and isinstance(c, (int, float)):
                if abs(g - c) > (tol if isinstance(tol, float) else 0):
                    failures.append(f"{k}: golden={g} current={c}")
            elif g != c:
                failures.append(f"{k}: golden={g!r} current={c!r}")

    if failures:
        print(f"GOLDEN REGRESSION — {len(failures)} deviation(s):")
        for f_ in failures:
            print(" ", f_)
        sys.exit(1)
    print(f"all goldens reproduce (frozen {goldens['_frozen']})")


if __name__ == "__main__":
    main()
