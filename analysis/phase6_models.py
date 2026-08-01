#!/usr/bin/env python3
"""
phase6_models.py — Phase 6 reference implementations (HYPOTHESES.md §11).

H4 (nomenclator/codebook): a codebook is a SET of codewords produced by a
positional slot grammar; a text draws codebook entries with frequencies inherited
from an underlying plaintext. The registered distinction from H5 is what the word
generator is fitted on: TYPES (a codebook was generated) vs TOKENS (text was
generated) — see T5 in §11.4.

Line conditioning (§11.3): wraps any base word model with line-position-class
conditioning (initial / medial / final), interpolated with the unconditioned model,
so the held-out gain is attributable to line position alone.

All models expose fit(train_sheets) / logp_sheet(...) compatible with the Phase 4
harness, but Phase 6 sheets are LINE-STRUCTURED: a sheet is a list of lines, each
line a list of segmented word tuples.
"""

import math
from collections import Counter, defaultdict

import numpy as np

EOW = "#"


def _flat(sheet_lines):
    return [w for line in sheet_lines for w in line]


class PositionalSlotGrammar:
    """The §11.2 code-space generator: P(sym | pos_from_start, pos_from_end, prev),
    backed off over contexts, with an explicit end-of-word event.

    fit_on: 'types'  -> each distinct word once  (codebook semantics, H4)
            'tokens' -> frequency-weighted       (generation semantics, H5)
    """

    # interpolation weights over (full ctx, pos-pair, prev-only, unigram, uniform)
    LAMBDAS = (0.45, 0.25, 0.18, 0.10, 0.02)

    def __init__(self, fit_on="types"):
        assert fit_on in ("types", "tokens")
        self.fit_on = fit_on

    def _contexts(self, w, i):
        """Conditioning contexts for emitting position i of word w (len L)."""
        L = len(w)
        ps = min(i, 4)                    # position from start, capped
        pe = min(L - i, 4)                # position from end, capped
        prev = w[i - 1] if i else EOW
        return (ps, pe, prev), (ps, pe), prev

    def fit(self, words_with_counts):
        """words_with_counts: iterable of (word_tuple, count)."""
        full, pair, prevc, uni = Counter(), Counter(), Counter(), Counter()
        fullN, pairN, prevN = Counter(), Counter(), Counter()
        alphabet = set()
        for w, c in words_with_counts:
            weight = 1 if self.fit_on == "types" else c
            seq = tuple(w) + (EOW,)
            alphabet.update(w)
            for i in range(len(seq)):
                sym = seq[i]
                cf, cp, cv = self._contexts(seq, i)
                full[(cf, sym)] += weight
                fullN[cf] += weight
                pair[(cp, sym)] += weight
                pairN[cp] += weight
                prevc[(cv, sym)] += weight
                prevN[cv] += weight
                uni[sym] += weight
        self.full, self.pair, self.prevc, self.uni = full, pair, prevc, uni
        self.fullN, self.pairN, self.prevN = fullN, pairN, prevN
        self.alphabet = sorted(alphabet) + [EOW]
        self.V = len(self.alphabet) + 1
        self.uniN = sum(uni.values())
        return self

    def logp_word(self, w):
        l1, l2, l3, l4, l5 = self.LAMBDAS
        seq = tuple(w) + (EOW,)
        total = 0.0
        for i in range(len(seq)):
            sym = seq[i]
            cf, cp, cv = self._contexts(seq, i)
            p = l5 / self.V
            if self.uniN:
                p += l4 * self.uni.get(sym, 0) / self.uniN
            if self.prevN.get(cv):
                p += l3 * self.prevc.get((cv, sym), 0) / self.prevN[cv]
            if self.pairN.get(cp):
                p += l2 * self.pair.get((cp, sym), 0) / self.pairN[cp]
            if self.fullN.get(cf):
                p += l1 * self.full.get((cf, sym), 0) / self.fullN[cf]
            total += math.log2(p)
        return total

    def n_params(self):
        return len(self.full) + len(self.pair) + len(self.prevc) + len(self.uni)


