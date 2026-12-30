# voynich-cfg-parser (`v4.1.0` — Scientific rigor)

[![Tests](https://github.com/Seiten09/voynich-cfg-parser/actions/workflows/tests.yml/badge.svg)](https://github.com/Seiten09/voynich-cfg-parser/actions/workflows/tests.yml)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25709376.svg)](https://doi.org/10.5281/zenodo.25709376)

Deterministic, zero-dependency Python 3.8+ tools for evaluating six-slot EVA text patterns and Currier Mode A/B shifts in the Voynich Manuscript (Beinecke MS 408). The `v4.1.0` release preserves the six-slot CFG and adds reproducible controls, provenance, and corpus exports.

See [Voynich/README.md](Voynich/README.md) for CLI usage, regression examples, and benchmark instructions.

## v4.1.0 highlights

- Keeps the existing `Prefix`, `Mantle`, `Gallows`, `Core`, `Tally`, and
  `Suffix` grammar rules and default text report.
- Adds seeded within-token shuffle and first-order character Markov null
  baselines, with null mean/SD, z-score, and Laplace-corrected empirical
  p-value. The parser uses a local random generator and does not change Python's
  global PRNG state.
- Ingests tagged IVTFF or plain EVA text and exports token records, including
  locus and failure reason, as JSON, CSV, or TSV.
- Writes deterministic, sorted JSON provenance manifests containing corpus
  and ruleset SHA-256 hashes, runtime details, seed, CLI parameters, and
  summary metrics. `timestamp_utc` defaults to the Unix epoch; set
  `SOURCE_DATE_EPOCH` to a chosen Unix timestamp when recording a specific
  build or run time. Runtime/platform metadata can still differ between hosts.

The primary CLI accepts `--seed` (default `42`), `--null-trials` (default
`0`), `--format {txt,json,csv,tsv}`, `--output PATH`, and `--manifest PATH`.
Null trials are disabled by default. Example:

```sh
python Voynich/voynich_cfg_parser.py --input test_corpus.txt --seed 42 --null-trials 50 --format json --output results.json --manifest manifest.json
```

## Blind semantic validation

Export parser token records, then run the standalone semantic audit with a JSON
mapping of core tokens to domain tags:

```sh
python Voynich/voynich_cfg_parser.py --input corpus.ivtff --format json --output results.json
python audit_semantic_blind.py --parsed results.json --lexicon core_domains.json --out-dir audit_out --seed 42 --trials 1000
```

The audit accepts parser JSON or CSV exports and writes `audit_out/` plus a
separate `unblind_key.json`; keep the key private until evaluation is complete.

![Voynich Six-Slot CFG Word Anatomy](Voynich/slot_anatomy.svg)

