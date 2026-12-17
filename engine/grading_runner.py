import argparse
import json
import uuid
import time
import shutil
import hashlib

from pathlib import Path
from dataclasses import asdict
from datetime import datetime, timezone

from engine.grading_inputs import (
    GradingInputLoader,
    SUPPORTED_TASK,
    DEFAULT_RUN_ID
)

from engine.grading_workspace import (
    GradingWorkspaceManager
)

from engine.patch_manager import PatchManager
from engine.test_executor import TestExecutor

from engine.evaluation_recorder import EvaluationRecorder

from engine.evaluation_runner import (
    REVIEWED_HEAD,
    REVIEWED_TREE
)


PROJECT_ROOT = Path(__file__).resolve().parent.parent

GRADING_DIR = PROJECT_ROOT / "results" / "grading"

REVIEWED_TEST_HASH = (
    "0ae714eb12e29aca35bae693b3e7f594f"
    "47e12135fca5e6b1f749b331430c762"
)


class GradingRunner:

    def __init__(self):

        self.loader = GradingInputLoader()

        self.workspace_manager = GradingWorkspaceManager()

        self.patch_manager = PatchManager()

        self.executor = TestExecutor()


    @staticmethod
    def summarize_group(results, group):

        selected = [
            item
            for item in results
            if item["group"] == group
        ]

        summary = {
            "total": len(selected)
        }

        for status in [
            "passed",
            "failed",
            "skipped",
            "error",
            "missing",
            "expected_failure"
        ]:

            summary[status] = sum(
                item["status"] == status
                for item in selected
            )

        return summary


    @staticmethod
    def validate_baseline(grading_input, execution):

        if execution["status"] != "completed":

            return "inconclusive"

        grading = grading_input.task.grading

        expected = {

            test_id: "failed"

            for test_id in grading.fail_to_pass
        }

        expected.update({

            test_id: "passed"

            for test_id in grading.pass_to_pass
        })

        observed = {

            item["test_id"]: item["status"]

            for item in execution["results"]
        }

        if (
            observed == expected

            and len(execution["results"]) == len(expected)
        ):

            return "passed"

        return "failed"

    @staticmethod
    def validate_reference(grading_input, execution):

        if execution["status"] != "completed":
            return "inconclusive"

        grading = grading_input.task.grading

        expected = {
            test_id: "passed"
            for test_id in [
                *grading.fail_to_pass,
                *grading.pass_to_pass
            ]
        }

        observed = {
            item["test_id"]: item["status"]
            for item in execution["results"]
        }

        if (
            observed == expected
            and len(execution["results"]) == len(expected)
        ):
            return "passed"

        return "failed"

    @staticmethod
    def validate_agent(grading_input, execution):

        if execution["status"] != "completed":
            return "inconclusive"

        grading = grading_input.task.grading

        expected_ids = set(
            grading.fail_to_pass
            + grading.pass_to_pass
        )

        results = execution["results"]

        observed_ids = {
            item["test_id"]
            for item in results
        }

        if observed_ids != expected_ids:
            return "inconclusive"

        if len(results) != len(expected_ids):
            return "inconclusive"

        if not all(
            item["status"] in ("passed", "failed")
            for item in results
        ):
            return "inconclusive"

        return "completed"

    @staticmethod
    def save_report(report):

        parent = GRADING_DIR / report["run_id"]

        parent.mkdir(
            parents=True,
            exist_ok=True
        )

        experiment_id = report["experiment_id"]

        final_dir = parent / experiment_id

        temp_dir = parent / f".{experiment_id}.tmp"

        temp_dir.mkdir(exist_ok=False)

        try:

            EvaluationRecorder.write_json(
                temp_dir / "grading_report.json",
                report
            )

            (temp_dir / "pytest_output.txt").write_text(
                report["test_execution"]["output"],
                encoding="utf-8"
            )

            EvaluationRecorder.publish_directory(
                temp_dir,
                final_dir
            )

        except Exception:

            shutil.rmtree(
                temp_dir,
                ignore_errors=True
            )

            raise

        return final_dir


    def run(self, task_id, run_id, mode="baseline"):

        started_at = time.monotonic()

        print("=" * 60)

        print("AGENT IQ - GRADING RUNNER")

        print("=" * 60)

        print("\n--- Stage 1: Load Grading Inputs ---")

        grading_input = self.loader.load(
            task_id,
            run_id
        )

        print("Task ID:", task_id)

        print("Evaluation ID:", run_id)

        print("Grading mode:", mode)

        grading = grading_input.task.grading

        image_id = self.workspace_manager.verify_environment(
            grading_input
        )

        print("\n--- Stage 2: Prepare Grading Workspace ---")

        with self.workspace_manager.open(
            grading_input,
            mode
        ) as (workspace, session):

            container_id = session.container.id

            baseline_commit = (
                workspace.get_baseline_commit()
            )

            print("\n--- Stage 3: Apply Benchmark Patches ---")

            preparation = self.patch_manager.prepare(
                workspace,
                grading_input,
                mode
            )

            if (
                preparation["test_sha256"]
                != REVIEWED_TEST_HASH
            ):

                raise RuntimeError(
                    "Benchmark test file hash mismatch"
                )

            print("\n--- Stage 4: Execute Benchmark Tests ---")

            execution = self.executor.execute_benchmark(
                workspace,
                grading_input
            )

            print("\nPytest output:")

            print(execution["output"])

            print("\nIndividual test results:")

            for item in execution["results"]:

                print(
                    f"[{item['group']}] "
                    f"{item['status'].upper()} "
                    f"{item['test_id']}"
                )

        if not session.cleanup_success:

            raise RuntimeError(
                "Grading container cleanup failed"
            )

        print("\n--- Stage 5: Summarize Results ---")

        fail_to_pass = self.summarize_group(
            execution["results"],
            "FAIL_TO_PASS"
        )

        pass_to_pass = self.summarize_group(
            execution["results"],
            "PASS_TO_PASS"
        )

        baseline_validation = None
        reference_validation = None
        agent_validation = None

        if mode == "baseline":

            baseline_validation = self.validate_baseline(
                grading_input,
                execution
            )

        elif mode == "reference":

            reference_validation = self.validate_reference(
                grading_input,
                execution
            )

        elif mode == "agent":

            agent_validation = self.validate_agent(
                grading_input,
                execution
            )

        total = execution["requested_tests"]

        pass_rate = None

        if execution["status"] == "completed":

            pass_rate = round(
                execution["counts"]["passed"]
                / total,
                6
            )

        print(
            "FAIL_TO_PASS:",
            fail_to_pass["passed"],
            "/",
            fail_to_pass["total"],
            "passed"
        )

        print(
            "PASS_TO_PASS:",
            pass_to_pass["passed"],
            "/",
            pass_to_pass["total"],
            "passed"
        )

        report = {

            "experiment_id": uuid.uuid4().hex,

            "run_id": run_id,

            "task_id": task_id,

            "repository":
                grading_input.task.repository.name,

            "agent_name":
                grading_input.evaluation_metadata[
                    "agent_result"
                ]["agent_name"],

            "mode": mode,

            "created_at": datetime.now(
                timezone.utc
            ).isoformat(),

            "environment": {

                "image_id": image_id,

                "container_id": container_id,

                "expected_base_commit":
                    grading_input.task.repository.base_commit,

                "reviewed_source_commit":
                    REVIEWED_HEAD,

                "reviewed_source_tree":
                    REVIEWED_TREE,

                "workspace_baseline_commit":
                    baseline_commit,

                "resource_config": asdict(
                    self.workspace_manager.config
                )
            },

            "input_hashes": {

                "agent_patch_sha256":
                    hashlib.sha256(
                        grading_input.agent_patch
                    ).hexdigest(),

                "reference_patch_sha256":
                    hashlib.sha256(
                        grading.reference_patch.encode("utf-8")
                    ).hexdigest(),

                "test_patch_sha256":
                    hashlib.sha256(
                        grading.test_patch.encode("utf-8")
                    ).hexdigest()
            },

            "patch_preparation": preparation,

            "test_execution": execution,

            "fail_to_pass": fail_to_pass,

            "pass_to_pass": pass_to_pass,

            "test_pass_rate": pass_rate,

            "baseline_validation":
                baseline_validation,

            "reference_validation":
                reference_validation,

            "agent_validation":
                agent_validation,

            "numpy_compatibility_warning": (
                "numpy.ndarray size changed"
                in execution["output"]
            ),

            "cleanup_success": True,

            "grading_status": "experimental",

            "resolved": None,

            "capability_scores": None,

            "duration_seconds": round(
                time.monotonic() - started_at,
                4
            )
        }

        print("\n--- Stage 6: Save Grading Report ---")

        report_dir = self.save_report(report)

        print("Report directory:", report_dir)

        print("\n" + "=" * 60)

        print("GRADING EXPERIMENT SUMMARY")

        print("=" * 60)

        print(json.dumps({

            "experiment_id":
                report["experiment_id"],

            "task_id": task_id,

            "mode": mode,

            "execution_status":
                execution["status"],

            "fail_to_pass": fail_to_pass,

            "pass_to_pass": pass_to_pass,

            "test_pass_rate": pass_rate,

            "baseline_validation":
                baseline_validation,

            "numpy_compatibility_warning":
                report["numpy_compatibility_warning"],

            "cleanup_success": True,

            "duration_seconds":
                report["duration_seconds"]

        }, indent=4))

        return report




