
import json
import uuid
import hashlib
import time

from pathlib import Path
from datetime import datetime, timezone

from engine.evaluation_runner import (
    EvaluationRunner,
    SUPPORTED_TASK
)

from engine.grading_runner import GradingRunner

from engine.correctness_scorer import CorrectnessScorer

from engine.grading_finalizer import (
    GradingFinalizer,
    EVALUATIONS_DIR,
    DEFAULT_RUN_ID
)

from sandbox.sandbox_manager import SandboxManager


PROJECT_ROOT = Path(__file__).resolve().parent.parent

VALIDATION_DIR = (
    PROJECT_ROOT
    / "results"
    / "grading_validation"
)


def require(condition, message):

    if not condition:
        raise RuntimeError(message)


def verify_cleanup(config):

    with SandboxManager(config) as manager:

        remaining = manager.client.containers.list(
            all=True,
            filters={
                "label": [
                    "project=agentiq",
                    "purpose=evaluation-session"
                ]
            }
        )

        require(
            len(remaining) == 0,
            "Evaluation containers remain"
        )

        print(
            "Remaining evaluation containers:",
            len(remaining)
        )


def main():

    started_at = time.monotonic()

    print("=" * 60)
    print("AGENT IQ - FINAL GRADING ENGINE VALIDATION")
    print("=" * 60)

    evaluation_runner = EvaluationRunner()

    grading_runner = GradingRunner()

    scorer = CorrectnessScorer()

    finalizer = GradingFinalizer()

    passed_tests = []

    def passed(number):

        passed_tests.append(number)

        print(f"TEST {number}: PASSED")

    # TEST 1: Verify initial cleanup.

    print("\n--- Test 1: Initial Cleanup ---")

    verify_cleanup(
        grading_runner.workspace_manager.config
    )

    passed(1)

    # TEST 2: Generate a fresh agent evaluation.

    print("\n--- Test 2: Fresh Agent Evaluation ---")

    evaluation = evaluation_runner.run(
        task_id=SUPPORTED_TASK,
        max_commands=20
    )

    run_id = evaluation["run_id"]

    require(
        evaluation["status"] == "completed"
        and evaluation["cleanup_success"]
        and evaluation["patch_available"],
        "Fresh agent evaluation failed"
    )

    require(
        run_id != DEFAULT_RUN_ID,
        "Previous evaluation was reused"
    )

    print("New evaluation ID:", run_id)

    passed(2)

    # TEST 3: Execute baseline grading.

    print("\n--- Test 3: Baseline Grading ---")

    baseline = grading_runner.run(
        task_id=SUPPORTED_TASK,
        run_id=run_id,
        mode="baseline"
    )

    require(
        baseline["baseline_validation"] == "passed",
        "Baseline validation failed"
    )

    require(
        baseline["fail_to_pass"]["failed"] == 2
        and baseline["pass_to_pass"]["passed"] == 13,
        "Unexpected baseline behavior"
    )

    passed(3)

    # TEST 4: Execute reference grading.

    print("\n--- Test 4: Reference Grading ---")

    reference = grading_runner.run(
        task_id=SUPPORTED_TASK,
        run_id=run_id,
        mode="reference"
    )

    require(
        reference["reference_validation"] == "passed",
        "Reference validation failed"
    )

    require(
        reference["fail_to_pass"]["passed"] == 2
        and reference["pass_to_pass"]["passed"] == 13,
        "Reference solution did not pass all tests"
    )

    passed(4)

    # TEST 5: Execute agent grading.

    print("\n--- Test 5: Agent Grading ---")

    agent = grading_runner.run(
        task_id=SUPPORTED_TASK,
        run_id=run_id,
        mode="agent"
    )

    require(
        agent["agent_validation"] == "completed",
        "Agent grading was inconclusive"
    )

    require(
        agent["fail_to_pass"]["failed"] == 2
        and agent["pass_to_pass"]["passed"] == 13,
        "Unexpected Mock Agent test results"
    )

    passed(5)

    # TEST 6: Verify independent grading environments.

    print("\n--- Test 6: Grading Environment Consistency ---")

    reports = [baseline, reference, agent]

    container_ids = {
        report["environment"]["container_id"]
        for report in reports
    }

    require(
        len(container_ids) == 3,
        "Grading containers were reused"
    )

    source_trees = {
        report["environment"]["reviewed_source_tree"]
        for report in reports
    }

    require(
        len(source_trees) == 1,
        "Grading source trees differ"
    )

    test_hashes = {
        report["patch_preparation"]["test_sha256"]
        for report in reports
    }

    require(
        len(test_hashes) == 1,
        "Benchmark test files differ"
    )

    print("Independent grading containers: 3")
    print("Identical source trees: VERIFIED")
    print("Identical benchmark tests: VERIFIED")

    passed(6)

    # TEST 7: Calculate correctness metrics.

    print("\n--- Test 7: Correctness Scoring ---")

    score = scorer.score(
        baseline,
        reference,
        agent
    )

    require(
        score["status"] == "graded"
        and score["resolved"] is False
        and score["binary_correctness"] == 0,
        "Incorrect Mock Agent score"
    )

    metrics = score["metrics"]

    require(
        metrics["bug_fix_success_rate"] == 0.0
        and metrics["regression_preservation_rate"] == 1.0
        and metrics["overall_test_pass_rate"] == 0.866667
        and metrics["improvement_over_baseline"] == 0.0,
        "Incorrect numerical metrics"
    )

    print(json.dumps(score, indent=4))

    passed(7)

    # TEST 8: Finalize the grading result.

    print("\n--- Test 8: Grading Finalization ---")

    final_result = finalizer.finalize(
        run_id,
        baseline["experiment_id"],
        reference["experiment_id"],
        agent["experiment_id"]
    )

    require(
        final_result["score"] == score,
        "Finalized score mismatch"
    )

    run_dir = EVALUATIONS_DIR / run_id

    metadata = finalizer.read_json(
        run_dir / "evaluation.json"
    )

    saved_result = finalizer.read_json(
        run_dir / "grading_result.json"
    )

    require(
        metadata["grading_status"] == "graded"
        and metadata["resolved"] is False
        and metadata["binary_correctness"] == 0,
        "Evaluation metadata was not updated"
    )

    require(
        saved_result == final_result,
        "Saved grading result mismatch"
    )

    print("Final grading result saved.")

    passed(8)

    # TEST 9: Verify reproducibility.

    print("\n--- Test 9: Grading Reproducibility ---")

    previous_dir = (
        EVALUATIONS_DIR / DEFAULT_RUN_ID
    )

    previous = finalizer.read_json(
        previous_dir / "grading_result.json"
    )

    previous_patch = (
        previous_dir / "solution.patch"
    ).read_bytes()

    current_patch = (
        run_dir / "solution.patch"
    ).read_bytes()

    require(
        previous_patch == current_patch,
        "Mock Agent patches differ"
    )

    require(
        hashlib.sha256(current_patch).hexdigest()
        == metadata["patch_sha256"],
        "Current patch integrity failure"
    )

    require(
        previous["score"]["metrics"]
        == score["metrics"],
        "Correctness metrics are not reproducible"
    )

    require(
        previous["score"]["binary_correctness"]
        == score["binary_correctness"],
        "Binary correctness differs"
    )

    print("Agent patch reproducibility: VERIFIED")
    print("Correctness metric reproducibility: VERIFIED")

    passed(9)

    # TEST 10: Verify repeated finalization.

    print("\n--- Test 10: Repeated Finalization ---")

    repeated = finalizer.finalize(
        run_id,
        baseline["experiment_id"],
        reference["experiment_id"],
        agent["experiment_id"]
    )

    require(
        repeated == final_result,
        "Repeated finalization changed the result"
    )

    print("Repeated finalization is consistent.")

    passed(10)

    # TEST 11: Verify capability score separation.

    print("\n--- Test 11: Capability Score Separation ---")

    require(
        score["capability_scores"] is None
        and metadata["capability_scores"] is None,
        "Capability scores were assigned prematurely"
    )

    print("Task correctness available.")
    print("IRT capability estimation pending.")

    passed(11)

    # TEST 12: Final container cleanup.

    print("\n--- Test 12: Final Cleanup ---")

    verify_cleanup(
        grading_runner.workspace_manager.config
    )

    passed(12)

    # Generate the final validation report.

    validation_id = uuid.uuid4().hex

    report = {
        "schema_version": 1,

        "validation_id": validation_id,

        "validated_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "phase": 5,

        "status": "passed",

        "task_id": SUPPORTED_TASK,

        "agent_name": "MockAgent",

        "evaluation_id": run_id,

        "previous_evaluation_id": DEFAULT_RUN_ID,

        "total_tests": 12,

        "passed_tests": len(passed_tests),

        "failed_tests": 0,

        "passed_test_numbers": passed_tests,

        "experiments": {
            "baseline": baseline["experiment_id"],
            "reference": reference["experiment_id"],
            "agent": agent["experiment_id"]
        },

        "benchmark_results": {
            "baseline_passed": 13,
            "reference_passed": 15,
            "agent_passed": score["total_passed"],
            "total_required": score["total_tests"]
        },

        "correctness_metrics": metrics,

        "resolved": score["resolved"],

        "binary_correctness":
            score["binary_correctness"],

        "patch_reproducibility": "passed",

        "grading_reproducibility": "passed",

        "container_cleanup": "passed",

        "capability_estimation": "pending",

        "duration_seconds": round(
            time.monotonic() - started_at,
            4
        ),

        "limitations": [
            "Only one benchmark task validated",
            "Only trusted MockAgent evaluated",
            "NumPy compatibility warning remains",
            "External agent integration pending",
            "Solution leakage prevention pending",
            "IRT calibration pending",
            "Adaptive task selection pending"
        ]
    }

    report_dir = VALIDATION_DIR / validation_id

    report_dir.mkdir(
        parents=True,
        exist_ok=False
    )

    report_file = (
        report_dir
        / "grading_validation_report.json"
    )

    finalizer.atomic_write_json(
        report_file,
        report
    )

    require(
        finalizer.read_json(report_file) == report,
        "Validation report storage failed"
    )

    print("\n" + "=" * 60)
    print("FINAL GRADING ENGINE VALIDATION SUMMARY")
    print("=" * 60)

    print(json.dumps(report, indent=4))

    print("\nValidation report saved to:")
    print(report_file)

    print("\nFINAL RESULT: ALL GRADING ENGINE TESTS PASSED")

    print("Controlled automated grading engine is ready.")

    print("=" * 60)


if __name__ == "__main__":
    main()
