#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Reproduce the historical H-subset semantic null benchmark as JSON."""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from voynich_bayes.analysis import audit_semantic_blind as audit

FIXTURE = ROOT / "tests" / "fixtures" / "lsi_h_eligible.txt"
LEXICON = ROOT / "core_domains.json"
FIXTURE_SHA256 = "1317e0d4bde63bbffb4f5e784cfd43763c3e7cd33f93a021e0213a2de2373a06"
LEXICON_SHA256 = "b800c44e471efa29078befe097609e503942837926306f9b6a5bcc02d5f0cea5"
SOURCE_SHA256 = {
    "ab6f89c1e33352c030e9c9a81ff494b1743e9af3a3a59b95e37c979e39267f21",
    "3f3f2af18cde10efe75c582f49b07b651c3397022fcbfa5854fecc424c121afa",
}
RECORD = re.compile(r"(<f[0-9]+[rv][0-9]*\.[^>]*;H>)\s*([a-z. \t]+)")
IMPLEMENTATIONS = (
    "voynich_bayes/analysis/audit_semantic_blind.py",
    "Voynich/voynich_cfg_parser.py",
    "Voynich/io_adapter.py",
    "Voynich/ivtff.py",
    "Voynich/provenance.py",
    "Voynich/stats_controls.py",
    "scripts/reproduce_h_corpus_benchmark.py",
)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def select_h_records(source):
    """Reconstruct the archived selection from a Latin-1 interlinear source."""
    records = []
    for line in source.decode("latin-1").splitlines():
        match = RECORD.fullmatch(line)
        if match and re.search(r"[a-z]", match.group(2)):
            records.append(match.group(1) + match.group(2))
    return ("#=IVTFF Eva- 1.5\n" + "\n".join(records) + "\n").encode("ascii")


def run_benchmark(source=None, seeds=range(10, 40), trials=1000):
    fixture = FIXTURE.read_bytes()
    if sha256(fixture) != FIXTURE_SHA256:
        raise ValueError("H-subset fixture does not match the archived SHA-256")
    if audit.sha256_file(LEXICON) != LEXICON_SHA256:
        raise ValueError("lexicon does not match the historical mapping")
    source_hash = None
    if source is not None:
        source_bytes = source.read_bytes()
        source_hash = sha256(source_bytes)
        if source_hash not in SOURCE_SHA256:
            raise ValueError("source transcription does not match a pinned SHA-256")
        if select_h_records(source_bytes) != fixture:
            raise ValueError("source selection does not match the archived fixture")

    parser = ROOT / "Voynich" / "voynich_cfg_parser.py"
    result = subprocess.run(
        [sys.executable, str(parser), "--input", str(FIXTURE), "--transcriber", "H",
         "--format", "json"],
        capture_output=True, text=True, encoding="utf-8",
    )
    if result.returncode:
        raise ValueError(f"parser exited with status {result.returncode}: {result.stderr.strip()}")
    parsed = json.loads(result.stdout)
    with tempfile.TemporaryDirectory() as directory:
        parsed_path = Path(directory) / "parsed.json"
        parsed_path.write_bytes(result.stdout.encode("utf-8"))
        folios = audit.load_folios(str(parsed_path))
    lexicon = audit.scored_lexicon(audit.load_lexicon(str(LEXICON)))
    monte_carlo = [
        {"seed": seed, **audit.null_test(folios, lexicon, trials, seed)}
        for seed in seeds
    ]
    exact = audit.null_test(folios, lexicon, trials, 42, exact=True)
    return {
        "benchmark": "eligible Landini-Stolfi H-transcriber subset",
        "inputs": {
            "fixture_sha256": sha256(fixture),
            "lexicon_sha256": audit.sha256_file(LEXICON),
            "parser_output_sha256": sha256(result.stdout.encode("utf-8")),
            "verified_source_sha256": source_hash,
        },
        "implementation_sha256": {
            name: audit.sha256_file(ROOT / name) for name in IMPLEMENTATIONS
        },
        "corpus": {
            "loci": len(fixture.splitlines()) - 1,
            "tokens": parsed["total_tokens"],
            "valid_cfg_tokens": parsed["valid_cfg_count"],
            "folios_with_valid_tokens": len(folios),
            "scored_cores": len(lexicon),
        },
        "monte_carlo": monte_carlo,
        "exact": exact,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="Optional pinned original Latin-1 corpus")
    parser.add_argument("--output", type=Path, help="Write JSON to this path instead of stdout")
    args = parser.parse_args(argv)
    try:
        result = run_benchmark(source=args.source)
    except (OSError, UnicodeError, ValueError) as exc:
        parser.exit(1, f"benchmark failed: {exc}\n")
    output = json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.output:
        with args.output.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(output)
    else:
        sys.stdout.write(output)


if __name__ == "__main__":
    main()
