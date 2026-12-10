
import json
from collections import Counter
from datasets import load_dataset


def parse_tests(value):
    if isinstance(value, str):
        return json.loads(value)
    return value


def main():
    dataset = load_dataset(
        "princeton-nlp/SWE-bench_Lite",
        split="test"
    )

    print("=" * 60)
    print("AGENT IQ - BENCHMARK DATASET ANALYSIS")
    print("=" * 60)

    print("\nTotal tasks:", len(dataset))

    # Count tasks in each repository
    repo_counts = Counter(dataset["repo"])

    print("Total repositories:", len(repo_counts))

    print("\n--- Repository Distribution ---")

    for repo, count in repo_counts.most_common():
        print(f"{repo}: {count} tasks")

    # Inspect the first five tasks
    print("\n--- Sample Benchmark Tasks ---")

    for index, task in enumerate(dataset.select(range(5)), 1):

        fail_to_pass = parse_tests(task["FAIL_TO_PASS"])
        pass_to_pass = parse_tests(task["PASS_TO_PASS"])

        print("\n" + "-" * 60)
        print(f"Task {index}")
        print("-" * 60)

        print("Task ID:", task["instance_id"])
        print("Repository:", task["repo"])
        print("Version:", task["version"])
        print("Base Commit:", task["base_commit"])

        print("Problem Title:")
        print(task["problem_statement"].splitlines()[0])

        print("Reference Patch Lines:",
              len(task["patch"].splitlines()))

        print("Test Patch Lines:",
              len(task["test_patch"].splitlines()))

        print("FAIL_TO_PASS Tests:", len(fail_to_pass))
        print("PASS_TO_PASS Tests:", len(pass_to_pass))

    print("\nDataset inspection completed!")


if __name__ == "__main__":
    main()
