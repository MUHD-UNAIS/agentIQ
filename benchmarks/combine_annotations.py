
import json
import math

from pathlib import Path
from collections import Counter

from task_model import Capability, Difficulty

from difficulty_estimator import classify_difficulty

from capability_annotator import annotate_capabilities

from feature_extractor import extract_features


DATA_DIR = Path(__file__).resolve().parent / "data"

TASKS_FILE = DATA_DIR / "tasks.json"

DIFFICULTY_FILE = DATA_DIR / "difficulty_estimates.json"

CAPABILITY_FILE = DATA_DIR / "capability_annotations.json"

OUTPUT_FILE = DATA_DIR / "task_annotations.json"


CAPABILITIES = [
    capability.value for capability in Capability
]

DIFFICULTIES = [
    "easy",
    "medium",
    "hard"
]


def load_json(path):

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def index_tasks(records, name):

    indexed = {
        record["task_id"]: record
        for record in records
    }

    if len(indexed) != len(records):

        raise ValueError(
            f"Duplicate task IDs in {name}"
        )

    return indexed


def combine_annotation(
    task,
    difficulty,
    capability,
    thresholds
):

    task_id = task["task_id"]

    score = difficulty["difficulty_score"]

    category = difficulty["difficulty"]

    labels = capability["capabilities"]

    evidence = capability["evidence"]

    # Validate difficulty score

    if not math.isfinite(score) or not 0 <= score <= 100:

        raise ValueError(
            f"Invalid difficulty score: {task_id}"
        )

    if category not in DIFFICULTIES:

        raise ValueError(
            f"Invalid difficulty label: {task_id}"
        )

    Difficulty(category)

    expected_category = classify_difficulty(
        score,
        thresholds["easy_upper_bound"],
        thresholds["medium_upper_bound"]
    )

    if category != expected_category:

        raise ValueError(
            f"Difficulty classification mismatch: {task_id}"
        )

    # Validate capability labels

    if not labels:

        raise ValueError(
            f"No capability labels: {task_id}"
        )

    if len(labels) != len(set(labels)):

        raise ValueError(
            f"Duplicate capability labels: {task_id}"
        )

    for label in labels:
        Capability(label)

    if capability["capability_count"] != len(labels):

        raise ValueError(
            f"Capability count mismatch: {task_id}"
        )

    if set(evidence) != set(labels):

        raise ValueError(
            f"Capability evidence mismatch: {task_id}"
        )

    # Verify repository and source information

    repository = task["repository"]["name"]

    if (
        difficulty["repository"] != repository
        or capability["repository"] != repository
    ):

        raise ValueError(
            f"Repository mismatch: {task_id}"
        )

    if capability["source"] != task["source"]:

        raise ValueError(
            f"Source mismatch: {task_id}"
        )

    # Recalculate capability annotation to detect stale data

    expected_annotation = annotate_capabilities(
        task,
        extract_features(task)
    )

    if capability != expected_annotation:

        raise ValueError(
            f"Outdated capability annotation: {task_id}"
        )

    # Combine annotation information

    return {
        "task_id": task_id,

        "repository": repository,

        "source": task["source"],

        "difficulty": category,

        "difficulty_score": score,

        "discrimination": None,

        "capabilities": labels,

        "capability_count": len(labels),

        "normalized_features":
            difficulty["normalized_features"],

        "feature_contributions":
            difficulty["feature_contributions"],

        "capability_evidence": evidence,

        "annotation_status": "provisional",

        "review_required": True
    }


