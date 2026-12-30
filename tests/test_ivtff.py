# SPDX-License-Identifier: MIT
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO


PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VOYNICH_DIR = os.path.join(PROJECT_ROOT, "Voynich")
sys.path.insert(0, VOYNICH_DIR)

from ivtff import has_ivtff_records, parse_ivtff  # noqa: E402
from audit_controls import (  # noqa: E402
    evaluate_corpus,
    is_valid_cfg_match,
    load_ivtff_corpus,
    run_benchmark,
)
from audit_table1 import load_ivtff_by_folio  # noqa: E402


SAMPLE_IVTFF = """# IVTFF test fixture
<f1r.1;H>qokedy.shedy <!comment>
<f1r.1;C>qokain
<f1r.2;H>otaly
<f1v.1;C>qokedy
"""


class IvtffTests(unittest.TestCase):
    def test_detects_records_and_selects_only_requested_transcriber(self):
        self.assertTrue(has_ivtff_records(SAMPLE_IVTFF))
        folios = parse_ivtff(SAMPLE_IVTFF, transcriber="H")
        self.assertEqual(folios, {"f1r": ["qokedy", "shedy", "otaly"]})

    def test_reader_fails_when_transcriber_is_absent(self):
        with self.assertRaisesRegex(ValueError, "available codes: C, H"):
            parse_ivtff(SAMPLE_IVTFF, transcriber="Z")

    def test_audit_loaders_share_transcriber_selection(self):
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", delete=False) as corpus:
            self.addCleanup(os.unlink, corpus.name)
            corpus.write(SAMPLE_IVTFF)
            corpus.flush()
            self.assertEqual(
                load_ivtff_by_folio(corpus.name, transcriber="C"),
                {"f1r": ["qokain"], "f1v": ["qokedy"]},
            )
            self.assertEqual(
                load_ivtff_corpus(corpus.name, transcriber="C"),
                ["qokain", "qokedy"],
            )

    def test_invalid_transcriber_code_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "single alphanumeric"):
            parse_ivtff(SAMPLE_IVTFF, transcriber="HH")

    def test_plain_text_is_not_an_ivtff_record(self):
        with self.assertRaisesRegex(ValueError, "does not contain IVTFF folio records"):
            parse_ivtff("qokedy shedy\n", transcriber="H")

    def test_unlabelled_ivtff_is_rejected_without_plain_text_fallback(self):
        text = "<f42r.1,@P0>qokedy.shedy\n"
        self.assertTrue(has_ivtff_records(text))
        with self.assertRaisesRegex(ValueError, "no recognizable transcriber codes"):
            parse_ivtff(text)

        with tempfile.TemporaryDirectory() as directory:
            corpus = os.path.join(directory, "unlabelled.ivtff")
            with open(corpus, "w", encoding="utf-8") as source:
                source.write(text)
            for script, option in (
                ("voynich_cfg_parser.py", "--input"),
                ("experimental_interlinear.py", "--input"),
                ("audit_table1.py", "--corpus"),
                ("audit_controls.py", "--corpus"),
            ):
                with self.subTest(script=script):
                    completed = subprocess.run(
                        [sys.executable, os.path.join(VOYNICH_DIR, script), option, corpus],
                        capture_output=True,
                        text=True,
                    )
                    self.assertEqual(completed.returncode, 2)
                    self.assertEqual(completed.stdout, "")
                    self.assertIn("no recognizable transcriber codes", completed.stderr)
                    self.assertNotIn("Traceback", completed.stderr)

    def test_comments_paragraph_markers_and_interlinear_alignment(self):
        folios = parse_ivtff(
            "<f33r.1;H><%>qoke dy<!? [x:y],>.shedy<$>",
            transcriber="H",
        )
        self.assertEqual(folios, {"f33r": ["qokedy", "shedy"]})

    def test_source_record_with_manually_enumerated_tokens(self):
        # LSI_ivtff_0d.txt, IVTFF 1.5, folio f1r locus 3, transcriber H.
        text = (
            "#=IVTFF Eva- 1.5\n"
            "<f1r.3,+P0;H>syaiir.sheky.or.ykaiin.shod.cthoary.cthes.daraiin.sa\n"
        )
        self.assertEqual(
            parse_ivtff(text),
            {"f1r": ["syaiir", "sheky", "or", "ykaiin", "shod",
                     "cthoary", "cthes", "daraiin", "sa"]},
        )

    def test_non_eva_or_malformed_header_is_rejected(self):
        for header in ("#=IVTFF Curr 1.5", "#=IVTFF", "#=IVTFFX Eva- 1.5"):
            with self.subTest(header=header):
                with self.assertRaisesRegex(ValueError, "header must specify the Eva-"):
                    parse_ivtff(header + "\n<f1r.1;H>qokedy\n")

    def test_selected_records_reject_invalid_locus_numbers(self):
        for number in ("44a", "0", "1000"):
            with self.subTest(number=number):
                with self.assertRaisesRegex(
                    ValueError, "locus number must be an integer from 1 to 999"
                ):
                    parse_ivtff(f"<f112v.{number},+P0;H>qokedy\n")
        self.assertEqual(
            parse_ivtff("<f1r.44a,+P0;C>qokedy\n<f1r.1;H>shedy\n"),
            {"f1r": ["shedy"]},
        )

    def test_ambiguous_or_unsupported_notation_is_rejected(self):
        for notation in (
            "k?iin", "k[o:a]iin", "k[o|a]iin", "qokedy,shedy",
            "k{oi}in", "qok!edy", "qok%edy", "qok*edy",
            "qok@128;edy", "qokéedy", "qok<@A=V>edy", "qoke/",
        ):
            with self.subTest(notation=notation):
                with self.assertRaisesRegex(
                    ValueError, r"line 2 <f1r\.1;H>: ambiguous or unsupported"
                ):
                    parse_ivtff("# header\n<f1r.1;H>" + notation)

    def test_folio_and_transcriber_filter_before_validation(self):
        text = (
            "<f1r.1;H>qokedy.shedy\n"
            "<f1r.1;C>qok?dy\n"
            "<f1v.1;H>qok?dy\n"
        )
        self.assertEqual(parse_ivtff(text, folio="f1r"), {"f1r": ["qokedy", "shedy"]})
        with self.assertRaisesRegex(ValueError, "line 3"):
            parse_ivtff(text)

    def test_primary_cli_warns_about_removed_inline_markup(self):
        with tempfile.TemporaryDirectory() as directory:
            corpus = os.path.join(directory, "uncertain.ivtff")
            with open(corpus, "w", encoding="utf-8") as source:
                source.write(
                    "<f1r.1;H>qok[?]edy\n"
                    "<f1r.1;C>qok[other]edy\n"
                    "<f1v.1;H>qok[elsewhere]edy\n"
                )
            result = subprocess.run(
                [sys.executable, os.path.join(VOYNICH_DIR, "voynich_cfg_parser.py"),
                 "--input", corpus, "--folio", "f1r", "--format", "json"],
                check=True, capture_output=True, text=True,
            )
            self.assertEqual(json.loads(result.stdout)["tokens"][0]["token"], "qokedy")
            self.assertIn("IVTFF normalization at <f1r.1;H>", result.stderr)
            self.assertIn("[?]", result.stderr)
            self.assertNotIn("[other]", result.stderr)
            self.assertNotIn("[elsewhere]", result.stderr)

    def test_all_clis_reject_ambiguous_transcription(self):
        with tempfile.TemporaryDirectory() as directory:
            corpus = os.path.join(directory, "uncertain.ivtff")
            with open(corpus, "w", encoding="utf-8") as source:
                source.write("<f1r.1;H>qok?dy\n")
            for script, option in (
                ("voynich_cfg_parser.py", "--input"),
                ("experimental_interlinear.py", "--input"),
                ("audit_table1.py", "--corpus"),
                ("audit_controls.py", "--corpus"),
            ):
                with self.subTest(script=script):
                    completed = subprocess.run(
                        [sys.executable, os.path.join(VOYNICH_DIR, script), option, corpus],
                        capture_output=True,
                        text=True,
                    )
                    self.assertEqual(completed.returncode, 2)
                    self.assertEqual(completed.stdout, "")
                    self.assertIn("line 1 <f1r.1;H>: ambiguous or unsupported", completed.stderr)
                    self.assertNotIn("Traceback", completed.stderr)

    def test_folio_clis_ignore_uncertainty_outside_selected_folio(self):
        with tempfile.TemporaryDirectory() as directory:
            corpus = os.path.join(directory, "selected.ivtff")
            with open(corpus, "w", encoding="utf-8") as source:
                source.write("<f1r.1;H>qokedy\n<f1v.1;H>qok?dy\n")
            for script in ("voynich_cfg_parser.py", "experimental_interlinear.py"):
                with self.subTest(script=script):
                    completed = subprocess.run(
                        [sys.executable, os.path.join(VOYNICH_DIR, script),
                         "--input", corpus, "--folio", "f1r"],
                        capture_output=True,
                        text=True,
                    )
                    self.assertEqual(completed.returncode, 0, completed.stderr)

    def test_missing_file_is_reported_by_audit_loader(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = os.path.join(directory, "missing.txt")
            with self.assertRaises(FileNotFoundError):
                load_ivtff_by_folio(missing, transcriber="H")

    def test_benchmark_rejects_invalid_trial_count_and_empty_input(self):
        with self.assertRaisesRegex(ValueError, "trials must be at least 2"):
            run_benchmark(["qokedy"], label="test", trials=0)
        with self.assertRaisesRegex(ValueError, "empty corpus"):
            run_benchmark([], label="test")
        with self.assertRaisesRegex(ValueError, "no usable tokens"):
            run_benchmark(["!!!", "..."], label="test")

    def test_audit_token_normalization_is_preserved(self):
        self.assertTrue(is_valid_cfg_match(" qokedy "))
        self.assertFalse(is_valid_cfg_match("qoke!dy"))
        self.assertEqual(evaluate_corpus(["qoke!dy"])["cfg_rate"], 100.0)

    def test_benchmark_reports_na_for_zero_shuffle_variance(self):
        output = StringIO()
        with redirect_stdout(output):
            run_benchmark(["a", "a"], label="test", trials=2, seed=42)
        self.assertIn("z = N/A", output.getvalue())

    def test_audit_cli_manifests_capture_input_and_run_options(self):
        corpus_bytes = SAMPLE_IVTFF.encode("utf-8")
        with tempfile.TemporaryDirectory() as directory:
            corpus_path = os.path.join(directory, "sample.ivtff")
            with open(corpus_path, "wb") as corpus:
                corpus.write(corpus_bytes)

            controls_manifest = os.path.join(directory, "controls.json")
            subprocess.run(
                [
                    sys.executable,
                    os.path.join(VOYNICH_DIR, "audit_controls.py"),
                    "--corpus",
                    corpus_path,
                    "--transcriber",
                    "H",
                    "--trials",
                    "2",
                    "--seed",
                    "17",
                    "--manifest",
                    controls_manifest,
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            table_manifest = os.path.join(directory, "table.json")
            subprocess.run(
                [
                    sys.executable,
                    os.path.join(VOYNICH_DIR, "audit_table1.py"),
                    "--corpus",
                    corpus_path,
                    "--transcriber",
                    "H",
                    "--limit",
                    "1",
                    "--manifest",
                    table_manifest,
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            with open(controls_manifest, encoding="utf-8") as source:
                controls = json.load(source)
            with open(table_manifest, encoding="utf-8") as source:
                table = json.load(source)

        expected_hash = hashlib.sha256(corpus_bytes).hexdigest()
        self.assertEqual(controls["input"]["sha256"], expected_hash)
        self.assertEqual(controls["input"]["transcriber"], "H")
        self.assertEqual(controls["options"], {"seed": 17, "trials": 2})
        self.assertEqual(table["input"]["sha256"], expected_hash)
        self.assertEqual(table["input"]["transcriber"], "H")
        self.assertEqual(table["options"], {"limit": 1})

    def test_empty_corpus_argument_does_not_run_builtin_audit(self):
        for script_name in ("audit_controls.py", "audit_table1.py"):
            completed = subprocess.run(
                [
                    sys.executable,
                    os.path.join(VOYNICH_DIR, script_name),
                    "--corpus",
                    "",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(completed.returncode, 2)
            self.assertEqual(completed.stdout, "")
            self.assertIn("No such file or directory", completed.stderr)

    def test_external_only_options_are_not_silently_ignored(self):
        controls = subprocess.run(
            [
                sys.executable,
                os.path.join(VOYNICH_DIR, "audit_controls.py"),
                "--transcriber",
                "H",
            ],
            capture_output=True,
            text=True,
        )
        table_transcriber = subprocess.run(
            [
                sys.executable,
                os.path.join(VOYNICH_DIR, "audit_table1.py"),
                "--transcriber",
                "H",
            ],
            capture_output=True,
            text=True,
        )
        table_limit = subprocess.run(
            [
                sys.executable,
                os.path.join(VOYNICH_DIR, "audit_table1.py"),
                "--limit",
                "1",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(controls.returncode, 2)
        self.assertIn("--transcriber requires --corpus", controls.stderr)
        self.assertEqual(table_transcriber.returncode, 2)
        self.assertIn("--transcriber requires --corpus", table_transcriber.stderr)
        self.assertEqual(table_limit.returncode, 2)
        self.assertIn("--limit requires --corpus", table_limit.stderr)


if __name__ == "__main__":
    unittest.main()
