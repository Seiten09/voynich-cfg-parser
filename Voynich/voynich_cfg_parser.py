#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""
voynich_cfg_parser.py (v4.1.0)
Deterministic Six-Slot Context-Free Grammar (CFG) Parser and Algorithmic Currier
Language A/B Threshold Classifier for Beinecke MS 408 (The Voynich Manuscript).

Author: Erik Catalan (https://orcid.org/0009-0009-2218-6583)
Repository: https://github.com/Seiten09/voynich-cfg-parser
License: MIT
"""

import argparse
import contextlib
import io
import json
import os
import re
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional

from run_manifest import (
    read_utf8_file,
    sha256_text,
)

PREFIXES = ("qo", "o", "y", "d", "a")
MANTLES = ("c", "s", "l")
GALLOWS = ("cfh", "cph", "ckh", "cth", "ch", "sh", "f", "p", "k", "t")
CORES = (
    "eeo", "eol", "eor", "achy", "aiin", "ain",
    "ore", "re",
    "ol", "or", "al", "ar",
    "ee", "eo", "e", "a", "o"
)
TALLIES = ("iii", "ii", "i", "r", "l")
SUFFIXES = ("dy", "am", "y", "s", "m", "n", "ny")

STANDALONE_DELIMITERS = {"s", "o", "y"}

ZODIAC_PHARMA_BRIDGES = {
    "otaly", "okeody", "otal", "okaiin", "okary",
    "okeeos", "okeoly", "okody", "osary", "otalam",
    "otaldy", "otary", "otoly"
}

CFG_REGEX = re.compile(
    rf"^(?P<prefix>{'|'.join(PREFIXES)})?"
    rf"(?P<mantle>{'|'.join(MANTLES)})?"
    rf"(?P<gallows>{'|'.join(GALLOWS)})?"
    rf"(?P<core>{'|'.join(CORES)})"
    rf"(?P<tally>{'|'.join(TALLIES)})?"
    rf"(?P<suffix>{'|'.join(sorted(SUFFIXES, key=len, reverse=True))})?$"
)


@dataclass
class TokenParse:
    token: str
    is_valid_cfg: bool
    status: str
    prefix: Optional[str] = None
    mantle: Optional[str] = None
    gallows: Optional[str] = None
    core: Optional[str] = None
    tally: Optional[str] = None
    suffix: Optional[str] = None
    is_bridge: bool = False
    failure_reason: Optional[str] = None


def clean_token(raw_token: str) -> str:
    return re.sub(r"[^a-zA-Z]", "", raw_token).lower()


def is_valid_cfg_match(token: str) -> bool:
    """
    Enforce six-slot CFG compliance with the strict Core-Required Guard.
    Standalone boundary delimiters ('s', 'o', 'y') return False.
    """
    t = clean_token(token)
    if not t or t in STANDALONE_DELIMITERS:
        return False
    m = CFG_REGEX.match(t)
    if not m:
        return False
    return bool(m.group("core"))


def diagnose_failure(token: str) -> str:
    """Classify a failed match by the furthest reachable grammar stage."""
    positions = {0}
    reached = []
    for options in (PREFIXES, MANTLES, GALLOWS, CORES, TALLIES, SUFFIXES):
        matched = {pos + len(option) for pos in positions for option in options
                   if token.startswith(option, pos)}
        reached.append(bool(matched))
        positions = matched if options is CORES else positions | matched
    if reached[3]:
        return "invalid_suffix_transition"
    if reached[2]:
        return "invalid_core_transition"
    if reached[0] or reached[1]:
        return "invalid_gallows_transition"
    if token and token[0] not in {option[0] for options in (PREFIXES, MANTLES, GALLOWS, CORES)
                                  for option in options}:
        return "invalid_prefix_transition"
    return "invalid_core_transition"


def parse_token(raw_token: str) -> TokenParse:
    t = clean_token(raw_token)
    if not t:
        return TokenParse(token=raw_token, is_valid_cfg=False, status="EMPTY",
                          failure_reason="empty_token")

    if t in STANDALONE_DELIMITERS:
        return TokenParse(
            token=t,
            is_valid_cfg=False,
            status="STANDALONE_DELIMITER_UNMAPPED_OUTLIER",
            failure_reason="standalone_delimiter",
        )

    m = CFG_REGEX.match(t)
    if not m or not m.group("core"):
        return TokenParse(
            token=t,
            is_valid_cfg=False,
            status="UNMAPPED_OUTLIER",
            failure_reason=diagnose_failure(t),
        )

    return TokenParse(
        token=t,
        is_valid_cfg=True,
        status="VALID_CFG",
        prefix=m.group("prefix"),
        mantle=m.group("mantle"),
        gallows=m.group("gallows"),
        core=m.group("core"),
        tally=m.group("tally"),
        suffix=m.group("suffix"),
        is_bridge=(t in ZODIAC_PHARMA_BRIDGES),
    )


def classify_currier_mode(tokens: List[str]) -> Dict[str, object]:
    """
    Currier threshold classifier using P_-dy (P_qo- is reported, not classified):
      - Language A (Grounded State): P_-dy < 0.12
      - Language B (Active Flow):    P_-dy > 0.18
      - Transition / Mixed:          0.12 <= P_-dy <= 0.18
    """
    cleaned = [clean_token(tok) or tok for tok in tokens]
    cleaned = [t for t in cleaned if t]
    n = len(cleaned)
    if n == 0:
        return {
            "total_tokens": 0,
            "valid_cfg_count": 0,
            "cfg_compliance_pct": 0.0,
            "p_dy_pct": 0.0,
            "p_qo_pct": 0.0,
            "delimiter_count": 0,
            "bridge_matches": [],
            "currier_regime": "EMPTY",
        }

    parses = [parse_token(t) for t in cleaned]
    valid_count = sum(1 for p in parses if p.is_valid_cfg)
    delim_count = sum(1 for t in cleaned if t in STANDALONE_DELIMITERS)
    dy_count = sum(1 for t in cleaned if t.endswith("dy"))
    qo_count = sum(1 for t in cleaned if t.startswith("qo"))
    bridges = sorted({t for t in cleaned if t in ZODIAC_PHARMA_BRIDGES})

    p_dy = dy_count / n
    p_qo = qo_count / n
    cfg_pct = round(100.0 * valid_count / n, 2)
    p_dy_pct = round(100.0 * p_dy, 2)
    p_qo_pct = round(100.0 * p_qo, 2)

    if p_dy < 0.12:
        regime = "Language A (Grounded State)"
    elif p_dy > 0.18:
        regime = "Language B (Active Flow)"
    else:
        regime = "Transition / Mixed Regime"

    return {
        "total_tokens": n,
        "valid_cfg_count": valid_count,
        "cfg_compliance_pct": cfg_pct,
        "p_dy_pct": p_dy_pct,
        "p_qo_pct": p_qo_pct,
        "delimiter_count": delim_count,
        "bridge_matches": bridges,
        "currier_regime": regime,
    }


def parse_sequence(text: str) -> Dict[str, object]:
    content_lines = [
        line for line in text.splitlines()
        if not line.strip().startswith("#")
    ]
    raw_tokens = re.split(r"[.\s,=+-]+", "\n".join(content_lines))
    tokens = [t for t in raw_tokens if clean_token(t)]
    summary = classify_currier_mode(tokens)
    summary["tokens"] = [asdict(parse_token(t)) for t in tokens]
    return summary


def main() -> None:
    from ivtff import has_ivtff_records
    from io_adapter import ivtff_records, plain_records, serialize_records
    from provenance import create_manifest, seeded_rng, write_run_manifest
    from stats_controls import null_controls, outlier_summary

    parser = argparse.ArgumentParser(
        description="Parse EVA Voynich text with the v4.1.0 six-slot CFG parser."
    )
    parser.add_argument(
        "--text",
        type=str,
        help="EVA transliteration string to parse.",
    )
    parser.add_argument(
        "--input",
        type=str,
        help="Path to plain text or an IVTFF corpus file to parse.",
    )
    parser.add_argument(
        "--transcriber",
        help="IVTFF transcriber code to select (default: H).",
    )
    parser.add_argument(
        "--folio",
        help="Optional IVTFF folio ID to parse (for example, f1r).",
    )
    parser.add_argument(
        "--manifest",
        help="Write a JSON provenance manifest for this run.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output full slot-by-slot parse as formatted JSON.",
    )
    parser.add_argument("--seed", type=int, default=42, help="Random seed (default: 42).")
    parser.add_argument("--null-trials", type=int, default=0,
                        help="Number of trials per null baseline (default: 0).")
    parser.add_argument("--format", choices=("txt", "json", "csv", "tsv"),
                        default=None, help="Output format (default: txt).")
    parser.add_argument("--output", help="Write output to a file instead of stdout.")
    args = parser.parse_args()

    if args.null_trials < 0:
        parser.error("--null-trials must be non-negative")
    if args.json and args.format not in (None, "json"):
        parser.error("--json cannot be combined with a non-JSON --format")
    if args.text is not None and args.input is not None:
        parser.error("--text and --input are mutually exclusive")
    if args.transcriber is not None and not args.transcriber:
        parser.error("--transcriber must be a non-empty code")
    if args.folio is not None and not args.folio:
        parser.error("--folio must be a non-empty folio ID")
    if args.folio is not None and args.input is None:
        parser.error("--folio requires an IVTFF --input file")

    input_transcriber = None
    if args.input is not None:
        try:
            text, input_sha256 = read_utf8_file(args.input)
        except (OSError, UnicodeError) as exc:
            parser.error(f"unable to read --input file: {exc}")
        if has_ivtff_records(text):
            try:
                input_transcriber = (
                    args.transcriber if args.transcriber is not None else "H"
                )
                folios, input_records = ivtff_records(text, input_transcriber, args.folio)
            except ValueError as exc:
                parser.error(str(exc))
            if args.folio is not None:
                if args.folio not in folios:
                    parser.error(
                        f"folio {args.folio!r} has no records for transcriber "
                        f"{input_transcriber!r}"
                    )
        elif args.folio is not None:
            parser.error("--folio can only be used with an IVTFF input file")
        elif args.transcriber is not None:
            parser.error("--transcriber requires an IVTFF input file")
        else:
            input_records = plain_records(text, clean_token)
        input_kind = "file"
        input_name = args.input
    else:
        if args.transcriber is not None:
            parser.error("--transcriber requires an IVTFF --input file")
        if args.text is not None:
            text = args.text
            input_kind = "inline"
        else:
            text = "fachys ykal ar ataiin shol shory cthres y kor sholdy"
            input_kind = "built-in"
        input_sha256 = sha256_text(text)
        input_name = None
        input_records = plain_records(text, clean_token)

    tokens = [token for _, token in input_records]
    result = classify_currier_mode(tokens)
    result["tokens"] = []
    for locus, token in input_records:
        record = asdict(parse_token(token))
        record["locus"] = locus
        result["tokens"].append(record)
    result["outliers"] = outlier_summary(result["tokens"])
    if args.null_trials:
        try:
            result["null_controls"] = null_controls(
                tokens, args.null_trials, seeded_rng(args.seed), is_valid_cfg_match
            )
        except ValueError as exc:
            parser.error(str(exc))

    implementation_files = [
        __file__,
        os.path.join(os.path.dirname(__file__), "ivtff.py"),
        os.path.join(os.path.dirname(__file__), "io_adapter.py"),
        os.path.join(os.path.dirname(__file__), "provenance.py"),
        os.path.join(os.path.dirname(__file__), "stats_controls.py"),
        os.path.join(os.path.dirname(__file__), "run_manifest.py"),
        os.path.join(os.path.dirname(os.path.dirname(__file__)), "ruleset.cfg"),
    ]
    protected = implementation_files + ([args.input] if args.input else [])
    for path in (args.output, args.manifest):
        if path and any(os.path.realpath(path) == os.path.realpath(p) or
                        (os.path.exists(path) and os.path.samefile(path, p))
                        for p in protected):
            parser.error("output must not overwrite an input or source file")
    if args.output and args.manifest and (
        os.path.realpath(args.output) == os.path.realpath(args.manifest) or
        (os.path.exists(args.output) and os.path.exists(args.manifest) and
         os.path.samefile(args.output, args.manifest))
    ):
        parser.error("--output and --manifest must use different paths")
    if args.manifest is not None:
        try:
            manifest = create_manifest(
                __file__, input_kind, input_sha256, input_name, input_transcriber,
                args.folio, {"json": args.json},
                {"input": os.path.basename(args.input) if args.input else None,
                 "input_kind": input_kind, "transcriber": input_transcriber,
                 "folio": args.folio, "json": args.json, "format": args.format or ("json" if args.json else "txt"),
                 "null_trials": args.null_trials, "seed": args.seed,
                 "output_requested": args.output is not None, "manifest_requested": True},
                {key: value for key, value in result.items() if key != "tokens"},
                implementation_files, args.seed, implementation_files[-1],
            )
            write_run_manifest(
                args.manifest,
                manifest,
                protected_paths=implementation_files + ([args.input] if args.input else []),
            )
        except (OSError, ValueError, OverflowError) as exc:
            parser.error(f"unable to write --manifest file: {exc}")

    fmt = "json" if args.json else args.format or "txt"
    if fmt != "txt":
        output_text = serialize_records(result, fmt)
    else:
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            print_text_result(result)
            if args.null_trials or args.format == "txt":
                print("UNMAPPED_OUTLIER diagnostics:", json.dumps(result["outliers"], sort_keys=True))
            if args.null_trials:
                print("Null controls:", json.dumps(result["null_controls"], sort_keys=True))
        output_text = buffer.getvalue()
    if args.output:
        try:
            with open(args.output, "w", encoding="utf-8", newline="\n") as output:
                output.write(output_text)
        except OSError as exc:
            parser.error(f"unable to write --output file: {exc}")
    else:
        print(output_text, end="")


def print_text_result(result):
    print(f"Currier Regime : {result['currier_regime']}")
    print(f"Total Tokens   : {result['total_tokens']}")
    print(f"CFG Compliance : {result['cfg_compliance_pct']}% ({result['valid_cfg_count']}/{result['total_tokens']})")
    print(f"P_-dy / P_qo-  : {result['p_dy_pct']}% / {result['p_qo_pct']}%")
    if result["bridge_matches"]:
        print(f"13-Bridge Hits : {', '.join(result['bridge_matches'])}")
    print("-" * 78)
    print(f"{'Token':<12} | {'Status':<34} | {'Slots [Pre|Man|Gal|Cor|Tal|Suf]'}")
    print("-" * 78)
    for item in result["tokens"]:
        slots_str = (
            f"[{item['prefix'] or '-'}|{item['mantle'] or '-'}|{item['gallows'] or '-'}|"
            f"{item['core'] or '-'}|{item['tally'] or '-'}|{item['suffix'] or '-'}]"
        )
        print(f"{item['token']:<12} | {item['status']:<34} | {slots_str}")


if __name__ == "__main__":
    main()
