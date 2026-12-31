# SPDX-License-Identifier: MIT
import csv
import json
import os
import random
import subprocess
import sys
import tempfile
import unittest
from collections import Counter

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from voynich_bayes.analysis import audit_semantic_blind as A


def tok(core, prefix="", suffix="", mantle="", gallows="", tally=""):
    return {"prefix": prefix, "mantle": mantle, "gallows": gallows,
            "core": core, "tally": tally, "suffix": suffix}


FOLIOS = [
    {"folio": "f1r", "section": "herbal",
     "lines": [[tok("a", "q", "y", "c", "k", "i"), tok("b"), tok("a", suffix="n")], [tok("c", suffix="y"), tok("a")]]},
    {"folio": "f2r", "section": "bath",
     "lines": [[tok("d"), tok("e", "o", "y")], [tok("d", suffix="n"), tok("e")]]},
    {"folio": "f3r", "section": "bath",
     "lines": [[tok("b"), tok("c")], [tok("a"), tok("d")]]},
]
LEX = {"a": "X", "b": "X", "c": "Y", "d": "Z", "e": "Z"}


def write(d, name, obj):
    p = os.path.join(d, name)
    with open(p, "w") as fh:
        json.dump(obj, fh)
    return p


def records(folios):
    return [
        {"locus": f'{folio["folio"]}.{number};H', "status": "VALID_CFG", **token}
        for folio in folios
        for number, line in enumerate(folio["lines"], 1)
        for token in line
    ]


