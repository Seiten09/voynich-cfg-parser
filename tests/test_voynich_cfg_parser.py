# SPDX-License-Identifier: MIT
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest


PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VOYNICH_DIR = os.path.join(PROJECT_ROOT, "Voynich")
sys.path.insert(0, VOYNICH_DIR)

from voynich_cfg_parser import (  # noqa: E402
    CFG_REGEX,
    CORES,
    GALLOWS,
    MANTLES,
    PREFIXES,
    SUFFIXES,
    TALLIES,
    clean_token,
    classify_currier_mode,
    is_valid_cfg_match,
    parse_sequence,
    parse_token,
)
from audit_controls import CFG_REGEX as AUDIT_CFG_REGEX  # noqa: E402
from experimental_interlinear import CFG_PATTERN, _SLOT_OPTIONS  # noqa: E402


def reference_terminals(path):
    terminals = {}
    current = None
    with open(path, encoding="utf-8") as source:
        for line in source:
            if "::=" in line:
                name, values = line.split("::=", 1)
                name = name.strip().lower()
                current = name if name in {
                    "prefix", "mantle", "gallows", "core", "tally", "suffix"
                } else None
                if current is not None:
                    terminals[current] = re.findall(r'"([^"]+)"', values)
            elif current is not None and line.lstrip().startswith("|"):
                terminals[current].extend(re.findall(r'"([^"]+)"', line))
            else:
                current = None
    return terminals


