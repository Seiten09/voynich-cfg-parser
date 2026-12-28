#!/usr/bin/env python3
"""
audit_table1.py
Folio-Level & Quire-Level Table 1 Audit Script for the Currier-Stolfi-CFG (v2.1.1)
Voynich Manuscript Operational Grammar.

Audits flagship folio benchmarks (including Folio 1r, the 71-token Folio 33r mode
switch, Folio 78r hydraulic pools, Folio 85v-86r mandala, and Quire 20 star recipes)
or parses an external IVTFF corpus file (ZL3b-n.txt) folio by folio.

Author: Erik Catalan (https://orcid.org/0009-0009-2218-6583)
Repository: https://github.com/Seiten09/voynich-cfg-parser
License: MIT

Usage:
    python3 audit_table1.py
    python3 audit_table1.py --corpus path/to/ZL3b-n.txt --transcriber H
"""

import argparse
import os
import re
from collections import OrderedDict
from typing import Dict, List

from voynich_cfg_parser import classify_currier_mode, clean_token

FLAGSHIP_FOLIOS = OrderedDict([
    (
        "Folio 1r (Quire 1 Opening)",
        "fachys ykal ar ataiin shol shory cthres y kor sholdy "
        "sory ckhar or y kair chtaiin shar are cthar cthar dan "
        "syaiir sheky or ykaiin shod cthoary cthes daraiin sa "
        "pcheol cthor cphol cheody dain cthor s dain sholdy"
    ),
    (
        "Folio 33r (Quire 5 Switch, 71-Token Benchmark)",
        "pcheol cthor cphol cheody qokchdy dain cthor s dain ctheey "
        "qokedy shedy qokain shedy chcthy qokedy otedy qotedy dar chedy "
        "qokeedy sholdy qokedy shedy chedy qokaiin dain cthor s chedy "
        "otedy qotedy chedy qokedy shedy chdy qokain chedy dain shol "
        "qokedy shedy qokedy chedy otedy qokaiin shedy chcthy qokedy "
        "dain ctheey qokedy shedy chedy qokain shedy otedy qokedy "
        "shol chol dain cthor s dain sholdy qokedy shedy chedy "
        "qokain shedy sholdy"
    ),
    (
        "Folio 57v & Zodiac Rings (Quire 9-12 Bridges)",
        "otaly okeody otal okaiin okary okeeos okeoly okody "
        "osary otalam otaldy otary otoly otedy otaiin okal "
        "qokaiin otedy otaly okeody okaiin otary otoly"
    ),
    (
        "Folio 78r & 80r (Quire 13 Purification Pools)",
        "qokedy shedy qokain shedy chcthy qokedy dain cthor dain "
        "chedy qokeedy sholdy okolo opor qokedy shedy chedy "
        "qokaiin shedy otedy qotedy chedy sholdy"
    ),
    (
        "Folios 85v-86r (Quire 14 Nine-Sphere Mandala)",
        "otedy otaiin qokedy shedy dain chedy otedy qotedy "
        "otaiin shedy qokeedy dain otedy sholdy"
    ),
    (
        "Folio 103r (Quire 20 Star-Indexed Recipes)",
        "pchedy qokedy chol shol dain shedy qokedy otedy sholdy "
        "polaiin qokedy chedy dain otaly shedy qokeedy sholdy "
        "fchedy qokedy shedy dain chedy qokain sholdy"
    ),
])


def clean_ivtff_line(text: str) -> List[str]:
    text = re.sub(r"<![^>]*>", "", text)
    text = re.sub(r"<[^>]*>", "", text)
    text = re.sub(r"\[[^\]]*\]", "", text)
    text = re.sub(r"\{[^}]*\}", "", text)
    raw_words = re.split(r"[.\s,=+-]+", text)
    return [clean_token(w) for w in raw_words if clean_token(w)]


def load_ivtff_by_folio(filepath: str, transcriber: str = "H") -> Dict[str, List[str]]:
    if not os.path.isfile(filepath):
        raise FileNotFoundError(f"Corpus file not found: {filepath}")

    folios: Dict[str, List[str]] = OrderedDict()
    fallback_folios: Dict[str, List[str]] = OrderedDict()
    tag_pattern = re.compile(r"^<(f\d+[rv]\d*)\.[^>]+;([A-Za-z0-9])>\s*(.*)$")

    with open(filepath, "r", encoding="utf-8", errors="replace") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            m = tag_pattern.match(line)
            if m:
                folio_id, code, text_part = m.group(1), m.group(2), m.group(3)
                toks = clean_ivtff_line(text_part)
                if code == transcriber:
                    folios.setdefault(folio_id, []).extend(toks)
                fallback_folios.setdefault(folio_id, []).extend(toks)

    return folios if folios else fallback_folios


def print_audit_table(sections: Dict[str, List[str]]) -> None:
    header = (
        f"| {'Section / Folio':<46} | {'Tokens':>6} | {'Strict CFG %':>12} | "
        f"{'P_-dy':>7} | {'P_qo-':>7} | {'Detected Currier Regime':<27} |"
    )
    sep = (
        "|" + "-" * 48 + "|" + "-" * 8 + "|" + "-" * 14 + "|"
        + "-" * 9 + "|" + "-" * 9 + "|" + "-" * 29 + "|"
    )
    print(header)
    print(sep)
    for label, tokens in sections.items():
        stats = classify_currier_mode(tokens)
        print(
            f"| {label:<46} | {stats['total_tokens']:>6} | "
            f"{stats['cfg_compliance_pct']:>11.2f}% | "
            f"{stats['p_dy_pct']:>6.2f}% | {stats['p_qo_pct']:>6.2f}% | "
            f"{stats['currier_regime']:<27} |"
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate Table 1 folio-level CFG and Currier regime audit metrics."
    )
    parser.add_argument(
        "--corpus",
        type=str,
        default=None,
        help="Optional path to IVTFF transliteration file (e.g., ZL3b-n.txt).",
    )
    parser.add_argument(
        "--transcriber",
        type=str,
        default="H",
        help="IVTFF transcriber code to audit (default: 'H').",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=25,
        help="Max number of folios to print when auditing an external corpus (default: 25).",
    )
    args = parser.parse_args()

    if args.corpus:
        folio_map = load_ivtff_by_folio(args.corpus, transcriber=args.transcriber)
        sliced = OrderedDict(list(folio_map.items())[: args.limit])
        print_audit_table(sliced)
    else:
        sections = OrderedDict(
            (label, [clean_token(w) for w in text.split() if clean_token(w)])
            for label, text in FLAGSHIP_FOLIOS.items()
        )
        print_audit_table(sections)


if __name__ == "__main__":
    main()
