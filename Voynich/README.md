# Voynich CFG Parser (`v2.2.1`)
[![Tests](https://github.com/Seiten09/voynich-cfg-parser/actions/workflows/tests.yml/badge.svg)](https://github.com/Seiten09/voynich-cfg-parser/actions/workflows/tests.yml)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25709376.svg)](https://doi.org/10.5281/zenodo.25709376)

Deterministic, zero-dependency Python 3.8+ parser, Currier Mode A/B classifier, and Monte Carlo audit suite for Voynich Manuscript (Beinecke MS 408) EVA transliterations.
![Voynich Six-Slot CFG Word Anatomy](slot_anatomy.svg)
## What's New in `v2.2.1`

- **Expanded Terminal Vocabularies:** Added `eol`, `achy`, `ore`, `re`, and `aiin` to `[Core]` and `ny` to `[Suffix]` across `voynich_cfg_parser.py`, `experimental_interlinear.py`, `ruleset.cfg`, and `experimental_ruleset.cfg` (`schema_version = 2.2.1`).
- **Compound & Bench-Gallows Coverage:** Eliminated false `UNMAPPED_OUTLIER` flags on compound words (`sholdy`, `shory`, `fachys`), embedded bench-gallows clusters (`cthor`, `cthres`, `cthores`, `chcthy`), and multi-tally diagram strings (`dkeoliiidy`, `qokaiiny`).
- **Automated CI Verification:** Added `.github/workflows/tests.yml` to run `unittest` regression checks, byte-deterministic `--manifest` verification, and audit smoke tests on Python 3.10–3.13.

## Project Layout

- `Voynich/voynich_cfg_parser.py` — Six-slot finite-state parser and Mode A/B classifier.
- `Voynich/experimental_interlinear.py` — Mode-locked Tier 3 interlinear gloss prototype (`json`, `csv`, `jsonl`).
- `Voynich/audit_table1.py` — Folio-level and external IVTFF coverage audit.
- `Voynich/audit_controls.py` — Seeded Monte Carlo intra-word shuffle benchmark.
- `Voynich/experimental_ruleset.cfg` — Mode-locked Tier 3 terminal and gloss ruleset (`v2.2.1`).
- `ruleset.cfg` — Reference six-slot grammar specification (`v2.2.1`).
- `test_corpus.txt` & `expected_output.txt` — Verified `f1r.1` reference input and pinned CLI output.
- `tests/test_v2_2_1.py` — Standard-library `unittest` regression suite.

## Quick Start

Requires **Python 3.8+** with no external packages.

```bash
# Parse an inline EVA string
python3 Voynich/voynich_cfg_parser.py --text "qokedy fachys ykal ar ataiin shol shory cthres y kor sholdy"

# Parse the checked-in reference corpus and write a deterministic SHA-256 manifest
python3 Voynich/voynich_cfg_parser.py --input test_corpus.txt --manifest run.json

# Filter a single transcriber and folio from an external IVTFF corpus
python3 Voynich/voynich_cfg_parser.py --input ZL3b-n.txt --transcriber H --folio f1r

# Run experimental interlinear segmentation (JSON, CSV, or JSONL)
python3 Voynich/experimental_interlinear.py --input ZL3b-n.txt --transcriber H --format csv

# Run folio coverage and Monte Carlo shuffle audits
python3 Voynich/audit_table1.py
python3 Voynich/audit_controls.py --trials 1000 --seed 42

# Run the full test suite
python3 -m unittest discover -s tests -v
