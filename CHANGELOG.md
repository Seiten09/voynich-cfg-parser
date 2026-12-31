# Changelog

Release dates and labels follow the repository's published GitHub releases.
Run `python -m unittest discover` from the repository root. Randomized controls
use local seeded generators, defaulting to 42; record the seed and inputs for
reproducible experiments. See [CONTRIBUTING.md](CONTRIBUTING.md).

## v4.4.1 - 2026-12-31

- Add `python -m voynich_bayes.pipeline`, an end-to-end held-out evaluation of an IVTFF
  transcription with a JSON report. Its summary states whether a pooled result survives the
  scribe/quire control; `--nuisance-perm` sets the (slow) log-linear permutation count.
- Run pytest (with numpy/scipy) in CI; score preregistered predictions with a page-level
  permutation test.

## v4.4.0 - 2026-12-31

- Organize the Bayesian held-out evaluation code as the `voynich_bayes` package
  (`corpus`, `validation`, `analysis`, `tests`); `audit_semantic_blind` now lives in
  `voynich_bayes.analysis`.
- Add deterministic `synthetic`, `prereg` and `expert_review_parser` modules.

## v4.3.0 - 2026-12-30

- Synchronize version metadata for the FAIR4RS and semantic benchmark
  reproducibility release.

## v4.2.2 - 2026-12-30

- Exclude uninterpreted cores from semantic scoring by default; report coverage
  and document the speculative gloss sources and null assumptions.
- Describe the exploratory 30-seed eligible H-corpus negative-control benchmark.

## v4.2.1 - 2026-12-30

- Synchronize documentation and citation metadata for the semantic audit.

## v4.2.0 - 2026-12-30

- Add FAIR software metadata, contributor guidance, SPDX identifiers, and a
  draft paper, with cross-platform CI.
- Make the semantic benchmark reproducible with a pinned corpus fixture,
  recorded hashes, and an exact permutation null.
- Add the blind semantic audit with seeded folio decoys and dictionary-shuffle
  null tests for parser JSON and CSV exports.

## v4.1.0 - 2026-12-30

- Add seeded negative controls, locus-aware exports, and deterministic
  provenance manifests.

## v4.0.1 - 2026-12-30

- Synchronize documentation and citation metadata.

## v4.0.0 - 2026-12-30

- Tighten IVTFF input validation and add an independent implementation
  comparison for a restricted subset.

## v3.0.0 - 2026-12-30

- Add a reference PDF of the manuscript's first 20 pages.

## v2.3.0 - 2026-12-30

- Share and check grammar definitions, improve provenance, and reject
  IVTFF records without recognized transcriber codes.

## v2.2.2 - 2026-12-30

- Publish v2.2.2.

## V2.2.1 - 2026-12-29

- Document compound core coverage, ruleset synchronization, and CI.

## v2.2.0 - 2026-12-28

- Publish v2.2.0.

## v2.1.1 - 2026-12-28

- Publish the Currier-Stolfi CFG parser and audit suite release.
