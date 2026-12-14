
import json
import uuid
import base64
import hashlib

from pathlib import Path
from datetime import datetime, timezone

from engine.evaluation_runner import (
    EvaluationRunner,
    SUPPORTED_TASK,
    REVIEWED_IMAGE
)

from engine.evaluation_recorder import EvaluationRecorder

from sandbox.sandbox_config import SandboxConfig
from sandbox.sandbox_manager import SandboxManager
from sandbox.session_manager import SandboxSession
from sandbox.workspace_manager import WorkspaceManager


PROJECT_ROOT = Path(__file__).resolve().parent.parent

VALIDATION_DIR = (
    PROJECT_ROOT / "results" / "harness_validation"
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

        print("Remaining evaluation containers:", len(remaining))


def verify_record(summary):

    run_dir = Path(summary["run_directory"])

    metadata = json.loads(
        (run_dir / "evaluation.json")
        .read_text(encoding="utf-8")
    )

    actions = json.loads(
        (run_dir / "actions.json")
        .read_text(encoding="utf-8")
    )

    patch = (
        run_dir / "solution.patch"
    ).read_bytes()

    require(
        metadata["run_id"] == summary["run_id"]
        and metadata["task_id"] == SUPPORTED_TASK
        and metadata["image_id"] == REVIEWED_IMAGE,
        "Evaluation metadata mismatch"
    )

    require(
        summary["status"] == "completed"
        and summary["cleanup_success"]
        and summary["commands_executed"] == 3,
        "Evaluation execution mismatch"
    )

    require(
        len(actions) == 3
        and metadata["actions_recorded"] == 3,
        "Unexpected action count"
    )

    require(
        [action["action_number"] for action in actions]
        == [1, 2, 3],
        "Invalid action sequence"
    )

    require(
        all(
            action["exit_code"] == 0
            for action in actions
        ),
        "Unexpected failed agent command"
    )

    require(
        hashlib.sha256(patch).hexdigest()
        == metadata["patch_sha256"]
        == summary["patch_sha256"],
        "Patch integrity mismatch"
    )

    require(
        len(patch) == metadata["patch_size_bytes"]
        == summary["patch_size_bytes"],
        "Patch size mismatch"
    )

    require(
        b"+# Agent IQ mock agent test" in patch,
        "Expected mock modification missing"
    )

    require(
        metadata["grading_status"] == "pending"
        and metadata["resolved"] is None
        and metadata["capability_scores"] is None,
        "Unexpected grading information"
    )

    return patch


def expect_error(function, error_type, message):

    try:

        function()

    except error_type as error:

        require(
            message in str(error),
            f"Unexpected error: {error}"
        )

        print("Expected rejection:", error)

    else:

        raise RuntimeError(
            "Invalid evaluation request was accepted"
        )


def main():

    print("=" * 60)
    print("AGENT IQ - FINAL HARNESS VALIDATION")
    print("=" * 60)

    config = SandboxConfig(
        cpu_limit=2,
        memory_limit_mb=4096,
        process_limit=256,
        timeout_seconds=120,
        session_timeout_seconds=600,
        max_output_bytes=1024 * 1024
    )

    validation_id = uuid.uuid4().hex

    validation_root = VALIDATION_DIR / validation_id

    runner = EvaluationRunner(config)

    # Store validation runs separately from normal runs.

    runner.recorder = EvaluationRecorder(
        validation_root / "evaluations"
    )

    passed_tests = []

    def passed(number):

        passed_tests.append(number)

        print(f"TEST {number}: PASSED")

    # TEST 1: Initial environment cleanup.

    print("\n--- Test 1: Initial Cleanup ---")

    verify_cleanup(config)

    passed(1)

    # TEST 2: Independent evaluations.

    print("\n--- Test 2: Independent Evaluations ---")

    first = runner.run(
        task_id=SUPPORTED_TASK,
        max_commands=20
    )

    verify_cleanup(config)

    second = runner.run(
        task_id=SUPPORTED_TASK,
        max_commands=20
    )

    verify_cleanup(config)

    require(
        first["run_id"] != second["run_id"],
        "Evaluation IDs are not unique"
    )

    require(
        first["status"] == "completed"
        and second["status"] == "completed",
        "Independent evaluation failed"
    )

    print("First run:", first["run_id"])
    print("Second run:", second["run_id"])

    passed(2)

    # TEST 3: Artifact integrity.

    print("\n--- Test 3: Artifact Integrity ---")

    first_patch = verify_record(first)

    second_patch = verify_record(second)

    print("Both evaluation records are valid.")

    passed(3)

    # TEST 4: Patch reproducibility.

    print("\n--- Test 4: Patch Reproducibility ---")

    require(
        first_patch == second_patch,
        "Identical mock workflows produced different patches"
    )

    require(
        first["patch_sha256"] == second["patch_sha256"],
        "Patch hashes differ"
    )

    print("Patch size:", len(first_patch), "bytes")

    print("Patch SHA-256:", first["patch_sha256"])

    print("Patch reproducibility: VERIFIED")

    passed(4)

    # TEST 5: Replay the saved patch.

    print("\n--- Test 5: Fresh Workspace Patch Replay ---")

    with SandboxManager(config) as manager:

        with SandboxSession(
            manager,
            REVIEWED_IMAGE
        ) as session:

            runner.verify_source(session)

            workspace = WorkspaceManager(session)

            workspace.prepare()

            runner.verify_workspace(workspace)

            encoded_patch = base64.b64encode(
                first_patch
            ).decode("ascii")

            result = workspace.execute([
                "/bin/bash",
                "-c",
                (
                    'set -euo pipefail; '
                    'printf "%s" "$1" | base64 -d | '
                    'git apply --check -'
                ),
                "patch-check",
                encoded_patch
            ])

            require(
                result["exit_code"] == 0,
                "Saved patch applicability check failed"
            )

            result = workspace.execute([
                "/bin/bash",
                "-c",
                (
                    'set -euo pipefail; '
                    'printf "%s" "$1" | base64 -d | '
                    'git apply -'
                ),
                "patch-apply",
                encoded_patch
            ])

            require(
                result["exit_code"] == 0,
                "Saved patch application failed"
            )

            replayed_patch = runner.recorder.capture_patch(
                workspace
            )

            require(
                replayed_patch == first_patch,
                "Replayed workspace differs from saved solution"
            )

            print("Saved patch successfully replayed.")

        require(
            session.cleanup_success,
            "Patch replay session cleanup failed"
        )

    passed(5)

    # TEST 6: Invalid request handling.

    print("\n--- Test 6: Invalid Request Handling ---")

    expect_error(
        lambda: runner.run(
            task_id="invalid_task",
            max_commands=20
        ),
        ValueError,
        "Only the reviewed Astropy task"
    )

    expect_error(
        lambda: runner.run(
            task_id=SUPPORTED_TASK,
            max_commands=0
        ),
        ValueError,
        "Command budget must be a positive integer"
    )

    verify_cleanup(config)

    passed(6)

    # TEST 7: Command budget failure handling.

    print("\n--- Test 7: Failed Evaluation Cleanup ---")

    output_dir = runner.recorder.output_dir

    before = {
        path.name
        for path in output_dir.iterdir()
    }

    expect_error(
        lambda: runner.run(
            task_id=SUPPORTED_TASK,
            max_commands=2
        ),
        RuntimeError,
        "Agent command budget exceeded"
    )

    after = {
        path.name
        for path in output_dir.iterdir()
    }

    require(
        before == after,
        "Failed evaluation published unexpected artifacts"
    )

    verify_cleanup(config)

    print("Failed evaluation container removed.")

    passed(7)

    # TEST 8: Final cleanup verification.

    print("\n--- Test 8: Final Cleanup ---")

    verify_cleanup(config)

    passed(8)

    # Generate validation report.

    report = {
        "validation_id": validation_id,
        "validated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "phase": 4,
        "task_id": SUPPORTED_TASK,
        "image_id": REVIEWED_IMAGE,
        "evaluation_mode": "controlled_mock",
        "status": "passed",
        "total_tests": 8,
        "passed_tests": len(passed_tests),
        "failed_tests": 0,
        "passed_test_numbers": passed_tests,
        "independent_runs": [
            first["run_id"],
            second["run_id"]
        ],
        "patch_reproducibility": "passed",
        "patch_replay": "passed",
        "patch_size_bytes": len(first_patch),
        "patch_sha256": first["patch_sha256"],
        "first_run_duration_seconds":
            first["total_duration_seconds"],
        "second_run_duration_seconds":
            second["total_duration_seconds"],
        "container_cleanup": "passed",
        "automated_grading": "not_implemented",
        "capability_estimation": "not_implemented",
        "external_agent_approval": False,
        "limitations": [
            "Only one benchmark environment validated",
            "Only trusted MockAgent evaluated",
            "Baseline and reference solution tests pending",
            "Solution leakage prevention pending",
            "Incomplete evaluation recovery pending",
            "Idle session watchdog pending"
        ]
    }

    report_file = (
        validation_root
        / "harness_validation_report.json"
    )

    report_file.write_text(
        json.dumps(
            report,
            indent=4,
            allow_nan=False
        ),
        encoding="utf-8"
    )

    print("\n" + "=" * 60)
    print("FINAL HARNESS VALIDATION SUMMARY")
    print("=" * 60)

    print(json.dumps(report, indent=4))

    print("\nValidation report saved to:")
    print(report_file)

    print("\nFINAL RESULT: ALL HARNESS TESTS PASSED")
    print("Controlled evaluation harness is ready.")
    print("=" * 60)


if __name__ == "__main__":
    main()
