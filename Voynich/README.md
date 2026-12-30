# Voynich CFG Parser (`v4.2.0` — FAIR4RS compliance and semantic benchmark reproducibility)
[![Tests](https://github.com/Seiten09/voynich-cfg-parser/actions/workflows/tests.yml/badge.svg)](https://github.com/Seiten09/voynich-cfg-parser/actions/workflows/tests.yml)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25709376.svg)](https://doi.org/10.5281/zenodo.25709376)

Deterministic, zero-dependency Python 3.8+ parser, Currier Mode A/B classifier, and Monte Carlo audit suite for Voynich Manuscript (Beinecke MS 408) EVA transliterations.
![Primary parser six-slot CFG word anatomy](slot_anatomy.svg)

## What's New in `v4.2.0`

- Add FAIR software metadata, contributor guidance, SPDX identifiers, and a
  draft paper, with cross-platform CI.
- Reproduce the semantic benchmark using a pinned corpus fixture, recorded
  hashes, and an exact permutation null.

## `v4.2.2`

- Add the conservative `audit_semantic_blind.py` pipeline, excluding
  uninterpreted cores by default and recording score coverage and gloss
  provenance. Domain mappings remain speculative hypotheses, not translations.
- Add a 30-seed dictionary-shuffle negative-control benchmark on the eligible
  H-transcriber corpus subset. With 1,000 trials per seed, p-values ranged
  from 0.633 to 0.704; this is exploratory, not semantic validation.

## `v4.1.0`

- Add seeded shuffle and first-order Markov null controls, outlier diagnostics,
  locus-aware CSV/TSV/JSON records, and reproducible provenance.

## `v4.0.1`

- Synchronize documentation and citation metadata with the release.

## `v4.0.0` — Safer IVTFF analysis

- Reject ambiguous or unsupported IVTFF notation and invalid locus numbers rather than silently normalizing them.
- Add a reproducible exploratory comparison with an independent IVTFF implementation; this is not a scientific gold standard.

## Earlier changes

- Added [`voynich_first_folios.pdf`](../voynich_first_folios.pdf), containing the first 20 pages of the [Wikimedia Commons manuscript PDF](https://commons.wikimedia.org/wiki/File:Voynich_Manuscript.pdf). This is a reference image document, not a transcription input to the parser.
- Share the primary grammar between the parser and control audit, with tests against both reference grammars.
- Include the IVTFF parser's transitive dependency in experimental provenance manifests.
- Reject IVTFF line records without recognizable transcriber codes instead of treating them as plain text.
- Update CI actions and add grammar, manifest, threshold, and input-format regression tests.
- Synchronized the primary and experimental terminal lists with their reference grammars and added a six-token regression test.
- Corrected the parser diagram, citation metadata, documentation links, and benchmark instructions.
- Enabled manual dispatch of the test workflow.

## Grammar and CI

- **Terminal vocabularies:** Both parsers and their reference grammars include the cores `eol`, `achy`, `ore`, `re`, and `aiin`, and suffix `ny`. Their complete grammars and segmentation choices differ.
- **Regression coverage:** The primary parser accepts `qokedy sholdy cthres dkeoliiidy qokaiiny fachys` (6/6). `chcthy` remains an unmapped outlier.
- **CI:** The test workflow runs on Linux, macOS, and Windows with Python 3.10–3.12 on pushes, pull requests, or manual dispatch. The suite includes manifest and audit checks.

The core slot is required in both grammars. The primary parser treats standalone `s`, `o`, and `y` as unmapped delimiters. Experimental interlinear glosses are speculative and are not translations.
The primary parser and control audit share one grammar; tests check both parser grammars against their reference rulesets.

The semantic audit excludes cores tagged `uninterpreted_core` by default.
`core_domains.json` is a hypothesis map derived from repository glosses, not an
independently validated lexicon; use `--include-uninterpreted` only for an
explicit sensitivity comparison. The report records frequencies and scored
folio counts so sparse coverage is visible. `core_domains.sources.json`
documents the repository-internal gloss hypotheses and domain-grouping choices.
The dictionary-shuffle null assumes domain labels are exchangeable across
mapped cores; its result is exploratory, not independent evidence of meaning.

## Project Layout

- [`voynich_cfg_parser.py`](voynich_cfg_parser.py) — Primary six-slot parser and Currier classifier.
- [`experimental_interlinear.py`](experimental_interlinear.py) — Experimental segmentation and speculative glosses (`json`, `csv`, `jsonl`).
- [`audit_table1.py`](audit_table1.py) — Folio-level and external IVTFF coverage audit.
- [`audit_controls.py`](audit_controls.py) — Seeded Monte Carlo intra-word shuffle benchmark.
- [`stats_controls.py`](stats_controls.py), [`io_adapter.py`](io_adapter.py), and
  [`provenance.py`](provenance.py) — Primary parser controls, exports, and provenance.
- [`experimental_ruleset.cfg`](experimental_ruleset.cfg) and [`ruleset.cfg`](../ruleset.cfg) — Experimental and primary reference grammars.
- [`test_corpus.txt`](../test_corpus.txt) and [`expected_output.txt`](../expected_output.txt) — Reference input and pinned primary parser output.
- [`tests/`](../tests/) — Standard-library regression suite and fixtures.

## Quick Start

Requires **Python 3.8+** with no external packages. Run the following commands from the repository root. The IVTFF examples require a local transcriber-labelled `transcriptions.ivtff` corpus file.

```bash
# Parse the six-token regression example
python3 Voynich/voynich_cfg_parser.py --text "qokedy sholdy cthres dkeoliiidy qokaiiny fachys"

# Parse the checked-in reference corpus and write a deterministic SHA-256 manifest
python3 Voynich/voynich_cfg_parser.py --input test_corpus.txt --manifest run.json

# Export records and seeded null controls
python3 Voynich/voynich_cfg_parser.py --input test_corpus.txt --seed 42 --null-trials 50 --format json --output results.json --manifest run.json

# Filter a single transcriber and folio from an external IVTFF corpus
python3 Voynich/voynich_cfg_parser.py --input transcriptions.ivtff --transcriber H --folio f1r

# Run experimental interlinear segmentation (JSON, CSV, or JSONL)
python3 Voynich/experimental_interlinear.py --input transcriptions.ivtff --transcriber H --format csv

# Run folio coverage and Monte Carlo shuffle audits on built-in data
python3 Voynich/audit_table1.py
python3 Voynich/audit_controls.py --trials 1000 --seed 42

# Run the full test suite
python3 -m unittest discover -v
```

The six-token example has 100% primary CFG compliance, 50% `-dy`, and 33.33% `qo-`; the primary classifier reports Language B. It is a small illustrative sample, not a corpus-wide result. To benchmark those exact tokens rather than the built-in audit corpus:

```bash
PYTHONPATH=Voynich python3 - <<'PY'
from audit_controls import run_benchmark

tokens = "qokedy sholdy cthres dkeoliiidy qokaiiny fachys".split()
run_benchmark(tokens, label="Six-token example", trials=1000, seed=42)
PY
```

For transcriber-labelled IVTFF input, `--transcriber` selects one transcription and `--folio` filters a folio. IVTFF line records without transcriber codes, such as those in the available ZL3b-n file, are not supported. The primary parser's `--json` is an alias for `--format json`; the experimental parser's CSV and JSONL formats output per-folio summaries. The experimental mode thresholds differ from the primary classifier's thresholds.

### Primary CLI exports and controls

`--seed INT` defaults to 42 and uses an isolated random generator. Set
`--null-trials N` (default 0) to compare the observed valid fraction against
within-token shuffles and a first-order character Markov model, including
word-start and end transitions. Each trial generates the original number of
words. The Markov model preserves transition probabilities in expectation,
not exact counts or word lengths. Null SD is the sample standard deviation
(zero for one trial); zero SD yields JSON `null` for the z-score. The
upper-tail empirical p-value counts null rates greater than or equal to the
observed rate, with a +1 correction. Empty inputs cannot run null trials.

`--format txt|json|csv|tsv` defaults to the existing text report; `--output PATH`
writes it to a file instead of stdout. JSON contains summary metrics,
`outliers`, optional `null_controls`, and a `tokens` array. CSV and TSV contain
one record per token with the locus, token, status, six slots, and
`failure_reason` columns. Outlier rates use all input tokens as the denominator;
top tokens are ordered by decreasing frequency and alphabetically for ties.
Failure reasons are heuristic furthest-reachable grammar-stage diagnostics,
not unique explanations of ambiguous segmentations. Standalone delimiters
and tokens without letters have their own reasons.

`--manifest PATH` writes sorted JSON with corpus and primary reference
ruleset SHA-256 hashes, runtime, seed, semantic CLI parameters, summary
metrics, and implementation hashes. Output paths and inline input text are
omitted from CLI parameters; inline input is identified by its hash.
For byte-identical manifests, `timestamp_utc` uses `SOURCE_DATE_EPOCH` (Unix
seconds), defaulting to `1970-01-01T00:00:00Z` when unset rather than recording
wall-clock time. Set the variable to a known release or run timestamp when
one is required. Runtime/platform changes can still change a manifest.

### IVTFF tokenization limitations

The shared reader accepts a **restricted EVA subset**, not every IVTFF file.
If an IVTFF header is present it must specify `Eva-`; headerless inputs are
assumed to be EVA. The reader treats `.` as a definite word boundary and the
legacy `-` and `=` as breaks; it ignores interlinear alignment whitespace,
free comments (`<!...>`), and paragraph tags (`<%>` and `<$>`). These rules
are informed by the [IVTFF 1.7 specification](https://voynich.nu/data/previous/IVTFF_format_1_7.pdf)
and the notation notes in the [Landini–Stolfi interlinear corpus](https://raw.githubusercontent.com/HinataSoft/voytools/main/data/LSI_ivtff_0d.txt)
(IVTFF 1.5). The test suite includes one manually enumerated record from that
corpus, whose downloaded bytes had SHA-256
`ab6f89c1e33352c030e9c9a81ff494b1743e9af3a3a59b95e37c979e39267f21`.

The primary CLI additionally strips inline `<...>`, `[...]`, and `{...}`
content and `#` comments before parsing selected records. This is a lossy
preprocessing choice: bracketed alternate readings and ligatures are removed,
not resolved. The primary CLI warns on standard error for each selected
record with removed inline content, identifying its locus and removed markers;
retain those warnings, the original input, and its manifest hash. The shared
reader used by the audit and experimental programs does not strip these tags.
The shared reader **fails rather than silently resolve or discard** uncertainty and
other unsupported notation, reporting the line and locator. This includes
uncertain spaces (`,`), unreadable characters (`?`), alternate readings,
ligature braces, alignment fillers (`!` and `%`), extended glyphs, text tags,
and wrapped records. Selected loci must also have a numeric identifier from
1 to 999. Only the selected transcriber and, when specified, folio
are checked. These rejections are a change from earlier lossy normalization.
The downloaded Landini–Stolfi file also contains bytes that are not UTF-8;
the tools require UTF-8 and will report a decoding error instead of silently
altering the file. Do not remove markers or replace bytes without documenting
and validating the transformation: doing so can change the evidence.

### Independent implementation comparison

The reproducible exploratory comparison in
[`tools/compare_ivtff_reference.py`](../tools/compare_ivtff_reference.py)
uses the separately developed [VCAT parser, profiles and word tokenizer](https://github.com/noah-chelednik/voynich-data/tree/ecd4c8145524d90373535ea3d1617d8190dc8208)
at commit `ecd4c8145524d90373535ea3d1617d8190dc8208` (MIT license).
The input is VCAT's separately distributed Landini–Stolfi IVTFF 1.5 file,
SHA-256 `3f3f2af18cde10efe75c582f49b07b651c3397022fcbfa5854fecc424c121afa`,
which VCAT documents as Latin-1 and CC0. This is a different byte-for-byte
copy from the mirror mentioned above. The original source is not modified.

The protocol selects H and C loci emitted by VCAT whose page IDs match
`f[0-9]+[rv][0-9]*` and whose text contains only lowercase ASCII letters,
periods, spaces and tabs, including at least one letter. It compares each
eligible locus to VCAT's `analysis-v1` profile and `split_words`, then checks
folio-grouped tokens and transcriber selection on the combined eligible
records. The comparison decodes the reference source as Latin-1, selects
ASCII records in memory, and supplies those records to this project's
reader; it does **not** make the original file valid UTF-8 CLI input.

On Python 3.12.3, H matched on **1,684 of 1,684** eligible loci (9,241
tokens) and C on **369 of 369** (2,339 tokens), with both combined selections
matching. The filter excluded 3,531 H and 2,181 C loci emitted by VCAT;
VCAT also reported four malformed source loci before selection. Thus these
results do not measure performance on excluded or rejected records.

To reproduce, with Python 3.11+ and the GitHub CLI:

```bash
ref=$(mktemp -d)
mkdir -p "$ref/parsers" "$ref/vcat"
rev=ecd4c8145524d90373535ea3d1617d8190dc8208
gh api -H 'Accept: application/vnd.github.raw+json' "repos/noah-chelednik/voynich-data/contents/parsers/ivtff_parser.py?ref=$rev" > "$ref/parsers/ivtff_parser.py"
gh api -H 'Accept: application/vnd.github.raw+json' "repos/noah-chelednik/voynich-data/contents/parsers/ivtff_markup.py?ref=$rev" > "$ref/parsers/ivtff_markup.py"
gh api -H 'Accept: application/vnd.github.raw+json' "repos/noah-chelednik/voynich-data/contents/vcat/profiles.py?ref=$rev" > "$ref/vcat/profiles.py"
gh api -H 'Accept: application/vnd.github.raw+json' "repos/noah-chelednik/voynich-data/contents/vcat/words.py?ref=$rev" > "$ref/vcat/words.py"
gh api -H 'Accept: application/vnd.github.raw+json' repos/noah-chelednik/voynich-data/git/blobs/f5e722e709874749b9b4f04b30406c7fb8e67fcc > "$ref/LSI_ivtff_0d.txt"
python3 tools/compare_ivtff_reference.py --reference-dir "$ref" --corpus "$ref/LSI_ivtff_0d.txt"
```

The script checks all five file hashes before importing the reference code
and emits JSON including exclusions, warnings, disagreements, and hashes.
Agreement between implementations over a convenient subset is not an
independently reviewed gold standard or held-out evaluation: both use the
same underlying transliterations and may share errors. It does not validate
manuscript readings, full IVTFF conformance, grammar, Currier classification,
or speculative glosses. Independent transcription review and a preregistered,
representative test set remain necessary.

Each program supports `--manifest PATH` to write a JSON provenance record with input and implementation hashes, runtime details, and run options. The manifest and CSV/JSONL summary schema versions are `1`, separate from the software version.

The checked-in regression examples are not an independently validated held-out corpus. For independent evaluation, use a separately sourced transcription and independently established expected results, record the corpus provenance and hash, and keep it separate from examples used to develop the grammar.

GitHub may require approval before running workflows on Copilot-authored pull requests. After reviewing the changes, use **Approve and run workflows** in the pull request. A manual workflow dispatch can test a commit, but does not resolve an approval requirement for another run; see [GitHub's workflow approval documentation](https://docs.github.com/en/copilot/how-tos/use-copilot-agents/cloud-agent/configuring-agent-settings#allowing-github-actions-workflows-to-run-automatically-when-copilot-pushes).
