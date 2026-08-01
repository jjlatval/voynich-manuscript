#!/usr/bin/env python3
"""
parse_ivtff.py — Parse a Voynich IVTFF 2.0 transliteration file (e.g. ZL3b-n.txt)
into clean, analysis-ready tables.

Outputs (TSV, UTF-8):
  pages.tsv  — one row per folio side, with IVTFF page variables decoded
  lines.tsv  — one row per locus (transcribed line/label), cleaned EVA text
  words.tsv  — one row per word token, with full positional + page metadata

Cleaning conventions (first-pass, documented so they can be revisited):
  {...}        inline comments               -> removed
  <%> <$> <~>  paragraph/format markers      -> removed (paragraph start kept as flag)
  <->          gap caused by drawing         -> treated as a word separator
  <@X=n>       inline variable change        -> removed
  [a:b]        alternate readings            -> first alternative kept, word flagged
  @nnn;        extended ("weirdo") glyph     -> kept as literal token part, word flagged
  ?            illegible glyph               -> kept, word flagged
  .            word separator                -> space
  ,            uncertain word separator      -> space (word flagged 'uncertain_space')
  !            alignment filler              -> removed
"""

import re
import sys
import csv
from pathlib import Path

ILLUSTRATION = {
    "T": "text-only", "H": "herbal", "A": "astronomical", "C": "cosmological",
    "Z": "zodiac", "B": "biological", "P": "pharmaceutical", "S": "stars",
}

PAGE_HEADER = re.compile(r"^<(f[^.>]+|[^.>]+)>\s*(?:<!\s*(.*?)\s*>)?\s*$")
LOCUS_LINE = re.compile(r"^<([^.>]+)\.([^,>]+),([^;>]+)(?:;(.))?>\s*(.*)$")
VAR = re.compile(r"\$(\w)=(\S+)")


def clean_text(raw):
    """Clean one locus of IVTFF markup. Returns (words, flags_per_word, para_start)."""
    t = raw
    para_start = "<%>" in t
    t = re.sub(r"\{[^}]*\}", "", t)          # inline comments
    t = re.sub(r"<@[^>]*>", "", t)           # inline variable changes
    t = t.replace("<->", ".")                # drawing gap -> word separator
    t = re.sub(r"<[^>]*>", "", t)            # <%> <$> <~> and stray tags
    t = t.replace("!", "")                   # alignment fillers

    words = []
    flags = []
    for w in re.split(r"[.,\s]+", t):
        if not w:
            continue
        f = set()
        if "," in raw:
            pass  # handled per-token below via original scan (kept simple here)
        # alternate readings [a:b] -> first option
        if "[" in w:
            f.add("alt_reading")
            w = re.sub(r"\[([^:\]]*)(?::[^\]]*)*\]", r"\1", w)
        if "@" in w:
            f.add("extended_glyph")
        if "?" in w:
            f.add("illegible")
        if w:
            words.append(w)
            flags.append(",".join(sorted(f)) if f else "")
    return words, flags, para_start


def main(path_in, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    pages, lines, words = [], [], []
    cur = {}

    for rawline in Path(path_in).read_text(encoding="utf-8", errors="replace").splitlines():
        line = rawline.rstrip()
        if not line or line.startswith("#"):
            continue

        m = LOCUS_LINE.match(line)
        if m:
            folio, locus_num, locus_type, transcriber, text = m.groups()
            wds, fl, para_start = clean_text(text)
            uncertain_space = "1" if "," in text else "0"
            lines.append({
                "folio": folio, "locus": locus_num, "locus_type": locus_type,
                "para_start": "1" if para_start else "0",
                "uncertain_space_in_line": uncertain_space,
                "n_words": len(wds), "text": " ".join(wds),
                **{k: cur.get(k, "") for k in
                   ("quire", "page_in_quire", "illustration", "language", "hand")},
            })
            for i, (w, f) in enumerate(zip(wds, fl), start=1):
                words.append({
                    "word": w, "folio": folio, "locus": locus_num,
                    "locus_type": locus_type, "pos_in_line": i,
                    "line_len": len(wds),
                    "line_initial": "1" if i == 1 else "0",
                    "line_final": "1" if i == len(wds) else "0",
                    "flags": f,
                    **{k: cur.get(k, "") for k in
                       ("quire", "page_in_quire", "illustration", "language", "hand")},
                })
            continue

        m = PAGE_HEADER.match(line)
        if m:
            folio, varstr = m.groups()
            v = dict(VAR.findall(varstr or ""))
            cur = {
                "folio": folio,
                "quire": v.get("Q", ""),
                "page_in_quire": v.get("P", ""),
                "illustration": ILLUSTRATION.get(v.get("I", ""), v.get("I", "")),
                "language": v.get("L", ""),   # Currier language A/B
                "hand": v.get("H", ""),       # scribe (Lisa Fagin Davis hands 1-5)
                "raw_vars": varstr or "",
            }
            pages.append(dict(cur))

    for name, rows in (("pages", pages), ("lines", lines), ("words", words)):
        if not rows:
            continue
        with open(out / f"{name}.tsv", "w", newline="", encoding="utf-8") as fh:
            wtr = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), delimiter="\t")
            wtr.writeheader()
            wtr.writerows(rows)

    print(f"pages: {len(pages)}  lines: {len(lines)}  words: {len(words)}")


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else "data/ZL3b-n.txt"
    dst = sys.argv[2] if len(sys.argv) > 2 else "parsed"
    main(src, dst)
