
import json
from pathlib import Path
from datasets import load_dataset

from task_model import (
    BenchmarkTask,
    RepositoryInfo,
    GradingInfo,
    TaskMetadata
)


OUTPUT_DIR = Path(__file__).resolve().parent / "data"


def parse_tests(value):
    if isinstance(value, str):
        return json.loads(value)

    return value


def convert_task(raw_task):

    fail_to_pass = parse_tests(raw_task["FAIL_TO_PASS"])
    pass_to_pass = parse_tests(raw_task["PASS_TO_PASS"])

    repository = RepositoryInfo(
        name=raw_task["repo"],
        url=f"https://github.com/{raw_task['repo']}.git",
        base_commit=raw_task["base_commit"],
        version=raw_task["version"],
        environment_setup_commit=raw_task[
            "environment_setup_commit"
        ]
    )

    grading = GradingInfo(
        reference_patch=raw_task["patch"],
        test_patch=raw_task["test_patch"],
        fail_to_pass=fail_to_pass,
        pass_to_pass=pass_to_pass
    )

    metadata = TaskMetadata(
        reference_patch_lines=len(
            raw_task["patch"].splitlines()
        ),
        test_patch_lines=len(
            raw_task["test_patch"].splitlines()
        ),
        fail_to_pass_count=len(fail_to_pass),
        pass_to_pass_count=len(pass_to_pass)
    )

    problem = raw_task["problem_statement"]

    return BenchmarkTask(
        task_id=raw_task["instance_id"],
        title=problem.splitlines()[0],
        problem_statement=problem,
        created_at=raw_task["created_at"],
        repository=repository,
        grading=grading,
        metadata=metadata
    )


def main():

    print("=" * 60)
    print("AGENT IQ - TASK REPOSITORY BUILDER")
    print("=" * 60)

    print("\nLoading SWE-bench Lite...")

    dataset = load_dataset(
        "princeton-nlp/SWE-bench_Lite",
        split="test"
    )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    tasks = []

    print("\nConverting benchmark tasks...")

    for raw_task in dataset:
        task = convert_task(raw_task)
        tasks.append(task)

    task_ids = [task.task_id for task in tasks]

    if len(task_ids) != len(set(task_ids)):
        raise ValueError("Duplicate task IDs detected")

    # Complete tasks for the internal grading engine
    output_file = OUTPUT_DIR / "tasks.json"

    with output_file.open("w", encoding="utf-8") as file:
        json.dump(
            [task.model_dump(mode="json") for task in tasks],
            file,
            indent=4,
            ensure_ascii=False
        )

    # Filtered tasks for coding agent input
    agent_file = OUTPUT_DIR / "agent_tasks.json"

    with agent_file.open("w", encoding="utf-8") as file:
        json.dump(
            [task.agent_view() for task in tasks],
            file,
            indent=4,
            ensure_ascii=False
        )

    print("\nTask repository created successfully!")
    print("Total tasks converted:", len(tasks))
    print("Unique task IDs:", len(set(task_ids)))
    print("Total repositories:",
          len({task.repository.name for task in tasks}))

    print("\nFiles created:")
    print(output_file)
    print(agent_file)

    print("\n--- First Task Summary ---")
    print("Task ID:", tasks[0].task_id)
    print("Repository:", tasks[0].repository.name)
    print("Difficulty:", tasks[0].metadata.difficulty.value)
    print("Capabilities:", tasks[0].metadata.capabilities)

    print("\nTask repository build completed!")


if __name__ == "__main__":
    main()
