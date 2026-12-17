import json
import math
import unittest

from pathlib import Path

from engine.irt_model import (
    probability_correct,
    probability_incorrect,
    log_response_probability,
    item_information
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]

PARAMETERS_FILE = (
    PROJECT_ROOT
    / "results"
    / "irt"
    / "task_parameters.json"
)


class TestIRTModel(unittest.TestCase):

    def test_01_midpoint_probability(self):

        probability = probability_correct(
            theta=0,
            a=1,
            b=0
        )

        self.assertAlmostEqual(probability, 0.5)

    def test_02_ability_monotonicity(self):

        low = probability_correct(-2, 1, 0)
        medium = probability_correct(0, 1, 0)
        high = probability_correct(2, 1, 0)

        self.assertLess(low, medium)
        self.assertLess(medium, high)

    def test_03_difficulty_monotonicity(self):

        easy = probability_correct(0, 1, -2)
        medium = probability_correct(0, 1, 0)
        hard = probability_correct(0, 1, 2)

        self.assertGreater(easy, medium)
        self.assertGreater(medium, hard)

    def test_04_discrimination_behavior(self):

        low_discrimination = probability_correct(
            1, 0.5, 0
        )

        high_discrimination = probability_correct(
            1, 2.0, 0
        )

        self.assertGreater(
            high_discrimination,
            low_discrimination
        )

        self.assertAlmostEqual(
            probability_correct(0, 2, 0),
            0.5
        )

    def test_05_probability_complements(self):

        for theta in (-3, -1, 0, 1, 3):

            p = probability_correct(theta, 1, 0)
            q = probability_incorrect(theta, 1, 0)

            self.assertAlmostEqual(p + q, 1.0)

    def test_06_numerical_stability(self):

        high = probability_correct(1000, 1, 0)
        low = probability_correct(-1000, 1, 0)

        self.assertEqual(high, 1.0)
        self.assertEqual(low, 0.0)

        log_p = log_response_probability(
            -1000, 1, 0, 1
        )

        log_q = log_response_probability(
            1000, 1, 0, 0
        )

        self.assertTrue(math.isfinite(log_p))
        self.assertTrue(math.isfinite(log_q))

    def test_07_log_response_probability(self):

        p = probability_correct(1, 1, 0)
        q = probability_incorrect(1, 1, 0)

        self.assertAlmostEqual(
            log_response_probability(1, 1, 0, 1),
            math.log(p)
        )

        self.assertAlmostEqual(
            log_response_probability(1, 1, 0, 0),
            math.log(q)
        )

    def test_08_item_information(self):

        midpoint = item_information(0, 1, 0)
        low = item_information(-2, 1, 0)
        high = item_information(2, 1, 0)

        self.assertAlmostEqual(midpoint, 0.25)

        self.assertGreater(midpoint, low)
        self.assertGreater(midpoint, high)

        self.assertAlmostEqual(low, high)

    def test_09_invalid_inputs(self):

        with self.assertRaises(ValueError):
            probability_correct(0, 0, 0)

        with self.assertRaises(ValueError):
            probability_correct(0, -1, 0)

        with self.assertRaises(ValueError):
            probability_correct(float("nan"), 1, 0)

        with self.assertRaises(ValueError):
            probability_correct(0, 1, float("inf"))

        with self.assertRaises(ValueError):
            log_response_probability(0, 1, 0, 2)

    def test_10_benchmark_parameter_integration(self):

        with PARAMETERS_FILE.open(
            "r",
            encoding="utf-8"
        ) as file:

            data = json.load(file)

        items = data["items"]

        self.assertEqual(
            len(items),
            data["total_tasks"]
        )

        self.assertGreater(len(items), 0)

        for item in items:

            parameters = item["irt_parameters"]

            a = parameters["a"]
            b = parameters["b"]

            p = probability_correct(0, a, b)

            self.assertGreater(p, 0)
            self.assertLess(p, 1)

            self.assertAlmostEqual(
                probability_correct(b, a, b),
                0.5
            )

            self.assertLess(
                probability_correct(-3, a, b),
                probability_correct(3, a, b)
            )

            self.assertGreaterEqual(
                item_information(0, a, b),
                0
            )

        print(
            f"\nSuccessfully validated "
            f"{len(items)} benchmark items."
        )

        print("\n--- Sample Task Probabilities ---")

        for item in items[:5]:

            a = item["irt_parameters"]["a"]
            b = item["irt_parameters"]["b"]

            probability = probability_correct(
                theta=0,
                a=a,
                b=b
            )

            print(
                f"{item['task_id']}: "
                f"{probability * 100:.2f}%"
            )


if __name__ == "__main__":

    print("=" * 60)
    print("AGENT IQ - IRT MODEL VALIDATION")
    print("=" * 60)

    unittest.main(verbosity=2)