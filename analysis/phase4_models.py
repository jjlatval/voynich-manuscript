#!/usr/bin/env python3
"""
phase4_models.py — Phase 4 round 1 reference implementations (HYPOTHESES.md §9).

All models expose:
    fit(train_sheets)              train_sheets: list of (sheet_id, [seg_word ...])
    logp_sheet(seg_words) -> bits  total log2 probability of one held-out sheet's
                                   token sequence (models that use history reset it
                                   per sheet)
where seg_word is a tuple of symbols (canonical per-fold BPE segmentation) — except
H1, which scores raw EVA characters (its observation space is declared in §9.3; the
canonical-segmentation lower bound applies to symbol-level models, and H1's
char-level likelihood is likewise a proper (sub-)distribution over the same strings).

Every per-symbol distribution carries an epsilon floor over (alphabet + UNK) so
held-out events never get zero mass.

Registered approximations (§9.3): H2 bigram source + symbol-level emissions;
H5-ts candidate truncation (edit<=2, window 200) biasing AGAINST H5-ts.
"""

import math
import random
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
LOG2 = math.log(2)
EOW = "#"


def _floor_dist(counts, alphabet, eps=0.5):
    """Add-eps smoothed distribution over alphabet (+ implicit UNK slot)."""
    tot = sum(counts.values()) + eps * (len(alphabet) + 1)
    return {a: (counts.get(a, 0) + eps) / tot for a in alphabet}, eps / tot


# ---------------------------------------------------------------- baselines

class SymbolBigram:
    """B1 — interpolated symbol bigram with EOW; the 'glyph grammar' baseline."""

    LAMBDAS = (0.75, 0.20, 0.05)  # bigram, unigram, uniform — fixed, declared

    def fit(self, train_sheets):
        uni, bi = Counter(), Counter()
        for _, words in train_sheets:
            for w in words:
                seq = (EOW,) + w + (EOW,)
                uni.update(w)
                uni[EOW] += 1
                bi.update(zip(seq, seq[1:]))
        self.alphabet = sorted(a for a in uni if a != EOW) + [EOW]
        self.V = len(self.alphabet) + 1
        self.uni_d, self.uni_unk = _floor_dist(uni, self.alphabet)
        self.bi = bi
        self.ctx = Counter()
        for (a, _), c in bi.items():
            self.ctx[a] += c

    def _p(self, cur, prev):
        l1, l2, l3 = self.LAMBDAS
        pb = self.bi.get((prev, cur), 0) / self.ctx[prev] if self.ctx.get(prev) else 0.0
        pu = self.uni_d.get(cur, self.uni_unk)
        return l1 * pb + l2 * pu + l3 / self.V

    def logp_word(self, w):
        seq = (EOW,) + w + (EOW,)
        return sum(math.log2(self._p(b, a)) for a, b in zip(seq, seq[1:]))

    def logp_sheet(self, words):
        return sum(self.logp_word(w) for w in words)


class LexiconUnigram:
    """B0 — word-unigram interpolated with B1 character backoff."""

    def fit(self, train_sheets):
        self.bg = SymbolBigram()
        self.bg.fit(train_sheets)
        words = [w for _, ws in train_sheets for w in ws]
        # tune lambda on a deterministic 90/10 internal split
        cut = int(0.9 * len(words))
        head, tail = words[:cut], words[cut:]
        hc = Counter(head)
        n = len(head)
        best = None
        for lam in (0.3, 0.5, 0.7, 0.8, 0.9, 0.95):
            ll = sum(math.log2(lam * hc.get(w, 0) / n +
                               (1 - lam) * 2 ** self.bg.logp_word(w)) for w in tail)
            if best is None or ll > best[0]:
                best = (ll, lam)
        self.lam = best[1]
        self.counts = Counter(words)
        self.n = len(words)

    def logp_sheet(self, words):
        lam = self.lam
        return sum(math.log2(lam * self.counts.get(w, 0) / self.n +
                             (1 - lam) * 2 ** self.bg.logp_word(w)) for w in words)


