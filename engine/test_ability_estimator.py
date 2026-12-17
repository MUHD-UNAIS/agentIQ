import math
import unittest

from engine.ability_estimator import estimate_ability


def make_observations(responses, b=0.0, a=1.0):

    return [
        {
            "task_id": f"synthetic-task-{index}",
            "response": response,
            "a": a,
            "b": b
        }
        for index, response in enumerate(responses)
    ]


class TestAbilityEstimator(unittest.TestCase):

    def test_01_balanced_responses(self):

        result = estimate_ability(
            make_observations([1, 0, 1, 0])
        )

        self.assertAlmostEqual(
            result["theta"], 0.0, places=6
        )

    def test_02_all_correct(self):

        result = estimate_ability(
            make_observations([1, 1, 1, 1])
        )

        self.assertGreater(result["theta"], 0)

        self.assertTrue(
            math.isfinite(result["theta"])
        )

    def test_03_all_incorrect(self):

        result = estimate_ability(
            make_observations([0, 0, 0, 0])
        )

        self.assertLess(result["theta"], 0)

        self.assertTrue(
            math.isfinite(result["theta"])
        )

    def test_04_ability_ordering(self):

        low = estimate_ability(
            make_observations([1, 0, 0, 0])
        )

        medium = estimate_ability(
            make_observations([1, 1, 0, 0])
        )

        high = estimate_ability(
            make_observations([1, 1, 1, 0])
        )

        self.assertLess(
            low["theta"],
            medium["theta"]
        )

        self.assertLess(
            medium["theta"],
            high["theta"]
        )

    def test_05_difficulty_sensitivity(self):

        easy = estimate_ability(
            make_observations([1], b=-2)
        )

        hard = estimate_ability(
            make_observations([1], b=2)
        )

        self.assertGreater(
            hard["theta"],
            easy["theta"]
        )

    def test_06_uncertainty_reduction(self):

        small = estimate_ability(
            make_observations([1, 0])
        )

        large = estimate_ability(
            make_observations([1, 0] * 10)
        )

        self.assertLess(
            large["posterior_sd_laplace"],
            small["posterior_sd_laplace"]
        )

    def test_07_duplicate_task_rejection(self):

        observation = {
            "task_id": "duplicate-task",
            "response": 1,
            "a": 1.0,
            "b": 0.0
        }

        with self.assertRaises(ValueError):

            estimate_ability([
                observation,
                observation
            ])

    def test_08_empty_response_rejection(self):

        with self.assertRaises(ValueError):
            estimate_ability([])

    def test_09_invalid_response_rejection(self):

        with self.assertRaises(ValueError):

            estimate_ability(
                make_observations([2])
            )

    def test_10_convergence_and_metrics(self):

        result = estimate_ability(
            make_observations([1, 1, 0])
        )

        self.assertTrue(result["converged"])

        self.assertEqual(
            result["total_responses"], 3
        )

        self.assertEqual(
            result["correct_responses"], 2
        )

        self.assertEqual(
            result["incorrect_responses"], 1
        )

        self.assertGreater(
            result["test_information"], 0
        )


if __name__ == "__main__":

    print("=" * 60)
    print("AGENT IQ - ABILITY ESTIMATOR VALIDATION")
    print("=" * 60)

    unittest.main(verbosity=2)