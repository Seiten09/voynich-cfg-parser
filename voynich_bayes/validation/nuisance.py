"""Does illustration type predict the text once scribe and quire are controlled?"""
from __future__ import annotations

import random
from collections import Counter, defaultdict
from math import factorial, prod

import numpy as np
from scipy.optimize import minimize
from scipy.special import log_softmax

from voynich_bayes.analysis.features import featurize
from voynich_bayes.validation.heldout import _naive_bayes, leaf_id


def _shuffle_leaves(labels, strata, rng):
    """Permute page labels as whole leaves, among equal-sized leaves of the same stratum."""
    leaves = defaultdict(list)
    for page in sorted(labels):
        leaves[(strata[page], leaf_id(page))].append(page)
    blocks = defaultdict(list)
    for (stratum, _), pages in leaves.items():
        blocks[(stratum, len(pages))].append(pages)
    out = {}
    for group in blocks.values():
        values = [[labels[p] for p in pages] for pages in group]
        rng.shuffle(values)
        for pages, vals in zip(group, values):
            out.update(zip(pages, vals))
    return out


def _testable(labels, strata, min_labelings=20):
    """Whether `_shuffle_leaves` can move every type and reach enough distinct labelings."""
    leaves = defaultdict(list)
    for page in sorted(labels):
        leaves[(strata[page], leaf_id(page))].append(labels[page])
    blocks = defaultdict(Counter)
    for (stratum, _), values in leaves.items():
        blocks[(stratum, len(values))][tuple(values)] += 1
    movable = {v for c in blocks.values() if len(c) > 1 for values in c for v in values}
    n = prod(factorial(sum(c.values())) // prod(map(factorial, c.values()))
             for c in blocks.values())
    return movable == set(labels.values()) and n >= min_labelings


def _balanced_accuracy(truth, predicted):
    return float(np.mean([np.mean([predicted[p] == c for p in truth if truth[p] == c])
                          for c in set(truth.values())]))


def evaluate_cross_scribe(folios, categories, scribes, features="word", train_scribes=None,
                          test_scribes=None, min_train=2, n_perm=500, seed=0):
    """Train on some hands, test on others, using only types both sides share.

    By default each hand is held out in turn. Leaves appearing in the test hands are removed
    from training. With fewer than two shared types there is nothing to discriminate, so the
    result is marked not identifiable. `p` is None when leaf permutation cannot move every
    shared type or allows fewer than 20 distinct labelings.
    """
    pages = {p: featurize(t, features) for p, t in folios.items() if p in scribes}
    hands = sorted(set(scribes.values()))
    splits = [test_scribes] if test_scribes else [[h] for h in hands]
    out = {}
    for held in splits:
        train_hands = set(train_scribes or hands) - set(held)
        test = [p for p in pages if scribes[p] in held]
        leaves = {leaf_id(p) for p in test}
        train = [p for p in pages if scribes[p] in train_hands and leaf_id(p) not in leaves]
        n_train = Counter(categories[p] for p in train)
        n_test = Counter(categories[p] for p in test)
        shared = sorted(c for c in n_test if n_train[c] >= min_train)
        row = {"shared_types": shared, "train_support": {c: n_train[c] for c in shared},
               "test_support": {c: n_test[c] for c in shared}, "identifiable": len(shared) >= 2}
        if row["identifiable"]:
            truth = {p: categories[p] for p in test if categories[p] in shared}
            pred = _naive_bayes({p: pages[p] for p in train if categories[p] in shared}, categories,
                                {p: pages[p] for p in truth}, uniform_prior=True)
            score = _balanced_accuracy(truth, pred)
            rng, one = random.Random(seed), dict.fromkeys(truth, 0)
            p_value = None
            if _testable(truth, one):
                hits = sum(_balanced_accuracy(_shuffle_leaves(truth, one, rng), pred) >= score
                           for _ in range(n_perm))
                p_value = (1 + hits) / (1 + n_perm)
            row.update(balanced_accuracy=score, chance=1 / len(shared), p=p_value)
        out["+".join(map(str, held))] = row
    return out


def _fit(counts, design, background, penalty):
    """MAP estimate of W in softmax(background + design @ W) with a Gaussian prior on W."""
    totals = counts.sum(1, keepdims=True)
    shape = design.shape[1], counts.shape[1]
    # diagonal preconditioner: approximate curvature differs hugely between rare and common features
    scale = 1 / np.sqrt(np.outer(design.T @ totals.ravel(), np.exp(background)) + penalty)

    def loss(flat):
        w = flat.reshape(shape) * scale
        logp = log_softmax(background + design @ w, axis=1)
        grad = (design.T @ (totals * np.exp(logp) - counts) + penalty * w) * scale
        return -(counts * logp).sum() + penalty / 2 * (w ** 2).sum(), grad.ravel()

    res = minimize(loss, np.zeros(shape[0] * shape[1]), jac=True, method="L-BFGS-B",
                   options={"maxiter": 500, "ftol": 1e-9, "gtol": 1e-3})
    return res.x.reshape(shape) * scale


