"""End-to-end held-out evaluation of an IVTFF transcription.

    python -m voynich_bayes.pipeline PATH_TO_IVTFF [--out report.json]

Tests whether page text predicts a page label (default: illustration type) on pages the model
never saw, with leaf-grouped cross-validation, a leaf-permutation null, a Currier-language
stratified check and scribe/quire controls. A significant result shows that text and
illustration covary; it is not a translation or decipherment of any word.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter

from voynich_bayes.corpus.voynich_loader import load_ivtff
from voynich_bayes.validation.heldout import (cross_validate, evaluate_within_strata,
                                              permutation_pvalue)
from voynich_bayes.validation.nuisance import evaluate_cross_scribe, residualize_nuisance

FEATURES = ("word", "ngram", "affix")
CAVEAT = ("Covariation between text and page label only. No claim is made about the meaning "
          "of any word; the label may also reflect scribe, quire or language effects.")


def _skip(fn, *args, **kwargs):
    """Run a control; a design that cannot be identified is reported, not fatal."""
    try:
        return fn(*args, **kwargs)
    except ValueError as exc:
        return {"skipped": str(exc)}


def run_pipeline(path, by="illustration", features=FEATURES, k=5, repeats=3, n_perm=99, seed=0,
                 nuisance_perm=0, **load_options):
    corpus = load_ivtff(path, **load_options)
    folios, cats = corpus.split_inputs(by)
    if len(set(cats.values())) < 2:
        raise ValueError(f"fewer than two distinct '{by}' labels with text in {path}")
    scribes = corpus.split_inputs("scribe")[1]
    languages = corpus.split_inputs("language")[1]
    quires = {p: f.quire for p, f in corpus.folios.items() if f.quire and p in folios}

    report = {
        "caveat": CAVEAT,
        "settings": {"by": by, "features": list(features), "k": k, "repeats": repeats,
                     "n_perm": n_perm, "nuisance_perm": nuisance_perm, "seed": seed, **load_options},
        "corpus": {"pages": len(folios), "tokens": sum(map(len, folios.values())),
                   "labels": dict(Counter(cats.values())), "dropped_words": dict(corpus.dropped)},
        "pooled": {}, "within_language": {}, "cross_scribe": {}, "nuisance": {},
    }
    for feats in features:
        cv = _skip(cross_validate, folios, cats, feats, k=k, repeats=repeats, seed=seed)
        p = _skip(permutation_pvalue, folios, cats, n_perm=n_perm, seed=seed, features=feats, k=k)
        report["pooled"][feats] = {"cv": cv, "p_value": p}
        report["within_language"][feats] = _skip(
            evaluate_within_strata, folios, cats, languages, features=feats, k=k,
            repeats=repeats, seed=seed)
        report["cross_scribe"][feats] = _skip(evaluate_cross_scribe, folios, cats, scribes,
                                              features=feats, n_perm=n_perm, seed=seed)
        report["nuisance"][feats] = _skip(residualize_nuisance, folios, cats, scribes, quires,
                                          features=feats, n_perm=nuisance_perm, seed=seed)
    report["summary"] = summarise(report)
    return report


def summarise(report, alpha=0.05):
    """Per feature kind: pooled held-out result, then whether it survives the scribe/quire control.

    The pooled test alone mixes illustration with scribe, quire and language. The control is
    passed only if the log-linear model's held-out gain from adding illustration has a 95%
    interval entirely above zero.
    """
    out = {}
    for feats, row in report["pooled"].items():
        cv, p = row["cv"], row["p_value"]
        if "skipped" in cv or isinstance(p, dict):
            out[feats] = "not testable"
            continue
        if not (cv["balanced_accuracy"] > 1 / cv["n_classes"] and p < alpha):
            out[feats] = "indistinguishable from chance"
            continue
        nuisance = report["nuisance"].get(feats, {})
        if "skipped" in nuisance or "gain_ci" not in nuisance:
            out[feats] = "above chance; scribe/quire control not run"
        elif nuisance["gain_ci"][0] > 0:
            out[feats] = "above chance and survives scribe/quire control"
        else:
            out[feats] = "above chance, not robust to scribe/quire control"
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("path", help="IVTFF EVA transcription")
    ap.add_argument("--by", default="illustration",
                    choices=["illustration", "language", "scribe", "quire"])
    ap.add_argument("--features", default=",".join(FEATURES))
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--n-perm", type=int, default=99)
    ap.add_argument("--nuisance-perm", type=int, default=0,
                    help="permutations for the log-linear scribe/quire control (each refits the "
                         "model; about a minute per fit on the full manuscript)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--mode", choices=["primary", "strict"], default="primary")
    ap.add_argument("--out", help="write the JSON report here (default: stdout)")
    a = ap.parse_args(argv)
    report = run_pipeline(a.path, a.by, tuple(a.features.split(",")), repeats=a.repeats,
                          n_perm=a.n_perm, seed=a.seed, nuisance_perm=a.nuisance_perm,
                          mode=a.mode)
    text = json.dumps(report, indent=2, sort_keys=True, default=str)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
        print(f"{report['corpus']['pages']} pages; summary: {report['summary']}; wrote {a.out}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
