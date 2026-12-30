---
title: "voynich-cfg-parser: Reproducible Structural and Semantic Controls for Voynich Transliteration Research"
tags:
  - Python
  - digital humanities
  - computational linguistics
  - Voynich manuscript
  - reproducible research
authors:
  - name: Erik Catalan
    orcid: 0009-0009-2218-6583
    affiliation: 1
affiliations:
  - name: "Independent Researcher"
    index: 1
date: 30 December 2026
bibliography: paper.bib
---

# Summary

The Voynich manuscript (Beinecke MS 408) is an illustrated manuscript whose
writing system and language remain undeciphered. Researchers study
transliterations of its glyphs to describe recurring word forms and their
distribution across the manuscript. A computational match to a proposed
pattern, however, does not by itself establish what a word means.

`voynich-cfg-parser` is a Python toolkit for testing explicitly defined
structural hypotheses about Voynich transliterations. It segments eligible
tokens using a six-slot grammar and reports which tokens do and do not match.
The toolkit provides reproducible negative controls, folio-aware data exports,
and an exploratory semantic audit. Its software and experimental rules are
available under the MIT license. This draft describes version 4.2.2 and
subsequent reproducibility work on the development branch; the companion
methodological study is *Walking Out of the Dark Wood* [@catalan2026].

# Statement of need

Research on an undeciphered text requires a distinction between observed
patterns and interpretations imposed on those patterns. Researchers need to
record exactly which transliteration, parsing rules, and randomization
settings produced a result. They also need to compare a proposed pattern with
plausible alternatives rather than treating a high match rate as conclusive.
Without that information, differences between analyses can reflect different
inputs or processing choices rather than a property of the manuscript.

The toolkit is intended for digital-humanities researchers and computational
linguists who want to inspect a particular grammar and its behavior on EVA
transliterations. It exposes token-level parses and failures rather than
returning only a summary percentage. Folio-level labels in a supported IVTFF
input permit analyses that keep local groupings visible. None of the included
grammar, folio classifications, or gloss hypotheses should be taken as an
independently established reading of the manuscript.

# State of the field

The Landini--Stolfi interlinear transcription provides transcriber-labelled
material that can be used to compare transcription choices [@lsi]. The
separately developed Voynich Computational Analysis Toolkit (VCAT) includes an IVTFF
reader and tokenization profiles [@vcat]. Such tools address transcription
access and preprocessing; `voynich-cfg-parser` instead packages a specific
six-slot hypothesis with grammar-match diagnostics and seeded controls.
Its choice of grammar and its experimental semantic mapping are project
hypotheses, not features that an independent corpus reader is expected to
endorse.

The repository includes an exploratory comparison with a pinned VCAT revision
over an eligible subset of records. Agreement between tokenizers on that
subset is useful as an interoperability check, but the implementations share
source transcription material and may share mistakes. It is not a gold
standard for manuscript readings, full IVTFF conformance, or the grammar.
Maintaining a separate tool makes the tested grammar and its null models
explicit without requiring those assumptions to be incorporated into a
general-purpose transcription reader.

# Software design

The primary parser represents a token using optional prefix, mantle, gallows,
tally, and suffix slots around a required core. It retains token status and
failure reasons, and exports token records as JSON, CSV, or TSV. Its restricted
IVTFF reader selects a transcriber and optionally a folio.

Structural controls compare the observed grammar-match fraction with
within-token character shuffles and a first-order character Markov baseline.
They use locally seeded pseudorandom generators; the command-line default is
42. The tools report control statistics and can record input and implementation
hashes. These design choices make runs easier to repeat and audit, although a
fixed seed is not a guarantee of byte-identical manifests across platforms.

The semantic audit accepts locus-bearing JSON or CSV output from the primary
parser. For an evaluation set, it creates one decoy per folio by shuffling
cores and suffixes independently within that folio while retaining other
slot values. This preserves their separate frequencies, not core--suffix pair
frequencies. It removes explicit folio labels and keeps a separate unblinding
key. Deterministic identifiers are not cryptographic secrecy: the seed and
candidate labels may permit identification. Decoys are a stimulus generation
method, not proof that a blind evaluation has actually occurred.

For its dictionary-shuffle control, the audit holds the real parses fixed and
permutes domain assignments across mapped cores. Folio coherence is the
probability that two distinct mapped token occurrences share a domain; the
reported statistic is the unweighted mean across scorable folios. The
upper-tail Monte Carlo p-value uses a +1 correction. An optional exact mode
enumerates all permutations for up to eight mapped cores and reports the
upper-tail proportion without that correction. Duplicate tags are retained
with their permutation multiplicities. A zero null standard deviation yields
an undefined, rather than zero, z-score. This null assumes domain assignments
are exchangeable across mapped cores. Uninterpreted cores are
excluded by default, and reports expose frequencies and folio coverage.
Repository-internal glosses are speculative and do not provide independent
semantic evidence. In particular, repeated occurrences of the same core can
contribute concordant pairs. These choices constrain what the test measures.

# Limitations and input handling

The primary CLI strips inline IVTFF `<...>`, `[...]`, and `{...}` content
before six-slot parsing. For example, `qok[?]edy` becomes `qokedy`; the
bracketed uncertainty is removed, not resolved. The token output does not
annotate individual removals; the CLI emits a standard-error warning with the
locus and removed inline markers for each affected selected record. Users
must retain those warnings and inspect the original input.
Other unsupported notation can be rejected. These preprocessing
choices are lossy and do not establish an authoritative transcription.

# Research impact statement

The release provides inspectable code, rules, tests, and reproducibility
metadata for exploratory analyses. An exploratory session on an eligible
H-transcriber subset of the Landini--Stolfi transcription used 1,684 loci,
with 5,211 valid parsed tokens across 165 folios. Under the conservative
mapping, 141 folios had at least two scored tokens. Repeating the null test
with 30 seeds and 1,000 trials per seed produced empirical p-values from
approximately 0.633 to 0.704. This is a sensitivity check of Monte Carlo
variation for one selected corpus subset and mapping, not a held-out
confirmatory study or evidence for semantic interpretation.

The four scored cores comprise one shared-domain pair and two singleton
domains. Although there are 24 labelled permutations, coherence distinguishes
only six pair partitions; this substantially limits the null's resolution.
Exact enumeration gives upper-tail p = 2/3 and z = -0.0589 for this subset,
under the same exchangeability assumption. It removes Monte Carlo error, not
uncertainty about the mapping, corpus selection, or interpretation.

The CC0 transcription subset, filtering rules, full per-seed results, hashes,
and exact result are archived with the repository. Reproduce the JSON artifact
from the repository root with:

```sh
python scripts/reproduce_h_corpus_benchmark.py --output h_corpus_benchmark.json
```

The script uses the checked-in 1,684-locus fixture, which contains H records
with lowercase ASCII letters, periods, and alignment whitespace. The fixture
can also be checked against a pinned Latin-1 source with `--source PATH`; that
option records the source hash in the output. See the repository documentation
for source attribution and hashes. The recorded artifact is
`paper/h_corpus_benchmark.json`; differences in the software implementation or
runtime may affect reproduction.

The repository's regression suite and documented commands support
reproduction of software behavior, but they do not establish that the grammar
matches linguistic structure. Broader claims would require independently
established glosses, representative transcriptions, preregistered analyses,
and independent evaluation.

# AI usage disclosure

GitHub Copilot assisted with code, documentation, and this paper draft. The
repository's automated tests were used to check software behavior; they do not
validate scholarly claims. The author must review the draft, its references,
and the complete development history before submission.

# Acknowledgements

No external funding received.

# References
