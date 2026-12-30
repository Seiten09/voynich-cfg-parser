#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Experimental, deterministic EVA segmentation with explicitly speculative glosses."""

import argparse
import csv
import json
import os
import re
import sys
from collections import Counter
from typing import Dict, List, Optional, Tuple

from ivtff import has_ivtff_records, parse_ivtff
from run_manifest import (
    create_run_manifest,
    read_utf8_file,
    sha256_text,
    write_run_manifest,
)


CFG_PATTERN = re.compile(
    r"^(?P<prefix>qo|o|y|d|a|s)?"
    r"(?P<mantle>sh|ch)?"
    r"(?P<gallows>cph|cfh|ckh|cth|f|p|k|t)?"
    r"(?P<core>shedy|chedy|shol|chol|dain|aiin|achy|ore|eol|eor|ain|re|ol|ar|or|al|ach|eey|eeo|eo|ea|oa|ia|a|e|o)"
    r"(?P<tally>iii|ii|i)?"
    r"(?P<suffix>dy|ary|aiin|am|ol|or|ny|r|d|s|y|n)?$"
)

MODE_A = "MODE_A"
MODE_B = "MODE_B"
HYBRID_TRANSITION = "HYBRID_TRANSITION"
UNKNOWN = "UNKNOWN"

LEXICON_MODE_A = {
    "f": "[SEAL:fiat]", "p": "[STAGE:pars]", "k": "[ALL:kol]", "t": "[AXIS:tav]",
    "cph": "[EMB-STAGE]", "cfh": "[EMB-SEAL]", "ckh": "[EMB-ALL:kol]", "cth": "[EMB-AXIS:tav]",
    "sh": "[MANTLE:sh]", "ch": "[MANTLE:ch]",
    "qo": "[QUAD:4°]", "o": "[COORD:ordo]", "y": "[STATE:9]", "d": "[SOURCE:8]",
    "a": "[DEG:a]", "s": "[MARK:s]",
    "shol": "[STATIC:kol]", "chol": "[STATIC:kol]", "dain": "[MEASURE:din]",
    "aiin": "[STATIC-COORD:9]", "ol": "[UNINTERPRETED:ol]",
    "ar": "[VEC:ad]", "or": "[LIGHT:or]", "al": "[VEC:to]",
    "i": "[TALLY:1]", "ii": "[TALLY:2]", "iii": "[TALLY:3]",
    "dy": "[OCTAVE:89]", "y_suf": "[COMPLETE:9]",
}

LEXICON_MODE_B = {
    "f": "[SEAL:finis]", "p": "[STEP:per]", "k": "[WITH:cum]", "t": "[CROSS:trans]",
    "cph": "[EMB-STEP]", "cfh": "[EMB-FINIS]", "ckh": "[EMB-WITH]", "cth": "[EMB-TRANS]",
    "sh": "[FLOW-MANTLE:sh]", "ch": "[FLOW-MANTLE:ch]",
    "qo": "[HARMONIZE:quo]", "o": "[SPHERE:orbis]", "y": "[FLOW-STATE:ur]", "d": "[FROM:de]",
    "a": "[DEG:a]", "s": "[MARK:s]",
    "shedy": "[FLOW:sol-dat]", "chedy": "[YIELD:cedit]", "dain": "[NEXT:deinde]",
    "aiin": "[CYCLE:9]", "ol": "[UNINTERPRETED:ol]",
    "ar": "[VEC:ad]", "or": "[SPHERE:or]", "al": "[VEC:ad]",
    "i": "[PROG:1]", "ii": "[PROG:2]", "iii": "[PROG:3]",
    "dy": "[GIVES:dat/89]", "y_suf": "[PASSIVE:ur]",
}

_TOKEN_SEPARATORS = re.compile(r"[.\s,=+-]+")
_SLOT_LABELS = {
    "prefix": "P",
    "mantle": "M",
    "gallows": "G",
    "core": "C",
    "tally": "T",
    "suffix": "S",
}
_SLOT_OPTIONS = (
    ("prefix", ("qo", "o", "y", "d", "a", "s")),
    ("mantle", ("sh", "ch")),
    ("gallows", ("cph", "cfh", "ckh", "cth", "f", "p", "k", "t")),
    ("core", ("shedy", "chedy", "shol", "chol", "dain", "aiin", "achy",
              "eol", "eor", "ain", "ore", "re", "ol", "ar", "or", "al",
              "ach", "eey", "eeo", "eo", "ea", "oa",
              "ia", "a", "e", "o")),
    ("tally", ("iii", "ii", "i")),
    ("suffix", ("dy", "ary", "aiin", "am", "ol", "or", "ny", "r", "d", "s", "y", "n")),
)


