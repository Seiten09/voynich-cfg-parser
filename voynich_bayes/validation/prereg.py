"""Preregistration: freeze predictions with a hash, then score them on held-out pages."""
from __future__ import annotations

import hashlib
import itertools
import json
import math
import random


def freeze(spec):
    """(canonical JSON blob, SHA-256 hex digest). Publish the hash before looking at test data."""
    blob = json.dumps(spec, sort_keys=True, indent=2)
    return blob, hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _mean(xs):
    return sum(xs) / len(xs)


def _page_permutation_p(rates, in_domain, n_mc=20000, seed=0):
    """One-sided p that the core's per-page rate is higher in the domain's pages than elsewhere.

    Pages, not tokens, are the unit: tokens within a page are not independent, so the domain
    labels are permuted across pages (exactly when feasible, else by seeded Monte Carlo).
    """
    k, n = len(in_domain), len(rates)
    inside = set(in_domain)
    gap = lambda idx: _mean([rates[i] for i in idx]) - _mean([rates[i] for i in range(n) if i not in idx])
    observed = gap(inside) - 1e-12
    if math.comb(n, k) <= n_mc:
        draws = [set(c) for c in itertools.combinations(range(n), k)]
        return sum(gap(d) >= observed for d in draws) / len(draws)
    rng = random.Random(seed)
    hits = sum(gap(set(rng.sample(range(n), k))) >= observed for _ in range(n_mc))
    return (1 + hits) / (1 + n_mc)


def evaluate_prereg(blob, digest, test_folios, categories):
    """Score frozen {core: domain} predictions on held-out pages.

    Raises ValueError if the blob no longer matches its hash. Each prediction is tested with a
    page-level permutation test (see _page_permutation_p), with the significance level divided
    by the number of predictions when correction is 'bonferroni'. Verdicts: 'matched',
    'not matched', or 'insufficient data' (fewer than min_count occurrences, or no pages of the
    predicted domain or of any other domain).
    """
    if hashlib.sha256(blob.encode("utf-8")).hexdigest() != digest:
        raise ValueError("preregistration blob does not match its hash")
    spec = json.loads(blob)
    predictions = spec["predictions"]
    alpha, min_count = spec.get("alpha", 0.05), spec.get("min_count", 5)
    if spec.get("correction", "none") == "bonferroni":
        alpha /= max(1, len(predictions))
    pages = sorted(test_folios)
    rows = []
    for core, domain in predictions.items():
        counts = [test_folios[f].count(core) for f in pages]
        rates = [c / len(test_folios[f]) if test_folios[f] else 0.0 for c, f in zip(counts, pages)]
        in_domain = [i for i, f in enumerate(pages) if categories[f] == domain]
        n = sum(counts)
        p = 1.0
        if n < min_count or not in_domain or len(in_domain) == len(pages):
            verdict = "insufficient data"
        else:
            p = _page_permutation_p(rates, in_domain)
            verdict = "matched" if p < alpha else "not matched"
        rows.append({"core": core, "predicted": domain, "n": n, "pages": len(pages),
                     "p_value": p, "alpha": alpha, "verdict": verdict})
    return {"rows": rows, "alpha": alpha}
