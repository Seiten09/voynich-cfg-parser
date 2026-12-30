# SPDX-License-Identifier: MIT
import csv
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest


PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PROJECT_ROOT, "Voynich"))

from experimental_interlinear import (  # noqa: E402
    CFG_PATTERN,
    HYBRID_TRANSITION,
    MODE_A,
    MODE_B,
    UNKNOWN,
    classify_folio_mode,
    is_valid_cfg_match,
    parse_folio,
)


class ExperimentalInterlinearTests(unittest.TestCase):
    def test_core_is_required_even_when_other_slots_match(self):
        self.assertFalse(is_valid_cfg_match(CFG_PATTERN.fullmatch("p")))
        self.assertFalse(is_valid_cfg_match(CFG_PATTERN.fullmatch("ch")))
        self.assertFalse(is_valid_cfg_match(CFG_PATTERN.fullmatch("dy")))
        self.assertTrue(is_valid_cfg_match(CFG_PATTERN.fullmatch("cthor")))
        self.assertTrue(is_valid_cfg_match(CFG_PATTERN.fullmatch("cphol")))
        self.assertTrue(is_valid_cfg_match(CFG_PATTERN.fullmatch("fachys")))
        self.assertTrue(is_valid_cfg_match(CFG_PATTERN.fullmatch("qokaiiny")))
        self.assertTrue(is_valid_cfg_match(CFG_PATTERN.fullmatch("dkeoliiidy")))

    def test_mode_threshold_boundaries(self):
        self.assertEqual(classify_folio_mode([]), (UNKNOWN, 0.0, 0.0))
        self.assertEqual(
            classify_folio_mode(["ar"] * 94 + ["qoar"] * 2 + ["ardy"] * 4),
            (MODE_A, 4.0, 2.0),
        )
        self.assertEqual(
            classify_folio_mode(["ar"] * 95 + ["qokedy"] * 3 + ["ardy"] * 2),
            (HYBRID_TRANSITION, 5.0, 3.0),
        )
        self.assertEqual(
            classify_folio_mode(["ar"] * 88 + ["qokedy"] * 8 + ["ardy"] * 4),
            (MODE_B, 12.0, 8.0),
        )
        self.assertEqual(
            classify_folio_mode(["ar"] * 88 + ["qokedy"] * 7 + ["ardy"] * 5),
            (HYBRID_TRANSITION, 12.0, 7.0),
        )

    def test_hybrid_mode_does_not_silently_use_mode_a_glosses(self):
        result = parse_folio("shedy ar")
        self.assertEqual(result["mode"], HYBRID_TRANSITION)
        self.assertIsNone(result["interlinear"][0]["tier3_gloss"])
        self.assertEqual(
            result["interlinear"][0]["tier3_gloss_status"],
            "NOT_ASSIGNED_FOR_MODE",
        )

    def test_unknown_force_mode_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "force_mode must be"):
            parse_folio("qokedy", force_mode="MODE_C")

    def test_forced_mode_is_reported_as_override(self):
        result = parse_folio("ar", force_mode=MODE_B)
        self.assertEqual(result["mode"], MODE_B)
        self.assertEqual(result["detected_mode"], MODE_A)
        self.assertTrue(result["mode_forced"])
        self.assertEqual(
            result["interlinear"][0]["tier3_gloss_status"], "SPECULATIVE"
        )

    def test_left_to_right_order_is_not_rewritten(self):
        result = parse_folio("pcheol cthor cphol dain shol")
        self.assertEqual(result["outliers"], {"pcheol": 1})
        self.assertEqual(result["interlinear"][1]["tier2_cfg"], "G:cth-C:or")
        self.assertEqual(result["interlinear"][2]["tier2_cfg"], "G:cph-C:ol")
        self.assertEqual(result["interlinear"][3]["tier2_cfg"], "C:dain")
        self.assertEqual(result["interlinear"][4]["tier2_cfg"], "C:shol")

    def test_unrecognized_input_characters_are_not_silently_removed(self):
        with self.assertRaisesRegex(ValueError, "unsupported characters"):
            parse_folio("qokedy[uncertain]")

    def test_comment_lines_are_ignored_and_token_count_is_reported(self):
        result = parse_folio("# sample\nqokedy ar")
        self.assertEqual(result["metrics"]["token_count"], 2)

    def test_ivtff_cli_selects_requested_transcriber_and_folio(self):
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", delete=False) as corpus:
            self.addCleanup(os.unlink, corpus.name)
            corpus.write(
                "<f1r.1;H>qokedy.ar\n"
                "<f1r.1;C>cphol\n"
                "<f1v.1;H>cthor\n"
            )
            corpus.flush()
            completed = subprocess.run(
                [
                    sys.executable,
                    os.path.join(PROJECT_ROOT, "Voynich", "experimental_interlinear.py"),
                    "--input",
                    corpus.name,
                    "--transcriber",
                    "H",
                    "--folio",
                    "f1r",
                ],
                check=True,
                capture_output=True,
                text=True,
            )
        result = json.loads(completed.stdout)
        self.assertEqual(result["metrics"]["token_count"], 2)
        self.assertEqual(
            [entry["tier1_eva"] for entry in result["interlinear"]],
            ["qokedy", "ar"],
        )

    def test_ivtff_cli_reports_missing_transcriber(self):
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", delete=False) as corpus:
            self.addCleanup(os.unlink, corpus.name)
            corpus.write("<f1r.1;H>qokedy\n<f1r.1;C>cphol\n")
            corpus.flush()
            completed = subprocess.run(
                [
                    sys.executable,
                    os.path.join(PROJECT_ROOT, "Voynich", "experimental_interlinear.py"),
                    "--input",
                    corpus.name,
                    "--transcriber",
                    "Z",
                ],
                capture_output=True,
                text=True,
            )
        self.assertEqual(completed.returncode, 2)
        self.assertIn("available codes: C, H", completed.stderr)

    def test_ivtff_cli_parses_all_selected_folios_when_unspecified(self):
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", delete=False) as corpus:
            self.addCleanup(os.unlink, corpus.name)
            corpus.write(
                "<f1r.1;H>qokedy.ar\n"
                "<f1r.1;C>cphol\n"
                "<f1v.1;H>cthor\n"
            )
            corpus.flush()
            completed = subprocess.run(
                [
                    sys.executable,
                    os.path.join(PROJECT_ROOT, "Voynich", "experimental_interlinear.py"),
                    "--input",
                    corpus.name,
                ],
                check=True,
                capture_output=True,
                text=True,
            )
        result = json.loads(completed.stdout)
        self.assertEqual(result["metrics"]["token_count"], 3)
        self.assertEqual(
            [entry["tier1_eva"] for entry in result["interlinear"]],
            ["qokedy", "ar", "cthor"],
        )

    def test_plain_text_folio_selection_is_rejected(self):
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", delete=False) as corpus:
            self.addCleanup(os.unlink, corpus.name)
            corpus.write("qokedy ar\n")
            corpus.flush()
            completed = subprocess.run(
                [
                    sys.executable,
                    os.path.join(PROJECT_ROOT, "Voynich", "experimental_interlinear.py"),
                    "--input",
                    corpus.name,
                    "--folio",
                    "f1r",
                ],
                capture_output=True,
                text=True,
            )
        self.assertEqual(completed.returncode, 2)
        self.assertIn("only be used with an IVTFF", completed.stderr)

    def test_plain_text_input_file_is_supported(self):
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", delete=False) as corpus:
            self.addCleanup(os.unlink, corpus.name)
            corpus.write("qokedy ar\n")
            corpus.flush()
            completed = subprocess.run(
                [
                    sys.executable,
                    os.path.join(PROJECT_ROOT, "Voynich", "experimental_interlinear.py"),
                    "--input",
                    corpus.name,
                ],
                check=True,
                capture_output=True,
                text=True,
            )
        result = json.loads(completed.stdout)
        self.assertEqual(result["metrics"]["token_count"], 2)
        self.assertEqual(
            [entry["tier1_eva"] for entry in result["interlinear"]],
            ["qokedy", "ar"],
        )

    def test_missing_ivtff_folio_is_reported(self):
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", delete=False) as corpus:
            self.addCleanup(os.unlink, corpus.name)
            corpus.write("<f1r.1;H>qokedy\n")
            corpus.flush()
            completed = subprocess.run(
                [
                    sys.executable,
                    os.path.join(PROJECT_ROOT, "Voynich", "experimental_interlinear.py"),
                    "--input",
                    corpus.name,
                    "--folio",
                    "f2r",
                ],
                capture_output=True,
                text=True,
            )
        self.assertEqual(completed.returncode, 2)
        self.assertIn("folio 'f2r' has no records", completed.stderr)

    def test_empty_folio_and_transcriber_values_are_rejected(self):
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", delete=False) as corpus:
            self.addCleanup(os.unlink, corpus.name)
            corpus.write("<f1r.1;H>qokedy\n")
            corpus.flush()
            empty_folio = subprocess.run(
                [
                    sys.executable,
                    os.path.join(PROJECT_ROOT, "Voynich", "experimental_interlinear.py"),
                    "--input",
                    corpus.name,
                    "--folio",
                    "",
                ],
                capture_output=True,
                text=True,
            )
            empty_transcriber = subprocess.run(
                [
                    sys.executable,
                    os.path.join(PROJECT_ROOT, "Voynich", "experimental_interlinear.py"),
                    "--input",
                    corpus.name,
                    "--transcriber",
                    "",
                ],
                capture_output=True,
                text=True,
            )
        self.assertEqual(empty_folio.returncode, 2)
        self.assertIn("--folio must be a non-empty folio ID", empty_folio.stderr)
        self.assertEqual(empty_transcriber.returncode, 2)
        self.assertIn("single alphanumeric code", empty_transcriber.stderr)

    def test_file_read_errors_are_reported_without_tracebacks(self):
        with tempfile.TemporaryDirectory() as directory:
            missing_path = os.path.join(directory, "missing.eva")
            missing = subprocess.run(
                [
                    sys.executable,
                    os.path.join(PROJECT_ROOT, "Voynich", "experimental_interlinear.py"),
                    "--input",
                    missing_path,
                ],
                capture_output=True,
                text=True,
            )
            invalid_path = os.path.join(directory, "invalid.eva")
            with open(invalid_path, "wb") as source:
                source.write(b"\xff")
            invalid_encoding = subprocess.run(
                [
                    sys.executable,
                    os.path.join(PROJECT_ROOT, "Voynich", "experimental_interlinear.py"),
                    "--input",
                    invalid_path,
                ],
                capture_output=True,
                text=True,
            )
        self.assertEqual(missing.returncode, 2)
        self.assertIn("unable to read --input file", missing.stderr)
        self.assertNotIn("Traceback", missing.stderr)
        self.assertEqual(invalid_encoding.returncode, 2)
        self.assertIn("unable to read --input file", invalid_encoding.stderr)
        self.assertNotIn("Traceback", invalid_encoding.stderr)

    def test_jsonl_reports_forced_and_detected_modes_separately(self):
        completed = subprocess.run(
            [
                sys.executable,
                os.path.join(PROJECT_ROOT, "Voynich", "experimental_interlinear.py"),
                "--text",
                "ar",
                "--force-mode",
                MODE_B,
                "--format",
                "jsonl",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        result = json.loads(completed.stdout)
        self.assertEqual(result["mode"], MODE_B)
        self.assertEqual(result["detected_mode"], MODE_A)
        self.assertTrue(result["mode_forced"])

    def test_run_manifest_records_ivtff_selection_and_input_hash(self):
        corpus_text = "<f1r.1;H>qokedy.shedy\n"
        corpus_bytes = corpus_text.encode("utf-8")
        with tempfile.TemporaryDirectory() as directory:
            corpus_path = os.path.join(directory, "sample.ivtff")
            manifest_path = os.path.join(directory, "run.json")
            with open(corpus_path, "wb") as corpus:
                corpus.write(corpus_bytes)
            subprocess.run(
                [
                    sys.executable,
                    os.path.join(PROJECT_ROOT, "Voynich", "experimental_interlinear.py"),
                    "--input",
                    corpus_path,
                    "--transcriber",
                    "H",
                    "--folio",
                    "f1r",
                    "--manifest",
                    manifest_path,
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            with open(manifest_path, encoding="utf-8") as source:
                manifest = json.load(source)
        self.assertEqual(manifest["input"]["transcriber"], "H")
        self.assertEqual(manifest["input"]["folio"], "f1r")
        self.assertEqual(
            manifest["input"]["sha256"], hashlib.sha256(corpus_bytes).hexdigest()
        )
        self.assertEqual(manifest["options"]["format"], "json")
        self.assertIn(
            "Voynich/experimental_interlinear.py",
            manifest["implementation_files"],
        )
        with open(
            os.path.join(PROJECT_ROOT, "Voynich", "voynich_cfg_parser.py"), "rb"
        ) as source:
            parser_hash = hashlib.sha256(source.read()).hexdigest()
        self.assertEqual(
            manifest["implementation_files"]["Voynich/voynich_cfg_parser.py"],
            parser_hash,
        )

    def test_manifest_cannot_overwrite_ivtff_parser_dependency(self):
        with tempfile.TemporaryDirectory() as directory:
            scripts = os.path.join(directory, "Voynich")
            os.mkdir(scripts)
            for name in (
                "experimental_interlinear.py", "experimental_ruleset.cfg",
                "ivtff.py", "run_manifest.py", "voynich_cfg_parser.py",
            ):
                shutil.copyfile(
                    os.path.join(PROJECT_ROOT, "Voynich", name),
                    os.path.join(scripts, name),
                )
            dependency = os.path.join(scripts, "voynich_cfg_parser.py")
            with open(dependency, "rb") as source:
                original = source.read()
            completed = subprocess.run(
                [
                    sys.executable,
                    os.path.join(scripts, "experimental_interlinear.py"),
                    "--text", "qokedy",
                    "--manifest", dependency,
                ],
                capture_output=True,
                text=True,
            )
            with open(dependency, "rb") as source:
                self.assertEqual(source.read(), original)
        self.assertEqual(completed.returncode, 2)
        self.assertIn("must not overwrite", completed.stderr)

    def test_csv_batch_output_has_one_row_per_selected_folio(self):
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", delete=False) as corpus:
            self.addCleanup(os.unlink, corpus.name)
            corpus.write(
                "<f1r.1;H>qokedy.ar.pcheol\n"
                "<f1r.1;C>cphol\n"
                "<f1v.1;H>cthor\n"
            )
            corpus.flush()
            completed = subprocess.run(
                [
                    sys.executable,
                    os.path.join(PROJECT_ROOT, "Voynich", "experimental_interlinear.py"),
                    "--input",
                    corpus.name,
                    "--format",
                    "csv",
                ],
                check=True,
                capture_output=True,
                text=True,
            )
        rows = list(csv.DictReader(io.StringIO(completed.stdout)))
        self.assertEqual([row["folio"] for row in rows], ["f1r", "f1v"])
        self.assertEqual([row["schema_version"] for row in rows], ["1", "1"])
        self.assertEqual([row["transcriber"] for row in rows], ["H", "H"])
        self.assertEqual([int(row["token_count"]) for row in rows], [3, 1])
        self.assertEqual([row["mode"] for row in rows], [MODE_B, MODE_A])
        self.assertEqual(json.loads(rows[0]["outliers"]), {"pcheol": 1})

    def test_jsonl_batch_output_has_one_json_object_per_folio(self):
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", delete=False) as corpus:
            self.addCleanup(os.unlink, corpus.name)
            corpus.write("<f1r.1;H>qokedy\n<f1v.1;H>cthor\n")
            corpus.flush()
            completed = subprocess.run(
                [
                    sys.executable,
                    os.path.join(PROJECT_ROOT, "Voynich", "experimental_interlinear.py"),
                    "--input",
                    corpus.name,
                    "--format",
                    "jsonl",
                ],
                check=True,
                capture_output=True,
                text=True,
            )
        rows = [json.loads(line) for line in completed.stdout.splitlines()]
        self.assertEqual([row["folio"] for row in rows], ["f1r", "f1v"])
        self.assertEqual([row["schema_version"] for row in rows], [1, 1])
        self.assertEqual([row["token_count"] for row in rows], [1, 1])


if __name__ == "__main__":
    unittest.main()
