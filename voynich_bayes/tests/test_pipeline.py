import json
import random

import pytest

from voynich_bayes.pipeline import main, run_pipeline


def _ivtff(signal=True, leaves=24, seed=1):
    """Invented IVTFF: illustration H/A/Z, two hands, several quires, text tied to illustration."""
    rng = random.Random(seed)
    stems = {"H": "ok", "A": "ch", "Z": "sh"}
    lines = ["#=IVTFF Eva- 2.0 M"]
    for i in range(leaves):
        ill = "HAZ"[i % 3]
        pool = stems[ill if signal else rng.choice("HAZ")]
        words = [f"{pool}{rng.choice(['dy', 'ol', 'ar', 'in'])}{rng.choice('aeo')}" for _ in range(30)]
        lines.append(f"<f{i + 1}r>  <! $Q={'ABCDEF'[i // 4]} $I={ill} $L={'AB'[i % 2]} $H={1 + i // 12}>")
        lines.append(f"<f{i + 1}r.1,@P0>  {'.'.join(words)}")
    return "\n".join(lines) + "\n"


@pytest.fixture
def corpus_file(tmp_path):
    def make(**kw):
        p = tmp_path / "c.txt"
        p.write_text(_ivtff(**kw))
        return str(p)
    return make


def test_pipeline_detects_signal_and_not_noise(corpus_file):
    sig = run_pipeline(corpus_file(), features=("ngram",), repeats=1, n_perm=39)
    assert sig["summary"]["ngram"].startswith("above chance")
    assert sig["corpus"]["pages"] == 24
    assert sig["corpus"]["labels"] == {"herbal": 8, "astronomical": 8, "zodiac": 8}
    null = run_pipeline(corpus_file(signal=False), features=("ngram",), repeats=1, n_perm=39)
    assert null["summary"]["ngram"] == "indistinguishable from chance"


def test_pipeline_is_deterministic_and_cli_writes_json(corpus_file, tmp_path):
    path = corpus_file()
    out = tmp_path / "r.json"
    assert main([path, "--features", "word", "--repeats", "1", "--n-perm", "9", "--out", str(out)]) == 0
    first = json.loads(out.read_text())
    main([path, "--features", "word", "--repeats", "1", "--n-perm", "9", "--out", str(out)])
    assert json.loads(out.read_text()) == first and "caveat" in first


def test_single_label_corpus_is_rejected(tmp_path):
    p = tmp_path / "one.txt"
    p.write_text("#=IVTFF Eva- 2.0 M\n<f1r>  <! $I=H>\n<f1r.1,@P0>  daiin.ol\n")
    with pytest.raises(ValueError):
        run_pipeline(str(p))