class CodebookH4:
    """H4 v0.1 — codebook lookup interpolated with the slot-grammar code space.

    P(token) = lam * empirical_type_freq + (1 - lam) * slotgrammar(word)
    The slot grammar is fitted on TYPES (codebook semantics). lam is tuned on a
    held-out slice of the training sheets, never on test.
    """

    LAM_GRID = (0.0, 0.15, 0.3, 0.5, 0.65, 0.8, 0.9, 0.95)

    def __init__(self, fit_on="types"):
        self.fit_on = fit_on

    def fit(self, train_sheets):
        words = [w for _, lines in train_sheets for w in _flat(lines)]
        counts = Counter(words)
        self.gram = PositionalSlotGrammar(self.fit_on).fit(counts.items())
        # tune lam on the last 10% of training sheets (sheet-level, no leakage)
        cut = max(1, int(0.9 * len(train_sheets)))
        head = [w for _, lines in train_sheets[:cut] for w in _flat(lines)]
        tail = [w for _, lines in train_sheets[cut:] for w in _flat(lines)]
        if not tail:
            head, tail = words, words
        hc, n = Counter(head), len(head)
        gcache = {}
        def gp(w):
            if w not in gcache:
                gcache[w] = 2 ** self.gram.logp_word(w)
            return gcache[w]
        best = None
        for lam in self.LAM_GRID:
            ll = sum(math.log2(lam * hc.get(w, 0) / n + (1 - lam) * gp(w)) for w in tail)
            if best is None or ll > best[0]:
                best = (ll, lam)
        self.lam = best[1]
        self.counts, self.n = counts, len(words)
        self._cache = {}
        return self

    def logp_word(self, w):
        if w not in self._cache:
            p = (self.lam * self.counts.get(w, 0) / self.n
                 + (1 - self.lam) * 2 ** self.gram.logp_word(w))
            self._cache[w] = math.log2(p) if p > 0 else -(len(w) + 1) * math.log2(self.gram.V)
        return self._cache[w]

    def logp_sheet(self, lines):
        return sum(self.logp_word(w) for w in _flat(lines))

    def n_params(self):
        return {"codebook_types": len(self.counts),
                "slot_grammar_cells": self.gram.n_params(),
                "mixture_weights": 1, "fit_on": self.fit_on}


class WordFormOnly:
    """T5 harness: scores held-out word STRINGS under a slot grammar alone (no
    codebook lookup), so type-fitting vs token-fitting is compared on the
    word-form task exactly as registered."""

    def __init__(self, fit_on):
        self.fit_on = fit_on

    def fit(self, train_sheets):
        counts = Counter(w for _, lines in train_sheets for w in _flat(lines))
        self.gram = PositionalSlotGrammar(self.fit_on).fit(counts.items())
        self._cache = {}
        return self

    def logp_word(self, w):
        if w not in self._cache:
            self._cache[w] = self.gram.logp_word(w)
        return self._cache[w]

    def logp_sheet(self, lines):
        return sum(self.logp_word(w) for w in _flat(lines))

    def n_params(self):
        return {"slot_grammar_cells": self.gram.n_params(), "fit_on": self.fit_on}


class LineConditioned:
    """§11.3 — wraps a base model with line-position-class conditioning.

    P(w | class) = a * empirical_class_freq(w) + (1 - a) * P_base(w)
    class in {initial, medial, final} (singleton lines -> 'initial').
    a is tuned on training sheets only. The held-out gain over the bare base model
    is the reported line-structure statistic.
    """

    A_GRID = (0.0, 0.1, 0.2, 0.35, 0.5, 0.65)

    def __init__(self, base):
        self.base = base

    @staticmethod
    def _classify(line):
        n = len(line)
        for i, w in enumerate(line):
            yield ("initial" if i == 0 else "final" if i == n - 1 else "medial"), w

    @staticmethod
    def _class_counts(sheets):
        cls = defaultdict(Counter)
        for _, lines in sheets:
            for line in lines:
                for c, w in LineConditioned._classify(line):
                    cls[c][w] += 1
        return cls, {c: sum(v.values()) for c, v in cls.items()}

    def fit(self, train_sheets):
        self.base.fit(train_sheets)
        # tune `a` on a genuinely held-out slice: class counts from HEAD only,
        # evaluated on TAIL (previously both came from all training sheets, which
        # biased `a` upward and made line conditioning look harmful)
        cut = max(1, int(0.9 * len(train_sheets)))
        head, tail = train_sheets[:cut], train_sheets[cut:] or train_sheets
        h_cls, h_N = self._class_counts(head)
        best = None
        for a in self.A_GRID:
            ll = 0.0
            for _, lines in tail:
                for line in lines:
                    for c, w in self._classify(line):
                        pb = 2 ** self.base.logp_word(w)
                        pc = h_cls[c].get(w, 0) / h_N[c] if h_N.get(c) else 0.0
                        p = a * pc + (1 - a) * pb
                        ll += math.log2(p) if p > 0 else -50
            if best is None or ll > best[0]:
                best = (ll, a)
        self.a = best[1]
        self.cls, self.clsN = self._class_counts(train_sheets)
        return self

    def logp_sheet(self, lines):
        out = 0.0
        for line in lines:
            for c, w in self._classify(line):
                pb = 2 ** self.base.logp_word(w)
                pc = self.cls[c].get(w, 0) / self.clsN[c] if self.clsN.get(c) else 0.0
                p = self.a * pc + (1 - self.a) * pb
                out += math.log2(p) if p > 0 else -50
        return out

    def n_params(self):
        base = self.base.n_params() if hasattr(self.base, "n_params") else {}
        return {"base": base, "line_class_entries": sum(len(v) for v in self.cls.values()),
                "interpolation_a": self.a}


