import random

from voynich_bayes.corpus.voynich_loader import parse_ivtff
from voynich_bayes.validation.nuisance import evaluate_cross_scribe, residualize_nuisance


def _corpus(topic_weight, type_follows_scribe=False, seed=0):
    """Each scribe and quire has its own words; types add theirs with probability topic_weight."""
    rng = random.Random(seed)
    folios, cats, scribes, quires = {}, {}, {}, {}
    for q in range(8):
        hand = str(q % 2 + 1)
        for leaf in range(4):
            cat = ("herbal" if hand == "1" else "stars") if type_follows_scribe and leaf < 3 else \
                ("herbal" if leaf % 2 else "stars")
            for side in "rv":
                p = f"f{q * 4 + leaf + 1}{side}"
                folios[p] = [f"{cat}{rng.randrange(4)}" if rng.random() < topic_weight
                             else rng.choice([f"s{hand}{rng.randrange(4)}", f"q{q}{rng.randrange(4)}",
                                              f"z{rng.randrange(8)}"])
                             for _ in range(60)]
                cats[p], scribes[p], quires[p] = cat, hand, str(q)
    return folios, cats, scribes, quires


def test_type_effect_detected_when_real():
    r = residualize_nuisance(*_corpus(0.3), n_perm=19)
    assert r["balanced_accuracy"] > 0.9 and r["gain_ci"][0] > 0
    assert r["p_balanced_accuracy"] == r["p_gain"] == 0.05


def test_scribe_vocabulary_alone_is_not_reported_as_topic():
    r = residualize_nuisance(*_corpus(0.0, type_follows_scribe=True), n_perm=19)
    assert r["balanced_accuracy"] < 0.7 and r["gain_per_token"] < 0.01
    assert r["p_balanced_accuracy"] > 0.05


def test_single_quire_types_are_excluded():
    folios, cats, scribes, quires = _corpus(0.3)
    for p in folios:
        if quires[p] == "0" and cats[p] == "stars":
            cats[p] = "bio"
    r = residualize_nuisance(folios, cats, scribes, quires)
    assert r["types"] == ["herbal", "stars"] and r["excluded"] == {"bio": 4}


def test_cross_scribe_transfers_real_signal_only():
    folios, cats, scribes, _ = _corpus(0.3)
    for r in evaluate_cross_scribe(folios, cats, scribes, n_perm=99).values():
        assert r["balanced_accuracy"] > 0.9 and r["p"] <= 0.01
    folios, cats, scribes, _ = _corpus(0.0)
    for r in evaluate_cross_scribe(folios, cats, scribes, n_perm=99).values():
        assert r["balanced_accuracy"] < 0.75


def test_cross_scribe_needs_two_shared_types():
    folios, cats, scribes, _ = _corpus(0.3)
    cats = {p: "herbal" if scribes[p] == "2" else c for p, c in cats.items()}
    res = evaluate_cross_scribe(folios, cats, scribes)
    assert not res["1"]["identifiable"] and "balanced_accuracy" not in res["1"]


def test_cross_scribe_p_is_none_when_labels_cannot_move():
    folios, cats, scribes, _ = _corpus(0.3)
    # hand 1 has one "stars" page, alone on the only single-page leaf, so it can never be permuted
    cats = {p: "herbal" if scribes[p] == "1" else c for p, c in cats.items()}
    folios["f99r"], cats["f99r"], scribes["f99r"] = ["stars0"] * 20, "stars", "1"
    res = evaluate_cross_scribe(folios, cats, scribes, test_scribes=["1"])["1"]
    assert res["identifiable"] and res["p"] is None


def test_loader_exposes_quire_and_scribe():
    c = parse_ivtff("#=IVTFF Eva- 2.0 M\n<f1r> <! $Q=A $H=1>\n<f1r.1,@P0> daiin\n"
                    "<f103r> <! $Q=T $H=@>\n<f103r.1,@P0> <@H=3>chedy\n<f104r>\n")
    assert [(f.quire, f.scribe) for f in c.folios.values()] == [(1, 1), (20, 3), (None, None)]
    assert c.split_inputs("scribe")[1] == {"f1r": "1", "f103r": "3"}
