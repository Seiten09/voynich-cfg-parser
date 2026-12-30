# voynich-cfg-parser (`v4.1.0` — Scientific rigor)

[![Tests](https://github.com/Seiten09/voynich-cfg-parser/actions/workflows/tests.yml/badge.svg)](https://github.com/Seiten09/voynich-cfg-parser/actions/workflows/tests.yml)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25709376.svg)](https://doi.org/10.5281/zenodo.25709376)

Deterministic, zero-dependency Python 3.8+ tools for evaluating six-slot EVA text patterns and Currier Mode A/B shifts in the Voynich Manuscript (Beinecke MS 408).

See [Voynich/README.md](Voynich/README.md) for CLI usage, regression examples, and benchmark instructions.

The primary CLI accepts `--seed` (default 42), `--null-trials` (default 0),
`--format` (`txt`, `json`, `csv`, `tsv`), `--output PATH`, and
`--manifest PATH` for reproducible controls, machine-readable records, and
provenance. Example:

```sh
python Voynich/voynich_cfg_parser.py --input test_corpus.txt --seed 42 --null-trials 50 --format json --output results.json --manifest manifest.json
```

![Voynich Six-Slot CFG Word Anatomy](Voynich/slot_anatomy.svg)

