# SPDX-License-Identifier: MIT
import csv
import hashlib
import io
import json
import os
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "Voynich"
sys.path.insert(0, str(SCRIPTS))
from provenance import seeded_rng  # noqa: E402
from stats_controls import null_controls  # noqa: E402
from voynich_cfg_parser import is_valid_cfg_match  # noqa: E402


class ScientificRigorTests(unittest.TestCase):
    def run_cli(self, *args, env=None, check=True):
        return subprocess.run(
            [sys.executable, str(SCRIPTS / "voynich_cfg_parser.py"), *map(str, args)],
            text=True, capture_output=True, check=check, env=env,
        )

    def test_reproducible_json_and_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            corpus = Path(directory) / "corpus.eva"
            manifest = Path(directory) / "manifest.json"
            corpus.write_text("qokedy zzzz s ar\n", encoding="utf-8")
            args = ("--input", corpus, "--format", "json", "--manifest", manifest,
                    "--seed", "42", "--null-trials", "50")
            env = dict(os.environ, PYTHONHASHSEED="1", SOURCE_DATE_EPOCH="0")
            first = self.run_cli(*args, env=env).stdout.encode()
            manifest_first = manifest.read_bytes()
            env["PYTHONHASHSEED"] = "999"
            second = self.run_cli(*args, env=env).stdout.encode()
            self.assertEqual(first, second)
            self.assertEqual(manifest_first, manifest.read_bytes())
            provenance = json.loads(manifest_first)
            self.assertEqual(provenance["software_version"], "4.1.0")
            self.assertEqual(provenance["seed"], 42)
            self.assertEqual(provenance["input_sha256"], hashlib.sha256(corpus.read_bytes()).hexdigest())
            self.assertEqual(provenance["ruleset_sha256"], hashlib.sha256((ROOT / "ruleset.cfg").read_bytes()).hexdigest())
            self.assertEqual(set(json.loads(first)["null_controls"]),
                             {"character_shuffle", "markov_chain"})

    def test_ivtff_tags_and_record_exports(self):
        text = ("#=IVTFF Eva- 1.5\n"
                "<f1r.1;H>qokedy.<note>shedy[editorial].{tag}zzzz # comment\n"
                "<f1r.1;C>ar\n<f1v.2;H>ar.<%>y\n")
        with tempfile.TemporaryDirectory() as directory:
            corpus = Path(directory) / "corpus.ivtff"
            output = Path(directory) / "records.csv"
            corpus.write_text(text, encoding="utf-8")
            result = json.loads(self.run_cli("--input", corpus, "--format", "json").stdout)
            records = result["tokens"]
            self.assertEqual([r["token"] for r in records], ["qokedy", "shedy", "zzzz", "ar", "y"])
            self.assertEqual([r["locus"] for r in records],
                             ["f1r.1;H"] * 3 + ["f1v.2;H"] * 2)
            self.run_cli("--input", corpus, "--format", "csv", "--output", output)
            rows = list(csv.DictReader(io.StringIO(output.read_text(encoding="utf-8"))))
            self.assertEqual(set(rows[0]), {"locus", "token", "status", "prefix", "mantle",
                                           "gallows", "core", "tally", "suffix", "failure_reason"})
            self.assertEqual([r["token"] for r in rows], [r["token"] for r in records])
            self.assertEqual(rows[2]["failure_reason"], "invalid_prefix_transition")

    def test_outliers_include_delimiters_and_nonletters(self):
        result = json.loads(self.run_cli("--text", "zzzz zzzz s 123 qokedy",
                                         "--format", "json").stdout)
        self.assertEqual(result["total_tokens"], 5)
        self.assertEqual(result["outliers"]["count"], 4)
        self.assertEqual(result["outliers"]["failure_counts"],
                         {"empty_token": 1, "invalid_prefix_transition": 2,
                          "standalone_delimiter": 1})
        self.assertEqual(result["outliers"]["top_tokens"][0], {"token": "zzzz", "count": 2})
        self.assertTrue(all(r["failure_reason"] for r in result["tokens"]
                            if r["status"] != "VALID_CFG"))

    def test_isolated_rng_and_zero_variance(self):
        random.seed(987)
        state = random.getstate()
        controls = null_controls(["e"], 5, seeded_rng(42), is_valid_cfg_match)
        self.assertEqual(random.getstate(), state)
        for result in controls.values():
            self.assertEqual(result["null_mean"], 1.0)
            self.assertEqual(result["null_sd"], 0)
            self.assertIsNone(result["z_score"])
            self.assertEqual(result["empirical_p_value"], 1)

    def test_null_upper_tail_and_failure_stages(self):
        controls = null_controls(["qokedy", "ar", "zzzz"], 10, seeded_rng(42),
                                 is_valid_cfg_match)
        self.assertAlmostEqual(controls["character_shuffle"]["empirical_p_value"], 1 / 11)
        self.assertAlmostEqual(controls["markov_chain"]["empirical_p_value"], 8 / 11)
        result = json.loads(self.run_cli("--text", "qoz kz ez", "--json").stdout)
        self.assertEqual([r["failure_reason"] for r in result["tokens"]],
                         ["invalid_gallows_transition", "invalid_core_transition",
                          "invalid_suffix_transition"])

    def test_invalid_trials_and_overwrite_are_rejected(self):
        self.assertNotEqual(self.run_cli("--null-trials", "-1", check=False).returncode, 0)
        self.assertNotEqual(self.run_cli("--text", "", "--null-trials", "2", check=False).returncode, 0)
        with tempfile.TemporaryDirectory() as directory:
            corpus = Path(directory) / "corpus.txt"
            corpus.write_text("qokedy", encoding="utf-8")
            self.assertNotEqual(self.run_cli("--input", corpus, "--output", corpus, check=False).returncode, 0)
            self.assertEqual(corpus.read_text(encoding="utf-8"), "qokedy")


if __name__ == "__main__":
    unittest.main()
