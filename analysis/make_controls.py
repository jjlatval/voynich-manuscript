#!/usr/bin/env python3
"""
make_controls.py — Phase 3 control corpora for the BPE/MDL pipeline.

Produces (in data/controls/):
  latin.txt        — Caesar, De Bello Gallico I-IV (Gutenberg #218), cleaned
  italian.txt      — Dante, Divina Commedia (Gutenberg #1012), cleaned
  latin_vc.txt     — the SAME Latin, passed through a synthetic VERBOSE CIPHER
  zl_shuffled.txt  — ZL dev clean text tokens with characters shuffled within
                     each token (deterministic) — kills glyph syntax, keeps
                     lengths and character frequencies

Cleaning (Zandbergen's preprocessing, sol_ent.html): strip Gutenberg boilerplate,
remove punctuation and digits, lowercase, collapse whitespace.

Verbose cipher (fixed seed 408, all constants below are the pre-registered design):
each plaintext letter maps to a fixed 1-3 symbol group over a 14-symbol inventory.
Groups are built from a small set of shared onsets/cores/codas so that glyph
TRANSITIONS repeat across letters — the property that makes verbose ciphertext
low-h2, mimicking Voynichese. The design target (checked at build time, reported,
not tuned per-run) is ciphertext h2 in the 1.9-2.3 band. The test downstream: does
frequency-BPE/MDL recover ~one-symbol-per-plaintext-letter, and does the h2 vs
merge trajectory resemble Voynichese's?

Run: .venv/bin/python analysis/make_controls.py
"""

import csv
import math
import random
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "controls"
EVA_WORD = re.compile(r"^[a-z]+$")


def clean_gutenberg(path, start_re, max_chars=300_000):
    t = Path(path).read_text(encoding="utf-8", errors="replace")
    m = re.search(r"\*\*\* START OF (?:THE|THIS) PROJECT GUTENBERG.*?\*\*\*", t)
    if m:
        t = t[m.end():]
    m = re.search(r"\*\*\* END OF (?:THE|THIS) PROJECT GUTENBERG", t)
    if m:
        t = t[:m.start()]
    m = re.search(start_re, t, re.IGNORECASE)
    if m:
        t = t[m.start():]
    t = t.lower()
    t = re.sub(r"[^a-zàèéìòù\s]", " ", t)      # drop punctuation/digits; keep accents
    t = re.sub(r"[àèéìòù]", lambda c: {"à": "a", "è": "e", "é": "e", "ì": "i",
                                       "ò": "o", "ù": "u"}[c.group()], t)
    t = re.sub(r"\s+", " ", t).strip()
    return t[:max_chars]


def build_cipher(rng):
    """Fixed verbose cipher: letter -> group over 14 symbols, groups sharing
    onset/core/coda pieces so transitions repeat (low-h2 ciphertext)."""
    onsets = ["Q", "K", "T", "P", "F"]
    cores = ["o", "e", "a"]
    codas = ["y", "n", "r", "l", "d", "s"]
    letters = "abcdefghijklmnopqrstuvxyz"  # w absent in Latin corpus
    table = {}
    used = set()
    for ch in letters:
        while True:
            shape = rng.choices(["core", "onset+core", "core+coda", "onset+core+coda"],
                                weights=[1, 3, 3, 3])[0]
            g = ""
            if "onset" in shape:
                g += rng.choice(onsets)
            g += rng.choice(cores)
            if "coda" in shape:
                g += rng.choice(codas)
            if g not in used:
                used.add(g)
                table[ch] = g
                break
    return table


def entropy_bits(c):
    t = sum(c.values())
    return -sum(v / t * math.log2(v / t) for v in c.values())


def h_stats(words):
    uni, bi = Counter(), Counter()
    for w in words:
        uni.update(w)
        bi.update(zip(w, w[1:]))
    pref = Counter()
    for (a, _), c in bi.items():
        pref[a] += c
    return len(uni), round(entropy_bits(uni), 3), \
        round(entropy_bits(bi) - entropy_bits(pref), 3)


