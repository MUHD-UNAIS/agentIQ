
import json

from pathlib import Path
from collections import Counter
from statistics import mean, median, pstdev

from task_model import Capability


PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATA_DIR = PROJECT_ROOT / "benchmarks" / "data"

DOCS_DIR = PROJECT_ROOT / "docs"

REPORT_FILE = DOCS_DIR / "benchmark_annotation_summary.md"

REVIEW_FILE = DATA_DIR / "manual_annotation_review.json"

CAPABILITIES = [item.value for item in Capability]

DIFFICULTIES = ["easy", "medium", "hard"]


def load_json(filename):
    with (DATA_DIR / filename).open(
        "r", encoding="utf-8"
    ) as file:
        return json.load(file)


def percentage(count, total):
    return f"{count / total * 100:.2f}%"


def main():

    print("=" * 60)
    print("AGENT IQ - ANNOTATION REPORT GENERATOR")
    print("=" * 60)

    tasks = load_json("tasks.json")

    validation = load_json(
        "annotation_validation_report.json"
    )

    difficulty_data = load_json(
        "difficulty_estimates.json"
    )

    total = len(tasks)

    if total == 0:
        raise ValueError("No benchmark tasks found")

    if validation["automated_validation"] != "passed":
        raise ValueError("Annotation validation required")

    if validation["total_tasks"] != total:
        raise ValueError("Validation task count mismatch")

    task_index = {
        task["task_id"]: task
        for task in tasks
    }

    if len(task_index) != total:
        raise ValueError("Duplicate task IDs")

    print("\nTotal benchmark tasks:", total)

    # Dataset and repository distribution

    source_counts = Counter(
        task["source"] for task in tasks
    )

    repository_counts = Counter(
        task["repository"]["name"]
        for task in tasks
    )

    difficulty_counts = Counter(
        task["metadata"]["difficulty"]
        for task in tasks
    )

    capability_counts = Counter()

    matrix = {
        capability: {
            difficulty: 0
            for difficulty in DIFFICULTIES
        }
        for capability in CAPABILITIES
    }

    scores = []

    source_difficulty = {
        source: {
            difficulty: 0
            for difficulty in DIFFICULTIES
        }
        for source in source_counts
    }

    # Calculate annotation statistics

    for task in tasks:

        metadata = task["metadata"]

        difficulty = metadata["difficulty"]

        scores.append(
            metadata["difficulty_score"]
        )

        source_difficulty[
            task["source"]
        ][difficulty] += 1

        for capability in metadata["capabilities"]:

            capability_counts[capability] += 1

            matrix[capability][difficulty] += 1

    # Check consistency with validation report

    if (
        dict(difficulty_counts)
        != validation["difficulty_distribution"]
    ):
        raise ValueError("Difficulty distribution mismatch")

    if (
        dict(capability_counts)
        != validation["capability_distribution"]
    ):
        raise ValueError("Capability distribution mismatch")

    if matrix != validation["capability_difficulty_matrix"]:
        raise ValueError("Capability matrix mismatch")

    print("Report data validation: PASSED")

    # Create a persistent manual review worksheet

    sample = validation["manual_review_sample"]

    review_ids = {
        task["task_id"] for task in sample
    }

    if not review_ids.issubset(task_index):
        raise ValueError("Unknown manual review task")

    if len(review_ids) != len(sample):
        raise ValueError("Duplicate manual review task")

    if not REVIEW_FILE.exists():

        review_records = []

        for item in sample:

            review_records.append({
                **item,
                "review_status": "pending",
                "reviewer": "",
                "difficulty_reasonable": None,
                "bug_localization_suitable": None,
                "patch_correctness_suitable": None,
                "multi_file_coordination_suitable": None,
                "test_suite_reasoning_suitable": None,
                "suggested_difficulty": None,
                "suggested_capabilities": None,
                "review_notes": ""
            })

        with REVIEW_FILE.open(
            "w", encoding="utf-8"
        ) as file:

            json.dump(
                review_records,
                file,
                indent=4,
                ensure_ascii=False
            )

        print("Manual review worksheet created.")

    else:

        print("Existing manual review worksheet preserved.")

    review_records = load_json(
        "manual_annotation_review.json"
    )

    if (
        len(review_records) != len(sample)
        or {item["task_id"] for item in review_records}
        != review_ids
    ):
        raise ValueError("Manual review sample mismatch")

    reviewed_count = sum(
        item["review_status"] == "reviewed"
        for item in review_records
    )

    # Generate Markdown report

    lines = [
        "# Agent IQ - Benchmark Annotation Report",
        "",
        "## 1. Dataset Overview",
        "",
        f"- Total benchmark tasks: {total}",
        f"- Total repositories: {len(repository_counts)}",
        f"- Benchmark datasets: {len(source_counts)}",
        f"- Capability dimensions: {len(CAPABILITIES)}",
        "- Annotation status: Provisional",
        "- Automated validation: Passed",
        "- Original data preservation: "
        + validation["original_data_preservation"],
        "",
        "## 2. Dataset Sources",
        "",
        "| Dataset | Tasks | Percentage |",
        "|---|---:|---:|"
    ]

    for source, count in source_counts.items():

        lines.append(
            f"| {source} | {count} | "
            f"{percentage(count, total)} |"
        )

    lines.extend([
        "",
        "## 3. Difficulty Distribution",
        "",
        "| Difficulty | Tasks | Percentage |",
        "|---|---:|---:|"
    ])

    for difficulty in DIFFICULTIES:

        count = difficulty_counts[difficulty]

        lines.append(
            f"| {difficulty.capitalize()} | {count} | "
            f"{percentage(count, total)} |"
        )

    thresholds = difficulty_data["difficulty_thresholds"]

    lines.extend([
        "",
        "### Difficulty Score Statistics",
        "",
        f"- Minimum: {min(scores):.4f}",
        f"- Maximum: {max(scores):.4f}",
        f"- Mean: {mean(scores):.4f}",
        f"- Median: {median(scores):.4f}",
        f"- Standard deviation: {pstdev(scores):.4f}",
        f"- Easy upper bound: "
        f"{thresholds['easy_upper_bound']:.4f}",
        f"- Medium upper bound: "
        f"{thresholds['medium_upper_bound']:.4f}",
        "",
        "## 4. Capability Distribution",
        "",
        "| Capability | Tasks | Coverage |",
        "|---|---:|---:|"
    ])

    for capability in CAPABILITIES:

        count = capability_counts[capability]

        lines.append(
            f"| {capability} | {count} | "
            f"{percentage(count, total)} |"
        )

    lines.extend([
        "",
        "## 5. Capability-Difficulty Matrix",
        "",
        "| Capability | Easy | Medium | Hard |",
        "|---|---:|---:|---:|"
    ])

    for capability, counts in matrix.items():

        lines.append(
            f"| {capability} | "
            f"{counts['easy']} | "
            f"{counts['medium']} | "
            f"{counts['hard']} |"
        )

    lines.extend([
        "",
        "## 6. Source-Difficulty Distribution",
        "",
        "| Dataset | Easy | Medium | Hard |",
        "|---|---:|---:|---:|"
    ])

    for source, counts in source_difficulty.items():

        lines.append(
            f"| {source} | "
            f"{counts['easy']} | "
            f"{counts['medium']} | "
            f"{counts['hard']} |"
        )

    lines.extend([
        "",
        "## 7. Repository Distribution",
        "",
        "| Repository | Tasks | Percentage |",
        "|---|---:|---:|"
    ])

    for repo, count in repository_counts.most_common():

        lines.append(
            f"| {repo} | {count} | "
            f"{percentage(count, total)} |"
        )

    lines.extend([
        "",
        "## 8. Coverage Gaps",
        ""
    ])

    for gap in validation["coverage_gaps"]:

        lines.append(
            f"- No {gap['difficulty']} tasks for "
            f"{gap['capability']}."
        )

    lines.extend([
        "",
        "## 9. Manual Annotation Review",
        "",
        f"- Selected review tasks: {len(sample)}",
        f"- Recorded as reviewed: {reviewed_count}",
        f"- Remaining: {len(sample) - reviewed_count}",
        "",
        "## 10. Methodology and Limitations",
        "",
        "- Difficulty scores are heuristic estimates.",
        "- Difficulty categories are relative to the task pool.",
        "- Capability labels are provisional.",
        "- Multi-file patches do not necessarily require "
        "multi-file coordination.",
        "- Test counts do not independently establish "
        "test-suite reasoning ability.",
        "- IRT difficulty and discrimination are not calibrated.",
        "- Automated validation checks consistency, "
        "not scientific measurement validity.",
        "- Actual agent evaluations are not yet completed.",
        "- Runtime environments still require verification.",
        ""
    ])

    DOCS_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    REPORT_FILE.write_text(
        "\n".join(lines),
        encoding="utf-8"
    )

    # Display final statistics

    print("\n--- Benchmark Summary ---")

    print("Total tasks:", total)

    print("Total repositories:", len(repository_counts))

    print("Dataset sources:", len(source_counts))

    print("\n--- Difficulty Distribution ---")

    for difficulty in DIFFICULTIES:

        print(
            f"{difficulty.capitalize()}: "
            f"{difficulty_counts[difficulty]}"
        )

    print("\n--- Capability Distribution ---")

    for capability in CAPABILITIES:

        print(
            f"{capability}: "
            f"{capability_counts[capability]}"
        )

    print("\n--- Source-Difficulty Matrix ---")

    for source, counts in source_difficulty.items():

        print(
            f"{source}: "
            f"Easy={counts['easy']}, "
            f"Medium={counts['medium']}, "
            f"Hard={counts['hard']}"
        )

    print("\n--- Manual Review ---")

    print("Selected tasks:", len(sample))

    print("Reviewed tasks:", reviewed_count)

    print(
        "Pending tasks:",
        len(sample) - reviewed_count
    )

    print(
        "Coverage gaps:",
        len(validation["coverage_gaps"])
    )

    print("\nSummary report saved to:")
    print(REPORT_FILE)

    print("\nManual review worksheet:")
    print(REVIEW_FILE)

    print("\n" + "=" * 60)

    print("ANNOTATION REPORT GENERATION SUCCESSFUL")

    print("=" * 60)


if __name__ == "__main__":
    main()
