import pytest

from voynich_bayes.corpus.voynich_loader import IVTFFError, load_ivtff, parse_ivtff
from voynich_bayes.validation.heldout import evaluate_heldout, learn_mapping, split_folios

# Invented EVA text in IVTFF layout
FIXTURE = """\
#=IVTFF Eva- 2.0 M
# file comment, may contain <, [ and /
#
<f1r>      <! $Q=A $P=A $I=H $L=A $H=1>
# page 1
<f1r.1,@P0>       <%>daiin.ol<->chedy,qokain.[cth:oto]res<!@254;>
<f1r.2,+P0>sho.d?n.{ck}hy.???.@192;chy<$>
<f1r.3,!P0>       phantom
#
<f1r.4,@Lp>       otol<!label>
<f2v>      <! $Q=A $P=B $I=H $L=A $H=1>
<f2v.1,@P0>       <%>chol.shol<~>dar /
/ .okaiin.cho /
/ l.s{c'y}<$>
<f67r1>    <! $Q=I $P=A $I=A>
<f67r1.1,@Cc>     otaly.[a:?]ram.[?:o]ky
<f85r1>    <! $Q=N $P=A $I=T $L=@>
<f85r1.1,@P0>     <@L=B>qokedy.shedy
<f85r1.2,+P0>     qokeey
<f86v3>    <! $Q=N $P=B $I=T $L=@>
<f86v3.1,@P0>     <@L=A>chor
<f86v3.2,+P0>     <@L=B>chedy
"""


def test_headers_metadata_and_primary_cleaning():
    c = parse_ivtff(FIXTURE)
    assert list(c.folios) == ["f1r", "f2v", "f67r1", "f85r1", "f86v3"]
    f1r = c.folios["f1r"]
    assert (f1r.section, f1r.currier_language, f1r.value("H")) == ("herbal", "A", "1")
    assert f1r.tokens == ["daiin", "ol", "chedy", "qokain", "cthres",
                          "sho", "ckhy", "\ue0c0chy", "otol"]
    assert c.folios["f67r1"].tokens == ["otaly", "aram"]
    assert c.folios["f67r1"].currier_language is None and c.folios["f67r1"].leaf == "f67"
    assert c.dropped == {"illegible": 3}


def test_wrapped_lines_are_rejoined():
    assert parse_ivtff(FIXTURE).folios["f2v"].tokens == ["chol", "shol", "dar", "okaiin", "chol", "sc'y"]


def test_strict_mode_drops_words_with_uncertain_readings():
    c = parse_ivtff(FIXTURE, mode="strict")
    assert "cthres" not in c.folios["f1r"].tokens
    assert c.folios["f67r1"].tokens == ["otaly"]
    assert c.dropped["uncertain"] == 3


def test_uncertain_space_and_locus_filter():
    c = parse_ivtff(FIXTURE, uncertain_space="join", locus_types="P")
    tokens = c.folios["f1r"].tokens
    assert "chedyqokain" in tokens and "otol" not in tokens


def test_text_tags_give_language_unless_mixed():
    c = parse_ivtff(FIXTURE)
    assert c.folios["f85r1"].currier_language == "B"
    assert c.folios["f86v3"].currier_language is None
    assert [ln.variables["L"] for ln in c.folios["f86v3"].lines] == ["A", "B"]


def test_split_inputs_work_with_heldout_split(tmp_path):
    path = tmp_path / "t.txt"
    path.write_bytes(FIXTURE.replace("\n", "\r\n").encode())
    folios, cats = load_ivtff(path).split_inputs("illustration")
    assert cats == {"f1r": "herbal", "f2v": "herbal", "f67r1": "astronomical",
                    "f85r1": "text", "f86v3": "text"}
    train, test = split_folios(folios, cats)
    assert not set(train) & set(test) and set(train) | set(test) == set(folios)
    assert 0 <= evaluate_heldout(learn_mapping(train, cats), test, cats)["accuracy"] <= 1
    assert set(load_ivtff(path).split_inputs("language")[1]) == {"f1r", "f2v", "f85r1"}


@pytest.mark.parametrize("text", [
    "<f1r>\n<f1r.1,@P0> daiin",                        # no file header
    "#=IVTFF STA1 2.0 M\n<f1r>\n",                     # not EVA
    "#=IVTFF Eva- 2.0 M\n<f1r>\n<f1r.1,@P0> [a:o",     # unclosed reading
    "#=IVTFF Eva- 2.0 M\n<f1r>\n<f2r.1,@P0> daiin",    # wrong page
    "#=IVTFF Eva- 2.0 M\n<f1r>\n<f1r.1,@P0> daiin /",  # dangling wrap
    "#=IVTFF Eva- 2.0 M\n<f1r>\ndaiin",                # stray line
])
def test_malformed_input_raises(text):
    with pytest.raises(IVTFFError):
        parse_ivtff(text)
