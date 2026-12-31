# voynich-cfg-parser (`v4.4.1` — voynich_bayes package restructure)

[![Tests](https://github.com/Seiten09/voynich-cfg-parser/actions/workflows/tests.yml/badge.svg)](https://github.com/Seiten09/voynich-cfg-parser/actions/workflows/tests.yml)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25709376.svg)](https://doi.org/10.5281/zenodo.25709376)

Deterministic, zero-dependency Python 3.8+ tools for evaluating six-slot EVA text patterns and Currier Mode A/B shifts in the Voynich Manuscript (Beinecke MS 408). Version `v4.4.1` includes a conservative blind semantic validation pipeline and a reproducible 30-seed H-corpus dictionary-shuffle negative-control benchmark.

See [Voynich/README.md](Voynich/README.md) for CLI usage, regression examples, and benchmark instructions.
See [CONTRIBUTING.md](CONTRIBUTING.md) for testing and reproducibility guidance,
and [CHANGELOG.md](CHANGELOG.md) for release history.
The companion study is [*Walking Out of the Dark Wood*](https://doi.org/10.5281/zenodo.25721567).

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
python -m voynich_bayes.analysis.audit_semantic_blind --parsed results.json --lexicon core_domains.json --out-dir audit_out --seed 42 --trials 1000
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
correction. With `--exact`, up to eight scored cores can instead be enumerated
over all permutations; the upper-tail proportion then uses no +1 correction.
Repeated tags retain their permutation multiplicities, and an undefined
zero-variance z-score is reported as JSON `null`. See
`core_domains.sources.json` for the source and rationale for each mapped
label. These internal gloss hypotheses do not constitute independent semantic
evidence; treat the result as exploratory.

To reproduce the historical 30-seed H-corpus run and its exact null:

```sh
python scripts/reproduce_h_corpus_benchmark.py --output h_corpus_benchmark.json
```

The script checks the hashes of the archived H-subset fixture and mapping,
parses the fixture, and records the per-seed results and implementation hashes.
Use `--source PATH` to additionally verify the selection against either pinned
Latin-1 source. The fixture is a filtered Landini--Stolfi interlinear
transcription (H transcriber), attributed to Gabriel Landini, Jorge Stolfi and
the original transcribers; the corresponding VCAT source is documented as
[CC0-1.0](https://github.com/noah-chelednik/voynich-data/blob/ecd4c8145524d90373535ea3d1617d8190dc8208/docs/SOURCES_LICENSE.md).
The historical mirror's SHA-256 is
`ab6f89c1e33352c030e9c9a81ff494b1743e9af3a3a59b95e37c979e39267f21`;
the [VCAT copy](https://github.com/noah-chelednik/voynich-data/blob/ecd4c8145524d90373535ea3d1617d8190dc8208/data_sources/cache/latin-1/LSI_ivtff_0d.txt)
has SHA-256 `3f3f2af18cde10efe75c582f49b07b651c3397022fcbfa5854fecc424c121afa`.
Both produce the checked-in fixture (SHA-256
`1317e0d4bde63bbffb4f5e784cfd43763c3e7cd33f93a021e0213a2de2373a06`)
under the script's filtering rules. These selected records are not a
representative or held-out corpus.

![Voynich Six-Slot CFG Word Anatomy](Voynich/slot_anatomy.svg)

## Held-out evaluation pipeline (`voynich_bayes`)

```bash
pip install -r requirements-bayes.txt
python -m voynich_bayes.pipeline path/to/transcription.ivtff --out report.json
python -m pytest voynich_bayes tests
```

Loads an IVTFF EVA transcription and tests whether page text predicts illustration type on
unseen pages (leaf-grouped cross-validation, leaf-permutation p-values, Currier-language
strata, scribe/quire controls). The report states its own limit: a result shows that text and
illustration covary, not what any word means. This is evidence for or against a topic signal
and is not a decipherment.
