
import json
import math
import shutil

from pathlib import Path
from collections import Counter

from task_model import BenchmarkTask

from combine_annotations import (
    combine_annotation,
    index_tasks
)


DATA_DIR = Path(__file__).resolve().parent / "data"

TASKS_FILE = DATA_DIR / "tasks.json"

AGENT_TASKS_FILE = DATA_DIR / "agent_tasks.json"

ANNOTATIONS_FILE = DATA_DIR / "task_annotations.json"

DIFFICULTY_FILE = DATA_DIR / "difficulty_estimates.json"

CAPABILITY_FILE = DATA_DIR / "capability_annotations.json"

BACKUP_FILE = DATA_DIR / "tasks_before_annotation.json"


def load_json(path):

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def save_json(path, data):

    temp_file = path.with_suffix(".json.tmp")

    with temp_file.open(
        "w", encoding="utf-8"
    ) as file:

        json.dump(
            data,
            file,
            indent=4,
            ensure_ascii=False,
            allow_nan=False
        )

    temp_file.replace(path)


def update_task(task, annotation):

    task_id = task["task_id"]

    score = annotation["difficulty_score"]

    if not math.isfinite(score) or not 0 <= score <= 100:

        raise ValueError(
            f"Invalid difficulty score: {task_id}"
        )

    if annotation["annotation_status"] != "provisional":

        raise ValueError(
            f"Unexpected annotation status: {task_id}"
        )

    if annotation["repository"] != task["repository"]["name"]:

        raise ValueError(
            f"Repository mismatch: {task_id}"
        )

    if annotation["source"] != task["source"]:

        raise ValueError(
            f"Source mismatch: {task_id}"
        )

    old_metadata = task["metadata"]

    if old_metadata["discrimination"] is not None:

        raise ValueError(
            f"Cannot overwrite calibrated task: {task_id}"
        )

    new_values = {
        "difficulty": annotation["difficulty"],
        "difficulty_score": score,
        "discrimination": None,
        "capabilities": annotation["capabilities"]
    }

    old_values = {
        key: old_metadata[key]
        for key in new_values
    }

    unannotated_values = {
        "difficulty": "unannotated",
        "difficulty_score": None,
        "discrimination": None,
        "capabilities": []
    }

    if (
        old_values != unannotated_values
        and old_values != new_values
    ):

        raise ValueError(
            f"Conflicting existing annotation: {task_id}"
        )

    updated_task = {
        **task,
        "metadata": {
            **old_metadata,
            **new_values
        }
    }

    # Validate the updated task schema

    BenchmarkTask.model_validate(updated_task)

    return updated_task


def main():

    print("=" * 60)
    print("AGENT IQ - TASK REPOSITORY UPDATER")
    print("=" * 60)

    tasks = load_json(TASKS_FILE)

    agent_tasks = load_json(AGENT_TASKS_FILE)

    annotation_data = load_json(ANNOTATIONS_FILE)

    difficulty_data = load_json(DIFFICULTY_FILE)

    capability_data = load_json(CAPABILITY_FILE)

    annotations = annotation_data["tasks"]

    print("\nExisting benchmark tasks:", len(tasks))

    print("Available annotations:", len(annotations))

    task_index = index_tasks(
        tasks,
        "benchmark tasks"
    )

    annotation_index = index_tasks(
        annotations,
        "combined annotations"
    )

    difficulty_index = index_tasks(
        difficulty_data["tasks"],
        "difficulty estimates"
    )

    capability_index = index_tasks(
        capability_data["tasks"],
        "capability annotations"
    )

    # Check task ID consistency

    expected_ids = set(task_index)

    if not expected_ids:
        raise ValueError("No benchmark tasks found")

    if not (
        expected_ids
        == set(annotation_index)
        == set(difficulty_index)
        == set(capability_index)
    ):

        raise ValueError("Annotation task IDs do not match")

    print("Task ID validation: PASSED")

    # Verify combined annotations against source annotations

    thresholds = difficulty_data[
        "difficulty_thresholds"
    ]

    for task in tasks:

        task_id = task["task_id"]

        expected = combine_annotation(
            task,
            difficulty_index[task_id],
            capability_index[task_id],
            thresholds
        )

        if expected != annotation_index[task_id]:

            raise ValueError(
                f"Combined annotation mismatch: {task_id}"
            )

    print("Annotation consistency: PASSED")

    # Update metadata

    print("\nUpdating task metadata...")

    updated_tasks = []

    changed_count = 0

    for task in tasks:

        annotation = annotation_index[
            task["task_id"]
        ]

        updated_task = update_task(
            task,
            annotation
        )

        if updated_task != task:
            changed_count += 1

        updated_tasks.append(updated_task)

    # Verify agent-visible information remains unchanged

    existing_agent_index = index_tasks(
        agent_tasks,
        "agent-visible tasks"
    )

    expected_agent_index = {
        task["task_id"]:
            BenchmarkTask.model_validate(
                task
            ).agent_view()
        for task in updated_tasks
    }

    if existing_agent_index != expected_agent_index:

        raise ValueError(
            "Agent-visible data validation failed"
        )

    print("Agent data protection: PASSED")

    # Calculate difficulty distribution

    difficulty_distribution = Counter(
        task["metadata"]["difficulty"]
        for task in updated_tasks
    )

    # Calculate capability distribution

    capability_distribution = Counter()

    for task in updated_tasks:

        capability_distribution.update(
            task["metadata"]["capabilities"]
        )

    if dict(difficulty_distribution) != (
        annotation_data["difficulty_distribution"]
    ):

        raise ValueError("Difficulty distribution mismatch")

    if dict(capability_distribution) != (
        annotation_data["capability_distribution"]
    ):

        raise ValueError("Capability distribution mismatch")

    print("Distribution validation: PASSED")

    # Create backup before modifying repository

    if changed_count > 0:

        if not BACKUP_FILE.exists():

            shutil.copy2(
                TASKS_FILE,
                BACKUP_FILE
            )

            print("\nBackup created:")
            print(BACKUP_FILE)

        else:

            print("\nExisting backup preserved.")

        save_json(
            TASKS_FILE,
            updated_tasks
        )

        print("\nTask repository updated.")

    else:

        print("\nTasks are already annotated.")

    # Verify saved data

    saved_tasks = load_json(TASKS_FILE)

    if saved_tasks != updated_tasks:

        raise RuntimeError(
            "Saved repository verification failed"
        )

    print("Saved repository verification: PASSED")

    print("\n--- Update Summary ---")

    print("Total tasks:", len(updated_tasks))

    print("Newly updated tasks:", changed_count)

    print(
        "Already annotated:",
        len(updated_tasks) - changed_count
    )

    print(
        "Unannotated tasks:",
        difficulty_distribution["unannotated"]
    )

    print("\n--- Difficulty Distribution ---")

    for difficulty in ["easy", "medium", "hard"]:

        print(
            f"{difficulty.capitalize()}: "
            f"{difficulty_distribution[difficulty]}"
        )

    print("\n--- Capability Distribution ---")

    for capability, count in (
        capability_distribution.items()
    ):

        print(f"{capability}: {count}")

    print("\n--- First Task Metadata ---")

    print(
        "Task ID:",
        updated_tasks[0]["task_id"]
    )

    print(
        json.dumps(
            updated_tasks[0]["metadata"],
            indent=4
        )
    )

    print("\n" + "=" * 60)

    print("Updated repository:")

    print(TASKS_FILE)

    print("\nAgent-visible repository unchanged.")

    print("\nTASK REPOSITORY UPDATE SUCCESSFUL")

    print("=" * 60)


if __name__ == "__main__":
    main()
