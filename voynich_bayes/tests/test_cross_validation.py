import pytest

from voynich_bayes.analysis.features import decompose, featurize
from voynich_bayes.analysis.synthetic import structured_corpus
from voynich_bayes.validation.expert_review_parser import (agreement, majority_labels, make_review_packet,
                                             parse_ratings_csv, replication_convergence, unblind)
from voynich_bayes.validation.heldout import (classification_report, cross_validate, evaluate_heldout,
                                evaluate_within_strata, leaf_id, learn_mapping,
                                permutation_pvalue, split_folios)
from voynich_bayes.validation.prereg import evaluate_prereg, freeze


def test_split_is_disjoint_stratified_and_reproducible():
    folios, cats, _ = structured_corpus()
    tr, te = split_folios(folios, cats)
    assert not set(tr) & set(te) and len(te) == 9
    assert {cats[f] for f in te} == set(cats.values())
    assert split_folios(folios, cats)[1].keys() == te.keys()


def test_heldout_generalises_on_structured_text():
    folios, cats, _ = structured_corpus()
    tr, te = split_folios(folios, cats)
    rep = evaluate_heldout(learn_mapping(tr, cats), te, cats)
    assert rep["accuracy"] > 0.9 and rep["accuracy"] > rep["majority_baseline"]


def _paired_pages(n_leaves=12):
    """Recto/verso corpus where the category is visible only inside words ('...xx' vs '...zz')."""
    folios, cats, n = {}, {}, 0
    for i in range(n_leaves):
        cat, tail = ("herbal", "xx") if i % 2 else ("stars", "zz")
        for side in "rv":
            f = f"f{i + 1}{side}"
            folios[f] = [f"w{n + j}{tail}" for j in range(20)]  # every word is unique
            cats[f] = cat
            n += 20
    return folios, cats


def test_split_never_separates_a_leaf_or_quire():
    folios, cats = _paired_pages()
    for extra in ("fRos", "f85r1", "f86v3"):
        folios[extra], cats[extra] = ["a"], "stars"
    quires = {f: str(int("".join(c for c in f[1:3] if c.isdigit()) or 85) // 4) for f in folios}
    for seed in range(20):
        tr, te = split_folios(folios, cats, seed=seed)
        assert te and not {leaf_id(f) for f in tr} & {leaf_id(f) for f in te}
        tr, te = split_folios(folios, cats, seed=seed, group_by="quire", quires=quires)
        assert te and not {quires[f] for f in tr} & {quires[f] for f in te}
    assert leaf_id("fRos") == leaf_id("f85r1") == leaf_id("f86v3")


def test_quire_grouping_requires_quire_map():
    folios, cats = _paired_pages()
    with pytest.raises(ValueError):
        split_folios(folios, cats, group_by="quire")


def test_subword_features_recover_signal_that_whole_words_miss():
    folios, cats = _paired_pages()
    assert cross_validate(folios, cats, "word", repeats=1, k=3)["balanced_accuracy"] <= 0.6
    assert cross_validate(folios, cats, "ngram", repeats=1, k=3)["balanced_accuracy"] > 0.9
    assert permutation_pvalue(folios, cats, n_perm=40, features="ngram", k=3) < 0.05


def test_stratified_evaluation_removes_language_confound():
    # category is fully determined by language, plus one herbal leaf that is in language B
    folios, cats, lang = {}, {}, {}
    for i in range(20):
        a = i < 10
        for side in "rv":
            f = f"f{i + 1}{side}"
            folios[f] = ["aaa" if a else "bbb"] * 5 + ["common"] * 5
            lang[f] = "A" if a else "B"
            cats[f] = ("herbal" if i % 2 else "pharma") if a else "stars"
            if i == 19:
                cats[f] = "herbal"
    pooled = cross_validate(folios, cats, repeats=1)
    assert pooled["accuracy"] > pooled["majority_baseline"]  # looks like topic signal
    res = evaluate_within_strata(folios, cats, lang, repeats=1)
    assert res["A"]["result"]["balanced_accuracy"] < 0.75  # none once language is fixed
    assert res["B"]["result"] is None and res["B"]["dropped"] == {"herbal": 2}


def test_affix_decomposition():
    assert decompose("qokeedy") == ("qo", "kee", "dy")
    assert decompose("daiin") == ("d", "a", "iin")
    assert decompose("o") == ("", "o", "")
    assert featurize(["ol"], "word+affix") == ["w:ol", "p:o", "c:l", "s:"]


def test_classification_report_per_domain():
    r = classification_report(["a", "a", "b"], ["a", "b", "b"])
    assert r["per_domain"]["a"] == {"precision": 1.0, "recall": 0.5}


def test_prereg_hash_and_verdicts():
    folios, cats, _ = structured_corpus()
    _, te = split_folios(folios, cats)
    blob, h = freeze({"predictions": {"bot0": "botanical", "zod0": "medical"}, "alpha": 0.05,
                      "correction": "bonferroni", "min_count": 5})
    assert [r["verdict"] for r in evaluate_prereg(blob, h, te, cats)["rows"]] == ["matched", "not matched"]
    with pytest.raises(ValueError):
        evaluate_prereg(blob.replace("0.05", "0.65"), h, te, cats)


def test_expert_review_pipeline(tmp_path):
    packet, key = make_review_packet([("or", "botanical"), ("al", "measure")])
    assert set(packet[0]) == {"id", "core", "proposed_domain"}
    ids = [f"H{i}" for i in range(20)]
    csv_file = tmp_path / "r.csv"
    rows = ["rater,item_id,label"] + [f"{r},{i},{'a' if n % 2 else 'b'}" for r in ("r1", "r2") for n, i in enumerate(ids)]
    csv_file.write_text("\n".join(rows))
    ratings = parse_ratings_csv(csv_file)
    res = agreement(ratings, n_boot=50)
    assert res["percent_agreement"] == 1.0 and res["kappa_ci"][0] > 0.9
    cons = majority_labels(ratings)
    assert len(cons) == 20
    assert unblind({packet[0]["id"]: "a"}, key)[0][2] == "a"
    assert replication_convergence({"or": "x", "al": "y"}, {"or": "x", "al": "z"})["percent_agreement"] == 0.5
