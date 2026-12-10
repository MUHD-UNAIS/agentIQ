
from datasets import load_dataset


def main():
    print("Loading SWE-bench Lite dataset...")

    dataset = load_dataset(
        "princeton-nlp/SWE-bench_Lite",
        split="test"
    )

    print("\nDataset loaded successfully!")
    print("Total tasks:", len(dataset))

    print("\nAvailable fields:")
    print(dataset.column_names)

    first_task = dataset[0]

    print("\n--- Sample Benchmark Task ---")
    print("Task ID:", first_task["instance_id"])
    print("Repository:", first_task["repo"])
    print("Base Commit:", first_task["base_commit"])

    print("\nProblem Description:")
    print(first_task["problem_statement"])


if __name__ == "__main__":
    main()
