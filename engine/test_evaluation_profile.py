import unittest

from copy import deepcopy

from engine.evaluation_profile import (
    EvaluationProtocol,
    build_evaluation_profile,
    load_agent_task,
    load_json,
    validate_environment_reports,
    ENVIRONMENT_DIR,
    SUPPORTED_TASK
)


class TestEvaluationProfile(unittest.TestCase):

    def setUp(self):

        self.task = load_agent_task(
            SUPPORTED_TASK
        )

        self.original = load_json(
            ENVIRONMENT_DIR / f"{SUPPORTED_TASK}.json"
        )

        self.agent = load_json(
            ENVIRONMENT_DIR
            / f"agent_{SUPPORTED_TASK}.json"
        )

    def test_01_valid_protocol(self):

        protocol = EvaluationProtocol()

        self.assertEqual(
            protocol.max_commands,
            20
        )

    def test_02_invalid_budget(self):

        with self.assertRaises(ValueError):

            EvaluationProtocol(
                max_commands=0
            )

    def test_03_protocol_identity(self):

        first = EvaluationProtocol()

        second = EvaluationProtocol()

        self.assertEqual(
            first.protocol_id,
            second.protocol_id
        )

    def test_04_protocol_change_detection(self):

        first = EvaluationProtocol()

        second = EvaluationProtocol(
            max_commands=30
        )

        self.assertNotEqual(
            first.protocol_id,
            second.protocol_id
        )

    def test_05_valid_environment_reports(self):

        validate_environment_reports(
            self.task,
            self.original,
            self.agent
        )

    def test_06_unreviewed_image_rejection(self):

        changed = deepcopy(self.agent)

        changed["agent_image_id"] = (
            "sha256:unreviewed-image"
        )

        with self.assertRaises(ValueError):

            validate_environment_reports(
                self.task,
                self.original,
                changed
            )

    def test_07_incomplete_validation_rejection(self):

        changed = deepcopy(self.agent)

        changed["passed_tests"] = 9

        with self.assertRaises(ValueError):

            validate_environment_reports(
                self.task,
                self.original,
                changed
            )

    def test_08_private_patch_rejection(self):

        changed = deepcopy(self.agent)

        changed["private_benchmark_patch_applied"] = True

        with self.assertRaises(ValueError):

            validate_environment_reports(
                self.task,
                self.original,
                changed
            )

    def test_09_dual_environment_profile(self):

        profile = build_evaluation_profile()

        self.assertNotEqual(
            profile["execution_environment"]["image_id"],
            profile["grading_environment"]["image_id"]
        )

        self.assertFalse(
            profile["real_agent_execution_enabled"]
        )

        self.assertFalse(
            profile["calibration_eligible"]
        )

    def test_10_profile_reproducibility(self):

        first = build_evaluation_profile()

        second = build_evaluation_profile()

        self.assertEqual(
            first["profile_id"],
            second["profile_id"]
        )


if __name__ == "__main__":

    print("=" * 60)
    print("AGENT IQ - EVALUATION PROFILE TEST")
    print("=" * 60)

    unittest.main(verbosity=2)