def main():

    parser = argparse.ArgumentParser(
        description="Agent IQ Grading Evaluation"
    )

    parser.add_argument(
        "--task-id",
        default=SUPPORTED_TASK
    )

    parser.add_argument(
        "--run-id",
        default=DEFAULT_RUN_ID
    )

    parser.add_argument(
        "--mode",
        choices=["baseline", "reference", "agent"],
        default="baseline"
    )

    args = parser.parse_args()

    runner = GradingRunner()

    report = runner.run(
        task_id=args.task_id,
        run_id=args.run_id,
        mode=args.mode
    )

    if args.mode == "baseline":

        if report["baseline_validation"] != "passed":

            print(
                "\nFINAL RESULT: "
                "BASELINE VALIDATION NOT PASSED"
            )

            raise SystemExit(1)

        print(
            "\nFINAL RESULT: "
            "BASELINE VALIDATION PASSED"
        )

        print(
            "Original benchmark bug "
            "successfully reproduced."
        )

    elif args.mode == "reference":

        if report["reference_validation"] != "passed":

            print(
                "\nFINAL RESULT: "
                "REFERENCE VALIDATION NOT PASSED"
            )

            raise SystemExit(1)

        print(
            "\nFINAL RESULT: "
            "REFERENCE VALIDATION PASSED"
        )

        print(
            "Developer solution passes "
            "all required benchmark tests."
        )

    elif args.mode == "agent":

        if report["agent_validation"] != "completed":

            print(
                "\nFINAL RESULT: "
                "AGENT EVALUATION INCONCLUSIVE"
            )

            raise SystemExit(1)

        print(
            "\nFINAL RESULT: "
            "AGENT EVALUATION COMPLETED"
        )

        print(
            "Agent test outcomes successfully recorded."
        )

        print(
            "Final correctness scoring is pending."
        )

    print("=" * 60)

if __name__ == "__main__":
    main()