# ---------------------------------------------------------------- Latin source LM

def latin_bigram_lm():
    """P(letter | prev) with '#' word boundary, add-0.5, from data/controls/latin.txt."""
    words = (ROOT / "data" / "controls" / "latin.txt").read_text().split()
    bi = Counter()
    for w in words:
        seq = EOW + w + EOW
        bi.update(zip(seq, seq[1:]))
    # full a-z so any injective 24-char map is scoreable; unused letters get only
    # smoothing mass and are avoided by the hill-climb
    states = list("abcdefghijklmnopqrstuvwxyz") + [EOW]
    idx = {c: i for i, c in enumerate(states)}
    T = np.full((len(states), len(states)), 0.5)
    for (a, b), c in bi.items():
        T[idx[a], idx[b]] += c
    T[:, idx[EOW]] = np.maximum(T[:, idx[EOW]], 0.5)
    T /= T.sum(1, keepdims=True)
    return states, idx, T


class MonoSubstitution:
    """H1 — bijective EVA-char -> Latin-letter map, hill-climbed on train counts
    against the Latin bigram LM. Held-out loss: mapped bigram loss under the map."""

    RESTARTS = 20

    def fit(self, train_sheets):
        self.states, self.idx, self.T = latin_bigram_lm()
        letters = [s for s in self.states if s != EOW]
        chars = sorted({c for _, ws in train_sheets for w in ws for c in "".join(w)})
        # H1 scores raw characters: seg words are joined back to char strings
        bi = Counter()
        for _, ws in train_sheets:
            for w in ws:
                s = EOW + "".join(w) + EOW
                bi.update(zip(s, s[1:]))
        logT = np.log2(self.T)
        rng = random.Random(408)
        best = None
        pool = letters + [c for c in "abcdefghijklmnopqrstuvwxyz" if c not in letters]
        for _ in range(self.RESTARTS):
            perm = pool[:]
            rng.shuffle(perm)
            mapping = dict(zip(chars, perm))
            def score(m):
                s = 0.0
                for (a, b), c in bi.items():
                    ia = self.idx[m[a]] if a != EOW else self.idx[EOW]
                    ib = self.idx[m[b]] if b != EOW else self.idx[EOW]
                    s += c * logT[ia, ib]
                return s
            cur = score(mapping)
            improved = True
            while improved:
                improved = False
                for i in range(len(chars)):
                    for j in range(i + 1, len(chars)):
                        a, b = chars[i], chars[j]
                        mapping[a], mapping[b] = mapping[b], mapping[a]
                        new = score(mapping)
                        if new > cur + 1e-9:
                            cur = new
                            improved = True
                        else:
                            mapping[a], mapping[b] = mapping[b], mapping[a]
            if best is None or cur > best[0]:
                best = (cur, dict(mapping))
        self.map = best[1]

    def logp_sheet(self, words):
        logT = np.log2(self.T)
        out = 0.0
        for w in words:
            s = "".join(w)
            prev = self.idx[EOW]
            for c in s:
                cur = self.idx[self.map.get(c, self.states[0])]
                out += logT[prev, cur]
                prev = cur
            out += logT[prev, self.idx[EOW]]
        return out


def _floor_bits(word_len, V):
    """Declared worst-case floor: uniform over (V+1)^(len+1) incl. EOW."""
    return -(word_len + 1) * math.log2(V + 1)


