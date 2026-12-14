
import json
import math
import random

from pathlib import Path
from collections import Counter

import numpy as np

from task_model import BenchmarkTask, Capability

from feature_extractor import extract_features

from difficulty_estimator import (
    estimate_difficulty,
    classify_difficulty,
    validate_inputs
)

from capability_annotator import annotate_capabilities

from combine_annotations import (
    combine_annotation,
    index_tasks
)


DATA_DIR = Path(__file__).resolve().parent / "data"

CAPABILITIES = [
    capability.value for capability in Capability
]

DIFFICULTIES = ["easy", "medium", "hard"]

ANNOTATION_FIELDS = {
    "difficulty",
    "difficulty_score",
    "discrimination",
    "capabilities"
}


def load_json(filename):

    with (DATA_DIR / filename).open(
        "r", encoding="utf-8"
    ) as file:

        return json.load(file)


def require(condition, message):

    if not condition:
        raise ValueError(message)


def original_content(task):

    return {
        **task,
        "metadata": {
            key: value
            for key, value in task["metadata"].items()
            if key not in ANNOTATION_FIELDS
        }
    }


def main():

    print("=" * 60)
    print("AGENT IQ - ANNOTATION VALIDATOR")
    print("=" * 60)

    tasks = load_json("tasks.json")

    agent_tasks = load_json("agent_tasks.json")

    features = load_json("task_features.json")

    statistics = load_json("feature_statistics.json")

    difficulty_data = load_json(
        "difficulty_estimates.json"
    )

    capability_data = load_json(
        "capability_annotations.json"
    )

    annotations = load_json(
        "task_annotations.json"
    )

    print("\nTotal benchmark tasks:", len(tasks))

    # 1. Validate task IDs and feature statistics

    task_index = index_tasks(tasks, "tasks")

    feature_index = index_tasks(
        features, "features"
    )

    difficulty_index = index_tasks(
        difficulty_data["tasks"], "difficulty"
    )

    capability_index = index_tasks(
        capability_data["tasks"], "capabilities"
    )

    annotation_index = index_tasks(
        annotations["tasks"], "annotations"
    )

    expected_ids = set(task_index)

    require(
        len(expected_ids) == 371,
        "Expected 371 benchmark tasks"
    )

    require(
        expected_ids
        == set(feature_index)
        == set(difficulty_index)
        == set(capability_index)
        == set(annotation_index),
        "Task ID mismatch"
    )

    validate_inputs(tasks, features, statistics)

    print("Task ID validation: PASSED")
    print("Feature statistics validation: PASSED")

    # 2. Independently recalculate difficulty scores

    recalculated = {}

    for task in tasks:

        task_id = task["task_id"]

        current_features = extract_features(task)

        require(
            current_features == feature_index[task_id],
            f"Outdated task features: {task_id}"
        )

        recalculated[task_id] = estimate_difficulty(
            current_features,
            statistics["feature_statistics"]
        )

    scores = [
        item["difficulty_score"]
        for item in recalculated.values()
    ]

    easy_threshold = float(
        np.percentile(scores, 100 / 3)
    )

    medium_threshold = float(
        np.percentile(scores, 200 / 3)
    )

    thresholds = difficulty_data[
        "difficulty_thresholds"
    ]

    require(
        math.isclose(
            easy_threshold,
            thresholds["easy_upper_bound"]
        ),
        "Easy threshold mismatch"
    )

    require(
        math.isclose(
            medium_threshold,
            thresholds["medium_upper_bound"]
        ),
        "Medium threshold mismatch"
    )

    # 3. Validate every task annotation

    difficulty_counts = Counter()

    capability_counts = Counter()

    matrix = {
        capability: {
            difficulty: 0
            for difficulty in DIFFICULTIES
        }
        for capability in CAPABILITIES
    }

    for task in tasks:

        task_id = task["task_id"]

        model = BenchmarkTask.model_validate(task)

        metadata = task["metadata"]

        expected_difficulty = recalculated[task_id]

        expected_difficulty["difficulty"] = (
            classify_difficulty(
                expected_difficulty["difficulty_score"],
                easy_threshold,
                medium_threshold
            )
        )

        require(
            expected_difficulty
            == difficulty_index[task_id],
            f"Difficulty estimate mismatch: {task_id}"
        )

        expected_capabilities = annotate_capabilities(
            task,
            feature_index[task_id]
        )

        require(
            expected_capabilities
            == capability_index[task_id],
            f"Capability annotation mismatch: {task_id}"
        )

        expected_annotation = combine_annotation(
            task,
            expected_difficulty,
            expected_capabilities,
            thresholds
        )

        require(
            expected_annotation
            == annotation_index[task_id],
            f"Unified annotation mismatch: {task_id}"
        )

        for field in ANNOTATION_FIELDS:

            require(
                metadata[field]
                == expected_annotation[field],
                f"Metadata mismatch: {task_id}, {field}"
            )

        require(
            model.metadata.discrimination is None,
            f"Unexpected calibrated value: {task_id}"
        )

        difficulty = metadata["difficulty"]

        difficulty_counts[difficulty] += 1

        for capability in metadata["capabilities"]:

            capability_counts[capability] += 1

            matrix[capability][difficulty] += 1

    print("Difficulty score validation: PASSED")
    print("Difficulty classification: PASSED")
    print("Capability rule validation: PASSED")
    print("Metadata consistency: PASSED")

    require(
        dict(difficulty_counts)
        == annotations["difficulty_distribution"],
        "Difficulty distribution mismatch"
    )

    require(
        dict(capability_counts)
        == annotations["capability_distribution"],
        "Capability distribution mismatch"
    )

    require(
        matrix
        == annotations["capability_difficulty_matrix"],
        "Capability-difficulty matrix mismatch"
    )

    print("Distribution validation: PASSED")

    # 4. Verify original benchmark data

    warnings = []

    backup_path = (
        DATA_DIR / "tasks_before_annotation.json"
    )

    if backup_path.exists():

        backup = load_json(
            "tasks_before_annotation.json"
        )

        backup_index = index_tasks(
            backup, "original backup"
        )

        require(
            set(backup_index) == expected_ids,
            "Backup task IDs do not match"
        )

        for task_id, task in task_index.items():

            require(
                original_content(task)
                == original_content(
                    backup_index[task_id]
                ),
                f"Original benchmark data changed: {task_id}"
            )

        preservation_status = "passed"

        print("Original data preservation: PASSED")

    else:

        preservation_status = "not_verified"

        warnings.append(
            "Original pre-annotation backup unavailable"
        )

        print(
            "Original data preservation: NOT VERIFIED"
        )

    # 5. Verify agent-visible information

    actual_agent_index = index_tasks(
        agent_tasks, "agent tasks"
    )

    expected_agent_index = {
        task["task_id"]:
            BenchmarkTask.model_validate(
                task
            ).agent_view()
        for task in tasks
    }

    require(
        actual_agent_index == expected_agent_index,
        "Agent-visible data mismatch"
    )

    print("Agent data protection: PASSED")

    # 6. Identify capability coverage gaps

    coverage_gaps = []

    print("\n--- Capability-Difficulty Matrix ---")

    print(
        f"{'Capability':<28}"
        f"{'Easy':>8}"
        f"{'Medium':>8}"
        f"{'Hard':>8}"
    )

    for capability, counts in matrix.items():

        print(
            f"{capability:<28}"
            f"{counts['easy']:>8}"
            f"{counts['medium']:>8}"
            f"{counts['hard']:>8}"
        )

        for difficulty, count in counts.items():

            if count == 0:

                coverage_gaps.append({
                    "capability": capability,
                    "difficulty": difficulty
                })

    print("\n--- Coverage Warnings ---")

    for gap in coverage_gaps:

        warning = (
            f"No {gap['difficulty']} tasks for "
            f"{gap['capability']}"
        )

        warnings.append(warning)

        print("WARNING:", warning)

    # 7. Generate reproducible manual review sample

    rng = random.Random(42)

    selected_ids = set()

    for capability in CAPABILITIES:

        for difficulty in DIFFICULTIES:

            candidates = sorted(
                task["task_id"]
                for task in tasks
                if capability
                in task["metadata"]["capabilities"]
                and task["metadata"]["difficulty"]
                == difficulty
            )

            selected_ids.update(
                rng.sample(
                    candidates,
                    min(2, len(candidates))
                )
            )

    # Include the highest complexity task

    highest_complexity = max(
        tasks,
        key=lambda task:
            task["metadata"]["difficulty_score"]
    )

    selected_ids.add(
        highest_complexity["task_id"]
    )

    review_sample = []

    for task_id in sorted(selected_ids):

        task = task_index[task_id]

        review_sample.append({
            "task_id": task_id,
            "repository": task["repository"]["name"],
            "difficulty": task["metadata"]["difficulty"],
            "difficulty_score":
                task["metadata"]["difficulty_score"],
            "capabilities":
                task["metadata"]["capabilities"],
            "review_status": "pending"
        })

    print("\n--- Manual Review Sample ---")

    print("Selected tasks:", len(review_sample))

    for task in review_sample:

        print(
            f"{task['task_id']}: "
            f"{task['difficulty']}"
        )

    # 8. Generate annotation validation report

    report = {
        "total_tasks": len(tasks),
        "automated_validation": "passed",
        "original_data_preservation":
            preservation_status,
        "annotation_status": "provisional",
        "manual_review_status": "pending",
        "difficulty_distribution":
            dict(difficulty_counts),
        "capability_distribution":
            dict(capability_counts),
        "capability_difficulty_matrix": matrix,
        "coverage_gaps": coverage_gaps,
        "warnings": warnings,
        "manual_review_sample": review_sample
    }

    output_file = (
        DATA_DIR / "annotation_validation_report.json"
    )

    with output_file.open(
        "w", encoding="utf-8"
    ) as file:

        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False,
            allow_nan=False
        )

    print("\n" + "=" * 60)

    print("Validated tasks:", len(tasks))
    print("Coverage gaps:", len(coverage_gaps))
    print("Manual review: PENDING")

    print("\nValidation report saved to:")
    print(output_file)

    print("\nAUTOMATED ANNOTATION VALIDATION PASSED")

    print("=" * 60)


if __name__ == "__main__":
    main()