def main():

    print("=" * 60)
    print("AGENT IQ - TASK ANNOTATION COMBINER")
    print("=" * 60)

    tasks = load_json(TASKS_FILE)

    difficulty_data = load_json(DIFFICULTY_FILE)

    capability_data = load_json(CAPABILITY_FILE)

    task_index = index_tasks(
        tasks,
        "benchmark tasks"
    )

    difficulty_index = index_tasks(
        difficulty_data["tasks"],
        "difficulty estimates"
    )

    capability_index = index_tasks(
        capability_data["tasks"],
        "capability annotations"
    )

    print("\nTotal benchmark tasks:", len(task_index))

    print("Difficulty estimates:", len(difficulty_index))

    print("Capability annotations:", len(capability_index))

    # Check that all three files contain identical task IDs

    if not task_index:

        raise ValueError("No benchmark tasks found")

    if set(task_index) != set(difficulty_index):

        raise ValueError(
            "Difficulty task IDs do not match"
        )

    if set(task_index) != set(capability_index):

        raise ValueError(
            "Capability task IDs do not match"
        )

    if (
        difficulty_data["total_tasks"] != len(tasks)
        or capability_data["total_tasks"] != len(tasks)
    ):

        raise ValueError(
            "Annotation task count mismatch"
        )

    print("Task ID validation: PASSED")

    thresholds = difficulty_data[
        "difficulty_thresholds"
    ]

    print("\nCombining task annotations...")

    combined = []

    for task in tasks:

        task_id = task["task_id"]

        annotation = combine_annotation(
            task,
            difficulty_index[task_id],
            capability_index[task_id],
            thresholds
        )

        combined.append(annotation)

    # Calculate difficulty distribution

    difficulty_distribution = Counter(
        task["difficulty"]
        for task in combined
    )

    # Calculate capability distribution

    capability_distribution = Counter()

    for task in combined:

        capability_distribution.update(
            task["capabilities"]
        )

    print("\n--- Difficulty Distribution ---")

    for category in DIFFICULTIES:

        print(
            f"{category.capitalize()}: "
            f"{difficulty_distribution[category]}"
        )

    print("\n--- Capability Distribution ---")

    for capability in CAPABILITIES:

        print(
            f"{capability}: "
            f"{capability_distribution[capability]}"
        )

    # Build capability-difficulty matrix

    capability_difficulty_matrix = {
        capability: {
            category: 0
            for category in DIFFICULTIES
        }
        for capability in CAPABILITIES
    }

    for task in combined:

        for capability in task["capabilities"]:

            capability_difficulty_matrix[
                capability
            ][task["difficulty"]] += 1

    print("\n--- Capability-Difficulty Matrix ---")

    print(
        f"{'Capability':<28}"
        f"{'Easy':>8}"
        f"{'Medium':>8}"
        f"{'Hard':>8}"
    )

    print("-" * 52)

    for capability, counts in (
        capability_difficulty_matrix.items()
    ):

        print(
            f"{capability:<28}"
            f"{counts['easy']:>8}"
            f"{counts['medium']:>8}"
            f"{counts['hard']:>8}"
        )

    # Verify distribution consistency

    if dict(difficulty_distribution) != (
        difficulty_data["difficulty_distribution"]
    ):

        raise ValueError(
            "Difficulty distribution mismatch"
        )

    if dict(capability_distribution) != (
        capability_data["capability_distribution"]
    ):

        raise ValueError(
            "Capability distribution mismatch"
        )

    print("\nDistribution validation: PASSED")

    print("\n--- First Five Combined Annotations ---")

    for task in combined[:5]:

        print("\nTask ID:", task["task_id"])

        print("Difficulty:", task["difficulty"])

        print(
            "Difficulty Score:",
            f"{task['difficulty_score']:.4f}"
        )

        print(
            "Capabilities:",
            ", ".join(task["capabilities"])
        )

        print("Discrimination:", task["discrimination"])

        print("Status:", task["annotation_status"])

    # Save unified annotation profiles

    output = {
        "total_tasks": len(combined),

        "annotation_status": "provisional",

        "difficulty_method":
            difficulty_data["method"],

        "capability_method":
            capability_data["method"],

        "difficulty_thresholds": thresholds,

        "difficulty_distribution":
            dict(difficulty_distribution),

        "capability_distribution":
            dict(capability_distribution),

        "capability_difficulty_matrix":
            capability_difficulty_matrix,

        "tasks": combined
    }

    temp_file = OUTPUT_FILE.with_suffix(".json.tmp")

    with temp_file.open(
        "w", encoding="utf-8"
    ) as file:

        json.dump(
            output,
            file,
            indent=4,
            ensure_ascii=False,
            allow_nan=False
        )

    temp_file.replace(OUTPUT_FILE)

    print("\n" + "=" * 60)

    print("Total combined annotations:", len(combined))

    print("\nAnnotations saved to:")

    print(OUTPUT_FILE)

    print("\nANNOTATION COMBINATION SUCCESSFUL")

    print("=" * 60)


if __name__ == "__main__":
    main()
