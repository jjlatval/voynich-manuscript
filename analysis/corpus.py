#!/usr/bin/env python3
"""
corpus.py — The canonical corpus loader. ALL exploratory/modeling code imports this.

load_dev() is the default and only returns dev-scope rows. load_full() requires an
explicit unseal reason and prints a warning suitable for the VAULT.md unsealing log;
outside battery/parser code, calling it is a protocol violation (HYPOTHESES.md §7.4).
"""

import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVA_WORD = re.compile(r"^[a-z]+$")


def _read(name):
    with open(ROOT / name, newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def _annotate(words, lines):
    for w in words:
        w["register"] = w["locus_type"][1] if len(w["locus_type"]) > 1 else "?"
        w["clean"] = w["flags"] == "" and bool(EVA_WORD.match(w["word"]))
    for l in lines:
        l["register"] = l["locus_type"][1] if len(l["locus_type"]) > 1 else "?"
    return words, lines


def dev_folios():
    return {r["folio"] for r in _read("dev_folios.tsv")}


def load_dev():
    """Dev-scope corpus: (words, lines, pages). Use this."""
    dev = dev_folios()
    words, lines = _annotate(_read("words.tsv"), _read("lines.tsv"))
    return ([w for w in words if w["folio"] in dev],
            [l for l in lines if l["folio"] in dev],
            [p for p in _read("pages.tsv") if p["folio"] in dev])


def load_full(unseal_reason=None):
    """Full corpus including vault folios. Requires an explicit reason; every call
    outside battery/parser code must be logged in VAULT.md's unsealing log."""
    if not unseal_reason:
        raise PermissionError(
            "load_full() touches vault folios. Pass unseal_reason='...' and log the "
            "event in VAULT.md, or use load_dev(). See HYPOTHESES.md §2 / §7.4.")
    print(f"[VAULT ACCESS] full-corpus load: {unseal_reason} — log this in "
          f"VAULT.md's unsealing log if used beyond the closed literature list.",
          file=sys.stderr)
    words, lines = _annotate(_read("words.tsv"), _read("lines.tsv"))
    return words, lines, _read("pages.tsv")
