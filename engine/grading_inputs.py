
import argparse
import json
import hashlib
import re

from pathlib import Path
from dataclasses import dataclass

from benchmarks.task_model import BenchmarkTask


PROJECT_ROOT = Path(__file__).resolve().parent.parent

TASKS_FILE = (
    PROJECT_ROOT / "benchmarks" / "data" / "tasks.json"
)

AGENT_TASKS_FILE = (
    PROJECT_ROOT / "benchmarks" / "data" / "agent_tasks.json"
)

EVALUATIONS_DIR = (
    PROJECT_ROOT / "results" / "evaluations"
)

SUPPORTED_TASK = "astropy__astropy-12907"

DEFAULT_RUN_ID = "4e547e48eebf47bda01694e2322146ab"


def require(condition, message):

    if not condition:
        raise ValueError(message)


def read_json(path):

    if not path.is_file():
        raise FileNotFoundError(
            f"Required file not found: {path}"
        )

    return json.loads(
        path.read_text(encoding="utf-8")
    )


@dataclass(frozen=True)
class GradingInput:

    task: BenchmarkTask

    run_id: str

    agent_patch: bytes

    evaluation_metadata: dict


class GradingInputLoader:

    def load_task(self, task_id):

        records = read_json(TASKS_FILE)

        matches = [
            record
            for record in records
            if record["task_id"] == task_id
        ]

        require(
            len(matches) == 1,
            "Expected exactly one matching benchmark task"
        )

        return BenchmarkTask.model_validate(matches[0])


    def validate_grading_data(self, task):

        grading = task.grading

        require(
            bool(grading.reference_patch.strip()),
            "Reference patch is empty"
        )

        require(
            bool(grading.test_patch.strip()),
            "Benchmark test patch is empty"
        )

        require(
            len(grading.fail_to_pass) > 0,
            "FAIL_TO_PASS tests are missing"
        )

        for name, tests in (
            ("FAIL_TO_PASS", grading.fail_to_pass),
            ("PASS_TO_PASS", grading.pass_to_pass)
        ):

            require(
                all(
                    isinstance(test, str) and test.strip()
                    for test in tests
                ),
                f"Invalid test identifier in {name}"
            )

            require(
                len(tests) == len(set(tests)),
                f"Duplicate tests in {name}"
            )

        overlap = (
            set(grading.fail_to_pass)
            & set(grading.pass_to_pass)
        )

        require(
            not overlap,
            "FAIL_TO_PASS and PASS_TO_PASS overlap"
        )


    def validate_agent_visibility(self, task):

        records = read_json(AGENT_TASKS_FILE)

        matches = [
            record
            for record in records
            if record["task_id"] == task.task_id
        ]

        require(
            len(matches) == 1,
            "Agent-visible task is missing or duplicated"
        )

        require(
            matches[0] == task.agent_view(),
            "Agent-visible data mismatch"
        )

        require(
            set(matches[0]) == {
                "task_id",
                "title",
                "problem_statement",
                "repository"
            },
            "Unexpected agent-visible fields"
        )

        require(
            set(matches[0]["repository"]) == {
                "name",
                "base_commit"
            },
            "Unexpected agent-visible repository fields"
        )


    def load_evaluation(self, run_id, task):

        require(
            isinstance(run_id, str)
            and re.fullmatch(r"[0-9a-f]{32}", run_id),
            "Invalid evaluation ID"
        )

        run_dir = EVALUATIONS_DIR / run_id

        metadata = read_json(
            run_dir / "evaluation.json"
        )

        require(
            metadata["run_id"] == run_id,
            "Evaluation ID mismatch"
        )

        require(
            metadata["task_id"] == task.task_id,
            "Evaluation task mismatch"
        )

        require(
            metadata["repository"]
            == task.repository.name,
            "Repository mismatch"
        )

        require(
            metadata["expected_base_commit"]
            == task.repository.base_commit,
            "Evaluation base commit mismatch"
        )

        require(
            metadata["agent_result"]["task_id"]
            == task.task_id,
            "Agent result task mismatch"
        )

        require(
            metadata["agent_result"]["status"]
            == "completed",
            "Agent execution did not complete"
        )

        require(
            metadata["grading_status"] == "pending",
            "Evaluation is not pending grading"
        )

        patch_file = run_dir / "solution.patch"

        if not patch_file.is_file():

            raise FileNotFoundError(
                "Agent solution patch not found"
            )

        patch = patch_file.read_bytes()

        require(
            len(patch) == metadata["patch_size_bytes"],
            "Agent patch size mismatch"
        )

        require(
            hashlib.sha256(patch).hexdigest()
            == metadata["patch_sha256"],
            "Agent patch SHA-256 mismatch"
        )

        require(
            bool(patch) == metadata["patch_available"],
            "Patch availability mismatch"
        )

        return metadata, patch


    def load(self, task_id, run_id):

        task = self.load_task(task_id)

        self.validate_grading_data(task)

        self.validate_agent_visibility(task)

        metadata, patch = self.load_evaluation(
            run_id,
            task
        )

        return GradingInput(
            task=task,
            run_id=run_id,
            agent_patch=patch,
            evaluation_metadata=metadata
        )


