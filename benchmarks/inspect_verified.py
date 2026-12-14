
import json
from pathlib import Path
from collections import Counter

from datasets import load_dataset

from feature_extractor import analyze_patch


DATA_DIR = Path(__file__).resolve().parent / "data"

TASKS_FILE = DATA_DIR / "tasks.json"

OUTPUT_FILE = DATA_DIR / "multifile_candidates.json"


def main():

    print("=" * 60)
    print("AGENT IQ - MULTI-FILE BENCHMARK INSPECTION")
    print("=" * 60)

    # Load existing SWE-bench Lite tasks

    with TASKS_FILE.open(
        "r", encoding="utf-8"
    ) as file:

        existing_tasks = json.load(file)

    existing_ids = {
        task["task_id"]
        for task in existing_tasks
    }

    print("\nExisting benchmark tasks:",
          len(existing_ids))

    # Load SWE-bench Verified

    print("\nLoading SWE-bench Verified...")

    dataset = load_dataset(
        "SWE-bench/SWE-bench_Verified",
        split="test"
    )

    print("Total Verified tasks:", len(dataset))

    file_distribution = Counter()

    repository_distribution = Counter()

    candidates = []

    overlapping_tasks = 0

    single_file_tasks = 0

    multi_file_tasks = 0

    zero_file_tasks = 0

    print("\nAnalyzing reference patches...")

    for task in dataset:

        task_id = task["instance_id"]

        patch_features = analyze_patch(
            task["patch"]
        )

        modified_files = patch_features[
            "modified_files"
        ]

        file_distribution[modified_files] += 1

        if modified_files == 1:
            single_file_tasks += 1

        elif modified_files > 1:
            multi_file_tasks += 1

        else:
            zero_file_tasks += 1

        # Prevent duplicate benchmark tasks

        if task_id in existing_ids:

            overlapping_tasks += 1

            continue

        # Select potential multi-file tasks

        if modified_files > 1:

            candidates.append({
                "task_id": task_id,

                "source": "SWE-bench Verified",

                "repository": task["repo"],

                "base_commit": task["base_commit"],

                "modified_files": modified_files,

                "added_lines":
                    patch_features["added_lines"],

                "deleted_lines":
                    patch_features["deleted_lines"],

                "total_changed_lines":
                    patch_features[
                        "total_changed_lines"
                    ],

                "patch_hunks":
                    patch_features["hunks"]
            })

            repository_distribution[
                task["repo"]
            ] += 1

    print("\n--- Modified File Distribution ---")

    for count, frequency in sorted(
        file_distribution.items()
    ):

        print(
            f"{count} file(s): "
            f"{frequency} tasks"
        )

    print("\n--- Verified Task Categories ---")

    print("Single-file tasks:", single_file_tasks)

    print("Multi-file tasks:", multi_file_tasks)

    print("Zero-file tasks:", zero_file_tasks)

    print("\n--- Dataset Overlap ---")

    print("Existing Lite tasks:",
          len(existing_ids))

    print("Overlapping task IDs:",
          overlapping_tasks)

    print("New multi-file candidates:",
          len(candidates))

    print("\n--- Candidate Repository Distribution ---")

    for repo, count in (
        repository_distribution.most_common()
    ):

        print(f"{repo}: {count}")

    print("\n--- First Five Multi-file Candidates ---")

    for task in candidates[:5]:

        print("\n" + "-" * 60)

        print("Task ID:", task["task_id"])

        print("Repository:", task["repository"])

        print("Modified Files:",
              task["modified_files"])

        print("Changed Lines:",
              task["total_changed_lines"])

        print("Patch Hunks:",
              task["patch_hunks"])

    candidate_ids = [
        task["task_id"]
        for task in candidates
    ]

    if len(candidate_ids) != len(set(candidate_ids)):
        raise ValueError("Duplicate candidate IDs")

    with OUTPUT_FILE.open(
        "w", encoding="utf-8"
    ) as file:

        json.dump(
            candidates,
            file,
            indent=4,
            ensure_ascii=False
        )

    print("\n" + "=" * 60)

    print("Total multi-file candidates:",
          len(candidates))

    print("Potential combined task pool:",
          len(existing_ids) + len(candidates))

    print("\nCandidates saved to:")

    print(OUTPUT_FILE)

    print("\nMULTI-FILE INSPECTION SUCCESSFUL")

    print("=" * 60)


if __name__ == "__main__":
    main()
