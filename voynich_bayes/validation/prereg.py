"""Preregistration: freeze predictions with a hash, then score them on held-out pages."""
from __future__ import annotations

import hashlib
import json
import math
from collections import Counter


def freeze(spec):
    """(canonical JSON blob, SHA-256 hex digest). Publish the hash before looking at test data."""
    blob = json.dumps(spec, sort_keys=True, indent=2)
    return blob, hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _binom_sf(k, n, p):
    """P(X >= k) for X ~ Binomial(n, p)."""
    return min(1.0, sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k, n + 1)))


def evaluate_prereg(blob, digest, test_folios, categories):
    """Score frozen {core: domain} predictions on held-out pages.

    Raises ValueError if the blob no longer matches its hash. Each prediction is tested against
    the null that the core's occurrences follow the domain's overall token share, with the
    significance level divided by the number of predictions when correction is 'bonferroni'.
    Verdicts: 'matched', 'not matched', or 'insufficient data' (fewer than min_count occurrences).
    """
    if hashlib.sha256(blob.encode("utf-8")).hexdigest() != digest:
        raise ValueError("preregistration blob does not match its hash")
    spec = json.loads(blob)
    predictions = spec["predictions"]
    alpha, min_count = spec.get("alpha", 0.05), spec.get("min_count", 5)
    if spec.get("correction", "none") == "bonferroni":
        alpha /= max(1, len(predictions))
    total = Counter()
    per_core = {core: Counter() for core in predictions}
    for page, tokens in test_folios.items():
        total[categories[page]] += len(tokens)
        for t in tokens:
            if t in per_core:
                per_core[t][categories[page]] += 1
    grand = sum(total.values())
    rows = []
    for core, domain in predictions.items():
        n, k = sum(per_core[core].values()), per_core[core][domain]
        base = total[domain] / grand if grand else 0.0
        p = _binom_sf(k, n, base) if n else 1.0
        if n < min_count:
            verdict = "insufficient data"
        else:
            verdict = "matched" if k / n > base and p < alpha else "not matched"
        rows.append({"core": core, "predicted": domain, "n": n, "hits": k,
                     "p_value": p, "alpha": alpha, "verdict": verdict})
    return {"rows": rows, "alpha": alpha}
