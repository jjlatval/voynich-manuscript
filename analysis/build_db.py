#!/usr/bin/env python3
"""
build_db.py — Load the parsed corpus into SQLite (corpus.db) for analysis +
experiment tracking. Rebuildable from TSVs at any time; the DB is a cache, the
TSVs (and ZL3b-n.txt behind them) are the source of truth.

Tables: pages, lines, words (mirroring the TSVs, with derived columns
register/clean/in_dev), and experiments (append-only run log).

Run: .venv/bin/python analysis/build_db.py
"""

import csv
import re
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "corpus.db"
EVA_WORD = re.compile(r"^[a-z]+$")


def main():
    if DB.exists():
        DB.unlink()
    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.executescript("""
    CREATE TABLE pages (
        folio TEXT PRIMARY KEY, quire TEXT, page_in_quire TEXT,
        illustration TEXT, language TEXT, hand TEXT, raw_vars TEXT,
        in_dev INTEGER NOT NULL
    );
    CREATE TABLE lines (
        folio TEXT, locus TEXT, locus_type TEXT, register TEXT,
        para_start INTEGER, uncertain_space_in_line INTEGER,
        n_words INTEGER, text TEXT, quire TEXT, page_in_quire TEXT,
        illustration TEXT, language TEXT, hand TEXT
    );
    CREATE TABLE words (
        word TEXT, folio TEXT, locus TEXT, locus_type TEXT, register TEXT,
        pos_in_line INTEGER, line_len INTEGER, line_initial INTEGER,
        line_final INTEGER, flags TEXT, clean INTEGER,
        quire TEXT, page_in_quire TEXT, illustration TEXT,
        language TEXT, hand TEXT, in_dev INTEGER NOT NULL
    );
    CREATE TABLE experiments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        started_at TEXT DEFAULT (datetime('now')),
        phase TEXT, name TEXT, script TEXT, params_json TEXT,
        scope TEXT CHECK (scope IN ('dev', 'full', 'vault')),
        results_json TEXT, notes TEXT
    );
    """)

    dev = {r["folio"] for r in csv.DictReader(open(ROOT / "dev_folios.tsv"), delimiter="\t")}

    pages = list(csv.DictReader(open(ROOT / "pages.tsv"), delimiter="\t"))
    cur.executemany(
        "INSERT INTO pages VALUES (?,?,?,?,?,?,?,?)",
        [(p["folio"], p["quire"], p["page_in_quire"], p["illustration"],
          p["language"], p["hand"], p["raw_vars"], int(p["folio"] in dev))
         for p in pages])

    lines = list(csv.DictReader(open(ROOT / "lines.tsv"), delimiter="\t"))
    cur.executemany(
        "INSERT INTO lines VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [(l["folio"], l["locus"], l["locus_type"],
          l["locus_type"][1] if len(l["locus_type"]) > 1 else "?",
          int(l["para_start"]), int(l["uncertain_space_in_line"]),
          int(l["n_words"]), l["text"], l["quire"], l["page_in_quire"],
          l["illustration"], l["language"], l["hand"]) for l in lines])

    words = list(csv.DictReader(open(ROOT / "words.tsv"), delimiter="\t"))
    cur.executemany(
        "INSERT INTO words VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [(w["word"], w["folio"], w["locus"], w["locus_type"],
          w["locus_type"][1] if len(w["locus_type"]) > 1 else "?",
          int(w["pos_in_line"]), int(w["line_len"]), int(w["line_initial"]),
          int(w["line_final"]), w["flags"],
          int(w["flags"] == "" and bool(EVA_WORD.match(w["word"]))),
          w["quire"], w["page_in_quire"], w["illustration"],
          w["language"], w["hand"], int(w["folio"] in dev)) for w in words])

    cur.executescript("""
    CREATE INDEX idx_words_word ON words(word);
    CREATE INDEX idx_words_folio ON words(folio);
    CREATE INDEX idx_words_scope ON words(in_dev, register, clean);
    CREATE INDEX idx_words_meta ON words(language, hand, illustration);
    CREATE INDEX idx_lines_folio ON lines(folio);
    """)
    con.commit()
    for t in ("pages", "lines", "words"):
        n = cur.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
        print(f"{t}: {n} rows")
    print("dev clean text tokens:",
          cur.execute("SELECT count(*) FROM words WHERE in_dev=1 AND register='P' AND clean=1")
          .fetchone()[0])
    con.close()


if __name__ == "__main__":
    main()
