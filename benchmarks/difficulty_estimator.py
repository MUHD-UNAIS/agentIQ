
import json
import math

from pathlib import Path
from collections import Counter

import numpy as np


DATA_DIR = Path(__file__).resolve().parent / "data"

TASKS_FILE = DATA_DIR / "tasks.json"

FEATURES_FILE = DATA_DIR / "task_features.json"

STATISTICS_FILE = DATA_DIR / "feature_statistics.json"

OUTPUT_FILE = DATA_DIR / "difficulty_estimates.json"


FEATURE_WEIGHTS = {
    "total_changed_lines": 0.30,
    "modified_files": 0.25,
    "patch_hunks": 0.15,
    "test_changed_lines": 0.15,
    "fail_to_pass_count": 0.10,
    "problem_word_count": 0.05
}


def load_json(path):

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def normalize_feature(value, statistics):

    minimum = statistics["minimum"]

    maximum = statistics["maximum"]

    percentile_90 = statistics["percentile_90"]

    if maximum == minimum:
        return 0.0

    scale = percentile_90 - minimum

    # Handle features with a constant lower distribution

    if scale <= 0:
        scale = maximum - minimum

    distance = max(0.0, value - minimum)

    normalized = distance / (distance + scale)

    return normalized


def estimate_difficulty(task, statistics):

    normalized_features = {}

    contributions = {}

    weighted_score = 0.0

    for feature, weight in FEATURE_WEIGHTS.items():

        value = task[feature]

        normalized = normalize_feature(
            value,
            statistics[feature]
        )

        contribution = normalized * weight * 100

        normalized_features[feature] = normalized

        contributions[feature] = contribution

        weighted_score += contribution

    return {
        "task_id": task["task_id"],

        "repository": task["repository"],

        "difficulty_score": round(
            weighted_score, 6
        ),

        "normalized_features": normalized_features,

        "feature_contributions": contributions
    }


def classify_difficulty(
    score,
    easy_threshold,
    hard_threshold
):

    if score <= easy_threshold:
        return "easy"

    elif score <= hard_threshold:
        return "medium"

    else:
        return "hard"


def validate_inputs(
    tasks,
    features,
    statistics_data
):

    if not features:
        raise ValueError("No task features found")

    task_ids = [
        task["task_id"] for task in tasks
    ]

    feature_ids = [
        task["task_id"] for task in features
    ]

    if len(task_ids) != len(set(task_ids)):
        raise ValueError("Duplicate benchmark task IDs")

    if len(feature_ids) != len(set(feature_ids)):
        raise ValueError("Duplicate feature task IDs")

    if set(task_ids) != set(feature_ids):
        raise ValueError(
            "Task and feature IDs do not match"
        )

    if statistics_data["total_tasks"] != len(features):
        raise ValueError(
            "Statistics and feature counts do not match"
        )

    if not math.isclose(
        sum(FEATURE_WEIGHTS.values()),
        1.0
    ):
        raise ValueError("Feature weights must sum to 1")

    statistics = statistics_data["feature_statistics"]

    for feature in FEATURE_WEIGHTS:

        values = np.array(
            [task[feature] for task in features],
            dtype=float
        )

        if not np.all(np.isfinite(values)):
            raise ValueError(
                f"Non-finite values in {feature}"
            )

        if np.any(values < 0):
            raise ValueError(
                f"Negative values in {feature}"
            )

        expected = {
            "minimum": float(np.min(values)),
            "maximum": float(np.max(values)),
            "percentile_90": float(
                np.percentile(values, 90)
            )
        }

        for key, value in expected.items():

            if not math.isclose(
                statistics[feature][key],
                value,
                rel_tol=1e-9,
                abs_tol=1e-9
            ):
                raise ValueError(
                    f"Outdated statistics: {feature}"
                )