def _tokenize_eva(eva_text: str) -> List[str]:
    tokens = []
    for line in eva_text.splitlines():
        if line.strip().startswith("#"):
            continue
        for token in _TOKEN_SEPARATORS.split(line.strip()):
            if not token:
                continue
            if not re.fullmatch(r"[a-zA-Z]+", token):
                raise ValueError(
                    f"unsupported characters in EVA token {token!r}; "
                    "preprocess annotations or IVTFF markup before parsing"
                )
            tokens.append(token.lower())
    return tokens


def is_valid_cfg_match(match: Optional[re.Match]) -> bool:
    """A complete match is valid only when its required core slot is present."""
    return bool(
        match
        and match.end() == len(match.string)
        and match.group("core")
    )


def _segment_token(token: str) -> Optional[Dict[str, Optional[str]]]:
    candidates = []

    def visit(slot_index: int, offset: int, slots: Dict[str, Optional[str]]) -> None:
        if slot_index == len(_SLOT_OPTIONS):
            if offset == len(token):
                core = slots["core"]
                occupied_optional_slots = sum(
                    bool(slots[name])
                    for name, _ in _SLOT_OPTIONS
                    if name != "core"
                )
                candidates.append((len(core or ""), -occupied_optional_slots, slots.copy()))
            return

        slot_name, options = _SLOT_OPTIONS[slot_index]
        choices = options if slot_name == "core" else (None,) + options
        for value in choices:
            if value is None:
                slots[slot_name] = None
                visit(slot_index + 1, offset, slots)
            elif token.startswith(value, offset):
                slots[slot_name] = value
                visit(slot_index + 1, offset + len(value), slots)
        slots.pop(slot_name, None)

    visit(0, 0, {})
    if not candidates:
        return None

    # Prefer the longest core, then the parse using the fewest optional slots.
    # Remaining ties use the fixed order in _SLOT_OPTIONS.
    _, _, selected = max(
        enumerate(candidates),
        key=lambda item: (item[1][0], item[1][1], -item[0]),
    )[1]
    return selected


def classify_folio_mode(tokens: List[str]) -> Tuple[str, float, float]:
    """Apply the documented P_-dy and P_qo- thresholds to normalized tokens."""
    if not tokens:
        return UNKNOWN, 0.0, 0.0
    dy_pct = 100.0 * sum(token.endswith("dy") for token in tokens) / len(tokens)
    qo_pct = 100.0 * sum(token.startswith("qo") for token in tokens) / len(tokens)
    if dy_pct < 5.0 and qo_pct < 3.0:
        mode = MODE_A
    elif dy_pct >= 12.0 and qo_pct >= 8.0:
        mode = MODE_B
    else:
        mode = HYBRID_TRANSITION
    return mode, dy_pct, qo_pct


def parse_folio(eva_text: str, force_mode: Optional[str] = None) -> Dict[str, object]:
    """Return tiers 1–3; tier-3 glosses are hypotheses, never a translation."""
    if force_mode is not None and force_mode not in (MODE_A, MODE_B):
        raise ValueError("force_mode must be MODE_A, MODE_B, or None")

    tokens = _tokenize_eva(eva_text)
    detected_mode, dy_pct, qo_pct = classify_folio_mode(tokens)
    active_mode = force_mode or detected_mode
    lexicon = {
        MODE_A: LEXICON_MODE_A,
        MODE_B: LEXICON_MODE_B,
    }.get(active_mode)

    parsed_output = []
    outliers = []
    for token in tokens:
        slots = _segment_token(token)
        if slots is None:
            outliers.append(token)
            parsed_output.append({
                "tier1_eva": token,
                "tier2_cfg": "UNMAPPED_OUTLIER",
                "tier3_gloss": None,
                "tier3_gloss_status": "NOT_ASSIGNED",
            })
            continue

        tier2_parts = [
            f"{_SLOT_LABELS[name]}:{value}"
            for name, value in slots.items()
            if value
        ]
        if lexicon is None:
            tier3_gloss = None
            gloss_status = "NOT_ASSIGNED_FOR_MODE"
        else:
            gloss_parts = []
            for slot_name, value in slots.items():
                if value:
                    lookup_key = "y_suf" if slot_name == "suffix" and value == "y" else value
                    gloss_parts.append(
                        lexicon.get(lookup_key, f"[UNMAPPED_SLOT:{value}]")
                    )
            tier3_gloss = "-".join(gloss_parts)
            gloss_status = "SPECULATIVE"

        parsed_output.append({
            "tier1_eva": token,
            "tier2_cfg": "-".join(tier2_parts),
            "tier3_gloss": tier3_gloss,
            "tier3_gloss_status": gloss_status,
        })

    coverage = (
        100.0 * (len(tokens) - len(outliers)) / len(tokens)
        if tokens else 0.0
    )
    return {
        "mode": active_mode,
        "detected_mode": detected_mode,
        "mode_forced": force_mode is not None,
        "metrics": {
            "token_count": len(tokens),
            "dy_pct": round(dy_pct, 2),
            "qo_pct": round(qo_pct, 2),
            "cfg_coverage_pct": round(coverage, 2),
        },
        "outlier_count": len(outliers),
        "outliers": dict(sorted(Counter(outliers).items())),
        "interlinear": parsed_output,
        "tier4_interpretation": None,
    }


