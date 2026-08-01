#!/usr/bin/env python3
"""
make_vault.py — Deterministic stratified dev/vault split of the Voynich corpus.

Splits at the PHYSICAL SHEET level (recto+verso together; foldout panels together;
f85/f86/fRos = one sheet) so no writing surface straddles the boundary. Strata are
(section = illustration type, scribe = hand), each unit assigned the token-weighted
majority values of its pages. Within each stratum, units are ranked by
SHA256("MS408-vault-v1:" + unit) and the top ~20% by unit count are vaulted —
never an entire stratum, never anything from a single-unit stratum.

Run: .venv/bin/python analysis/make_vault.py
Outputs: vault_folios.tsv, dev_folios.tsv (one row per folio side), VAULT.md appendix
printed to stdout (checksums).
"""

import csv
import hashlib
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEED = "MS408-vault-v1"
TARGET = 0.20


def physical_unit(folio):
    if folio == "fRos" or re.match(r"f8[56]\b", folio) or re.match(r"f8[56][rv]", folio):
        return "f85-86"
    m = re.match(r"f(\d+)", folio)
    assert m, f"unparseable folio name: {folio}"
    return f"f{m.group(1)}"


def main():
    pages = list(csv.DictReader(open(ROOT / "pages.tsv"), delimiter="\t"))
    words = list(csv.DictReader(open(ROOT / "words.tsv"), delimiter="\t"))
    tokens_per_folio = Counter(w["folio"] for w in words)

    units = defaultdict(list)
    for p in pages:
        units[physical_unit(p["folio"])].append(p)

    unit_info = {}
    for u, plist in sorted(units.items()):
        weights = defaultdict(float)
        for p in plist:
            weights[(p["illustration"], p["hand"])] += tokens_per_folio.get(p["folio"], 0)
        # token-weighted majority stratum; deterministic tie-break by stratum name
        stratum = max(sorted(weights), key=lambda k: weights[k])
        unit_info[u] = {
            "folios": [p["folio"] for p in plist],
            "stratum": stratum,
            "tokens": sum(tokens_per_folio.get(p["folio"], 0) for p in plist),
        }

    strata = defaultdict(list)
    for u, info in unit_info.items():
        strata[info["stratum"]].append(u)

    vault_units = []
    for stratum, ulist in sorted(strata.items()):
        # strata with n<=2 sheets stay entirely in dev; n==3 contributes exactly 1
        # (33%, above the 20% target — accepted for stratum coverage); n>=4
        # contributes round(0.2*n), at least 1, capped at n-1
        n = len(ulist)
        k = round(TARGET * n)
        if n >= 2 and k == 0:
            k = 1 if n >= 4 else 0
        k = min(k, n - 1)
        if k <= 0:
            continue
        ranked = sorted(ulist, key=lambda u: hashlib.sha256(f"{SEED}:{u}".encode()).hexdigest())
        vault_units.extend(ranked[:k])

    vault_units = sorted(vault_units, key=lambda u: unit_info[u]["folios"][0])
    vault_set = set(vault_units)

    rows_v, rows_d = [], []
    for u, info in sorted(unit_info.items()):
        target = rows_v if u in vault_set else rows_d
        for f in info["folios"]:
            target.append({
                "folio": f, "unit": u,
                "stratum_section": info["stratum"][0], "stratum_hand": info["stratum"][1],
                "unit_tokens": info["tokens"],
            })

    for name, rows in (("vault_folios.tsv", rows_v), ("dev_folios.tsv", rows_d)):
        with open(ROOT / name, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), delimiter="\t")
            w.writeheader()
            w.writerows(rows)

    tot_tok = sum(i["tokens"] for i in unit_info.values())
    v_tok = sum(unit_info[u]["tokens"] for u in vault_set)
    print(f"units: {len(unit_info)} total, {len(vault_set)} vaulted "
          f"({len(vault_set)/len(unit_info):.1%} of units)")
    print(f"folio sides: {len(rows_v)} vault / {len(rows_d)} dev "
          f"({len(rows_v)/(len(rows_v)+len(rows_d)):.1%})")
    print(f"tokens: {v_tok} vault / {tot_tok} total ({v_tok/tot_tok:.1%})")
    print("\nvault units by stratum:")
    by_s = defaultdict(list)
    for u in vault_set:
        by_s[unit_info[u]["stratum"]].append(u)
    for s in sorted(by_s):
        n_str = len(strata[s])
        print(f"  {s[0] or '(none)'} / hand {s[1] or '(none)'}: "
              f"{len(by_s[s])}/{n_str} units -> {sorted(by_s[s])}")
    empty = [s for s in strata if s not in by_s]
    print(f"strata with no vault unit (too small): "
          f"{[(f'{s[0]}/h{s[1]}', len(strata[s])) for s in sorted(empty)]}")
    for name in ("vault_folios.tsv", "dev_folios.tsv"):
        h = hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
        print(f"sha256 {name}: {h}")


if __name__ == "__main__":
    main()
