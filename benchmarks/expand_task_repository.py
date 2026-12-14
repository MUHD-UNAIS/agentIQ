
import json
from pathlib import Path
from collections import Counter

from datasets import load_dataset

from task_model import (
    BenchmarkTask,
    RepositoryInfo,
    GradingInfo,
    TaskMetadata
)

from feature_extractor import analyze_patch


DATA_DIR = Path(__file__).resolve().parent / "data"

TASKS_FILE = DATA_DIR / "tasks.json"

AGENT_TASKS_FILE = DATA_DIR / "agent_tasks.json"

CANDIDATES_FILE = DATA_DIR / "multifile_candidates.json"


def load_json(path):

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def save_json(path, data):

    temp_path = path.with_suffix(".json.tmp")

    with temp_path.open("w", encoding="utf-8") as file:

        json.dump(
            data,
            file,
            indent=4,
            ensure_ascii=False
        )

    temp_path.replace(path)


def parse_tests(value):

    if isinstance(value, str):
        value = json.loads(value)

    if not isinstance(value, list):
        raise ValueError("Invalid test list")

    return value


def convert_verified_task(raw_task):

    problem = raw_task["problem_statement"]

    reference_patch = raw_task["patch"]

    test_patch = raw_task["test_patch"]

    fail_to_pass = parse_tests(
        raw_task["FAIL_TO_PASS"]
    )

    pass_to_pass = parse_tests(
        raw_task["PASS_TO_PASS"]
    )

    title = problem.strip().splitlines()[0]

    return BenchmarkTask(

        task_id=raw_task["instance_id"],

        title=title,

        source="SWE-bench Verified",

        problem_statement=problem,

        created_at=raw_task.get("created_at"),

        repository=RepositoryInfo(

            name=raw_task["repo"],

            url=(
                f"https://github.com/"
                f"{raw_task['repo']}.git"
            ),

            base_commit=raw_task["base_commit"],

            version=raw_task["version"],

            environment_setup_commit=raw_task.get(
                "environment_setup_commit"
            )
        ),

        grading=GradingInfo(

            reference_patch=reference_patch,

            test_patch=test_patch,

            fail_to_pass=fail_to_pass,

            pass_to_pass=pass_to_pass
        ),

        metadata=TaskMetadata(

            reference_patch_lines=len(
                reference_patch.splitlines()
            ),

            test_patch_lines=len(
                test_patch.splitlines()
            ),

            fail_to_pass_count=len(fail_to_pass),

            pass_to_pass_count=len(pass_to_pass)
        )
    )


def main():

    print("=" * 60)
    print("AGENT IQ - TASK REPOSITORY EXPANSION")
    print("=" * 60)

    # Load and validate existing tasks

    raw_existing = load_json(TASKS_FILE)

    existing_tasks = [
        BenchmarkTask.model_validate(task)
        for task in raw_existing
    ]

    existing_by_id = {
        task.task_id: task
        for task in existing_tasks
    }

    if len(existing_by_id) != len(existing_tasks):
        raise ValueError("Duplicate existing task IDs")

    print("\nExisting tasks:", len(existing_tasks))

    # Load selected multi-file candidates

    candidates = load_json(CANDIDATES_FILE)

    candidate_by_id = {
        task["task_id"]: task
        for task in candidates
    }

    candidate_ids = set(candidate_by_id)

    if len(candidate_ids) != len(candidates):
        raise ValueError("Duplicate candidate IDs")

    if len(candidate_ids) != 71:
        raise ValueError("Expected 71 candidates")

    print("Multi-file candidates:", len(candidate_ids))

    # Load SWE-bench Verified

    print("\nLoading SWE-bench Verified...")

    dataset = load_dataset(
        "SWE-bench/SWE-bench_Verified",
        split="test"
    )

    print("Verified dataset size:", len(dataset))

    new_tasks = []

    found_candidates = set()

    skipped_duplicates = 0

    print("\nConverting selected tasks...")

    for raw_task in dataset:

        task_id = raw_task["instance_id"]

        if task_id not in candidate_ids:
            continue

        if task_id in found_candidates:
            raise ValueError(
                f"Duplicate source task: {task_id}"
            )

        found_candidates.add(task_id)

        candidate = candidate_by_id[task_id]

        if raw_task["base_commit"] != candidate["base_commit"]:
            raise ValueError(
                f"Candidate commit mismatch: {task_id}"
            )

        patch_features = analyze_patch(
            raw_task["patch"]
        )

        if patch_features["modified_files"] <= 1:
            raise ValueError(
                f"Not a multi-file task: {task_id}"
            )

        # Allow safe re-execution of the script

        if task_id in existing_by_id:

            existing = existing_by_id[task_id]

            if (
                existing.source != "SWE-bench Verified"
                or existing.repository.base_commit
                != raw_task["base_commit"]
            ):
                raise ValueError(
                    f"Conflicting existing task: {task_id}"
                )

            skipped_duplicates += 1

            continue

        new_task = convert_verified_task(raw_task)

        new_tasks.append(new_task)

    missing_candidates = candidate_ids - found_candidates

    if missing_candidates:
        raise ValueError(
            f"Missing candidates: {missing_candidates}"
        )

    combined_tasks = existing_tasks + new_tasks

    combined_ids = {
        task.task_id
        for task in combined_tasks
    }

    if len(combined_ids) != len(combined_tasks):
        raise ValueError("Duplicate combined task IDs")

    source_distribution = Counter(
        task.source
        for task in combined_tasks
    )

    expected_sources = {
        "SWE-bench Lite": 300,
        "SWE-bench Verified": 71
    }

    if dict(source_distribution) != expected_sources:
        raise ValueError(
            f"Unexpected task distribution: "
            f"{source_distribution}"
        )

    # Generate internal task data

    internal_data = [
        task.model_dump(mode="json")
        for task in combined_tasks
    ]

    # Generate filtered agent-visible data

    agent_data = [
        task.agent_view()
        for task in combined_tasks
    ]

    save_json(TASKS_FILE, internal_data)

    save_json(AGENT_TASKS_FILE, agent_data)

    repository_distribution = Counter(
        task.repository.name
        for task in combined_tasks
    )

    print("\n--- Expansion Summary ---")

    print("New tasks added:", len(new_tasks))

    print("Existing candidates skipped:",
          skipped_duplicates)

    print("Total combined tasks:",
          len(combined_tasks))

    print("Unique task IDs:",
          len(combined_ids))

    print("Total repositories:",
          len(repository_distribution))

    print("\n--- Source Distribution ---")

    for source, count in source_distribution.items():
        print(f"{source}: {count}")

    print("\n--- Repository Distribution ---")

    for repo, count in (
        repository_distribution.most_common()
    ):
        print(f"{repo}: {count}")

    print("\nFiles updated:")

    print(TASKS_FILE)

    print(AGENT_TASKS_FILE)

    print("\nTASK REPOSITORY EXPANSION SUCCESSFUL")

    print("=" * 60)


if __name__ == "__main__":
    main()