def _select_input_text(
    input_text: str,
    transcriber: str,
    folio: Optional[str],
) -> Tuple[str, Optional[Dict[str, List[str]]]]:
    if not has_ivtff_records(input_text):
        if folio is not None:
            raise ValueError("--folio can only be used with an IVTFF input file")
        return input_text, None

    folios = parse_ivtff(input_text, transcriber=transcriber, folio=folio)
    if folio is not None:
        if folio not in folios:
            raise ValueError(
                f"folio {folio!r} has no records for transcriber {transcriber!r}"
            )
        return " ".join(folios[folio]), folios
    return " ".join(token for tokens in folios.values() for token in tokens), folios


_SUMMARY_SCHEMA_VERSION = 1
_SUMMARY_FIELDS = (
    "schema_version",
    "folio",
    "transcriber",
    "mode",
    "detected_mode",
    "mode_forced",
    "token_count",
    "dy_pct",
    "qo_pct",
    "cfg_coverage_pct",
    "outlier_count",
    "outliers",
)


def _summary_record(
    result: Dict[str, object],
    folio: str = "",
    transcriber: str = "",
) -> Dict[str, object]:
    metrics = result["metrics"]
    return {
        "schema_version": _SUMMARY_SCHEMA_VERSION,
        "folio": folio,
        "transcriber": transcriber,
        "mode": result["mode"],
        "detected_mode": result["detected_mode"],
        "mode_forced": result["mode_forced"],
        "token_count": metrics["token_count"],
        "dy_pct": metrics["dy_pct"],
        "qo_pct": metrics["qo_pct"],
        "cfg_coverage_pct": metrics["cfg_coverage_pct"],
        "outlier_count": result["outlier_count"],
        "outliers": result["outliers"],
    }


