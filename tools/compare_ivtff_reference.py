#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare a restricted IVTFF subset with a pinned external implementation."""

import argparse
import hashlib
import importlib
import json
import platform
import re
import sys
import types
from collections import Counter, defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
REFERENCE_REVISION = "ecd4c8145524d90373535ea3d1617d8190dc8208"
CORPUS_SHA256 = "3f3f2af18cde10efe75c582f49b07b651c3397022fcbfa5854fecc424c121afa"
REFERENCE_HASHES = {
    "parsers/ivtff_parser.py": "2dbb662c11880c23240af3b2687bf237bac887181edeb7cc31eb6113a4463299",
    "parsers/ivtff_markup.py": "6a5497a933c52629bb4c7d4a6290f06b87f15259a3958d9a85259233630144b2",
    "vcat/profiles.py": "3dd176955040bbcb4b7e69468907d1842c1aa47a454445cad8dd96d822cc62a7",
    "vcat/words.py": "34697a0dab46846c21b5db6c2e7b539aa54642823a89827ed410af047396ed2f",
}
TRANSCRIBERS = ("H", "C")
PAGE = re.compile(r"f[0-9]+[rv][0-9]*")
TEXT = re.compile(r"[a-z. \t]+")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def compare_records(records, reference_words, parse_ivtff):
    """Evaluate every eligible record and the combined transcriber selections."""
    counts = {code: Counter() for code in TRANSCRIBERS}
    expected = {code: defaultdict(list) for code in TRANSCRIBERS}
    selected_lines = []
    disagreements = []
    for locus in records:
        code = locus.transcriber
        if code not in counts:
            continue
        counts[code]["reference_records"] += 1
        if (
            not PAGE.fullmatch(locus.page_id)
            or not TEXT.fullmatch(locus.text_raw)
            or not re.search(r"[a-z]", locus.text_raw)
        ):
            counts[code]["excluded_records"] += 1
            continue
        counts[code]["eligible_records"] += 1
        words = reference_words(locus)
        expected[code][locus.page_id].extend(words)
        line = locus.raw_locator + locus.separator + locus.text_raw
        selected_lines.append(line)
        try:
            actual = parse_ivtff(line, transcriber=code)[locus.page_id]
        except (ValueError, KeyError) as exc:
            actual = None
            error = str(exc)
        else:
            error = None
        if actual == words:
            counts[code]["matching_records"] += 1
        else:
            disagreements.append({
                "locator": locus.raw_locator,
                "expected": words,
                "actual": actual,
                "error": error,
            })

    combined_input = "#=IVTFF Eva- 1.5\n" + "\n".join(selected_lines)
    selections = {}
    for code in TRANSCRIBERS:
        try:
            actual = parse_ivtff(combined_input, transcriber=code)
        except ValueError as exc:
            selections[code] = {"matches": False, "error": str(exc)}
        else:
            selections[code] = {
                "matches": actual == expected[code],
                "error": None,
            }
        counts[code]["folios"] = len(expected[code])
        counts[code]["tokens"] = sum(len(words) for words in expected[code].values())
        for field in ("reference_records", "excluded_records", "eligible_records", "matching_records"):
            counts[code][field] += 0
    return {
        "counts": {code: dict(counts[code]) for code in TRANSCRIBERS},
        "combined_selection": selections,
        "record_disagreements": disagreements,
    }


def comparison_passed(result):
    return (
        not result["record_disagreements"]
        and all(result["counts"][code]["eligible_records"] for code in TRANSCRIBERS)
        and all(result["combined_selection"][code]["matches"] for code in TRANSCRIBERS)
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-dir", type=Path, required=True)
    parser.add_argument("--corpus", type=Path, required=True)
    args = parser.parse_args()
    if sys.version_info < (3, 11):
        parser.error("the pinned reference implementation requires Python 3.11+")
    try:
        for name, digest in REFERENCE_HASHES.items():
            if sha256((args.reference_dir / name).read_bytes()) != digest:
                raise ValueError(f"reference file hash does not match: {name}")
        corpus_bytes = args.corpus.read_bytes()
        if sha256(corpus_bytes) != CORPUS_SHA256:
            raise ValueError("corpus SHA-256 does not match the pinned source")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))

    sys.path.insert(0, str(ROOT / "Voynich"))
    from ivtff import parse_ivtff

    # Import only the fingerprinted modules, not either package's __init__.py.
    for package in ("parsers", "vcat"):
        namespace = types.ModuleType(package)
        namespace.__path__ = [str((args.reference_dir / package).resolve())]
        sys.modules[package] = namespace
    IVTFFParser = importlib.import_module("parsers.ivtff_parser").IVTFFParser
    apply_profile = importlib.import_module("vcat.profiles").apply_profile
    split_words = importlib.import_module("vcat.words").split_words

    reference = IVTFFParser()
    pages = list(reference.parse_string(corpus_bytes.decode("latin-1")))
    records = (locus for page in pages for locus in page.loci)
    result = compare_records(
        records,
        lambda locus: [
            word for word, _ in split_words(apply_profile("analysis-v1", locus.markup))
        ],
        parse_ivtff,
    )
    result.update({
        "corpus_sha256": CORPUS_SHA256,
        "corpus_encoding": "latin-1",
        "reference_revision": REFERENCE_REVISION,
        "reference_file_sha256": REFERENCE_HASHES,
        "reference_warnings": [
            {"line": warning.line_number, "reason": warning.reason}
            for warning in reference.warnings
        ],
        "implementation_sha256": sha256((ROOT / "Voynich/ivtff.py").read_bytes()),
        "comparison_script_sha256": sha256(Path(__file__).read_bytes()),
        "python_version": platform.python_version(),
    })
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if comparison_passed(result) else 1


if __name__ == "__main__":
    sys.exit(main())
