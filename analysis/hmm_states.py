#!/usr/bin/env python3
"""
hmm_states.py — Phase 3, method 2: latent-state word grammar via HMM.

Fits first-order HMMs (Baum-Welch EM, scaled, length-batched) over within-word
symbol sequences of the dev-scope clean text stream, for k = 2..K_MAX states with
R random restarts each (fixed seeds). Reports per-k log-likelihood and BIC, and
the emission inventories of the BIC-best small models — the data-driven version of
Stolfi's core/mantle/crust slot structure.

Runs on two alphabets: raw EVA characters, and the MDL-optimal BPE alphabet
(first N_OPT merges from results/bpe_ZL.json applied to the same stream) — the
Phase 3 question is precisely how the word grammar changes under the learned
alphabet.

BIC = -2*LL + P*ln(n_obs), P = (k-1) + k*(k-1) + k*(V-1), n_obs = total symbols.

Run: .venv/bin/python analysis/hmm_states.py   -> results/hmm_states.json
"""

import csv
import json
import re
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
EVA_WORD = re.compile(r"^[a-z]+$")
K_MAX = 16
RESTARTS = 5
ITERS = 80


def load_words():
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from corpus import load_dev_clean_text
    return load_dev_clean_text()


def apply_merges(words, merges):
    seqs = [tuple(w) for w in words]
    for m in merges:
        new = m["new"]
        out_all = []
        for w in seqs:
            out, i = [], 0
            while i < len(w):
                if i + 1 < len(w) and w[i] == m["pair"][0] and w[i + 1] == m["pair"][1]:
                    out.append(new)
                    i += 2
                else:
                    out.append(w[i])
                    i += 1
            out_all.append(tuple(out))
        seqs = out_all
    return seqs


def fit_hmm(seq_counter, V, k, seed):
    """Length-batched scaled Baum-Welch on weighted sequences. Returns (LL, pi, A, B)."""
    rng = np.random.default_rng(seed)
    pi = rng.dirichlet(np.ones(k))
    A = rng.dirichlet(np.ones(k), size=k)
    B = rng.dirichlet(np.ones(V) * 2, size=k)
    by_len = {}
    for seq, c in seq_counter.items():
        by_len.setdefault(len(seq), []).append((np.array(seq), c))
    batches = {L: (np.stack([s for s, _ in items]), np.array([c for _, c in items], float))
               for L, items in by_len.items()}
    ll = -np.inf
    for _ in range(ITERS):
        pi_n = np.zeros(k)
        A_n = np.zeros((k, k))
        B_n = np.zeros((k, V))
        ll_new = 0.0
        for L, (obs, wts) in batches.items():   # obs: (n, L) int, wts: (n,)
            n = obs.shape[0]
            alpha = np.zeros((n, L, k))
            beta = np.zeros((n, L, k))
            scale = np.zeros((n, L))
            e = B[:, obs].transpose(1, 2, 0)     # (n, L, k)
            alpha[:, 0] = pi * e[:, 0]
            scale[:, 0] = alpha[:, 0].sum(1)
            alpha[:, 0] /= scale[:, 0, None]
            for t in range(1, L):
                alpha[:, t] = (alpha[:, t - 1] @ A) * e[:, t]
                scale[:, t] = alpha[:, t].sum(1)
                alpha[:, t] /= scale[:, t, None]
            beta[:, L - 1] = 1.0
            for t in range(L - 2, -1, -1):
                beta[:, t] = (beta[:, t + 1] * e[:, t + 1]) @ A.T
                beta[:, t] /= scale[:, t + 1, None]
            ll_new += float(wts @ np.log(scale).sum(1))
            gamma = alpha * beta                  # (n, L, k), rows sum to 1
            gamma /= gamma.sum(2, keepdims=True)
            wg = gamma * wts[:, None, None]
            pi_n += wg[:, 0].sum(0)
            for t in range(L - 1):
                xi = alpha[:, t, :, None] * A[None] * \
                     (e[:, t + 1] * beta[:, t + 1])[:, None, :]
                xi /= xi.sum((1, 2), keepdims=True)
                A_n += (xi * wts[:, None, None]).sum(0)
            flat = wg.reshape(-1, k)
            np.add.at(B_n.T, obs.reshape(-1), flat)
        pi = pi_n / pi_n.sum()
        # dead-state guard: a state with no expected transitions gets uniform rows
        dead = A_n.sum(1) < 1e-8
        A = A_n / np.maximum(A_n.sum(1, keepdims=True), 1e-12)
        A[dead] = 1.0 / k
        B = (B_n + 1e-9) / (B_n + 1e-9).sum(1, keepdims=True)
        if abs(ll_new - ll) < 0.01:
            return ll_new, pi, A, B, True
        ll = ll_new
    return ll, pi, A, B, False