def _write_summaries(records: List[Dict[str, object]], output_format: str) -> None:
    if output_format == "jsonl":
        for record in records:
            print(json.dumps(record, sort_keys=True))
    else:
        writer = csv.DictWriter(sys.stdout, fieldnames=_SUMMARY_FIELDS, lineterminator="\n")
        writer.writeheader()
        for record in records:
            csv_record = dict(record)
            csv_record["outliers"] = json.dumps(record["outliers"], sort_keys=True)
            writer.writerow(csv_record)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Experimental EVA morphology segmentation; glosses are speculative."
    )
    parser.add_argument("--text", help="Plain EVA text to parse.")
    parser.add_argument(
        "--input",
        help="Path to plain EVA text or an IVTFF transcription file.",
    )
    parser.add_argument(
        "--transcriber",
        help="IVTFF transcriber code to select (default: H for IVTFF input).",
    )
    parser.add_argument(
        "--folio",
        help="Optional IVTFF folio ID, such as f1r.",
    )
    parser.add_argument(
        "--force-mode",
        choices=(MODE_A, MODE_B),
        help="Explicitly force the speculative Tier 3 mode lexicon.",
    )
    parser.add_argument(
        "--format",
        dest="output_format",
        choices=("json", "jsonl", "csv"),
        default="json",
        help="Output format: full interlinear JSON (default), or summary JSONL/CSV.",
    )
    parser.add_argument(
        "--manifest",
        help="Write a JSON provenance manifest for this run.",
    )
    args = parser.parse_args()

    if args.text is not None and args.input is not None:
        parser.error("--text and --input are mutually exclusive")
    if args.folio is not None and not args.folio:
        parser.error("--folio must be a non-empty folio ID")
    if args.folio is not None and args.input is None:
        parser.error("--folio requires an --input file")

    corpus_folios = None
    input_transcriber = ""
    input_name = args.input
    if args.input is not None:
        try:
            corpus_text, input_sha256 = read_utf8_file(args.input)
        except (OSError, UnicodeError) as exc:
            parser.error(f"unable to read --input file: {exc}")
        is_ivtff_input = has_ivtff_records(corpus_text)
        if args.transcriber is not None and not is_ivtff_input:
            parser.error("--transcriber requires an IVTFF input file")
        try:
            selected_transcriber = (
                args.transcriber if args.transcriber is not None else "H"
            )
            eva_text, corpus_folios = _select_input_text(
                corpus_text,
                transcriber=selected_transcriber,
                folio=args.folio,
            )
        except ValueError as exc:
            parser.error(str(exc))
        if is_ivtff_input:
            input_transcriber = selected_transcriber
        input_kind = "file"
    elif args.text is not None:
        if args.transcriber is not None:
            parser.error("--transcriber requires an IVTFF --input file")
        eva_text = args.text
        input_kind = "inline"
    else:
        if args.transcriber is not None:
            parser.error("--transcriber requires an IVTFF --input file")
        eva_text = "pcheol cthor cphol cheody qokchdy dain cthor s dain ctheey"
        input_kind = "built-in"

    if args.output_format == "json":
        try:
            result = parse_folio(eva_text, force_mode=args.force_mode)
        except ValueError as exc:
            parser.error(str(exc))
        if args.input is None:
            input_sha256 = sha256_text(eva_text)
        if args.manifest is not None:
            _write_run_manifest(
                parser,
                args.manifest,
                input_kind,
                input_sha256,
                input_name,
                input_transcriber or None,
                args.folio,
                args.output_format,
                args.force_mode,
            )
        print(json.dumps(result, indent=2, sort_keys=True))
        return

    try:
        if corpus_folios is None:
            records = [
                _summary_record(
                    parse_folio(eva_text, force_mode=args.force_mode),
                    folio=args.folio if args.folio is not None else "",
                    transcriber=input_transcriber,
                )
            ]
        else:
            selected_folios = (
                {args.folio: corpus_folios[args.folio]}
                if args.folio is not None
                else corpus_folios
            )
            records = [
                _summary_record(
                    parse_folio(" ".join(tokens), force_mode=args.force_mode),
                    folio=folio,
                    transcriber=input_transcriber,
                )
                for folio, tokens in selected_folios.items()
            ]
    except ValueError as exc:
        parser.error(str(exc))
    if args.input is None:
        input_sha256 = sha256_text(eva_text)
    if args.manifest is not None:
        _write_run_manifest(
            parser,
            args.manifest,
            input_kind,
            input_sha256,
            input_name,
            input_transcriber or None,
            args.folio,
            args.output_format,
            args.force_mode,
        )
    _write_summaries(records, args.output_format)


def _write_run_manifest(
    parser: argparse.ArgumentParser,
    manifest_path: str,
    input_kind: str,
    input_sha256: str,
    input_name: Optional[str],
    transcriber: Optional[str],
    folio: Optional[str],
    output_format: str,
    force_mode: Optional[str],
) -> None:
    implementation_files = [
        __file__,
        os.path.join(os.path.dirname(__file__), "ivtff.py"),
        os.path.join(os.path.dirname(__file__), "voynich_cfg_parser.py"),
        os.path.join(os.path.dirname(__file__), "experimental_ruleset.cfg"),
    ]
    try:
        manifest = create_run_manifest(
            program_path=__file__,
            input_kind=input_kind,
            input_sha256=input_sha256,
            input_name=input_name,
            transcriber=transcriber,
            folio=folio,
            options={"format": output_format, "force_mode": force_mode},
            source_paths=implementation_files,
        )
        write_run_manifest(
            manifest_path,
            manifest,
            protected_paths=implementation_files
            + ([input_name] if input_kind == "file" and input_name else []),
        )
    except (OSError, ValueError) as exc:
        parser.error(f"unable to write --manifest file: {exc}")


if __name__ == "__main__":
    main()