def main():

    parser = argparse.ArgumentParser(
        description="Agent IQ Grading Input Loader"
    )

    parser.add_argument(
        "--task-id",
        default=SUPPORTED_TASK
    )

    parser.add_argument(
        "--run-id",
        default=DEFAULT_RUN_ID
    )

    args = parser.parse_args()

    print("=" * 60)
    print("AGENT IQ - GRADING INPUT VALIDATION")
    print("=" * 60)

    loader = GradingInputLoader()

    # TEST 1: Load private benchmark information.

    print("\n--- Test 1: Benchmark Task Loading ---")

    task = loader.load_task(args.task_id)

    print("Task ID:", task.task_id)
    print("Repository:", task.repository.name)
    print("Base commit:", task.repository.base_commit)
    print("Source:", task.source)

    print("TEST 1: PASSED")

    # TEST 2: Validate grading information.

    print("\n--- Test 2: Private Grading Data ---")

    loader.validate_grading_data(task)

    grading = task.grading

    print(
        "Reference patch bytes:",
        len(grading.reference_patch.encode("utf-8"))
    )

    print(
        "Test patch bytes:",
        len(grading.test_patch.encode("utf-8"))
    )

    print("TEST 2: PASSED")

    # TEST 3: Inspect expected tests.

    print("\n--- Test 3: Benchmark Test Inventory ---")

    print(
        "FAIL_TO_PASS tests:",
        len(grading.fail_to_pass)
    )

    print(
        "PASS_TO_PASS tests:",
        len(grading.pass_to_pass)
    )

    print("\nFAIL_TO_PASS identifiers:")

    for test in grading.fail_to_pass:
        print(" -", test)

    print("\nPASS_TO_PASS sample:")

    for test in grading.pass_to_pass[:10]:
        print(" -", test)

    print("TEST 3: PASSED")

    # TEST 4: Agent-visible data filtering.

    print("\n--- Test 4: Agent Data Filtering ---")

    loader.validate_agent_visibility(task)

    print("Private grading fields excluded from agent data.")

    print("TEST 4: PASSED")

    # TEST 5: Load saved agent evaluation.

    print("\n--- Test 5: Saved Evaluation Loading ---")

    metadata, patch = loader.load_evaluation(
        args.run_id,
        task
    )

    print("Evaluation ID:", args.run_id)

    print(
        "Agent:",
        metadata["agent_result"]["agent_name"]
    )

    print(
        "Grading status:",
        metadata["grading_status"]
    )

    print("TEST 5: PASSED")

    # TEST 6: Verify patch integrity.

    print("\n--- Test 6: Agent Patch Integrity ---")

    print("Patch size:", len(patch), "bytes")

    print(
        "Patch SHA-256:",
        hashlib.sha256(patch).hexdigest()
    )

    print("Patch integrity: VERIFIED")

    print("TEST 6: PASSED")

    # TEST 7: Complete grading input preparation.

    print("\n--- Test 7: Grading Input Preparation ---")

    grading_input = loader.load(
        args.task_id,
        args.run_id
    )

    require(
        grading_input.agent_patch == patch,
        "Grading input patch mismatch"
    )

    require(
        grading_input.task.task_id == args.task_id,
        "Grading input task mismatch"
    )

    print("Grading input prepared successfully.")

    print("TEST 7: PASSED")

    print("\n" + "=" * 60)

    print("FINAL RESULT: ALL GRADING INPUT TESTS PASSED")

    print("Private grading inputs are ready.")

    print("=" * 60)


if __name__ == "__main__":
    main()
