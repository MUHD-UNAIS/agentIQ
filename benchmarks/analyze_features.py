
import json
from pathlib import Path
from collections import Counter

import numpy as np


DATA_DIR = Path(__file__).resolve().parent / "data"

FEATURES_FILE = DATA_DIR / "task_features.json"

STATISTICS_FILE = DATA_DIR / "feature_statistics.json"


FEATURE_NAMES = [
    "modified_files",
    "added_lines",
    "deleted_lines",
    "total_changed_lines",
    "patch_hunks",
    "test_files_changed",
    "test_changed_lines",
    "fail_to_pass_count",
    "pass_to_pass_count",
    "problem_word_count",
    "problem_character_count"
]


def calculate_statistics(values):

    values = np.array(values, dtype=float)

    return {
        "minimum": float(np.min(values)),
        "maximum": float(np.max(values)),
        "mean": float(np.mean(values)),
        "median": float(np.median(values)),
        "standard_deviation": float(np.std(values)),
        "percentile_25": float(np.percentile(values, 25)),
        "percentile_50": float(np.percentile(values, 50)),
        "percentile_75": float(np.percentile(values, 75)),
        "percentile_90": float(np.percentile(values, 90))
    }


def main():

    print("=" * 60)
    print("AGENT IQ - FEATURE DISTRIBUTION ANALYSIS")
    print("=" * 60)

    with FEATURES_FILE.open(
        "r", encoding="utf-8"
    ) as file:

        tasks = json.load(file)

    if not tasks:
        raise ValueError("No task features found")

    task_ids = [task["task_id"] for task in tasks]

    if len(task_ids) != len(set(task_ids)):
        raise ValueError("Duplicate task IDs found")

    print("\nTotal tasks analyzed:", len(tasks))

    statistics = {}

    print("\n--- Feature Statistics ---")

    for feature in FEATURE_NAMES:

        values = [task[feature] for task in tasks]

        stats = calculate_statistics(values)

        statistics[feature] = stats

        print("\n" + "-" * 60)

        print("Feature:", feature)

        for name, value in stats.items():
            print(f"{name}: {value:.2f}")

    # Analyze modified file distribution

    file_distribution = Counter(
        task["modified_files"] for task in tasks
    )

    print("\n--- Modified File Distribution ---")

    for count, frequency in sorted(
        file_distribution.items()
    ):

        percentage = frequency / len(tasks) * 100

        print(
            f"{count} file(s): "
            f"{frequency} tasks "
            f"({percentage:.2f}%)"
        )

    single_file_tasks = sum(
        task["modified_files"] == 1
        for task in tasks
    )

    multi_file_tasks = sum(
        task["modified_files"] > 1
        for task in tasks
    )

    zero_file_tasks = sum(
        task["modified_files"] == 0
        for task in tasks
    )

    print("\n--- Task Categories ---")

    print("Single-file tasks:", single_file_tasks)

    print("Multi-file tasks:", multi_file_tasks)

    print("Zero-file tasks:", zero_file_tasks)

    # Identify largest reference patches

    largest_tasks = sorted(
        tasks,
        key=lambda task: task["total_changed_lines"],
        reverse=True
    )[:5]

    print("\n--- Top Five Largest Reference Patches ---")

    for task in largest_tasks:

        print(
            f"{task['task_id']}: "
            f"{task['total_changed_lines']} changed lines, "
            f"{task['modified_files']} files"
        )

    # Save statistics for difficulty estimation

    output = {
        "total_tasks": len(tasks),

        "feature_statistics": statistics,

        "file_distribution": {
            str(count): frequency
            for count, frequency
            in sorted(file_distribution.items())
        },

        "single_file_tasks": single_file_tasks,

        "multi_file_tasks": multi_file_tasks,

        "zero_file_tasks": zero_file_tasks,

        "largest_reference_patches": [
            {
                "task_id": task["task_id"],
                "total_changed_lines":
                    task["total_changed_lines"],
                "modified_files":
                    task["modified_files"]
            }
            for task in largest_tasks
        ]
    }

    with STATISTICS_FILE.open(
        "w", encoding="utf-8"
    ) as file:

        json.dump(
            output,
            file,
            indent=4,
            ensure_ascii=False
        )

    print("\n" + "=" * 60)

    print("Statistics saved to:")

    print(STATISTICS_FILE)

    print("\nFEATURE ANALYSIS SUCCESSFUL")

    print("=" * 60)


if __name__ == "__main__":
    main()
