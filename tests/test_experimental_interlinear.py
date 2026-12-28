import os
import sys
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


if __name__ == "__main__":
    unittest.main()