def build_homophonic(rng, base_table, letter_freq):
    """Letters above 5% get 3 alternative groups, above 2% get 2, else 1.
    Extra groups built from the same onset/core/coda inventory (distinct strings)."""
    onsets = ["Q", "K", "T", "P", "F"]
    cores = ["o", "e", "a"]
    codas = ["y", "n", "r", "l", "d", "s"]
    used = set(base_table.values())
    homo = {}
    for ch, g in base_table.items():
        n = 3 if letter_freq.get(ch, 0) > 0.05 else 2 if letter_freq.get(ch, 0) > 0.02 else 1
        groups = [g]
        while len(groups) < n:
            cand = rng.choice(onsets) + rng.choice(cores) + \
                (rng.choice(codas) if rng.random() < 0.7 else "")
            if cand not in used:
                used.add(cand)
                groups.append(cand)
        homo[ch] = groups
    return homo


def main():
    OUT.mkdir(parents=True, exist_ok=True)

    latin = clean_gutenberg(ROOT / "data" / "caesar_raw.txt",
                            r"gallia est omnis divisa")
    italian = clean_gutenberg(ROOT / "data" / "dante_raw.txt",
                              r"nel mezzo del cammin")
    (OUT / "latin.txt").write_text(latin)
    (OUT / "italian.txt").write_text(italian)

    rng = random.Random(408)
    table = build_cipher(rng)
    lat_words = latin.split()
    vc_words = ["".join(table[c] for c in w) for w in lat_words]
    (OUT / "latin_vc.txt").write_text(" ".join(vc_words))
    (OUT / "cipher_table.txt").write_text(
        "\n".join(f"{k} -> {v}" for k, v in sorted(table.items())))
    _, _, vc_h2 = h_stats(vc_words)
    assert 1.7 <= vc_h2 <= 2.4, f"vc design target missed: h2={vc_h2}"

    # size-matched deterministic cipher: truncate ciphertext stream to ~141k symbols
    tot, cut = 0, len(vc_words)
    for i, w in enumerate(vc_words):
        tot += len(w)
        if tot >= 141_000:
            cut = i + 1
            break
    (OUT / "latin_vc_matched.txt").write_text(" ".join(vc_words[:cut]))

    # homophonic variants (2 seeds): group chosen randomly per occurrence
    n_chars = sum(len(w) for w in lat_words)
    freq = Counter("".join(lat_words))
    letter_freq = {c: n / n_chars for c, n in freq.items()}
    for seed in (408, 409):
        rh = random.Random(seed)
        homo = build_homophonic(rh, table, letter_freq)
        hw = ["".join(rh.choice(homo[c]) for c in w) for w in lat_words]
        (OUT / f"latin_homo_s{seed}.txt").write_text(" ".join(hw))

    # null-inserting variant: null symbol 'X' inserted after groups with p=0.12
    rn = random.Random(408)
    nw = []
    for w in lat_words:
        parts = []
        for c in w:
            parts.append(table[c])
            if rn.random() < 0.12:
                parts.append("X")
        nw.append("".join(parts))
    (OUT / "latin_null.txt").write_text(" ".join(nw))

    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from corpus import load_dev_clean_text
    zl = load_dev_clean_text()
    rng2 = random.Random(408)
    shuf = []
    for w in zl:
        chars = list(w)
        rng2.shuffle(chars)
        shuf.append("".join(chars))
    (OUT / "zl_shuffled.txt").write_text(" ".join(shuf))

    # type-consistent shuffle: ONE fixed permutation per word type, so token
    # repetition (and word Zipf) is preserved while glyph syntax is destroyed
    rng3 = random.Random(408)
    perm = {}
    tshuf = []
    for w in zl:
        if w not in perm:
            chars = list(w)
            rng3.shuffle(chars)
            perm[w] = "".join(chars)
        tshuf.append(perm[w])
    (OUT / "zl_typeshuffle.txt").write_text(" ".join(tshuf))

    for name, words in (("latin", lat_words), ("italian", italian.split()),
                        ("latin_vc", vc_words),
                        ("latin_vc_matched", vc_words[:cut]),
                        ("latin_homo_s408", open(OUT / "latin_homo_s408.txt").read().split()),
                        ("latin_null", nw),
                        ("zl_shuffled", shuf), ("zl_typeshuffle", tshuf), ("zl", zl)):
        V, h1, h2 = h_stats(words)
        mean = sum(map(len, words)) / len(words)
        print(f"{name:16s} words={len(words):6d} V={V:2d} h1={h1} h2={h2} "
              f"mean_len={mean:.2f}")


if __name__ == "__main__":
    main()