class LexiconBaseline:
    """B0 re-expressed on line-structured sheets: word unigram + slot-grammar
    backoff fitted on TOKENS. Serves as the §9.6.1 baseline for this round."""

    LAM_GRID = (0.0, 0.15, 0.3, 0.5, 0.65, 0.8, 0.9, 0.95)

    def fit(self, train_sheets):
        words = [w for _, lines in train_sheets for w in _flat(lines)]
        self.counts, self.n = Counter(words), len(words)
        self.gram = PositionalSlotGrammar("tokens").fit(self.counts.items())
        cut = max(1, int(0.9 * len(train_sheets)))
        head = [w for _, lines in train_sheets[:cut] for w in _flat(lines)]
        tail = [w for _, lines in train_sheets[cut:] for w in _flat(lines)] or words
        hc, n = Counter(head), max(1, len(head))
        best = None
        for lam in self.LAM_GRID:
            ll = sum(math.log2(lam * hc.get(w, 0) / n
                               + (1 - lam) * 2 ** self.gram.logp_word(w)) for w in tail)
            if best is None or ll > best[0]:
                best = (ll, lam)
        self.lam = best[1]
        self._cache = {}
        return self

    def logp_word(self, w):
        if w not in self._cache:
            p = (self.lam * self.counts.get(w, 0) / self.n
                 + (1 - self.lam) * 2 ** self.gram.logp_word(w))
            self._cache[w] = math.log2(p) if p > 0 else -(len(w) + 1) * math.log2(self.gram.V)
        return self._cache[w]

    def logp_sheet(self, lines):
        return sum(self.logp_word(w) for w in _flat(lines))

    def n_params(self):
        return {"lexicon_types": len(self.counts),
                "slot_grammar_cells": self.gram.n_params(), "mixture_weights": 1}


class LineConditionedGrammar:
    """§11.3 as actually registered — conditions the GRAMMAR on line-position class,
    not a class-conditional lexicon.

    Added in the §11.7 amendment after review showed the original LineConditioned
    wrapper could not detect line structure: it bolted a class-conditional lexicon
    onto a base whose lexicon term had already tuned to weight 0, so a=0 was
    arithmetically near-guaranteed and the contrast was degenerate.

    Per-class token-fitted slot grammars interpolated with the global grammar:
        P(w | class) = b * gram_class(w) + (1 - b) * gram_global(w)
    b tuned held-out on the head/tail split (grammars for tuning are fitted on the
    head slice only, so the tuning slice is genuinely unseen).
    """

    B_GRID = (0.0, 0.2, 0.35, 0.5, 0.65, 0.8, 0.9, 1.0)

    @staticmethod
    def _classify(line):
        n = len(line)
        for i, w in enumerate(line):
            yield ("initial" if i == 0 else "final" if i == n - 1 else "medial"), w

    @staticmethod
    def _fit_grams(sheets):
        glob = Counter()
        per = defaultdict(Counter)
        for _, lines in sheets:
            for line in lines:
                for c, w in LineConditionedGrammar._classify(line):
                    glob[w] += 1
                    per[c][w] += 1
        g = PositionalSlotGrammar("tokens").fit(glob.items())
        pc = {c: PositionalSlotGrammar("tokens").fit(v.items()) for c, v in per.items()}
        return g, pc

    def fit(self, train_sheets):
        cut = max(1, int(0.9 * len(train_sheets)))
        head, tail = train_sheets[:cut], train_sheets[cut:] or train_sheets
        hg, hpc = self._fit_grams(head)
        best = None
        for b in self.B_GRID:
            ll = 0.0
            for _, lines in tail:
                for line in lines:
                    for c, w in self._classify(line):
                        pg = 2 ** hg.logp_word(w)
                        pcw = 2 ** hpc[c].logp_word(w) if c in hpc else pg
                        p = b * pcw + (1 - b) * pg
                        ll += math.log2(p) if p > 0 else -50
            if best is None or ll > best[0]:
                best = (ll, b)
        self.b = best[1]
        self.gram, self.per = self._fit_grams(train_sheets)
        self._cache = {}
        return self

    def logp_sheet(self, lines):
        out = 0.0
        for line in lines:
            for c, w in self._classify(line):
                key = (c, w)
                if key not in self._cache:
                    pg = 2 ** self.gram.logp_word(w)
                    pcw = 2 ** self.per[c].logp_word(w) if c in self.per else pg
                    p = self.b * pcw + (1 - self.b) * pg
                    self._cache[key] = math.log2(p) if p > 0 else -50
                out += self._cache[key]
        return out

    def n_params(self):
        return {"global_grammar_cells": self.gram.n_params(),
                "per_class_grammar_cells": {c: g.n_params() for c, g in self.per.items()},
                "interpolation_b": self.b}
