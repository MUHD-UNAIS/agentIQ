import json
import re
import subprocess
from pathlib import Path
from collections import Counter

from pydantic import ValidationError
from task_model import BenchmarkTask


PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATA_DIR = PROJECT_ROOT / "benchmarks" / "data"

TASKS_FILE = DATA_DIR / "tasks.json"
AGENT_TASKS_FILE = DATA_DIR / "agent_tasks.json"

WORKSPACE_DIR = PROJECT_ROOT / "workspaces"


def load_json(path):
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def validate_task(task):

    errors = []

    if not task.task_id.strip():
        errors.append("Missing task ID")

    if not task.problem_statement.strip():
        errors.append("Missing problem statement")

    expected_url = (
        f"https://github.com/{task.repository.name}.git"
    )

    if task.repository.url != expected_url:
        errors.append("Invalid repository URL")

    if not re.fullmatch(
        r"[0-9a-fA-F]{40}",
        task.repository.base_commit
    ):
        errors.append("Invalid base commit")

    if not task.grading.reference_patch.strip():
        errors.append("Missing reference patch")

    if not task.grading.test_patch.strip():
        errors.append("Missing test patch")

    if not task.grading.fail_to_pass:
        errors.append("Missing FAIL_TO_PASS tests")

    if task.metadata.fail_to_pass_count != len(
        task.grading.fail_to_pass
    ):
        errors.append("FAIL_TO_PASS count mismatch")

    if task.metadata.pass_to_pass_count != len(
        task.grading.pass_to_pass
    ):
        errors.append("PASS_TO_PASS count mismatch")

    if task.metadata.reference_patch_lines != len(
        task.grading.reference_patch.splitlines()
    ):
        errors.append("Reference patch line count mismatch")

    if task.metadata.test_patch_lines != len(
        task.grading.test_patch.splitlines()
    ):
        errors.append("Test patch line count mismatch")

    return errors


def validate_workspace(task):

    workspace = WORKSPACE_DIR / task.task_id

    if not workspace.exists():
        return None

    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=workspace,
        capture_output=True,
        text=True
    )

    if result.returncode != 0:
        return False

    current_commit = result.stdout.strip()

    return (
        current_commit.lower()
        == task.repository.base_commit.lower()
    )


def main():

    print("=" * 60)
    print("AGENT IQ - TASK REPOSITORY VALIDATOR")
    print("=" * 60)

    raw_tasks = load_json(TASKS_FILE)
    agent_tasks = load_json(AGENT_TASKS_FILE)

    print("\nTotal internal tasks:", len(raw_tasks))
    print("Total agent-visible tasks:", len(agent_tasks))

    valid_tasks = []
    invalid_tasks = []
    global_errors = []

    print("\nValidating benchmark tasks...")

    for raw_task in raw_tasks:

        task_id = raw_task.get("task_id", "unknown")

        try:
            task = BenchmarkTask.model_validate(raw_task)

            errors = validate_task(task)

            if errors:
                invalid_tasks.append((task_id, errors))
            else:
                valid_tasks.append(task)

        except ValidationError as error:
            invalid_tasks.append(
                (task_id, [str(error)])
            )

    task_ids = [
        task.get("task_id") for task in raw_tasks
    ]

    duplicate_ids = [
        task_id
        for task_id, count in Counter(task_ids).items()
        if count > 1
    ]

    if duplicate_ids:
        global_errors.append(
            f"Duplicate task IDs: {duplicate_ids}"
        )

    print("\n--- Task Validation ---")
    print("Valid tasks:", len(valid_tasks))
    print("Invalid tasks:", len(invalid_tasks))
    print("Duplicate task IDs:", len(duplicate_ids))

    # Verify the filtered agent-visible dataset
    print("\n--- Agent Data Validation ---")

    expected_agent_tasks = {
        task.task_id: task.agent_view()
        for task in valid_tasks
    }

    agent_ids = [
        task.get("task_id") for task in agent_tasks
    ]

    if len(agent_ids) != len(set(agent_ids)):
        global_errors.append(
            "Duplicate agent-visible task IDs"
        )

    actual_agent_tasks = {
        task.get("task_id"): task
        for task in agent_tasks
    }

    if actual_agent_tasks == expected_agent_tasks:
        print("Agent data filtering: PASSED")
    else:
        print("Agent data filtering: FAILED")
        global_errors.append(
            "Agent-visible data does not match expected data"
        )

    # Validate downloaded repositories
    print("\n--- Workspace Validation ---")

    verified_workspaces = 0
    failed_workspaces = 0
    not_downloaded = 0

    for task in valid_tasks:

        status = validate_workspace(task)

        if status is None:
            not_downloaded += 1

        elif status:
            verified_workspaces += 1
            print(f"{task.task_id}: PASSED")

        else:
            failed_workspaces += 1
            print(f"{task.task_id}: FAILED")

    print("\nVerified workspaces:", verified_workspaces)
    print("Failed workspaces:", failed_workspaces)
    print("Not downloaded:", not_downloaded)

    
    if len(raw_tasks) != 371:
        global_errors.append(
            "Expected 371 benchmark tasks"
        )

    source_counts = Counter(
        task.source for task in valid_tasks
    )

    expected_sources = {
        "SWE-bench Lite": 300,
        "SWE-bench Verified": 71
    }

    if dict(source_counts) != expected_sources:
        global_errors.append(
            f"Unexpected source distribution: "
            f"{source_counts}"
        )

    print("\n--- Dataset Source Validation ---")

    for source, count in source_counts.items():
        print(f"{source}: {count}")

    if verified_workspaces == 0:
        global_errors.append(
            "No downloaded workspace was verified"
        )

    print("\n" + "=" * 60)

    if (
        not invalid_tasks
        and not global_errors
        and failed_workspaces == 0
    ):
        print("FINAL RESULT: VALIDATION PASSED")
        print("Task repository is ready for annotation.")

    else:
        print("FINAL RESULT: VALIDATION FAILED")

        for task_id, errors in invalid_tasks:
            print(f"\nTask: {task_id}")

            for error in errors:
                print(" -", error)

        for error in global_errors:
            print(" -", error)

        raise SystemExit(1)

    print("=" * 60)


if __name__ == "__main__":
    main()
