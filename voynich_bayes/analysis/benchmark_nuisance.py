"""Scribe/quire-controlled benchmark: python -m analysis.benchmark_nuisance PATH_TO_IVTFF"""
from __future__ import annotations

import sys

from voynich_bayes.corpus.voynich_loader import load_ivtff
from voynich_bayes.validation.heldout import evaluate_within_strata
from voynich_bayes.validation.nuisance import evaluate_cross_scribe, residualize_nuisance

FEATURES = ("word", "ngram", "affix")


def main(path, features=",".join(FEATURES), n_perm=99):
    features = features.split(",")
    corpus = load_ivtff(path)
    folios, cats = corpus.split_inputs("illustration")
    scribes = corpus.split_inputs("scribe")[1]
    quires = {p: f.quire for p, f in corpus.folios.items() if f.quire}

    print("Cross-scribe (naive Bayes)")
    for name, options in (("leave one hand out", {}),
                          ("train 1, test 2", {"train_scribes": ["1"], "test_scribes": ["2"]}),
                          ("train 2, test 1", {"train_scribes": ["2"], "test_scribes": ["1"]})):
        for feats in features:
            res = evaluate_cross_scribe(folios, cats, scribes, features=feats, **options)
            for hand, row in res.items():
                print(f"  {name}, {feats}, test {hand}: {row}", flush=True)

    print("\nScribe + quire controlled log-linear model, leave one quire out")
    for feats in features:
        for sigma in (1.0, 0.3, 3.0):
            r = residualize_nuisance(folios, cats, scribes, quires, features=feats, sigma=sigma,
                                     n_perm=n_perm if sigma == 1.0 else 0)
            print(f"  {feats} sigma={sigma}: {r}", flush=True)

    print("\nWithin one hand, grouped by quire (naive Bayes)")
    for feats in features:
        res = evaluate_within_strata(folios, cats, scribes, features=feats, group_by="quire",
                                     quires=quires)
        for hand, s in res.items():
            r = s["result"]
            score = (f"bal {r['balanced_accuracy']:.3f} acc {r['accuracy']:.3f} majority "
                     f"{r['majority_baseline']:.3f}") if r else "not identifiable"
            print(f"  {feats} hand {hand}: {s['counts']} dropped {s['dropped']} {score}", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:3])
