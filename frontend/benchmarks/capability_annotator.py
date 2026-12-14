
import json
from pathlib import Path
from collections import Counter

from feature_extractor import extract_features


DATA_DIR = Path(__file__).resolve().parent / "data"

TASKS_FILE = DATA_DIR / "tasks.json"

FEATURES_FILE = DATA_DIR / "task_features.json"

OUTPUT_FILE = DATA_DIR / "capability_annotations.json"


CAPABILITIES = [
    "bug_localization",
    "patch_correctness",
    "multi_file_coordination",
    "test_suite_reasoning"
]


# Initial annotation thresholds

RULES = {
    "multi_file_minimum": 2,
    "reasoning_minimum_bug_fix_tests": 2,
    "reasoning_minimum_test_files": 2,
    "reasoning_minimum_test_changed_lines": 31
}


def load_json(path):

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def annotate_capabilities(task, features):

    capabilities = []

    evidence = {}

    # 1. Bug localization

    if task["problem_statement"].strip():

        capabilities.append("bug_localization")

        evidence["bug_localization"] = [
            "Contains a software issue description"
        ]

    # 2. Patch correctness

    if features["fail_to_pass_count"] >= 1:

        capabilities.append("patch_correctness")

        evidence["patch_correctness"] = [
            f"{features['fail_to_pass_count']} "
            "bug-fix tests",
            f"{features['pass_to_pass_count']} "
            "regression tests"
        ]

    # 3. Multi-file coordination

    if (
        features["modified_files"]
        >= RULES["multi_file_minimum"]
    ):

        capabilities.append(
            "multi_file_coordination"
        )

        evidence["multi_file_coordination"] = [
            f"Reference patch modifies "
            f"{features['modified_files']} files"
        ]

    # 4. Test-suite reasoning

    reasoning_evidence = []

    if (
        features["fail_to_pass_count"]
        >= RULES["reasoning_minimum_bug_fix_tests"]
    ):

        reasoning_evidence.append(
            f"{features['fail_to_pass_count']} "
            "bug-fix tests"
        )

    if (
        features["test_files_changed"]
        >= RULES["reasoning_minimum_test_files"]
    ):

        reasoning_evidence.append(
            f"{features['test_files_changed']} "
            "modified test files"
        )

    if (
        features["test_changed_lines"]
        >= RULES["reasoning_minimum_test_changed_lines"]
    ):

        reasoning_evidence.append(
            f"{features['test_changed_lines']} "
            "test patch changed lines"
        )

    if reasoning_evidence:

        capabilities.append(
            "test_suite_reasoning"
        )

        evidence["test_suite_reasoning"] = (
            reasoning_evidence
        )

    return {
        "task_id": task["task_id"],

        "repository": task["repository"]["name"],

        "source": task["source"],

        "capabilities": capabilities,

        "capability_count": len(capabilities),

        "evidence": evidence,

        "annotation_status": "provisional",

        "review_required": True
    }


def validate_inputs(tasks, features):

    if not tasks:
        raise ValueError("No benchmark tasks found")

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

    features_by_id = {
        task["task_id"]: task
        for task in features
    }

    # Check that stored features are up to date

    for task in tasks:

        task_id = task["task_id"]

        expected = extract_features(task)

        actual = features_by_id[task_id]

        if actual != expected:

            raise ValueError(
                f"Outdated features: {task_id}"
            )

    return features_by_id


def main():

    print("=" * 60)
    print("AGENT IQ - TASK CAPABILITY ANNOTATOR")
    print("=" * 60)

    tasks = load_json(TASKS_FILE)

    features = load_json(FEATURES_FILE)

    features_by_id = validate_inputs(
        tasks,
        features
    )

    print("\nTotal benchmark tasks:", len(tasks))

    print("Input validation: PASSED")

    print("\n--- Annotation Rules ---")

    for rule, value in RULES.items():
        print(f"{rule}: {value}")

    print("\nAnnotating benchmark capabilities...")

    annotations = []

    for task in tasks:

        task_features = features_by_id[
            task["task_id"]
        ]

        annotation = annotate_capabilities(
            task,
            task_features
        )

        annotations.append(annotation)

    # Validate generated capability labels

    for annotation in annotations:

        labels = annotation["capabilities"]

        if not labels:
            raise ValueError(
                f"No capabilities assigned: "
                f"{annotation['task_id']}"
            )

        if len(labels) != len(set(labels)):
            raise ValueError("Duplicate capability labels")

        if not set(labels).issubset(CAPABILITIES):
            raise ValueError("Unknown capability label")

        if set(annotation["evidence"]) != set(labels):
            raise ValueError("Missing capability evidence")

    # Calculate capability distribution

    distribution = Counter()

    for annotation in annotations:

        distribution.update(
            annotation["capabilities"]
        )

    print("\n--- Capability Distribution ---")

    for capability in CAPABILITIES:

        count = distribution[capability]

        percentage = count / len(tasks) * 100

        print(
            f"{capability}: "
            f"{count} tasks ({percentage:.2f}%)"
        )

    # Calculate number of capabilities per task

    count_distribution = Counter(
        annotation["capability_count"]
        for annotation in annotations
    )

    print("\n--- Capabilities Per Task ---")

    for count, frequency in sorted(
        count_distribution.items()
    ):

        print(
            f"{count} capabilities: "
            f"{frequency} tasks"
        )

    # Calculate capability combinations

    combinations = Counter(
        " + ".join(annotation["capabilities"])
        for annotation in annotations
    )

    print("\n--- Capability Combinations ---")

    for combination, count in (
        combinations.most_common()
    ):

        print(f"{combination}: {count}")

    # Display sample annotations

    print("\n--- First Five Task Annotations ---")

    for annotation in annotations[:5]:

        print("\n" + "-" * 60)

        print("Task ID:", annotation["task_id"])

        print(
            "Capabilities:",
            ", ".join(annotation["capabilities"])
        )

        print("Evidence:")

        for capability, reasons in (
            annotation["evidence"].items()
        ):

            print(f"  {capability}:")

            for reason in reasons:
                print(f"    - {reason}")

    # Display multi-file samples

    print("\n--- First Five Multi-file Tasks ---")

    multi_file_tasks = [
        annotation
        for annotation in annotations
        if "multi_file_coordination"
        in annotation["capabilities"]
    ]

    for annotation in multi_file_tasks[:5]:

        print(
            f"{annotation['task_id']}: "
            f"{', '.join(annotation['capabilities'])}"
        )

    # Save annotations

    output = {
        "method": "rule_based_multilabel_v1",

        "status": "provisional_heuristic",

        "total_tasks": len(annotations),

        "annotation_rules": RULES,

        "capability_distribution": {
            capability: distribution[capability]
            for capability in CAPABILITIES
        },

        "capabilities_per_task": dict(
            count_distribution
        ),

        "capability_combinations": dict(
            combinations
        ),

        "tasks": annotations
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

    print("Total annotated tasks:", len(annotations))

    print("\nCapability annotations saved to:")

    print(OUTPUT_FILE)

    print("\nCAPABILITY ANNOTATION SUCCESSFUL")

    print("=" * 60)


if __name__ == "__main__":
    main()
