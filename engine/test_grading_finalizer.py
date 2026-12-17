
import json
import shutil
import tempfile

from pathlib import Path

from engine.grading_finalizer import (
    GradingFinalizer,
    EVALUATIONS_DIR,
    GRADING_DIR,
    DEFAULT_RUN_ID,
    DEFAULT_BASELINE_ID,
    DEFAULT_REFERENCE_ID,
    DEFAULT_AGENT_ID
)


def require(condition, message):

    if not condition:

        raise RuntimeError(message)


def main():

    print("=" * 60)

    print("AGENT IQ - GRADING FINALIZER TEST")

    print("=" * 60)

    with tempfile.TemporaryDirectory() as directory:

        root = Path(directory)

        evaluations = root / "evaluations"

        grading = root / "grading"

        run_id = DEFAULT_RUN_ID

        # TEST 1: Prepare temporary evaluation data.

        print("\n--- Test 1: Test Data Preparation ---")

        shutil.copytree(
            EVALUATIONS_DIR / run_id,
            evaluations / run_id
        )

        shutil.copytree(
            GRADING_DIR / run_id,
            grading / run_id
        )

        run_dir = evaluations / run_id

        metadata_file = run_dir / "evaluation.json"

        result_file = run_dir / "grading_result.json"

        finalizer = GradingFinalizer(
            evaluations_dir=evaluations,
            grading_dir=grading
        )

        print("TEST 1: PASSED")

        # TEST 2: Finalize the grading result.

        print("\n--- Test 2: Grading Finalization ---")

        result = finalizer.finalize(
            run_id,
            DEFAULT_BASELINE_ID,
            DEFAULT_REFERENCE_ID,
            DEFAULT_AGENT_ID
        )

        require(
            result["score"]["status"] == "graded",
            "Grading finalization failed"
        )

        print("TEST 2: PASSED")

        # TEST 3: Verify final result storage.

        print("\n--- Test 3: Result Storage ---")

        require(
            result_file.is_file(),
            "Grading result file missing"
        )

        saved = finalizer.read_json(result_file)

        require(
            saved == result,
            "Saved result mismatch"
        )

        print("TEST 3: PASSED")

        # TEST 4: Verify evaluation metadata.

        print("\n--- Test 4: Evaluation Metadata ---")

        metadata = finalizer.read_json(metadata_file)

        require(
            metadata["grading_status"] == "graded"
            and metadata["resolved"] is False
            and metadata["binary_correctness"] == 0,
            "Incorrect evaluation metadata"
        )

        require(
            metadata["artifacts"]["grading_result"]
            == "grading_result.json",
            "Grading result link missing"
        )

        print("TEST 4: PASSED")

        # TEST 5: Verify numerical correctness.

        print("\n--- Test 5: Correctness Metrics ---")

        metrics = result["score"]["metrics"]

        require(
            metrics["bug_fix_success_rate"] == 0.0
            and metrics["regression_preservation_rate"] == 1.0
            and metrics["overall_test_pass_rate"] == 0.866667
            and metrics["improvement_over_baseline"] == 0.0,
            "Incorrect saved metrics"
        )

        print("TEST 5: PASSED")

        # TEST 6: Verify repeated finalization.

        print("\n--- Test 6: Repeated Finalization ---")

        repeated = finalizer.finalize(
            run_id,
            DEFAULT_BASELINE_ID,
            DEFAULT_REFERENCE_ID,
            DEFAULT_AGENT_ID
        )

        require(
            repeated == result,
            "Repeated finalization changed the result"
        )

        print("TEST 6: PASSED")

        # TEST 7: Reject invalid identifiers.

        print("\n--- Test 7: Invalid Identifier ---")

        try:

            finalizer.finalize(
                "../invalid",
                DEFAULT_BASELINE_ID,
                DEFAULT_REFERENCE_ID,
                DEFAULT_AGENT_ID
            )

        except ValueError:

            print("Invalid identifier rejected.")

        else:

            raise RuntimeError(
                "Invalid identifier accepted"
            )

        print("TEST 7: PASSED")

        # TEST 8: Detect a modified agent patch.

        print("\n--- Test 8: Patch Integrity ---")

        patch_file = run_dir / "solution.patch"

        original_patch = patch_file.read_bytes()

        patch_file.write_bytes(
            original_patch + b"\nmodified"
        )

        try:

            finalizer.finalize(
                run_id,
                DEFAULT_BASELINE_ID,
                DEFAULT_REFERENCE_ID,
                DEFAULT_AGENT_ID
            )

        except ValueError as error:

            require(
                "integrity" in str(error),
                "Unexpected validation error"
            )

            print("Modified patch rejected.")

        else:

            raise RuntimeError(
                "Modified patch was accepted"
            )

        finally:

            patch_file.write_bytes(original_patch)

        print("TEST 8: PASSED")

        # TEST 9: Verify capability scores remain pending.

        print("\n--- Test 9: Capability Score Separation ---")

        require(
            metadata["capability_scores"] is None
            and result["score"]["capability_scores"] is None,
            "Unexpected capability score"
        )

        print("TEST 9: PASSED")

        # TEST 10: Verify temporary file cleanup.

        print("\n--- Test 10: Temporary File Cleanup ---")

        require(
            not list(run_dir.glob(".*.tmp")),
            "Temporary files remain"
        )

        print("TEST 10: PASSED")

    print("\n" + "=" * 60)

    print("FINAL RESULT: ALL FINALIZER TESTS PASSED")

    print("Grading result storage is ready.")

    print("=" * 60)


if __name__ == "__main__":
    main()
