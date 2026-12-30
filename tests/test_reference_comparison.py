# SPDX-License-Identifier: MIT
import importlib.util
import os
import sys
import unittest
from types import SimpleNamespace


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "Voynich"))
from ivtff import parse_ivtff  # noqa: E402

spec = importlib.util.spec_from_file_location(
    "compare_ivtff_reference",
    os.path.join(ROOT, "tools", "compare_ivtff_reference.py"),
)
comparison = importlib.util.module_from_spec(spec)
spec.loader.exec_module(comparison)


def record(code, text):
    return SimpleNamespace(
        transcriber=code,
        page_id="f1r",
        text_raw=text,
        raw_locator=f"<f1r.1,@P0;{code}>",
        separator=" ",
    )


class ReferenceComparisonTests(unittest.TestCase):
    def test_subset_and_combined_transcriber_selection(self):
        records = [
            record("H", "qokedy.shedy"),
            record("H", "qok?dy"),
            record("C", "otaly"),
            record("X", "ignored"),
        ]
        reference = lambda locus: {  # noqa: E731
            "H": ["qokedy", "shedy"],
            "C": ["otaly"],
        }[locus.transcriber]
        result = comparison.compare_records(records, reference, parse_ivtff)
        self.assertTrue(comparison.comparison_passed(result))
        self.assertEqual(result["counts"]["H"]["reference_records"], 2)
        self.assertEqual(result["counts"]["H"]["excluded_records"], 1)
        self.assertEqual(result["counts"]["H"]["matching_records"], 1)
        self.assertEqual(result["counts"]["C"]["tokens"], 1)
        self.assertTrue(result["combined_selection"]["C"]["matches"])

    def test_disagreements_and_empty_subsets_fail(self):
        records = [record("H", "qokedy"), record("C", "otaly")]
        result = comparison.compare_records(records, lambda locus: ["wrong"], parse_ivtff)
        self.assertFalse(comparison.comparison_passed(result))
        self.assertEqual(len(result["record_disagreements"]), 2)
        self.assertFalse(result["combined_selection"]["H"]["matches"])

        result = comparison.compare_records(
            [record("H", "qok?dy"), record("C", "otaly")],
            lambda locus: ["otaly"],
            parse_ivtff,
        )
        self.assertFalse(comparison.comparison_passed(result))
        self.assertEqual(result["counts"]["H"]["eligible_records"], 0)


if __name__ == "__main__":
    unittest.main()
