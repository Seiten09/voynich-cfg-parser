#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""
audit_table1.py
Folio-Level & Quire-Level Table 1 Audit Script for the Currier-Stolfi-CFG (v4.1.0)
Voynich Manuscript Operational Grammar.

Audits flagship folio benchmarks (including Folio 1r, the 71-token Folio 33r mode
switch, Folio 78r hydraulic pools, Folio 85v-86r mandala, and Quire 20 star recipes)
or parses a transcriber-labelled IVTFF corpus file folio by folio.

Author: Erik Catalan (https://orcid.org/0009-0009-2218-6583)
Repository: https://github.com/Seiten09/voynich-cfg-parser
License: MIT

Usage:
    python3 audit_table1.py
    python3 audit_table1.py --corpus path/to/transcriptions.ivtff --transcriber H
"""

import argparse
import os
from collections import OrderedDict
from typing import Dict, List

from ivtff import load_ivtff, parse_ivtff
from run_manifest import (
    create_run_manifest,
    read_utf8_file,
    sha256_text,
    write_run_manifest,
)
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


def load_ivtff_by_folio(filepath: str, transcriber: str = "H") -> Dict[str, List[str]]:
    """Load selected-transcriber tokens grouped by folio from IVTFF."""
    return load_ivtff(filepath, transcriber=transcriber)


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
        help="Optional path to a transcriber-labelled IVTFF file.",
    )
    parser.add_argument(
        "--transcriber",
        type=str,
        help="IVTFF transcriber code to audit (default: 'H').",
    )
    parser.add_argument(
        "--limit",
        type=int,
        help="Max number of folios to print when auditing an external corpus (default: 25).",
    )
    parser.add_argument(
        "--manifest",
        help="Write a JSON provenance manifest for this run.",
    )
    args = parser.parse_args()

    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be at least 1")
    if args.transcriber is not None and not args.transcriber:
        parser.error("--transcriber must be a non-empty code")
    if args.corpus is None and args.transcriber is not None:
        parser.error("--transcriber requires --corpus")
    if args.corpus is None and args.limit is not None:
        parser.error("--limit requires --corpus")

    input_transcriber = None
    input_name = args.corpus
    if args.corpus is not None:
        try:
            corpus_text, input_sha256 = read_utf8_file(args.corpus)
            input_transcriber = (
                args.transcriber if args.transcriber is not None else "H"
            )
            folio_map = parse_ivtff(corpus_text, transcriber=input_transcriber)
        except (OSError, UnicodeError, ValueError) as exc:
            parser.error(str(exc))
        limit = args.limit if args.limit is not None else 25
        sliced = OrderedDict(list(folio_map.items())[:limit])
        effective_limit = limit
        input_kind = "file"
    else:
        sections = OrderedDict(
            (label, [clean_token(w) for w in text.split() if clean_token(w)])
            for label, text in FLAGSHIP_FOLIOS.items()
        )
        sliced = sections
        effective_limit = None
        input_kind = "built-in"
        input_name = None
        source_text = "\n".join(
            f"{label}\t{text}" for label, text in FLAGSHIP_FOLIOS.items()
        )
        input_sha256 = sha256_text(source_text)

    if args.manifest is not None:
        implementation_files = [
            __file__,
            os.path.join(os.path.dirname(__file__), "ivtff.py"),
            os.path.join(os.path.dirname(__file__), "voynich_cfg_parser.py"),
            os.path.join(os.path.dirname(os.path.dirname(__file__)), "ruleset.cfg"),
        ]
        try:
            manifest = create_run_manifest(
                program_path=__file__,
                input_kind=input_kind,
                input_sha256=input_sha256,
                input_name=input_name,
                transcriber=input_transcriber,
                options={"limit": effective_limit},
                source_paths=implementation_files,
            )
            write_run_manifest(
                args.manifest,
                manifest,
                protected_paths=implementation_files
                + ([input_name] if input_kind == "file" and input_name else []),
            )
        except (OSError, ValueError) as exc:
            parser.error(f"unable to write --manifest file: {exc}")

    print_audit_table(sliced)


if __name__ == "__main__":
    main()
