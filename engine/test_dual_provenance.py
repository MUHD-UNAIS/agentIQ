import json
import unittest

from pathlib import Path
from copy import deepcopy

from engine.evaluation_profile import (
    load_agent_task,
    REVIEWED_GRADING_IMAGE,
    validate_evaluation_provenance
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]

RUN_ID = "95cd15063a9f4d2ebdbd14a1ed6ecf00"

EVALUATION_FILE = (
    PROJECT_ROOT
    / "results"
    / "evaluations"
    / RUN_ID
    / "evaluation.json"
)


class TestDualProvenance(unittest.TestCase):

    def setUp(self):

        self.metadata = json.loads(
            EVALUATION_FILE.read_text(
                encoding="utf-8"
            )
        )

        self.task = load_agent_task(
            self.metadata["task_id"]
        )

    def validate(self, metadata):

        validate_evaluation_provenance(
            metadata,
            self.task,
            REVIEWED_GRADING_IMAGE
        )

    def test_01_valid_dual_environment(self):

        self.validate(self.metadata)

    def test_02_modified_metadata_rejection(self):

        invalid_fields = {
            "image_id": "sha256:invalid",
            "execution_image_id": "sha256:invalid",
            "grading_image_id": "sha256:invalid",
            "profile_id": "invalid",
            "protocol_id": "invalid",
            "command_budget": 999,
            "calibration_eligible": True,
            "evaluation_mode": "unauthorized_mode"
        }

        for field, value in invalid_fields.items():

            with self.subTest(field=field):

                changed = deepcopy(self.metadata)

                changed[field] = value

                with self.assertRaises(ValueError):

                    self.validate(changed)

    def test_03_modified_profile_rejection(self):

        changed = deepcopy(self.metadata)

        changed["evaluation_profile"][
            "real_agent_execution_enabled"
        ] = True

        with self.assertRaises(ValueError):

            self.validate(changed)

    def test_04_legacy_mode_bypass_rejection(self):

        changed = deepcopy(self.metadata)

        changed["evaluation_mode"] = "controlled_mock"

        with self.assertRaises(ValueError):

            self.validate(changed)

    def test_05_unapproved_grading_image(self):

        with self.assertRaises(ValueError):

            validate_evaluation_provenance(
                self.metadata,
                self.task,
                "sha256:unapproved"
            )

    def test_06_unexpected_agent_rejection(self):

        changed = deepcopy(self.metadata)

        changed["agent_result"]["agent_name"] = (
            "UnauthorizedAgent"
        )

        with self.assertRaises(ValueError):

            self.validate(changed)


if __name__ == "__main__":

    print("=" * 60)
    print("AGENT IQ - DUAL ENVIRONMENT PROVENANCE TEST")
    print("=" * 60)

    unittest.main(verbosity=2)