def _prepare_folds(data, pages, quires, min_count):
    """Leave-one-quire-out count matrices; independent of the type labels."""
    folds = []
    for q in sorted({quires[p] for p in pages}):
        train = [p for p in pages if quires[p] != q]
        test = [p for p in pages if quires[p] == q]
        total = Counter(f for p in train for f in data[p])
        vocab = {f: i for i, f in enumerate(sorted(f for f, n in total.items() if n >= min_count))}
        matrix = np.zeros((len(pages), len(vocab) + 1))  # last column: rare or unseen
        row = {p: i for i, p in enumerate(train + test)}
        for p, i in row.items():
            for f, n in Counter(data[p]).items():
                matrix[i, vocab.get(f, len(vocab))] += n
        tr, te = matrix[:len(train)], matrix[len(train):]
        freq = tr.sum(0) + 0.5
        folds.append((q, train, test, tr, te, np.log(freq / freq.sum())))
    return folds


def _design(keys):
    """One-hot design over the distinct rows of (effect, ...) tuples."""
    cells = sorted(set(keys))
    columns = sorted({(i, v) for cell in cells for i, v in enumerate(cell)})
    index = {c: j for j, c in enumerate(columns)}
    x = np.zeros((len(cells), len(columns)))
    for r, cell in enumerate(cells):
        for i, v in enumerate(cell):
            x[r, index[(i, v)]] = 1
    return cells, index, x


def _fit_cells(counts, keys, background, penalty):
    cells, index, x = _design(keys)
    summed = np.array([counts[[k == c for k in keys]].sum(0) for c in cells])
    return index, _fit(summed, x, background, penalty)


def _run(folds, labels, scribes, quires, scored, penalty, null_cache):
    pred, delta, tokens = {}, {}, {}
    for q, train, test, tr, te, background in folds:
        if not any(p in scored for p in test):
            continue
        if q not in null_cache:  # the nuisance-only model never sees the labels
            null_cache[q] = _fit_cells(tr, [(scribes[p], quires[p]) for p in train], background, penalty)
        n_index, n_w = null_cache[q]
        index, w = _fit_cells(tr, [(scribes[p], quires[p], labels[p]) for p in train],
                              background, penalty)
        types = sorted({labels[p] for p in train})
        for i, p in enumerate(test):
            if p not in scored:
                continue
            # the held-out quire has no estimate, so its effect is the prior mean, zero
            base = background + (w[index[(0, scribes[p])]] if (0, scribes[p]) in index else 0)
            ll = {t: float(te[i] @ log_softmax(base + w[index[(2, t)]])) for t in types}
            null = background + (n_w[n_index[(0, scribes[p])]] if (0, scribes[p]) in n_index else 0)
            pred[p] = max(ll, key=ll.get)
            true_ll = ll.get(labels[p], float(te[i] @ log_softmax(base)))
            delta[p] = true_ll - float(te[i] @ log_softmax(null))
            tokens[p] = te[i].sum()
    return pred, delta, tokens


def residualize_nuisance(folios, categories, scribes, quires, features="word", sigma=1.0,
                         min_count=3, n_perm=0, n_boot=2000, seed=0):
    """Compare log-linear token models with and without an illustration-type effect.

      null: background + scribe + quire
      full: background + scribe + quire + type
    Every effect is a vector over features with a N(0, sigma^2) prior. Evaluation leaves out
    one quire at a time. Only types found in two or more quires are scored.

    gain_per_token: mean held-out log-likelihood gain (nats) from adding type, with a 95%
    bootstrap interval over quires. balanced_accuracy: type predicted from the text given the
    scribe, uniform type prior. p-values shuffle types between leaves of the same scribe.
    Gains are not comparable across feature kinds (different units; n-grams overlap).
    """
    pages = sorted(p for p in folios if p in scribes and p in quires and p in categories)
    data = {p: featurize(folios[p], features) for p in pages}
    spread = defaultdict(set)
    for p in pages:
        spread[categories[p]].add(quires[p])
    types = sorted(c for c, qs in spread.items() if len(qs) >= 2)
    if len(types) < 2:
        raise ValueError("fewer than two types span two or more quires")
    scored = {p for p in pages if categories[p] in types}
    folds, cache, penalty = _prepare_folds(data, pages, quires, min_count), {}, sigma ** -2

    def score(labels):
        current = {p for p in pages if labels[p] in types}
        pred, delta, tokens = _run(folds, labels, scribes, quires, current, penalty, cache)
        bal = _balanced_accuracy({p: labels[p] for p in pred}, pred)
        return bal, sum(delta.values()) / sum(tokens.values()), pred, delta, tokens

    labels = {p: categories[p] for p in pages}
    bal, gain, pred, delta, tokens = score(labels)
    by_quire = defaultdict(lambda: np.zeros(2))
    for p in delta:
        by_quire[quires[p]] += delta[p], tokens[p]
    stats = np.array([by_quire[q] for q in sorted(by_quire)])
    picks = np.random.default_rng(seed).integers(0, len(stats), (n_boot, len(stats)))
    boot = stats[picks].sum(1)
    out = {"types": types, "excluded": dict(Counter(categories[p] for p in pages if p not in scored)),
           "n_pages": len(scored), "chance": 1 / len(types), "balanced_accuracy": bal,
           "gain_per_token": float(gain),
           "gain_ci": tuple(float(v) for v in np.percentile(boot[:, 0] / boot[:, 1], [2.5, 97.5])),
           "recall": {c: float(np.mean([pred[p] == c for p in pred if labels[p] == c])) for c in types}}
    if n_perm:
        rng, null = random.Random(seed), []
        for _ in range(n_perm):
            null.append(score(_shuffle_leaves(labels, scribes, rng))[:2])
        for i, (name, value) in enumerate((("p_balanced_accuracy", bal), ("p_gain", gain))):
            out[name] = (1 + sum(n[i] >= value for n in null)) / (1 + n_perm)
    return out