def main():

    print("=" * 60)
    print("AGENT IQ - TASK DIFFICULTY ESTIMATOR")
    print("=" * 60)

    tasks = load_json(TASKS_FILE)

    features = load_json(FEATURES_FILE)

    statistics_data = load_json(STATISTICS_FILE)

    validate_inputs(
        tasks,
        features,
        statistics_data
    )

    statistics = statistics_data[
        "feature_statistics"
    ]

    print("\nTotal benchmark tasks:", len(features))

    print("Input validation: PASSED")

    print("\n--- Feature Weights ---")

    for feature, weight in FEATURE_WEIGHTS.items():

        print(f"{feature}: {weight * 100:.0f}%")

    print("\nCalculating difficulty scores...")

    estimates = []

    for task in features:

        estimate = estimate_difficulty(
            task,
            statistics
        )

        estimates.append(estimate)

    scores = [
        task["difficulty_score"]
        for task in estimates
    ]

    easy_threshold = float(
        np.percentile(scores, 100 / 3)
    )

    hard_threshold = float(
        np.percentile(scores, 200 / 3)
    )

    print("\n--- Difficulty Thresholds ---")

    print(
        f"Easy: score <= {easy_threshold:.4f}"
    )

    print(
        f"Medium: score > {easy_threshold:.4f} "
        f"and <= {hard_threshold:.4f}"
    )

    print(
        f"Hard: score > {hard_threshold:.4f}"
    )

    for task in estimates:

        task["difficulty"] = classify_difficulty(
            task["difficulty_score"],
            easy_threshold,
            hard_threshold
        )

    distribution = Counter(
        task["difficulty"]
        for task in estimates
    )

    print("\n--- Difficulty Distribution ---")

    for category in ["easy", "medium", "hard"]:

        count = distribution[category]

        percentage = count / len(estimates) * 100

        print(
            f"{category.capitalize()}: "
            f"{count} tasks ({percentage:.2f}%)"
        )

    print("\n--- Difficulty Score Statistics ---")

    print(f"Minimum: {np.min(scores):.4f}")

    print(f"Maximum: {np.max(scores):.4f}")

    print(f"Mean: {np.mean(scores):.4f}")

    print(f"Median: {np.median(scores):.4f}")

    sorted_tasks = sorted(
        estimates,
        key=lambda task: (
            task["difficulty_score"],
            task["task_id"]
        )
    )

    print("\n--- Five Lowest Complexity Tasks ---")

    for task in sorted_tasks[:5]:

        print(
            f"{task['task_id']}: "
            f"{task['difficulty_score']:.4f} "
            f"({task['difficulty']})"
        )

    print("\n--- Five Highest Complexity Tasks ---")

    for task in reversed(sorted_tasks[-5:]):

        print(
            f"{task['task_id']}: "
            f"{task['difficulty_score']:.4f} "
            f"({task['difficulty']})"
        )

    print("\n--- First Five Task Estimates ---")

    for task in estimates[:5]:

        print("\nTask ID:", task["task_id"])

        print(
            "Difficulty Score:",
            f"{task['difficulty_score']:.4f}"
        )

        print(
            "Difficulty:",
            task["difficulty"]
        )

    output = {
        "method": "weighted_percentile_scaled_v1",

        "status": "provisional_heuristic",

        "total_tasks": len(estimates),

        "feature_weights": FEATURE_WEIGHTS,

        "normalization_statistics": {
            feature: statistics[feature]
            for feature in FEATURE_WEIGHTS
        },

        "difficulty_thresholds": {
            "easy_upper_bound": easy_threshold,
            "medium_upper_bound": hard_threshold
        },

        "difficulty_distribution": {
            category: distribution[category]
            for category in ["easy", "medium", "hard"]
        },

        "tasks": estimates
    }

    with OUTPUT_FILE.open(
        "w", encoding="utf-8"
    ) as file:

        json.dump(
            output,
            file,
            indent=4,
            ensure_ascii=False
        )

    print("\n" + "=" * 60)

    print("Difficulty estimates saved to:")

    print(OUTPUT_FILE)

    print("\nDIFFICULTY ESTIMATION SUCCESSFUL")

    print("=" * 60)


if __name__ == "__main__":
    main()
