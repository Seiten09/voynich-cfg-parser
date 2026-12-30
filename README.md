# voynich-cfg-parser (`v4.2.2` — Conservative blind semantic validation)

[![Tests](https://github.com/Seiten09/voynich-cfg-parser/actions/workflows/tests.yml/badge.svg)](https://github.com/Seiten09/voynich-cfg-parser/actions/workflows/tests.yml)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25709376.svg)](https://doi.org/10.5281/zenodo.25709376)

Deterministic, zero-dependency Python 3.8+ tools for evaluating six-slot EVA text patterns and Currier Mode A/B shifts in the Voynich Manuscript (Beinecke MS 408). Version `v4.2.2` adds a conservative blind semantic validation pipeline and a 30-seed H-corpus dictionary-shuffle negative-control benchmark.

See [Voynich/README.md](Voynich/README.md) for CLI usage, regression examples, and benchmark instructions.
See [CONTRIBUTING.md](CONTRIBUTING.md) for testing and reproducibility guidance,
and [CHANGELOG.md](CHANGELOG.md) for release history.

## Highlights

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
- Adds the conservative `audit_semantic_blind.py` pipeline with shuffled folio
  decoys and a dictionary-shuffle null test. Uninterpreted cores are excluded
  by default; domain mappings and glosses remain speculative.
- Adds a 30-seed dictionary-shuffle negative-control benchmark on the eligible
  H-transcriber corpus subset. With 1,000 trials per seed, p-values ranged
  from 0.633 to 0.704; this is exploratory, not semantic validation.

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

The audit accepts parser JSON or CSV exports with IVTFF loci. It writes the
blinded set, report, and `unblind_key.json` under `audit_out/`; keep the key
private until evaluation is complete. Deterministic identifiers do not provide
cryptographic secrecy. The provided mapping groups uninterpreted cores together;
they are excluded from scoring by default. `--include-uninterpreted` opts in to
that assumption. Reports list core frequencies, assigned tags, and the number
of folios included in the statistic. All glosses are hypotheses, not validated
meanings or evidence of a translation.

The score is the unweighted mean across scorable folios of the probability that
two distinct mapped core tokens share a domain. The null randomly permutes
domain assignments across mapped cores, assuming those core labels are
exchangeable under the null; the empirical p-value is upper-tailed with a +1
correction. See `core_domains.sources.json` for the source and rationale for
each mapped label. These internal gloss hypotheses do not constitute independent
semantic evidence; treat the result as exploratory.

![Voynich Six-Slot CFG Word Anatomy](Voynich/slot_anatomy.svg)

