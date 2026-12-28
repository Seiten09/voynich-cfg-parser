import json
import os
import subprocess
import sys
import tempfile
import unittest


PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VOYNICH_DIR = os.path.join(PROJECT_ROOT, "Voynich")
sys.path.insert(0, VOYNICH_DIR)

from voynich_cfg_parser import (  # noqa: E402
    clean_token,
    classify_currier_mode,
    is_valid_cfg_match,
    parse_sequence,
    parse_token,
)


class ParserTests(unittest.TestCase):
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
        self.assertFalse(is_valid_cfg_match("fachys"))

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

    def test_sequence_keeps_invalid_tokens(self):
        result = parse_sequence("qokedy fachys")
        self.assertEqual(result["total_tokens"], 2)
        self.assertEqual(result["valid_cfg_count"], 1)
        self.assertEqual(result["cfg_compliance_pct"], 50.0)

    def test_punctuation_cleanup_is_deterministic(self):
        result = parse_sequence("qokedy...shedy! qokain,ar")
        self.assertEqual(
            [item["token"] for item in result["tokens"]],
            ["qokedy", "shedy", "qokain", "ar"],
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
        self.assertEqual(result["total_tokens"], 78)
        self.assertEqual(result["valid_cfg_count"], 60)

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

    def test_ivtff_cli_transcriber_and_folio_selection(self):
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8") as corpus:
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
