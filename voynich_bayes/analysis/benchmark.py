"""Held-out illustration-type benchmark: python -m analysis.benchmark PATH_TO_IVTFF"""
from __future__ import annotations

import sys

from voynich_bayes.corpus.voynich_loader import load_ivtff
from voynich_bayes.validation.heldout import cross_validate, evaluate_within_strata, permutation_pvalue

FEATURES = ("word", "ngram", "affix", "word+ngram")


def _fmt(r):
    return f"acc {r['accuracy']:.3f} (majority {r['majority_baseline']:.3f})  bal {r['balanced_accuracy']:.3f}"


def main(path, n_perm=200):
    corpus = load_ivtff(path)
    folios, cats = corpus.split_inputs("illustration")
    quires = corpus.split_inputs("quire")[1]
    language = corpus.split_inputs("language")[1]
    runs = [("mapping", "word")] + [("nb", f) for f in FEATURES]
    for group_by in ("leaf", "quire"):
        print(f"\nAll pages, grouped by {group_by}")
        for model, feats in runs:
            opts = dict(model=model, features=feats, group_by=group_by, quires=quires)
            line = f"  {model:8}{feats:12}{_fmt(cross_validate(folios, cats, **opts))}"
            if group_by == "leaf":
                line += f"  p {permutation_pvalue(folios, cats, n_perm, model=model, features=feats):.3f}"
            print(line)
    print("\nGrouped by quire, only types found in 2+ quires")
    everything = dict.fromkeys(folios, "all")
    for feats in FEATURES:
        s = evaluate_within_strata(folios, cats, everything, features=feats,
                                   group_by="quire", quires=quires)["all"]
        print(f"  nb      {feats:12}{_fmt(s['result'])}")
    print(f"  {s['counts']} dropped {s['dropped']}")
    for feats in FEATURES:
        print(f"\nWithin Currier language, grouped by leaf, nb {feats}")
        for lang, s in evaluate_within_strata(folios, cats, language, features=feats).items():
            print(f"  {lang}: {s['counts']} dropped {s['dropped']}")
            if s["result"]:
                sub = {f: t for f, t in folios.items() if language.get(f) == lang and cats[f] in s["counts"]}
                p = permutation_pvalue(sub, cats, n_perm, features=feats)
                print(f"     {_fmt(s['result'])}  p {p:.3f}")


if __name__ == "__main__":
    main(sys.argv[1])