class VerboseCipherLatin:
    """H2-lat v0.1 — proper noisy channel: hidden Latin letters ~ bigram LM
    (word-bounded); each letter emits exactly one BPE symbol; emissions learned by
    EM on train types (weighted by counts). Likelihood by forward algorithm."""

    EM_ITERS = 30
    RESTARTS = 5

    def fit(self, train_sheets):
        self.states, self.idx, T = latin_bigram_lm()
        self.nL = len(self.states)
        self.T = T
        vocab = Counter(w for _, ws in train_sheets for w in ws)
        self.symbols = sorted({s for w in vocab for s in w})
        self.sym_idx = {s: i for i, s in enumerate(self.symbols)}
        self.nS = len(self.symbols)
        best_E, best_ll = None, None
        for restart in range(self.RESTARTS):
            rng = np.random.default_rng(408 + restart)
            E = rng.dirichlet(np.ones(self.nS + 1) * 2, size=self.nL)  # +1 UNK slot
            b = self.idx[EOW]
            pi = self.T[b]      # P(first letter | '#')
            end = self.T[:, b]  # P('#' | last letter)
            # interior transitions keep their original mass so continue + stop sums
            # to 1 per position (rows sum to 1 - end); renormalizing here made the
            # model improper (caught by independent validity check)
            Tin = self.T.copy()
            Tin[:, b] = 0
            for _ in range(self.EM_ITERS):
                E_n = np.zeros_like(E)
                ll = 0.0
                for w, c in vocab.items():
                    obs = [self.sym_idx[s] for s in w]
                    L = len(obs)
                    al = np.zeros((L, self.nL))
                    al[0] = pi * E[:, obs[0]]
                    for t in range(1, L):
                        al[t] = (al[t - 1] @ Tin) * E[:, obs[t]]
                    be = np.zeros((L, self.nL))
                    be[L - 1] = end
                    for t in range(L - 2, -1, -1):
                        be[t] = Tin @ (E[:, obs[t + 1]] * be[t + 1])
                    z = float(al[L - 1] @ end)
                    if z <= 0:
                        continue
                    ll += c * math.log2(z)
                    g = al * be / z
                    for t, o in enumerate(obs):
                        E_n[:, o] += c * g[t]
                E = (E_n + 1e-6)
                E /= E.sum(1, keepdims=True)
            if best_ll is None or ll > best_ll:
                best_ll, best_E = ll, E
                self.pi, self.end, self.Tin = pi, end, Tin
        self.E = best_E

    floor_hits = 0

    def logp_word(self, w):
        obs = [self.sym_idx.get(s, self.nS) for s in w]  # UNK -> last slot
        al = self.pi * self.E[:, obs[0]]
        ll = 0.0
        for o in obs[1:]:
            s = al.sum()
            if s <= 0:
                VerboseCipherLatin.floor_hits += 1
                return _floor_bits(len(w), self.nS)
            ll += math.log2(s)
            al = ((al / s) @ self.Tin) * self.E[:, o]
        s = float(al @ self.end)
        if s <= 0:
            VerboseCipherLatin.floor_hits += 1
            return _floor_bits(len(w), self.nS)
        return ll + math.log2(s)

    def logp_sheet(self, words):
        return sum(self.logp_word(w) for w in words)


# ---------------------------------------------------------------- H5 family

class SlotHMM:
    """H5-oth v0.1 — the §8.0(d)-registered glossolalia class: k-state HMM over
    BPE symbols with explicit EOW; i.i.d. tokens."""

    floor_hits = 0

    def __init__(self, k=8):
        self.k = k

    def fit(self, train_sheets):
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from hmm_states import fit_hmm
        vocab = Counter(w + (EOW,) for _, ws in train_sheets for w in ws)
        self.symbols = sorted({s for w in vocab for s in w})
        self.sym_idx = {s: i for i, s in enumerate(self.symbols)}
        seq_counter = Counter({tuple(self.sym_idx[s] for s in w): c
                               for w, c in vocab.items()})
        best = None
        for r in range(5):
            ll, pi, A, B, _ = fit_hmm(seq_counter, len(self.symbols), self.k,
                                      seed=408 + r)
            if best is None or ll > best[0]:
                best = (ll, pi, A, B)
        _, self.pi, self.A, self.B = best
        self.V = len(self.symbols)

    def logp_word(self, w):
        obs = [self.sym_idx.get(s, None) for s in w + (EOW,)]
        eps = 1e-6 / self.V
        e0 = (self.B[:, obs[0]] if obs[0] is not None
              else np.full(self.k, eps))
        al = self.pi * (e0 + eps)
        ll = 0.0
        for o in obs[1:]:
            s = al.sum()
            if s <= 0:
                SlotHMM.floor_hits += 1
                return _floor_bits(len(w), self.V)
            ll += math.log2(s)
            e = (self.B[:, o] if o is not None else np.full(self.k, eps))
            al = (al / s) @ self.A * (e + eps)
        s = al.sum()
        if s <= 0:
            SlotHMM.floor_hits += 1
            return _floor_bits(len(w), self.V)
        return ll + math.log2(s)

    def logp_sheet(self, words):
        cache = {}
        out = 0.0
        for w in words:
            if w not in cache:
                cache[w] = self.logp_word(w)
            out += cache[w]
        return out


