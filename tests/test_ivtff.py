import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO


PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VOYNICH_DIR = os.path.join(PROJECT_ROOT, "Voynich")
sys.path.insert(0, VOYNICH_DIR)

from ivtff import has_ivtff_records, parse_ivtff  # noqa: E402
from audit_controls import load_ivtff_corpus, run_benchmark  # noqa: E402
from audit_table1 import load_ivtff_by_folio  # noqa: E402


SAMPLE_IVTFF = """# IVTFF test fixture
<f1r.1;H>qokedy.shedy <!comment> [uncertain] {variant}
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
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8") as corpus:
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

    def test_whole_word_tags_and_uncertainty_are_removed(self):
        folios = parse_ivtff(
            "<f33r.1;H>qokedy<!comment>.shedy[something]{variant}<bad>",
            transcriber="H",
        )
        self.assertEqual(folios, {"f33r": ["qokedy", "shedy"]})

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

    def test_benchmark_reports_na_for_zero_shuffle_variance(self):
        output = StringIO()
        with redirect_stdout(output):
            run_benchmark(["a", "a"], label="test", trials=2, seed=42)
        self.assertIn("z = N/A", output.getvalue())


if __name__ == "__main__":
    unittest.main()
