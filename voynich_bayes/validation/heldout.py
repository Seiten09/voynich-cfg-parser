"""Held-out (cross-validation) evaluation with physically grouped pages."""
from __future__ import annotations

import math
import random
import re
from collections import Counter, defaultdict

import numpy as np

from voynich_bayes.analysis.features import featurize


def leaf_id(page):
    """Physical sheet unit for a page name: f1r, f1v -> f1.

    f85, fRos and f86 are one foldout sheet. Names not starting f<number> are their own group.
    """
    if page == "fRos":
        return "f85/86"
    m = re.match(r"f(\d+)", page)
    if not m:
        return page
    return "f85/86" if m.group(1) in ("85", "86") else m.group()


def _strata(folios, categories, group_by, quires):
    """{category: [[pages of one group], ...]}; a group's category is its pages' majority."""
    if group_by == "leaf":
        key = leaf_id
    elif group_by == "quire":
        if quires is None:
            raise ValueError("group_by='quire' needs quires={page: quire}")
        key = quires.__getitem__
    else:
        raise ValueError("group_by must be 'leaf' or 'quire'")
    groups = defaultdict(list)
    for f in folios:
        groups[key(f)].append(f)
    strata = defaultdict(list)
    for pages in groups.values():
        strata[Counter(categories[f] for f in pages).most_common(1)[0][0]].append(pages)
    return strata


def split_folios(folios, categories, test_frac=0.2, seed=0, group_by="leaf", quires=None):
    """Stratified split that keeps every leaf (or quire) entirely in train or in test.

    group_by='quire' requires quires={page: quire}, e.g. corpus.split_inputs("quire")[1].
    A category with a single group stays in train.
    """
    rng = random.Random(seed)
    test = set()
    for groups in _strata(folios, categories, group_by, quires).values():
        rng.shuffle(groups)
        k = min(max(1, round(len(groups) * test_frac)), len(groups) - 1)
        test.update(f for g in groups[:k] for f in g)
    pick = lambda keep: {f: t for f, t in folios.items() if (f in test) == keep}
    return pick(False), pick(True)


def predict_folio(mapping, tokens, domains, alpha=0.05):
    """Predict a folio's domain from a core->{domain: weight} hypothesis (naive-Bayes style)."""
    score = dict.fromkeys(domains, 0.0)
    for c in tokens:
        w = mapping.get(c, {})
        tot = sum(w.values()) + alpha * len(domains)
        for d in domains:
            score[d] += math.log((w.get(d, 0.0) + alpha) / tot)
    return max(score, key=score.get)


def learn_mapping(folios, categories):
    """Baseline data-driven mapping from training folios only."""
    m = defaultdict(Counter)
    for f, toks in folios.items():
        for c in toks:
            m[c][categories[f]] += 1
    return {c: dict(v) for c, v in m.items()}


def classification_report(y_true, y_pred):
    out = {"accuracy": float(np.mean([a == b for a, b in zip(y_true, y_pred)])),
           "majority_baseline": max(Counter(y_true).values()) / len(y_true), "per_domain": {}}
    for d in sorted(set(y_true) | set(y_pred)):
        tp = sum(a == d and b == d for a, b in zip(y_true, y_pred))
        fp = sum(a != d and b == d for a, b in zip(y_true, y_pred))
        fn = sum(a == d and b != d for a, b in zip(y_true, y_pred))
        out["per_domain"][d] = {"precision": tp / (tp + fp) if tp + fp else 0.0,
                                "recall": tp / (tp + fn) if tp + fn else 0.0}
    return out


def evaluate_heldout(mapping, test_folios, categories):
    domains = sorted(set(categories.values()))
    y_true = [categories[f] for f in test_folios]
    y_pred = [predict_folio(mapping, t, domains) for t in test_folios.values()]
    return classification_report(y_true, y_pred)


def _naive_bayes(train, categories, test, alpha=0.1, uniform_prior=False):
    """Multinomial naive Bayes over pre-featurised folios."""
    counts = defaultdict(Counter)
    for f, toks in train.items():
        counts[categories[f]].update(toks)
    prior = Counter(categories[f] for f in train)
    vocab = set().union(*counts.values())
    classes = sorted(prior)
    den = {c: sum(counts[c].values()) + alpha * len(vocab) for c in classes}
    out = {}
    for f, toks in test.items():
        seen = [t for t in toks if t in vocab]
        out[f] = max(classes, key=lambda c: (0.0 if uniform_prior else math.log(prior[c]))
                     + sum(math.log((counts[c][t] + alpha) / den[c]) for t in seen))
    return out