def _edit_channel_logp(target, source, a, b, eta, V, cache):
    """log2 P(target | source) under the normalized PFST edit channel:
    while source remains: insert w.p. a (uniform char); else delete w.p. b;
    else consume+emit (match 1-eta, specific other char eta/(V-1)).
    Source consumed: insert w.p. a; terminate w.p. 1-a. Proper distribution."""
    key = (target, source, a, b, eta)
    if key in cache:
        return cache[key]
    S, T = len(source), len(target)
    ins, sub = a / V, (1 - a) * (1 - b)
    # exact sum DP in linear space (strings are short; underflow not a concern)
    g = np.zeros((S + 1, T + 1))
    g[0, 0] = 1.0
    for i in range(S + 1):
        for j in range(T + 1):
            v = g[i, j]
            if v == 0.0:
                continue
            if j < T:
                g[i, j + 1] += v * ins
            if i < S:
                g[i + 1, j] += v * (1 - a) * b
                if j < T:
                    p = (1 - eta) if source[i] == target[j] else eta / (V - 1)
                    g[i + 1, j + 1] += v * sub * p
    p = g[S, T] * (1 - a)
    out = math.log2(p) if p > 0 else _floor_bits(T, V)
    cache[key] = out
    return out


class SelfCitation:
    """H5-ts v0.1 — copy-with-edit mixture over a recency window, background =
    fold's SlotHMM. Candidates: window types with edit distance <= MAXED (declared
    truncation, biases against H5-ts)."""

    W = 200
    MAXED = 2

    def __init__(self, background):
        self.bg = background

    @staticmethod
    def _neighbors(types, maxed):
        """Symmetric-delete candidate pairs with edit distance <= maxed."""
        def dels(s, d):
            out = {s}
            frontier = {s}
            for _ in range(d):
                frontier = {t[:i] + t[i + 1:] for t in frontier for i in range(len(t))}
                out |= frontier
            return out
        buckets = defaultdict(set)
        for t in types:
            for v in dels(t, maxed):
                buckets[v].add(t)
        def editdist(x, y):
            m, n = len(x), len(y)
            if abs(m - n) > maxed:
                return maxed + 1
            prev = list(range(n + 1))
            for i in range(1, m + 1):
                cur = [i] + [0] * n
                for j in range(1, n + 1):
                    cur[j] = min(prev[j] + 1, cur[j - 1] + 1,
                                 prev[j - 1] + (x[i - 1] != y[j - 1]))
                prev = cur
            return prev[n]
        nb = defaultdict(set)
        for t in types:
            cands = set()
            for v in dels(t, maxed):
                cands |= buckets[v]
            for c in cands:
                if c != t and editdist(t, c) <= maxed:
                    nb[t].add(c)
        return nb

    def _prep(self, words):
        """Per-token candidate lists [(source_type, [distances...]), ...] — the
        window walk done once; parameter evaluations reuse it."""
        window = []
        prep = []
        for w in words:
            cands = defaultdict(list)
            for dist, s in enumerate(reversed(window)):
                if s == w or s in self.nb.get(w, ()):
                    cands[s].append(dist)
            prep.append((w, list(cands.items())))
            window.append(w)
            if len(window) > self.W:
                window.pop(0)
        return prep

    def fit(self, train_sheets):
        types = {w for _, ws in train_sheets for w in ws}
        self.nb = self._neighbors(types, self.MAXED)
        self.V = len({s for w in types for s in w}) + 1
        self.bg_cache = {}
        preps = [self._prep(ws) for _, ws in train_sheets]
        grids = {"lam": [0.15, 0.3, 0.45, 0.6], "delta": [0.985, 0.995],
                 "a": [0.03, 0.08], "b": [0.05, 0.12], "eta": [0.05, 0.12]}
        params = {k: v[0] for k, v in grids.items()}
        cache = {}
        def train_ll(p):
            return sum(self._prep_ll(pr, p, cache) for pr in preps)
        for _ in range(2):  # coordinate descent passes
            for key, vals in grids.items():
                best = None
                for v in vals:
                    q = dict(params)
                    q[key] = v
                    ll = train_ll(q)
                    if best is None or ll > best[0]:
                        best = (ll, v)
                params[key] = best[1]
        self.params = params
        self.cache = cache

    def _bg_logp(self, w):
        if w not in self.bg_cache:
            self.bg_cache[w] = self.bg.logp_word(w)
        return self.bg_cache[w]

    def _prep_ll(self, prep, p, cache):
        lam, delta, a, b, eta = (p["lam"], p["delta"], p["a"], p["b"], p["eta"])
        ll = 0.0
        for w, cands in prep:
            p_copy = 0.0
            if cands:
                weights = [sum(delta ** d for d in dists) for _, dists in cands]
                z = sum(weights)
                for (s, _), weight in zip(cands, weights):
                    p_copy += (weight / z) * 2 ** _edit_channel_logp(
                        w, s, a, b, eta, self.V, cache)
            p_bg = 2 ** self._bg_logp(w)
            mix = lam * p_copy + (1 - lam) * p_bg
            ll += math.log2(mix) if mix > 0 else -1e9
        return ll

    def logp_sheet(self, words):
        return self._prep_ll(self._prep(words), self.params, self.cache)


