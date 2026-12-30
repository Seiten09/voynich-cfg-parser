# SPDX-License-Identifier: MIT
import tempfile
import unittest
from pathlib import Path

from scripts import reproduce_h_corpus_benchmark as benchmark


class BenchmarkTests(unittest.TestCase):
    def test_selects_only_eligible_h_records(self):
        source = (
            b"#=IVTFF Eva- 1.5\n"
            b"<f1r.3,+P0;H>  qokedy.shedy \n"
            b"<f1r.4;H>qok[?]edy\n"
            b"<f1r.5;C>qokedy\n"
            b"<f1r.6;H>qok,edy\n"
            b"<f1r.7;H>... \n"
            b"<f1r.8;H>qok\xffedy\n"
        )
        self.assertEqual(
            benchmark.select_h_records(source),
            b"#=IVTFF Eva- 1.5\n<f1r.3,+P0;H>qokedy.shedy \n",
        )

    def test_rejects_unpinned_source(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source.txt"
            source.write_bytes(b"not the transcription")
            with self.assertRaisesRegex(ValueError, "pinned SHA-256"):
                benchmark.run_benchmark(source=source)

    def test_fixture_benchmark_is_deterministic(self):
        result = benchmark.run_benchmark(seeds=(10, 11), trials=3)
        self.assertEqual(result, benchmark.run_benchmark(seeds=(10, 11), trials=3))
        self.assertEqual(result["corpus"], {
            "loci": 1684, "tokens": 9241, "valid_cfg_tokens": 5211,
            "folios_with_valid_tokens": 165, "scored_cores": 4,
        })
        self.assertEqual([run["seed"] for run in result["monte_carlo"]], [10, 11])
        self.assertTrue(result["exact"]["exact_enumeration"])
        self.assertEqual(result["exact"]["total_permutations"], 24)
        self.assertEqual(result["exact"]["folios_scored"], 141)

    def test_historical_seed_and_exact_results(self):
        result = benchmark.run_benchmark(seeds=(10,), trials=1000)
        self.assertAlmostEqual(result["monte_carlo"][0]["empirical_p_value"], 685 / 1001)
        self.assertAlmostEqual(result["exact"]["empirical_p_value"], 2 / 3)
        self.assertAlmostEqual(result["exact"]["observed_coherence"], 0.46286879927)
        self.assertAlmostEqual(result["exact"]["null_mean"], 0.465080556915)


if __name__ == "__main__":
    unittest.main()