def run_alphabet(name, seqs_sym):
    inv = sorted({s for seq in seqs_sym for s in seq})
    idx = {s: i for i, s in enumerate(inv)}
    V = len(inv)
    seq_counter = Counter(tuple(idx[s] for s in seq) for seq in seqs_sym)
    n_obs = sum(len(s) * c for s, c in seq_counter.items())
    out = {"alphabet_size": V, "n_obs": n_obs, "by_k": {}}
    best_small = None
    for k in range(2, K_MAX + 1):
        best = None
        n_conv = 0
        for r in range(RESTARTS):
            ll, pi, A, B, conv = fit_hmm(seq_counter, V, k, seed=408 + 31 * k + r)
            n_conv += conv
            if best is None or ll > best[0]:
                best = (ll, pi, A, B)
        ll, pi, A, B = best
        P = (k - 1) + k * (k - 1) + k * (V - 1)
        bic = -2 * ll + P * np.log(n_obs)
        out["by_k"][str(k)] = {"loglik": round(ll, 1), "params": P,
                               "bic": round(float(bic), 1),
                               "converged_restarts": f"{n_conv}/{RESTARTS}"}
        if best_small is None or bic < best_small[0]:
            best_small = (bic, k, pi, A, B)
        print(f"  {name} k={k}: LL={ll:.0f} BIC={bic:.0f} conv={n_conv}/{RESTARTS}")
    bic, k, pi, A, B = best_small
    out["bic_best_k"] = k
    out["bic_best_states"] = [
        {"state": i, "pi": round(float(pi[i]), 3),
         "top_emissions": [(inv[j], round(float(B[i, j]), 3))
                           for j in np.argsort(B[i])[::-1][:8] if B[i, j] > 0.01],
         "top_transitions": [(int(j), round(float(A[i, j]), 3))
                             for j in np.argsort(A[i])[::-1][:3] if A[i, j] > 0.05]}
        for i in range(k)]
    return out


def main():
    words = load_words()
    results = {}
    print("raw EVA alphabet:")
    results["eva"] = run_alphabet("eva", [tuple(w) for w in words])
    bpe = json.load(open(ROOT / "results" / "bpe_ZL.json"))
    n_opt = bpe["mdl_optimum"]["step"]
    merges = bpe["merges_first_80"][:n_opt]
    print(f"MDL-optimal alphabet ({n_opt} merges):")
    results["mdl_opt"] = run_alphabet("mdl", apply_merges(words, merges))
    results["mdl_opt"]["n_merges_applied"] = n_opt
    with open(ROOT / "results" / "hmm_states.json", "w") as fh:
        json.dump(results, fh, indent=1)
    for al in ("eva", "mdl_opt"):
        r = results[al]
        print(f"\n{al}: V={r['alphabet_size']} BIC-best k={r['bic_best_k']}")
        for s in r["bic_best_states"]:
            print(f"  state {s['state']} pi={s['pi']}: {s['top_emissions'][:6]}")


if __name__ == "__main__":
    main()
