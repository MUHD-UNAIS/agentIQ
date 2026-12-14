
import json
from pathlib import Path


DATA_DIR = Path(__file__).resolve().parent / "data"

TASKS_FILE = DATA_DIR / "tasks.json"

FEATURES_FILE = DATA_DIR / "task_features.json"


def analyze_patch(patch):

    modified_files = 0
    added_lines = 0
    deleted_lines = 0
    hunks = 0

    inside_hunk = False

    for line in patch.splitlines():

        if line.startswith("diff --git "):
            modified_files += 1
            inside_hunk = False

        elif line.startswith("@@ "):
            hunks += 1
            inside_hunk = True

        elif inside_hunk and line.startswith("+"):
            added_lines += 1

        elif inside_hunk and line.startswith("-"):
            deleted_lines += 1

    return {
        "modified_files": modified_files,
        "added_lines": added_lines,
        "deleted_lines": deleted_lines,
        "total_changed_lines": (
            added_lines + deleted_lines
        ),
        "hunks": hunks
    }


def extract_features(task):

    grading = task["grading"]

    reference_patch = grading["reference_patch"]

    test_patch = grading["test_patch"]

    problem = task["problem_statement"]

    patch_features = analyze_patch(reference_patch)

    test_features = analyze_patch(test_patch)

    return {
        "task_id": task["task_id"],

        "repository": task["repository"]["name"],

        "modified_files": patch_features[
            "modified_files"
        ],

        "added_lines": patch_features[
            "added_lines"
        ],

        "deleted_lines": patch_features[
            "deleted_lines"
        ],

        "total_changed_lines": patch_features[
            "total_changed_lines"
        ],

        "patch_hunks": patch_features["hunks"],

        "test_files_changed": test_features[
            "modified_files"
        ],

        "test_changed_lines": test_features[
            "total_changed_lines"
        ],

        "fail_to_pass_count": len(
            grading["fail_to_pass"]
        ),

        "pass_to_pass_count": len(
            grading["pass_to_pass"]
        ),

        "problem_word_count": len(
            problem.split()
        ),

        "problem_character_count": len(problem)
    }


def main():

    print("=" * 60)
    print("AGENT IQ - TASK FEATURE EXTRACTOR")
    print("=" * 60)

    with TASKS_FILE.open(
        "r", encoding="utf-8"
    ) as file:
        tasks = json.load(file)

    print("\nTotal benchmark tasks:", len(tasks))

    print("\nExtracting task complexity features...")

    all_features = []

    for task in tasks:

        features = extract_features(task)

        all_features.append(features)

    with FEATURES_FILE.open(
        "w", encoding="utf-8"
    ) as file:

        json.dump(
            all_features,
            file,
            indent=4,
            ensure_ascii=False
        )

    print("\nFeature extraction completed!")
    print("Total tasks processed:", len(all_features))

    print("\n--- First Five Tasks ---")

    for features in all_features[:5]:

        print("\n" + "-" * 60)

        print("Task ID:", features["task_id"])

        print("Modified Files:",
              features["modified_files"])

        print("Added Lines:",
              features["added_lines"])

        print("Deleted Lines:",
              features["deleted_lines"])

        print("Total Changed Lines:",
              features["total_changed_lines"])

        print("Patch Hunks:",
              features["patch_hunks"])

        print("Test Files Changed:",
              features["test_files_changed"])

        print("FAIL_TO_PASS Tests:",
              features["fail_to_pass_count"])

        print("PASS_TO_PASS Tests:",
              features["pass_to_pass_count"])

        print("Problem Word Count:",
              features["problem_word_count"])

    print("\n" + "=" * 60)

    print("Features saved to:")
    print(FEATURES_FILE)

    print("\nFEATURE EXTRACTION SUCCESSFUL")

    print("=" * 60)


if __name__ == "__main__":
    main()