class ParserTests(unittest.TestCase):
    def test_reference_grammars_match_parser_terminals(self):
        primary = dict(zip(
            ("prefix", "mantle", "gallows", "core", "tally", "suffix"),
            (PREFIXES, MANTLES, GALLOWS, CORES, TALLIES, SUFFIXES),
        ))
        grammars = (
            (os.path.join(PROJECT_ROOT, "ruleset.cfg"), primary, CFG_REGEX),
            (
                os.path.join(VOYNICH_DIR, "experimental_ruleset.cfg"),
                dict(_SLOT_OPTIONS),
                CFG_PATTERN,
            ),
        )
        for path, slots, pattern in grammars:
            with self.subTest(grammar=os.path.basename(path)):
                reference = reference_terminals(path)
                self.assertEqual(set(reference), set(slots))
                for name, options in slots.items():
                    self.assertEqual(set(reference[name]), set(options), name)
                    group = re.search(
                        r"\(\?P<" + name + r">([^)]*)\)", pattern.pattern
                    )
                    self.assertIsNotNone(group, name)
                    self.assertEqual(set(group.group(1).split("|")), set(options), name)

    def test_audit_shares_primary_grammar(self):
        self.assertIs(AUDIT_CFG_REGEX, CFG_REGEX)

    def test_clean_token_removes_punctuation(self):
        self.assertEqual(clean_token("  QO-kEDy! "), "qokedy")

    def test_valid_token_reports_slots(self):
        parsed = parse_token("qokedy")
        self.assertTrue(parsed.is_valid_cfg)
        self.assertEqual(parsed.prefix, "qo")
        self.assertEqual(parsed.gallows, "k")
        self.assertEqual(parsed.core, "e")
        self.assertEqual(parsed.suffix, "dy")

    def test_core_is_required(self):
        self.assertFalse(is_valid_cfg_match(""))
        self.assertFalse(is_valid_cfg_match("s"))
        self.assertFalse(is_valid_cfg_match("o"))
        self.assertFalse(is_valid_cfg_match("y"))
        self.assertTrue(is_valid_cfg_match("fachys"))
        self.assertTrue(is_valid_cfg_match("qokaiiny"))
        self.assertTrue(is_valid_cfg_match("dkeoliiidy"))

    def test_empty_sequence(self):
        result = parse_sequence("")
        self.assertEqual(result["total_tokens"], 0)
        self.assertEqual(result["currier_regime"], "EMPTY")

    def test_comment_lines_are_ignored(self):
        result = parse_sequence("# explanatory comment\nqokedy")
        self.assertEqual(result["total_tokens"], 1)
        self.assertEqual(result["tokens"][0]["token"], "qokedy")

    def test_currier_thresholds(self):
        language_a = classify_currier_mode(["ar", "ar", "ar", "ar", "ar"])
        language_b = classify_currier_mode(["qokedy", "shedy", "qokedy"])
        mixed = classify_currier_mode(["qokedy", "ar", "ar", "ar", "ar", "ar", "ar"])
        self.assertEqual(language_a["currier_regime"], "Language A (Grounded State)")
        self.assertEqual(language_b["currier_regime"], "Language B (Active Flow)")
        self.assertEqual(mixed["currier_regime"], "Transition / Mixed Regime")

    def test_currier_threshold_boundaries(self):
        for dy_count, expected in (
            (11, "Language A (Grounded State)"),
            (12, "Transition / Mixed Regime"),
            (18, "Transition / Mixed Regime"),
            (19, "Language B (Active Flow)"),
        ):
            with self.subTest(dy_count=dy_count):
                result = classify_currier_mode(
                    ["qokedy"] * dy_count + ["ar"] * (100 - dy_count)
                )
                self.assertEqual(result["currier_regime"], expected)

    def test_sequence_keeps_invalid_tokens(self):
        result = parse_sequence("qokedy zzzz")
        self.assertEqual(result["total_tokens"], 2)
        self.assertEqual(result["valid_cfg_count"], 1)
        self.assertEqual(result["cfg_compliance_pct"], 50.0)

    def test_punctuation_cleanup_is_deterministic(self):
        result = parse_sequence("qokedy...shedy! qokain,ar")
        self.assertEqual(
            [item["token"] for item in result["tokens"]],
            ["qokedy", "shedy", "qokain", "ar"],
        )

    def test_v221_compound_and_bench_gallows_tokens(self):
        result = parse_sequence(
            "qokedy sholdy cthres dkeoliiidy qokaiiny fachys"
        )
        self.assertEqual(result["total_tokens"], 6)
        self.assertEqual(result["valid_cfg_count"], 6)
        self.assertEqual(result["cfg_compliance_pct"], 100.0)
        self.assertEqual(result["p_dy_pct"], 50.0)
        self.assertEqual(result["p_qo_pct"], 33.33)
        self.assertEqual(
            [item["status"] for item in result["tokens"]],
            ["VALID_CFG"] * 6,
        )

    def test_standalone_delimiters_remain_invalid(self):
        result = parse_sequence("s o y")
        self.assertEqual(result["delimiter_count"], 3)
        self.assertEqual(result["valid_cfg_count"], 0)
        self.assertEqual(
            [item["status"] for item in result["tokens"]],
            ["STANDALONE_DELIMITER_UNMAPPED_OUTLIER"] * 3,
        )

    def test_text_and_input_are_mutually_exclusive(self):
        completed = subprocess.run(
            [
                sys.executable,
                os.path.join(VOYNICH_DIR, "voynich_cfg_parser.py"),
                "--text",
                "qokedy",
                "--input",
                os.path.join(PROJECT_ROOT, "test_corpus.txt"),
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 2)
        self.assertIn("--text and --input are mutually exclusive", completed.stderr)

    def test_input_file_cli(self):
        completed = subprocess.run(
            [
                sys.executable,
                os.path.join(VOYNICH_DIR, "voynich_cfg_parser.py"),
                "--input",
                os.path.join(PROJECT_ROOT, "test_corpus.txt"),
                "--json",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        result = json.loads(completed.stdout)
        self.assertEqual(result["total_tokens"], 10)
        self.assertEqual(result["valid_cfg_count"], 9)

    def test_checked_in_reference_output_matches_parser_cli(self):
        completed = subprocess.run(
            [
                sys.executable,
                os.path.join(VOYNICH_DIR, "voynich_cfg_parser.py"),
                "--input",
                os.path.join(PROJECT_ROOT, "test_corpus.txt"),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        with open(
            os.path.join(PROJECT_ROOT, "expected_output.txt"),
            encoding="utf-8",
        ) as reference:
            expected_output = reference.read()
        self.assertEqual(completed.stdout, expected_output)

    def test_unverified_examples_remain_separate_parser_regression_data(self):
        completed = subprocess.run(
            [
                sys.executable,
                os.path.join(VOYNICH_DIR, "voynich_cfg_parser.py"),
                "--input",
                os.path.join(
                    PROJECT_ROOT, "tests", "fixtures", "unverified_eva_examples.txt"
                ),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        with open(
            os.path.join(
                PROJECT_ROOT,
                "tests",
                "fixtures",
                "expected_unverified_eva_examples.txt",
            ),
            encoding="utf-8",
        ) as reference:
            expected_output = reference.read()
        self.assertEqual(completed.stdout, expected_output)

    def test_explicit_empty_text_is_not_replaced_by_the_default_sample(self):
        completed = subprocess.run(
            [
                sys.executable,
                os.path.join(VOYNICH_DIR, "voynich_cfg_parser.py"),
                "--text",
                "",
                "--json",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        self.assertEqual(json.loads(completed.stdout)["total_tokens"], 0)

    def test_empty_input_path_is_not_replaced_by_the_default_sample(self):
        completed = subprocess.run(
            [
                sys.executable,
                os.path.join(VOYNICH_DIR, "voynich_cfg_parser.py"),
                "--input",
                "",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 2)
        self.assertIn("unable to read --input file", completed.stderr)
        self.assertEqual(completed.stdout, "")

    def test_transcriber_option_is_rejected_for_plain_text(self):
        completed = subprocess.run(
            [
                sys.executable,
                os.path.join(VOYNICH_DIR, "voynich_cfg_parser.py"),
                "--text",
                "qokedy",
                "--transcriber",
                "H",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 2)
        self.assertIn("--transcriber requires an IVTFF", completed.stderr)

    def test_run_manifest_hashes_input_and_implementation(self):
        input_bytes = b"qokedy shedy\n"
        with tempfile.TemporaryDirectory() as directory:
            input_path = os.path.join(directory, "sample.eva")
            manifest_path = os.path.join(directory, "run.json")
            second_manifest_path = os.path.join(directory, "run-again.json")
            with open(input_path, "wb") as source:
                source.write(input_bytes)
            command = [
                sys.executable,
                os.path.join(VOYNICH_DIR, "voynich_cfg_parser.py"),
                "--input",
                input_path,
                "--json",
                "--manifest",
                manifest_path,
            ]
            subprocess.run(
                command,
                check=True,
                capture_output=True,
                text=True,
            )
            command[-1] = second_manifest_path
            subprocess.run(
                command,
                check=True,
                capture_output=True,
                text=True,
            )
            with open(manifest_path, encoding="utf-8") as source:
                manifest_text = source.read()
            manifest = json.loads(manifest_text)
            with open(second_manifest_path, encoding="utf-8") as source:
                self.assertEqual(source.read(), manifest_text)
        self.assertEqual(manifest["schema_version"], 1)
        self.assertEqual(manifest["input"]["kind"], "file")
        self.assertEqual(manifest["input"]["name"], "sample.eva")
        self.assertEqual(
            manifest["input"]["sha256"], hashlib.sha256(input_bytes).hexdigest()
        )
        self.assertEqual(manifest["options"], {"json": True})
        self.assertIn("platform", manifest["runtime"])
        self.assertIn(
            "Voynich/voynich_cfg_parser.py", manifest["implementation_files"]
        )
        self.assertNotIn("qokedy", manifest_text)

    def test_run_manifest_cannot_overwrite_its_input(self):
        input_bytes = b"qokedy\n"
        with tempfile.TemporaryDirectory() as directory:
            input_path = os.path.join(directory, "sample.eva")
            with open(input_path, "wb") as source:
                source.write(input_bytes)
            completed = subprocess.run(
                [
                    sys.executable,
                    os.path.join(VOYNICH_DIR, "voynich_cfg_parser.py"),
                    "--input",
                    input_path,
                    "--manifest",
                    input_path,
                ],
                capture_output=True,
                text=True,
            )
            with open(input_path, "rb") as source:
                self.assertEqual(source.read(), input_bytes)
        self.assertEqual(completed.returncode, 2)
        self.assertIn("must not overwrite", completed.stderr)

    def test_ivtff_cli_transcriber_and_folio_selection(self):
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", delete=False) as corpus:
            self.addCleanup(os.unlink, corpus.name)
            corpus.write(
                "<f1r.1;H>qokedy.shedy\n"
                "<f1r.1;C>qokain\n"
                "<f1v.1;H>otaly\n"
            )
            corpus.flush()
            command = [
                sys.executable,
                os.path.join(VOYNICH_DIR, "voynich_cfg_parser.py"),
                "--input",
                corpus.name,
                "--transcriber",
                "H",
                "--folio",
                "f1r",
                "--json",
            ]
            result = json.loads(
                subprocess.run(
                    command, check=True, capture_output=True, text=True
                ).stdout
            )
            self.assertEqual(result["total_tokens"], 2)
            self.assertEqual([item["token"] for item in result["tokens"]], ["qokedy", "shedy"])

            missing = subprocess.run(
                command[:command.index("--transcriber") + 1]
                + ["Z"]
                + command[command.index("--transcriber") + 2:],
                capture_output=True,
                text=True,
            )
            self.assertEqual(missing.returncode, 2)
            self.assertIn("available codes: C, H", missing.stderr)

    def test_control_benchmark_repeats_with_fixed_seed(self):
        command = [
            sys.executable,
            os.path.join(VOYNICH_DIR, "audit_controls.py"),
            "--trials",
            "10",
            "--seed",
            "42",
        ]
        first = subprocess.run(
            command, check=True, capture_output=True, text=True
        )
        second = subprocess.run(
            command, check=True, capture_output=True, text=True
        )
        self.assertEqual(first.stdout, second.stdout)

    def test_folio_option_requires_input_file(self):
        completed = subprocess.run(
            [
                sys.executable,
                os.path.join(VOYNICH_DIR, "voynich_cfg_parser.py"),
                "--folio",
                "f1r",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 2)
        self.assertIn("--folio requires an IVTFF --input file", completed.stderr)


if __name__ == "__main__":
    unittest.main()
