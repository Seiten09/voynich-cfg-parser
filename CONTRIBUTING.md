# Contributing

Report bugs and propose changes through GitHub issues or pull requests. Include
the command, input provenance, Python version, expected behavior, and observed
behavior when reporting a problem. Do not upload unpublished or restricted
transcriptions without permission.

## Development and tests

The parser tools use the Python standard library. The Bayesian analysis tests
also require pytest, NumPy, and SciPy. From the repository root, run:

```sh
python -m pip install pytest==8.4.2 numpy==2.2.6 scipy==1.15.3
python -m unittest discover
python -m pytest voynich_bayes/tests
```

CI runs the suites on Linux and Windows with Python 3.10, 3.11, and 3.12.
Add focused regression tests for behavior changes, including invalid input and
reproducibility where applicable.

## Reproducibility and scientific claims

Randomized CLI controls use a local `random.Random(seed)` and default to seed
42. Pass `--seed` explicitly for experiments; record the seed, trial count,
input and ruleset hashes, parser version, and any corpus filters. Do not mutate
the process-wide random generator when adding stochastic controls. Semantic
audit decoys and dictionary shuffles each use a local generator initialized
with the supplied seed.

Primary parser provenance timestamps default to the Unix epoch; set
`SOURCE_DATE_EPOCH` when a specific timestamp is needed. Runtime and platform
metadata can differ across hosts, so fixed seeds alone do not guarantee
byte-identical manifests everywhere.

Keep unsupported or ambiguous IVTFF input visible rather than silently
discarding it. Explain sampling, exclusions, null assumptions, and limitations;
the included domain glosses are speculative and are not translations.
Independent data and preregistration are needed for confirmatory claims.

## Licensing

Contributions are made under the repository's [MIT license](LICENSE). Add
`# SPDX-License-Identifier: MIT` to new Python files, after any shebang.