def _fold_predictions(data, categories, strata, model, k, rng):
    """One grouped, stratified k-fold pass: (page, predicted, training-majority) per page."""
    folds = [[] for _ in range(k)]
    i = 0
    for cat in sorted(strata):
        groups = list(strata[cat])
        rng.shuffle(groups)
        for g in groups:
            folds[i % k].extend(g)
            i += 1
    rows = []
    for fold in folds:
        held = set(fold)
        train = {f: t for f, t in data.items() if f not in held}
        test = {f: data[f] for f in fold}
        if not test:
            continue
        majority = Counter(categories[f] for f in train).most_common(1)[0][0]
        if model == "nb":
            pred = _naive_bayes(train, categories, test)
        else:
            mapping = learn_mapping(train, categories)
            domains = sorted({categories[f] for f in train})
            pred = {f: predict_folio(mapping, t, domains) for f, t in test.items()}
        rows.extend((f, pred[f], majority) for f in fold)
    return rows


def cross_validate(folios, categories, features="word", model="nb", k=5, repeats=5,
                   group_by="leaf", quires=None, seed=0):
    """Repeated grouped k-fold; every page is predicted once per repeat.

    model: 'nb' (multinomial naive Bayes) or 'mapping' (the learn_mapping baseline).
    Baseline is the training folds' majority class. balanced_accuracy is mean recall, for
    which always guessing one class scores 1 / number of classes.
    """
    if model not in ("nb", "mapping"):
        raise ValueError("model must be 'nb' or 'mapping'")
    data = {f: featurize(t, features) for f, t in folios.items()}
    strata = _strata(folios, categories, group_by, quires)
    rng = random.Random(seed)
    rows = [r for _ in range(repeats)
            for r in _fold_predictions(data, categories, strata, model, k, rng)]
    rep = classification_report([categories[f] for f, _, _ in rows], [p for _, p, _ in rows])
    rep["majority_baseline"] = float(np.mean([categories[f] == m for f, _, m in rows]))
    true = {categories[f] for f in folios}
    rep["balanced_accuracy"] = float(np.mean([rep["per_domain"][c]["recall"] for c in true]))
    rep["n_pages"], rep["n_classes"] = len(folios), len(true)
    return rep


def permutation_pvalue(folios, categories, n_perm=200, seed=0, **options):
    """P-value for balanced accuracy, shuffling labels between equal-sized leaves.

    Labels move as whole leaves, so within-leaf agreement is preserved under the null.
    Only leaf grouping is supported: quires differ too much in size to be exchanged.
    """
    options = {**options, "repeats": 1, "group_by": "leaf"}
    observed = cross_validate(folios, categories, seed=seed, **options)["balanced_accuracy"]
    by_size = defaultdict(list)
    for groups in _strata(folios, categories, "leaf", None).values():
        for g in groups:
            by_size[len(g)].append(sorted(g))
    rng, hits = random.Random(seed), 0
    for _ in range(n_perm):
        shuffled = {}
        for groups in by_size.values():
            labels = [[categories[f] for f in g] for g in groups]
            rng.shuffle(labels)
            for g, lab in zip(groups, labels):
                shuffled.update(zip(g, lab))
        hits += cross_validate(folios, shuffled, seed=seed, **options)["balanced_accuracy"] >= observed
    return (1 + hits) / (1 + n_perm)


def evaluate_within_strata(folios, categories, strata, min_groups=2, **options):
    """Cross-validate `categories` separately inside each stratum (e.g. Currier A and B).

    Pages with no stratum are left out. Categories found on fewer than min_groups leaves (or
    quires) inside a stratum cannot be both trained and tested, so they are dropped and listed.
    """
    out = {}
    for s in sorted(set(strata.values())):
        sub = {f: t for f, t in folios.items() if strata.get(f) == s}
        groups = _strata(sub, categories, options.get("group_by", "leaf"), options.get("quires"))
        spread = Counter(c for gs in groups.values() for g in gs for c in {categories[f] for f in g})
        keep = {c for c, n in spread.items() if n >= min_groups}
        dropped = dict(Counter(categories[f] for f in sub if categories[f] not in keep))
        sub = {f: t for f, t in sub.items() if categories[f] in keep}
        result = cross_validate(sub, categories, **options) if len(keep) >= 2 else None
        out[s] = {"result": result, "dropped": dropped,
                  "counts": dict(Counter(categories[f] for f in sub))}
    return out


