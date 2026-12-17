
import argparse
import json
import hashlib
import os
import re
import time
import uuid

from pathlib import Path
from datetime import datetime, timezone

from engine.correctness_scorer import CorrectnessScorer

from engine.evaluation_profile import (
    REVIEWED_GRADING_IMAGE,
    load_agent_task,
    validate_evaluation_provenance
)


PROJECT_ROOT = Path(__file__).resolve().parent.parent

EVALUATIONS_DIR = PROJECT_ROOT / "results" / "evaluations"

GRADING_DIR = PROJECT_ROOT / "results" / "grading"

DEFAULT_RUN_ID = "4e547e48eebf47bda01694e2322146ab"

DEFAULT_BASELINE_ID = "5853e1cb90bb436899d93ce1fd4ac8ab"

DEFAULT_REFERENCE_ID = "0878fbb8252042748a146f29d7ce08bc"

DEFAULT_AGENT_ID = "ccee77ed93eb478a8f4ce3e45353f0ad"


class GradingFinalizer:

    def __init__(
        self,
        evaluations_dir=EVALUATIONS_DIR,
        grading_dir=GRADING_DIR
    ):

        self.evaluations_dir = Path(evaluations_dir)

        self.grading_dir = Path(grading_dir)

        self.scorer = CorrectnessScorer()


    @staticmethod
    def validate_id(value):

        if (
            not isinstance(value, str)
            or not re.fullmatch(r"[0-9a-f]{32}", value)
        ):

            raise ValueError("Invalid identifier")


    @staticmethod
    def read_json(path):

        return json.loads(
            path.read_text(encoding="utf-8")
        )


    @staticmethod
    def atomic_write_json(path, data):

        temp_file = path.with_name(
            f".{path.name}.{uuid.uuid4().hex}.tmp"
        )

        try:

            with temp_file.open(
                "x",
                encoding="utf-8"
            ) as file:

                json.dump(
                    data,
                    file,
                    indent=4,
                    ensure_ascii=False,
                    allow_nan=False
                )

                file.flush()

                os.fsync(file.fileno())

            for attempt in range(8):

                try:

                    os.replace(temp_file, path)

                    break

                except PermissionError:

                    if attempt == 7:
                        raise

                    time.sleep(
                        min(0.25 * 2 ** attempt, 2)
                    )

        finally:

            if temp_file.exists():

                temp_file.unlink()


    def load_report(self, run_id, experiment_id):

        self.validate_id(run_id)

        self.validate_id(experiment_id)

        path = (
            self.grading_dir
            / run_id
            / experiment_id
            / "grading_report.json"
        )

        report = self.read_json(path)

        if report["run_id"] != run_id:

            raise ValueError("Report run ID mismatch")

        if report["experiment_id"] != experiment_id:

            raise ValueError("Experiment ID mismatch")

        return report


    def finalize(
        self,
        run_id,
        baseline_id,
        reference_id,
        agent_id
    ):

        self.validate_id(run_id)

        run_dir = self.evaluations_dir / run_id

        metadata_file = run_dir / "evaluation.json"

        result_file = run_dir / "grading_result.json"

        metadata = self.read_json(metadata_file)

        if metadata["run_id"] != run_id:

            raise ValueError("Evaluation ID mismatch")

        baseline = self.load_report(
            run_id,
            baseline_id
        )

        reference = self.load_report(
            run_id,
            reference_id
        )

        agent = self.load_report(
            run_id,
            agent_id
        )

        evaluation_mode = metadata.get(
            "evaluation_mode",
            "controlled_mock"
        )

        if evaluation_mode == "controlled_clean_mock":

            task = load_agent_task(
                metadata["task_id"]
            )

            if (
                metadata["expected_base_commit"]
                != task.repository.base_commit
            ):

                raise ValueError(
                    "Evaluation base commit mismatch"
                )

            expected_grading_image = REVIEWED_GRADING_IMAGE

            validate_evaluation_provenance(
                metadata,
                task,
                expected_grading_image
            )

        elif evaluation_mode == "controlled_mock":

            # Preserve the existing legacy evaluation behavior.
            expected_grading_image = metadata["image_id"]

            validate_evaluation_provenance(
                metadata,
                None,
                expected_grading_image
            )

        else:

            raise ValueError(
                "Unsupported evaluation mode"
            )

        for report in (baseline, reference, agent):

            if report["task_id"] != metadata["task_id"]:

                raise ValueError("Task ID mismatch")

            if (
                report["environment"]["image_id"]
                != expected_grading_image
            ):
                raise ValueError("Grading image ID mismatch")

            if (
                report["environment"]["expected_base_commit"]
                != metadata["expected_base_commit"]
            ):

                raise ValueError("Base commit mismatch")

        # Verify the original agent patch.

        patch = (run_dir / "solution.patch").read_bytes()

        patch_hash = hashlib.sha256(patch).hexdigest()

        if (
            patch_hash != metadata["patch_sha256"]
            or len(patch) != metadata["patch_size_bytes"]
        ):

            raise ValueError("Agent patch integrity failure")

        if (
            agent["input_hashes"]["agent_patch_sha256"]
            != patch_hash
        ):

            raise ValueError("Grading patch mismatch")

        # Calculate correctness using all three reports.

        score = self.scorer.score(
            baseline,
            reference,
            agent
        )

        if score["status"] != "graded":

            raise RuntimeError(
                "Cannot finalize inconclusive grading"
            )

        # Prevent conflicting finalization.

        if result_file.exists():

            existing = self.read_json(result_file)

            if existing["score"] != score:

                raise ValueError(
                    "Conflicting grading result already exists"
                )

            final_result = existing

        else:

            if metadata["grading_status"] != "pending":

                raise ValueError(
                    "Unexpected evaluation grading status"
                )

            final_result = {

                "schema_version": 1,

                "run_id": run_id,

                "task_id": metadata["task_id"],

                "agent_name": metadata[
                    "agent_result"
                ]["agent_name"],

                "finalized_at": datetime.now(
                    timezone.utc
                ).isoformat(),

                "agent_patch_sha256": patch_hash,

                "score": score
            }

        if metadata["grading_status"] not in (
            "pending",
            "graded"
        ):

            raise ValueError(
                "Unexpected evaluation grading status"
            )

        # Save the final grading result first.
        # If interrupted before metadata is updated,
        # the same finalization can safely be retried.

        if not result_file.exists():

            self.atomic_write_json(
                result_file,
                final_result
            )

        # Link grading information to evaluation metadata.

        metadata["grading_status"] = "graded"

        metadata["resolved"] = score["resolved"]

        metadata["binary_correctness"] = (
            score["binary_correctness"]
        )

        metadata["correctness_metrics"] = (
            score["metrics"]
        )

        metadata["graded_at"] = (
            final_result["finalized_at"]
        )

        metadata["capability_scores"] = None

        metadata.setdefault("artifacts", {})[
            "grading_result"
        ] = "grading_result.json"

        self.atomic_write_json(
            metadata_file,
            metadata
        )

        # Verify the persisted result.

        saved_result = self.read_json(result_file)

        saved_metadata = self.read_json(metadata_file)

        if saved_result != final_result:

            raise RuntimeError(
                "Saved grading result mismatch"
            )

        if (
            saved_metadata["grading_status"] != "graded"
            or saved_metadata["resolved"] != score["resolved"]
            or saved_metadata["binary_correctness"]
            != score["binary_correctness"]
        ):

            raise RuntimeError(
                "Evaluation metadata verification failed"
            )

        return final_result


def main():

    parser = argparse.ArgumentParser(
        description="Agent IQ Grading Finalizer"
    )

    parser.add_argument(
        "--run-id",
        default=DEFAULT_RUN_ID
    )

    parser.add_argument(
        "--baseline-id",
        default=DEFAULT_BASELINE_ID
    )

    parser.add_argument(
        "--reference-id",
        default=DEFAULT_REFERENCE_ID
    )

    parser.add_argument(
        "--agent-id",
        default=DEFAULT_AGENT_ID
    )

    args = parser.parse_args()

    print("=" * 60)

    print("AGENT IQ - GRADING FINALIZER")

    print("=" * 60)

    finalizer = GradingFinalizer()

    result = finalizer.finalize(
        args.run_id,
        args.baseline_id,
        args.reference_id,
        args.agent_id
    )

    print(json.dumps(result, indent=4))

    print("\nFinal grading result saved to:")

    print(
        EVALUATIONS_DIR
        / args.run_id
        / "grading_result.json"
    )

    print("\nFINAL RESULT: GRADING FINALIZATION PASSED")

    print("Evaluation metadata successfully updated.")

    print("=" * 60)


if __name__ == "__main__":
    main()
