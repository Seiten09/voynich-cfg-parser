# Voynich Manuscript (Beinecke MS 408) CFG Parser

Reproducibility repository for a deterministic, dependency-free parser and
negative-control scripts for the manuscript's EVA transliterations.

## Repository Contents
* `voynich_cfg_parser.py` — Main parser and Currier threshold classifier.
* `audit_table1.py` — Folio-level and optional external-IVTFF audit.
* `audit_controls.py` — Shuffle and natural-language control benchmarks.
* `../ruleset.cfg` — Human-readable reference grammar.
* `../test_corpus.txt` — Small, checked-in parser input corpus.
* `../expected_output.txt` — Plain-text reference output for that corpus.

## Requirements

Python 3.8 or newer. This project has no third-party runtime dependencies.

## Usage

Parse a text string:

```bash
python3 Voynich/voynich_cfg_parser.py --text "fachys ykal ar ataiin sholdy"
```

Parse the checked-in corpus:

```bash
python3 Voynich/voynich_cfg_parser.py --input test_corpus.txt
```

Parse a selected transcription from an IVTFF corpus, optionally limited to a
folio:

```bash
python3 Voynich/voynich_cfg_parser.py --input ZL3b-n.txt --transcriber H --folio f1r
```

For IVTFF input, the parser uses only the requested transcriber and reports an
error if that code is absent; it does not silently combine other transcriptions.

Emit machine-readable JSON:

```bash
python3 Voynich/voynich_cfg_parser.py --input test_corpus.txt --json
```

Generate the audit tables:

```bash
python3 Voynich/audit_table1.py
python3 Voynich/audit_controls.py --trials 1000 --seed 42
python3 Voynich/audit_table1.py --corpus ZL3b-n.txt --transcriber H
python3 Voynich/audit_controls.py --corpus ZL3b-n.txt --transcriber H --trials 1000
```

Run the test suite:

```bash
python3 -m unittest discover -s tests -v
```

## Scope and Interpretation

The parser is an explicit, six-slot pattern matcher. It is not a learned model
of Voynichese and it does not demonstrate a historical grammatical
interpretation. The Currier-regime thresholds and CFG vocabulary are
prespecified experimental conventions. Treat audit output as descriptive
metrics, not as proof of linguistic or historical conclusions.

## Citation & Archiving
If you use this ruleset or code, please cite the archived release via Zenodo:
https://zenodo.org/badge/github/1514764057
.svg<img width="193" height="20" alt="1514764057" src="https://github.com/user-attachments/assets/e3dce6be-cc88-43aa-894a-b62168604be0" />
<svg xmlns="http://www.w3.org/2000/svg"
     width="193.0" height="20">
        <linearGradient id="b" x2="0" y2="100%">
            <stop offset="0" stop-color="#bbb" stop-opacity=".1"/>
            <stop offset="1" stop-opacity=".1"/>
        </linearGradient>
        <mask id="a" width="193.0" height="20">
            <rect width="193.0" height="20" rx="3"
            fill="#fff"/>
        </mask>
        <g mask="url(#a)">
            <path fill="#555" d="M0 0h31.0v20H0z" />
            <path fill="#007ec6"
            d="M31.0 0h162.0v20H31.0z"
            />
            <path fill="url(#b)" d="M0 0h193.0v20H0z" />
        </g>
        <g fill="#fff" text-anchor="middle" font-family="DejaVu Sans,
        Verdana,Geneva,sans-serif" font-size="11">
            <text x="16.0" y="15" fill="#010101"
            fill-opacity=".3">
                DOI
            </text>
            <text x="16.0" y="14">
                DOI
            </text>
            <text x="111.5"
            y="15" fill="#010101" fill-opacity=".3">
                10.5281/zenodo.25709376
            </text>
            <text x="111.5" y="14">
                10.5281/zenodo.25709376
            </text>
        </g>
    </svg>