# ------------------------------------------------- §9.6 attribution ablations

class SelfCitationCache(SelfCitation):
    """Ablation (a): delta = 1, W = whole sheet — pure within-sheet cache,
    no recency. Isolates 'recent copying' from 'any within-sheet repetition'."""
    W = 10 ** 6

    def fit(self, train_sheets):
        types = {w for _, ws in train_sheets for w in ws}
        self.nb = self._neighbors(types, self.MAXED)
        self.V = len({s for w in types for s in w}) + 1
        self.bg_cache = {}
        preps = [self._prep(ws) for _, ws in train_sheets]
        grids = {"lam": [0.15, 0.3, 0.45, 0.6],
                 "a": [0.03, 0.08], "b": [0.05, 0.12], "eta": [0.05, 0.12]}
        params = {k: v[0] for k, v in grids.items()}
        params["delta"] = 1.0
        cache = {}
        def train_ll(q):
            return sum(self._prep_ll(pr, q, cache) for pr in preps)
        for _ in range(2):
            for key, vals in grids.items():
                best = None
                for v in vals:
                    q = dict(params)
                    q[key] = v
                    ll = train_ll(q)
                    if best is None or ll > best[0]:
                        best = (ll, v)
                params[key] = best[1]
        self.params = params
        self.cache = cache


