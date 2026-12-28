# Voynich Manuscript (Beinecke MS 408) CFG Parser

Reproducibility repository for a deterministic, dependency-free parser and
negative-control scripts for the manuscript's EVA transliterations.

## Repository Contents
* `voynich_cfg_parser.py` — Main parser and Currier threshold classifier.
* `audit_table1.py` — Folio-level and optional external-IVTFF audit.
* `audit_controls.py` — Shuffle and natural-language control benchmarks.
* `experimental_interlinear.py` — Separate experimental morphology/gloss prototype.
* `experimental_ruleset.cfg` — Human-readable reference for the experimental grammar.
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

`test_corpus.txt` is a parser fixture, not a continuous folio transcription.
Its first data line matches record `f1r.1` (`@P0`) in [VT0e-n.txt](https://www.voynich.nu/data/VT0e-n.txt),
version 0e, SHA-256
`e13ba5e073cae54722bc095db8eb9a1aa9c7105f45a70f66a0aad236077f2426`. The
remaining fixture lines did not match complete records in that transcription.
The image associated with the additional excerpt is not retained, so it remains
unverified and should not be treated as corpus evidence. The source hash is
also recorded in [an independent source-verification report](https://github.com/noah-chelednik/voynich-data/blob/ecd4c8145524d90373535ea3d1617d8190dc8208/reports/source_verification.json).
`expected_output.txt` is the exact CLI output for the full fixture; the test
suite checks that it remains in sync with the parser.

Parse a selected transcription from an IVTFF corpus, optionally limited to a
folio:

```bash
python3 Voynich/voynich_cfg_parser.py --input ZL3b-n.txt --transcriber H --folio f1r
```

For IVTFF input, the parser uses only the requested transcriber and reports an
error if that code is absent; it does not silently combine other transcriptions.
`--transcriber` and `--folio` are accepted only for IVTFF input; the transcriber
defaults to `H` for IVTFF files.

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

The audit transcriber options require `--corpus`; `audit_table1.py --limit`
also applies only to external corpus input.

Add `--manifest run.json` to any parser, audit, or experimental-parser command
to write a deterministic JSON sidecar. It records the input SHA-256, selected
transcriber/folio, effective options, Python implementation/version, and hashes
of the source files used by that command. It does not embed input text or a
timestamp, so identical inputs, options, source files, and runtime produce the
same manifest. Hashes identify the bytes used but do not validate the source's
authority. The manifest output path's parent directory must already exist.

Run the test suite:

```bash
python3 -m unittest discover -s tests -v
```

### Experimental interlinear prototype

This separate prototype applies its own six-slot grammar and two-metric
Mode A/B thresholds. It does not change the main parser or its audit results.
Run its example with:

```bash
cd Voynich
python3 experimental_interlinear.py
```

Parse a plain EVA file, an entire selected IVTFF transcription, or one folio:

```bash
python3 Voynich/experimental_interlinear.py --input sample.eva
python3 Voynich/experimental_interlinear.py --input ZL3b-n.txt --transcriber H
python3 Voynich/experimental_interlinear.py --input ZL3b-n.txt --transcriber H --folio f1r
```

IVTFF input uses the shared strict transcriber selector; a missing transcriber
or folio is reported as an error instead of falling back to other variants.
`--transcriber` is accepted only for IVTFF input.

The default JSON output includes token-by-token segmentation. For compact
per-folio metrics, select CSV or JSON Lines; when no `--folio` is specified,
these formats emit one summary record for each folio of the selected
transcriber:

```bash
python3 Voynich/experimental_interlinear.py --input ZL3b-n.txt --transcriber H --format csv
python3 Voynich/experimental_interlinear.py --input ZL3b-n.txt --transcriber H --format jsonl
```

These commands also accept `--manifest run.json`.

Summary records contain folio/transcriber, detected and active modes, token
count, suffix/prefix rates, CFG coverage, and outlier counts. They include
`schema_version: 1`; CSV serializes the outlier-frequency map as a JSON string.

The API is `parse_folio(eva_text, force_mode=None)`. It accepts plain
alphabetic EVA tokens separated by whitespace or `. , = + -`; it rejects
annotations and other unrecognized characters rather than silently deleting
them. Preprocess IVTFF markup and annotations before parsing. `force_mode`
accepts only `MODE_A` or `MODE_B`; hybrid and unknown modes do not receive a
mode-specific gloss. Tier 3 lexicon entries are explicitly speculative and
are not translations. No Tier 4 interpretation is produced.

Mode percentages use all parsed tokens as the denominator. Mode A requires
`P_-dy < 5%` and `P_qo- < 3%`; Mode B requires `P_-dy >= 12%` and
`P_qo- >= 8%`; all other non-empty cases are hybrid. When a token has more
than one legal segmentation, the prototype prefers the longest core, then the
fewest optional slots, then the fixed slot-option order in the implementation.
The segmentation policy is mechanical and reproducible, not evidence that the
proposed morphology or glosses are historically correct.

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