class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.parsed = write(self.tmp.name, "p.json", {"tokens": records(FOLIOS)})
        self.lex = write(self.tmp.name, "l.json", LEX)

    def test_decoy_preserves_frequencies_and_grammar(self):
        for seed in range(20):
            d = A.make_decoy(FOLIOS[0], random.Random(seed))
            src = [t for l in FOLIOS[0]["lines"] for t in l]
            out = [t for l in d["lines"] for t in l]
            self.assertEqual(Counter(t["core"] for t in src), Counter(t["core"] for t in out))
            self.assertEqual(Counter(t["suffix"] for t in src), Counter(t["suffix"] for t in out))
            self.assertEqual([bool(t["suffix"]) for t in src], [bool(t["suffix"]) for t in out])
            for slot in ("prefix", "mantle", "gallows", "tally"):
                self.assertEqual([t[slot] for t in src], [t[slot] for t in out])
            self.assertTrue(all(t["core"] for t in out))

    def test_decoy_never_creates_bare_o_delimiter(self):
        folio = {"folio": "f1r", "section": "",
                 "lines": [[tok("o", gallows="k"), tok("a"), tok("e")]]}
        for seed in range(50):
            result = A.make_decoy(folio, random.Random(seed))
            tokens = result["lines"][0]
            self.assertEqual(Counter(t["core"] for t in tokens), Counter("oae"))
            self.assertNotIn("o", ["".join(t[s] for s in A.SLOTS) for t in tokens])

    def test_decoy_does_not_mutate_source(self):
        before = json.dumps(FOLIOS)
        A.make_decoy(FOLIOS[1], random.Random(1))
        self.assertEqual(before, json.dumps(FOLIOS))

    def test_blinding_integrity(self):
        blinded, key = A.build_blinded_set(A.load_folios(self.parsed), 42, random.Random(42))
        self.assertEqual(len(blinded["items"]), 2 * len(FOLIOS))
        self.assertEqual(sum(v["is_decoy"] for v in key.values()), len(FOLIOS))
        text = json.dumps(blinded)
        for f in FOLIOS:
            self.assertNotIn(f["folio"], text)
            self.assertNotIn(f["section"], text)
        for item in blinded["items"]:
            self.assertEqual(set(item), {"id", "lines"})
            self.assertEqual(len(item["id"]), 64)
            self.assertIn(item["id"], key)
        self.assertEqual(len({i["id"] for i in blinded["items"]}), 2 * len(FOLIOS))
        self.assertEqual(
            A.blind_id(42, "real", "f1r"),
            next(k for k, v in key.items() if v["folio"] == "f1r" and not v["is_decoy"]),
        )

    def test_deterministic_run_and_seed_sensitivity(self):
        r1 = A.run(self.parsed, self.lex, os.path.join(self.tmp.name, "a"), 42, 200)
        r2 = A.run(self.parsed, self.lex, os.path.join(self.tmp.name, "b"), 42, 200)
        self.assertEqual(r1, r2)
        for n in ("blinded_eval_set.json", "unblind_key.json", "audit_report.json"):
            with open(os.path.join(self.tmp.name, "a", n)) as x, open(os.path.join(self.tmp.name, "b", n)) as y:
                self.assertEqual(x.read(), y.read())
        r3 = A.run(self.parsed, self.lex, os.path.join(self.tmp.name, "c"), 7, 200)
        self.assertNotEqual(r1["stage1"]["blinded_eval_set_sha256"], r3["stage1"]["blinded_eval_set_sha256"])

    def test_report_provenance_and_stats(self):
        r = A.run(self.parsed, self.lex, os.path.join(self.tmp.name, "o"), 42, 100)
        self.assertEqual(r["inputs"]["parsed_sha256"], A.sha256_file(self.parsed))
        self.assertEqual(r["inputs"]["lexicon_sha256"], A.sha256_file(self.lex))
        s = r["stage4"]
        self.assertEqual(s["trials"], 100)
        self.assertGreater(s["empirical_p_value"], 0)
        self.assertLessEqual(s["empirical_p_value"], 1)

    def test_coherence(self):
        self.assertEqual(A.coherence(Counter({"a": 2, "b": 1}), LEX), 1.0)
        self.assertEqual(A.coherence(Counter({"a": 1, "c": 1}), LEX), 0.0)
        self.assertIsNone(A.coherence(Counter({"a": 1}), LEX))

    def test_exact_null_enumerates_duplicate_tags_with_correct_weights(self):
        folios = [{"folio": "f1r", "section": "", "lines": [[tok("a"), tok("b")]]}]
        lexicon = {"a": "X", "b": "X", "c": "Y"}
        result = A.null_test(folios, lexicon, 1000, 42, exact=True)
        self.assertEqual(result, A.null_test(folios, lexicon, 1000, 7, exact=True))
        self.assertTrue(result["exact_enumeration"])
        self.assertEqual(result["total_permutations"], 6)
        self.assertEqual(result["trials"], 6)
        self.assertEqual(result["requested_trials"], 1000)
        self.assertEqual(result["observed_coherence"], 1)
        self.assertAlmostEqual(result["null_mean"], 1 / 3)
        self.assertAlmostEqual(result["null_std"], (2 / 9) ** 0.5)
        self.assertAlmostEqual(result["empirical_p_value"], 1 / 3)
        self.assertAlmostEqual(result["z_score"], 2 ** 0.5)

    def test_degenerate_null_has_undefined_z_score(self):
        folios = [{"folio": "f1r", "section": "", "lines": [[tok("a"), tok("a")]]}]
        for exact in (False, True):
            result = A.null_test(folios, {"a": "X"}, 10, 42, exact=exact)
            self.assertEqual(result["null_std"], 0)
            self.assertIsNone(result["z_score"])
            self.assertEqual(result["empirical_p_value"], 1)

    def test_exact_size_limit_and_monte_carlo_fallback(self):
        folios = [{"folio": "f1r", "section": "", "lines": [[tok("a"), tok("b")]]}]
        lexicon = {chr(97 + i): str(i % 2) for i in range(9)}
        with self.assertRaisesRegex(ValueError, "at most 8 scored cores"):
            A.null_test(folios, lexicon, 10, 42, exact=True)
        result = A.null_test(folios, lexicon, 10, 42)
        self.assertFalse(result["exact_enumeration"])
        self.assertIsNone(result["total_permutations"])
        self.assertEqual(result["trials"], 10)

    def test_cli_exact_mode(self):
        output = os.path.join(self.tmp.name, "exact")
        subprocess.run(
            [sys.executable, A.__file__, "--parsed", self.parsed, "--lexicon", self.lex,
             "--out-dir", output, "--trials", "10", "--exact"],
            check=True, capture_output=True, text=True,
        )
        with open(os.path.join(output, "audit_report.json"), encoding="utf-8") as fh:
            result = json.load(fh)["stage4"]
        self.assertTrue(result["exact_enumeration"])
        self.assertEqual(result["total_permutations"], 120)
        self.assertEqual(result["trials"], 120)

    def test_uninterpreted_cores_are_excluded_unless_explicitly_included(self):
        lexicon = {"a": "X", "b": "uninterpreted_core", "c": "Y"}
        self.assertEqual(A.scored_lexicon(lexicon), {"a": "X", "c": "Y"})
        self.assertEqual(A.scored_lexicon(lexicon, True), lexicon)

        lex_path = write(self.tmp.name, "partial_lexicon.json", lexicon)
        default = A.run(
            self.parsed, lex_path, os.path.join(self.tmp.name, "default"), 42, 20
        )
        included = A.run(
            self.parsed, lex_path, os.path.join(self.tmp.name, "included"), 42, 20, True
        )
        self.assertFalse(default["scoring"]["include_uninterpreted"])
        self.assertTrue(included["scoring"]["include_uninterpreted"])
        default_cores = {entry["core"]: entry for entry in default["scoring"]["cores"]}
        self.assertFalse(default_cores["b"]["scored"])
        self.assertTrue(default_cores["b"]["frequency"] > 0)
        included_cores = {entry["core"]: entry for entry in included["scoring"]["cores"]}
        self.assertTrue(included_cores["b"]["scored"])

    def test_null_test_rejects_empty_scoring_cohorts(self):
        folios = [{"folio": "f1r", "section": "", "lines": [[tok("a")]]}]
        with self.assertRaisesRegex(ValueError, "no interpreted cores"):
            A.null_test(folios, {}, 10, 42)
        with self.assertRaisesRegex(ValueError, "at least two scored core tokens"):
            A.null_test(folios, {"a": "X"}, 10, 42)
        with self.assertRaisesRegex(ValueError, "trials must be at least 1"):
            A.null_test(folios, {"a": "X"}, 0, 42)

    def test_domain_provenance_matches_scored_core_tags(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, "core_domains.json"), encoding="utf-8") as fh:
            lexicon = json.load(fh)
        with open(os.path.join(root, "core_domains.sources.json"), encoding="utf-8") as fh:
            sources = json.load(fh)
        mapped = {core for core, domain in lexicon.items() if domain != "uninterpreted_core"}
        self.assertEqual(mapped, set(sources["sources"]))
        for core, evidence in sources["sources"].items():
            self.assertEqual(evidence["assigned_domain"], lexicon[core])
        self.assertEqual(lexicon["a"], "uninterpreted_core")
        self.assertEqual(lexicon["o"], "uninterpreted_core")

    def test_null_detects_structure(self):
        folios = [{"folio": f"f{i}", "section": "", "lines": [[tok(c) for c in cs]]}
                  for i, cs in enumerate(["aab", "aba", "cdd", "dcd", "eef", "efe", "ggh", "ghg"])]
        lex = {c: t for c, t in zip("abcdefgh", "XXYYZZWW")}
        s = A.null_test(folios, lex, 300, 42)
        self.assertGreater(s["z_score"], 0)
        self.assertLess(s["empirical_p_value"], 0.2)

    def test_csv_loading(self):
        p = os.path.join(self.tmp.name, "p.csv")
        with open(p, "w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=("locus", "status", *A.SLOTS))
            writer.writeheader()
            writer.writerows(records(FOLIOS))
        json_folios = A.load_folios(self.parsed)
        self.assertEqual(A.load_folios(p), json_folios)
        self.assertEqual([f["folio"] for f in json_folios], ["f1r", "f2r", "f3r"])
        self.assertEqual(json_folios[0]["lines"], FOLIOS[0]["lines"])

    def test_empty_and_invalid_records_fail(self):
        for values in ([], [{"locus": "f1r.1;H", "status": "UNMAPPED_OUTLIER"}]):
            with self.subTest(values=values):
                path = write(self.tmp.name, "empty.json", {"tokens": values})
                with self.assertRaisesRegex(ValueError, "no folios or valid tokens"):
                    A.load_folios(path)
        with open(os.path.join(self.tmp.name, "empty.csv"), "w", encoding="utf-8") as fh:
            fh.write("locus,status,prefix,mantle,gallows,core,tally,suffix\n")
        with self.assertRaisesRegex(ValueError, "no folios or valid tokens"):
            A.load_folios(os.path.join(self.tmp.name, "empty.csv"))

    def test_rejects_missing_locus_or_slots_and_skips_outliers(self):
        valid = records(FOLIOS[:1])[0]
        for bad in ({**valid, "locus": None}, {**valid, "locus": "f1r"},
                    {key: value for key, value in valid.items() if key != "mantle"},
                    {**valid, "core": None}):
            with self.subTest(bad=bad):
                path = write(self.tmp.name, "bad.json", {"tokens": [bad]})
                with self.assertRaises(ValueError):
                    A.load_folios(path)
        path = write(self.tmp.name, "mixed.json", {"tokens": [
            valid, {"locus": "f1r.1;H", "status": "UNMAPPED_OUTLIER"}]})
        self.assertEqual(A.load_folios(path)[0]["lines"], [[FOLIOS[0]["lines"][0][0]]])

    def test_parser_exports_end_to_end(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        candidates = [os.path.join(root, "Voynich", "voynich_cfg_parser.py"),
                      os.path.join(root, "voynich_cfg_parser.py")]
        parser = os.environ.get("VOYNICH_CFG_PARSER",
                                next((p for p in candidates if os.path.isfile(p)), candidates[0]))
        if not os.path.isfile(parser) and "VOYNICH_CFG_PARSER" not in os.environ:
            self.skipTest("parser checkout not present; set VOYNICH_CFG_PARSER")
        corpus = os.path.join(self.tmp.name, "sample.ivtff")
        with open(corpus, "w", encoding="utf-8") as fh:
            # LSI_ivtff_0d.txt, IVTFF 1.5, folio f1r locus 3, transcriber H.
            fh.write("#=IVTFF Eva- 1.5\n"
                     "<f1r.3,+P0;H>syaiir.sheky.or.ykaiin.shod.cthoary.cthes.daraiin.sa\n"
                     "<f1r.4;H>qokedy.shedy\n"
                     "<f1v.1;H>otaly.qokedy\n")
        outputs = {}
        for fmt in ("json", "csv"):
            with self.subTest(format=fmt):
                parsed = os.path.join(self.tmp.name, f"parser.{fmt}")
                subprocess.run([sys.executable, parser, "--input", corpus, "--format", fmt,
                                "--output", parsed], check=True, capture_output=True, text=True)
                folios = A.load_folios(parsed)
                if fmt == "json":
                    with open(parsed, encoding="utf-8") as fh:
                        raw_records = json.load(fh)["tokens"]
                    expected = [
                        {slot: record[slot] or "" for slot in A.SLOTS}
                        for record in raw_records if record["status"] == "VALID_CFG"
                    ]
                    self.assertGreater(len(expected), 0)
                    self.assertEqual(
                        [token for folio in folios for line in folio["lines"] for token in line],
                        expected,
                    )
                out = os.path.join(self.tmp.name, f"audit-{fmt}")
                subprocess.run([sys.executable, A.__file__, "--parsed", parsed, "--lexicon",
                                self.lex, "--out-dir", out, "--trials", "20"],
                               check=True, capture_output=True, text=True)
                with open(os.path.join(out, "audit_report.json"), encoding="utf-8") as fh:
                    report = json.load(fh)
                self.assertEqual(report["stage1"]["real_folios"], 2)
                self.assertEqual(report["stage1"]["decoy_folios"], 2)
                with open(os.path.join(out, "blinded_eval_set.json"), encoding="utf-8") as fh:
                    blinded = json.load(fh)
                with open(os.path.join(out, "unblind_key.json"), encoding="utf-8") as fh:
                    key = json.load(fh)
                decoys = [item for item in blinded["items"] if key[item["id"]]["is_decoy"]]
                words = ["".join(token[slot] for slot in A.SLOTS)
                         for item in decoys for line in item["lines"] for token in line]
                reparse = subprocess.run([sys.executable, parser, "--text", " ".join(words),
                                          "--format", "json"], check=True,
                                         capture_output=True, text=True)
                self.assertTrue(all(record["status"] == "VALID_CFG"
                                    for record in json.loads(reparse.stdout)["tokens"]))
                outputs[fmt] = (folios, blinded, report["stage4"])
        self.assertEqual(outputs["json"], outputs["csv"])
        self.assertEqual([len(f["lines"]) for f in outputs["json"][0]], [2, 1])


if __name__ == "__main__":
    unittest.main()
