import unittest

from engine.capability_estimator import (
    CAPABILITIES,
    estimate_capability_profile
)


def make_observation(
    task_id,
    response,
    capabilities,
    a=1.0,
    b=0.0
):

    return {
        "task_id": task_id,
        "response": response,
        "a": a,
        "b": b,
        "capabilities": capabilities
    }


class TestCapabilityEstimator(unittest.TestCase):

    def test_01_capability_grouping(self):

        observations = [
            make_observation(
                "task-1",
                1,
                [
                    "bug_localization",
                    "patch_correctness"
                ]
            )
        ]

        result = estimate_capability_profile(
            observations
        )

        profile = result["capability_profile"]

        self.assertEqual(
            profile["bug_localization"]["task_count"],
            1
        )

        self.assertEqual(
            profile["patch_correctness"]["task_count"],
            1
        )

    def test_02_identical_evidence(self):

        observations = [
            make_observation(
                "task-1",
                0,
                [
                    "bug_localization",
                    "patch_correctness"
                ]
            )
        ]

        result = estimate_capability_profile(
            observations
        )

        profile = result["capability_profile"]

        self.assertAlmostEqual(
            profile["bug_localization"][
                "ability_estimate"
            ]["theta"],
            profile["patch_correctness"][
                "ability_estimate"
            ]["theta"]
        )

        self.assertIn(
            [
                "bug_localization",
                "patch_correctness"
            ],
            result["identical_evidence_groups"]
        )

    def test_03_missing_capability_evidence(self):

        result = estimate_capability_profile([
            make_observation(
                "task-1",
                1,
                ["bug_localization"]
            )
        ])

        multi_file = result[
            "capability_profile"
        ]["multi_file_coordination"]

        self.assertEqual(
            multi_file["status"],
            "no_evidence"
        )

        self.assertIsNone(
            multi_file["ability_estimate"]
        )

    def test_04_capability_ability_ordering(self):

        observations = [
            make_observation(
                "task-1",
                1,
                ["bug_localization"]
            ),
            make_observation(
                "task-2",
                0,
                ["multi_file_coordination"]
            )
        ]

        result = estimate_capability_profile(
            observations
        )

        profile = result["capability_profile"]

        bug_ability = profile[
            "bug_localization"
        ]["ability_estimate"]["theta"]

        multi_ability = profile[
            "multi_file_coordination"
        ]["ability_estimate"]["theta"]

        self.assertGreater(
            bug_ability,
            multi_ability
        )

    def test_05_duplicate_task_rejection(self):

        observation = make_observation(
            "task-1",
            1,
            ["bug_localization"]
        )

        with self.assertRaises(ValueError):

            estimate_capability_profile([
                observation,
                observation
            ])

    def test_06_invalid_response_rejection(self):

        with self.assertRaises(ValueError):

            estimate_capability_profile([
                make_observation(
                    "task-1",
                    3,
                    ["patch_correctness"]
                )
            ])

    def test_07_unknown_capability_rejection(self):

        with self.assertRaises(ValueError):

            estimate_capability_profile([
                make_observation(
                    "task-1",
                    1,
                    ["unknown_capability"]
                )
            ])

    def test_08_duplicate_label_rejection(self):

        with self.assertRaises(ValueError):

            estimate_capability_profile([
                make_observation(
                    "task-1",
                    1,
                    [
                        "bug_localization",
                        "bug_localization"
                    ]
                )
            ])

    def test_09_empty_evidence(self):

        result = estimate_capability_profile([])

        self.assertIsNone(
            result["overall_ability_estimate"]
        )

        for capability in CAPABILITIES:

            self.assertIsNone(
                result["capability_profile"][
                    capability
                ]["ability_estimate"]
            )

    def test_10_shared_evidence_accounting(self):

        observation = make_observation(
            "task-1",
            1,
            list(CAPABILITIES)
        )

        result = estimate_capability_profile([
            observation
        ])

        self.assertEqual(
            result["total_unique_tasks"],
            1
        )

        self.assertEqual(
            result["overall_ability_estimate"][
                "total_responses"
            ],
            1
        )

        self.assertEqual(
            result["shared_evidence_tasks"],
            1
        )

        self.assertIsNone(
            result["official_capability_scores"]
        )


if __name__ == "__main__":

    print("=" * 60)
    print("AGENT IQ - CAPABILITY ESTIMATOR VALIDATION")
    print("=" * 60)

    unittest.main(verbosity=2)