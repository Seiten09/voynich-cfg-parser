# Voynich CFG Parser (`v2.2.2`)
[![Tests](https://github.com/Seiten09/voynich-cfg-parser/actions/workflows/tests.yml/badge.svg)](https://github.com/Seiten09/voynich-cfg-parser/actions/workflows/tests.yml)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25709376.svg)](https://doi.org/10.5281/zenodo.25709376)

Deterministic, zero-dependency Python 3.8+ parser, Currier Mode A/B classifier, and Monte Carlo audit suite for Voynich Manuscript (Beinecke MS 408) EVA transliterations.
![Primary parser six-slot CFG word anatomy](slot_anatomy.svg)

## What's New in `v2.2.2`

- Synchronized the primary and experimental terminal lists with their reference grammars and added a six-token regression test.
- Corrected the parser diagram, citation metadata, documentation links, and benchmark instructions.
- Enabled manual dispatch of the test workflow.

## Grammar and CI

- **Terminal vocabularies:** Both parsers and their reference grammars include the cores `eol`, `achy`, `ore`, `re`, and `aiin`, and suffix `ny`. Their complete grammars and segmentation choices differ.
- **Regression coverage:** The primary parser accepts `qokedy sholdy cthres dkeoliiidy qokaiiny fachys` (6/6). `chcthy` remains an unmapped outlier.
- **CI:** The test workflow runs on Python 3.10–3.13 on pushes, pull requests, or manual dispatch. The suite includes manifest and audit checks.

The core slot is required in both grammars. The primary parser treats standalone `s`, `o`, and `y` as unmapped delimiters. Experimental interlinear glosses are speculative and are not translations.

## Project Layout

- [`voynich_cfg_parser.py`](voynich_cfg_parser.py) — Primary six-slot parser and Currier classifier.
- [`experimental_interlinear.py`](experimental_interlinear.py) — Experimental segmentation and speculative glosses (`json`, `csv`, `jsonl`).
- [`audit_table1.py`](audit_table1.py) — Folio-level and external IVTFF coverage audit.
- [`audit_controls.py`](audit_controls.py) — Seeded Monte Carlo intra-word shuffle benchmark.
- [`experimental_ruleset.cfg`](experimental_ruleset.cfg) and [`ruleset.cfg`](../ruleset.cfg) — Experimental and primary reference grammars.
- [`test_corpus.txt`](../test_corpus.txt) and [`expected_output.txt`](../expected_output.txt) — Reference input and pinned primary parser output.
- [`tests/`](../tests/) — Standard-library regression suite and fixtures.

## Quick Start

Requires **Python 3.8+** with no external packages. Run the following commands from the repository root. The IVTFF examples require a local `ZL3b-n.txt` corpus file.

```bash
# Parse the six-token regression example
python3 Voynich/voynich_cfg_parser.py --text "qokedy sholdy cthres dkeoliiidy qokaiiny fachys"

# Parse the checked-in reference corpus and write a deterministic SHA-256 manifest
python3 Voynich/voynich_cfg_parser.py --input test_corpus.txt --manifest run.json

# Filter a single transcriber and folio from an external IVTFF corpus
python3 Voynich/voynich_cfg_parser.py --input ZL3b-n.txt --transcriber H --folio f1r

# Run experimental interlinear segmentation (JSON, CSV, or JSONL)
python3 Voynich/experimental_interlinear.py --input ZL3b-n.txt --transcriber H --format csv

# Run folio coverage and Monte Carlo shuffle audits on built-in data
python3 Voynich/audit_table1.py
python3 Voynich/audit_controls.py --trials 1000 --seed 42

# Run the full test suite
python3 -m unittest discover -s tests -v
```

The six-token example has 100% primary CFG compliance, 50% `-dy`, and 33.33% `qo-`; the primary classifier reports Language B. It is a small illustrative sample, not a corpus-wide result. To benchmark those exact tokens rather than the built-in audit corpus:

```bash
PYTHONPATH=Voynich python3 - <<'PY'
from audit_controls import run_benchmark

tokens = "qokedy sholdy cthres dkeoliiidy qokaiiny fachys".split()
run_benchmark(tokens, label="Six-token example", trials=1000, seed=42)
PY
```

For IVTFF input, `--transcriber` selects one transcription and `--folio` filters a folio. The primary parser's `--json` outputs token-level results; the experimental parser's CSV and JSONL formats output per-folio summaries. The experimental mode thresholds differ from the primary classifier's thresholds.

Each program supports `--manifest PATH` to write a JSON provenance record with input and implementation hashes, runtime details, and run options. The manifest and CSV/JSONL summary schema versions are `1`, separate from the software version.