class SelfCitationFreq(SelfCitation):
    """Ablation (b): copy source = frequency-weighted TRAINING lexicon (static,
    no history) — 'repetition without recency'."""

    def fit(self, train_sheets):
        types = Counter(w for _, ws in train_sheets for w in ws)
        self.nb = self._neighbors(set(types), self.MAXED)
        self.V = len({s for w in types for s in w}) + 1
        self.bg_cache = {}
        self.freq = types
        preps = [self._prep(ws) for _, ws in train_sheets]
        grids = {"lam": [0.15, 0.3, 0.45, 0.6],
                 "a": [0.03, 0.08], "b": [0.05, 0.12], "eta": [0.05, 0.12]}
        params = {k: v[0] for k, v in grids.items()}
        params["delta"] = 1.0
        cache = {}
        def train_ll(q):
            return sum(self._prep_ll(pr, q, cache) for pr in preps)
        for _ in range(2):
            for key, vals in grids.items():
                best = None
                for v in vals:
                    q = dict(params)
                    q[key] = v
                    ll = train_ll(q)
                    if best is None or ll > best[0]:
                        best = (ll, v)
                params[key] = best[1]
        self.params = params
        self.cache = cache

    def _prep(self, words):
        # static candidates: target's neighborhood in the train lexicon (+ itself)
        prep = []
        for w in words:
            cands = [(s, [0]) for s in ({w} | self.nb.get(w, set()))
                     if s in self.freq]
            prep.append((w, cands))
        return prep

    def _prep_ll(self, prep, q, cache):
        lam, a, b, eta = q["lam"], q["a"], q["b"], q["eta"]
        ll = 0.0
        for w, cands in prep:
            p_copy = 0.0
            if cands:
                z = sum(self.freq[s] for s, _ in cands)
                for s, _ in cands:
                    p_copy += (self.freq[s] / z) * 2 ** _edit_channel_logp(
                        w, s, a, b, eta, self.V, cache)
            p_bg = 2 ** self._bg_logp(w)
            mix = lam * p_copy + (1 - lam) * p_bg
            ll += math.log2(mix) if mix > 0 else _floor_bits(len(w), self.V)
        return ll


class LexiconCache(LexiconUnigram):
    """Ablation (c): B0 + within-sheet cache unigram — isolates test-time
    adaptivity without any edit channel or recency weighting."""

    GRID = [(0.5, 0.1), (0.5, 0.2), (0.6, 0.1), (0.6, 0.2), (0.7, 0.1),
            (0.4, 0.3), (0.5, 0.3)]

    def fit(self, train_sheets):
        super().fit(train_sheets)
        best = None
        for l1, l2 in self.GRID:
            ll = sum(self._stream_ll(ws, l1, l2) for _, ws in train_sheets)
            if best is None or ll > best[0]:
                best = (ll, (l1, l2))
        self.l1, self.l2 = best[1]

    def _stream_ll(self, words, l1, l2):
        cache = Counter()
        seen = 0
        ll = 0.0
        for w in words:
            p_cache = cache[w] / seen if seen else 0.0
            p = (l1 * self.counts.get(w, 0) / self.n + l2 * p_cache +
                 (1 - l1 - l2) * 2 ** self.bg.logp_word(w))
            ll += math.log2(p) if p > 0 else _floor_bits(len(w), self.bg.V)
            cache[w] += 1
            seen += 1
        return ll

    def logp_sheet(self, words):
        return self._stream_ll(words, self.l1, self.l2)


def param_count(model):
    """§7.6 parameter accounting (fitted structure sizes)."""
    n = model.__class__.__name__
    if n == "SymbolBigram":
        return {"bigram_cells": len(model.bi), "note": "3 fixed weights"}
    if n in ("LexiconUnigram", "LexiconCache"):
        return {"lexicon_types": len(model.counts),
                "backoff_bigram_cells": len(model.bg.bi),
                "mixture_weights": 2 if n == "LexiconCache" else 1}
    if n == "MonoSubstitution":
        return {"map_entries": len(model.map), "source_lm": "external Latin bigram"}
    if n == "VerboseCipherLatin":
        return {"emission_cells": int(model.E.size),
                "source_lm": "external Latin bigram"}
    if n == "SlotHMM":
        return {"hmm_params": int(model.k * (model.k - 1) + model.k * (model.V - 1)
                                  + model.k - 1)}
    if n in ("SelfCitation", "SelfCitationCache", "SelfCitationFreq"):
        return {"hyperparams": len(model.params),
                "neighbor_pairs": sum(len(v) for v in model.nb.values()),
                "background": "fold SlotHMM (counted separately)"}
    return {}
