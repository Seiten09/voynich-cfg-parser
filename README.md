# voynich-cfg-parser (`v2.2.1`)

[![CI Status](https://github.com)](https://github.com)
[![DOI](https://zenodo.org)](https://doi.org)

Deterministic, zero-dependency Python 3.8+ tools for evaluating six-slot EVA text patterns and Currier Mode A/B shifts in the Voynich Manuscript (Beinecke MS 408).

See [Voynich/README.md](Voynich/README.md) for full installation, CLI usage, and reproducibility documentation.

### Voynich Six-Slot CFG Word Anatomy (`v2.2.1`)
* `[Prefix] + [Mantle] + [Gallows] + [Core] + [Tally] + [Suffix]`
* Example 1: `qo` (`Prefix`) + `k` (`Gallows`) + `e` (`Core`) + `dy` (`Suffix`) → `qokedy`
* Example 2: `shol` (`Core`) + `dy` (`Suffix`) → `sholdy`
