import json
import math
import statistics

from pathlib import Path
from collections import Counter


PROJECT_ROOT = Path(__file__).resolve().parents[1]

TASKS_FILE = (
    PROJECT_ROOT / "benchmarks" / "data" / "tasks.json"
)

RESPONSES_FILE = (
    PROJECT_ROOT / "results" / "irt" / "response_records.json"
)

OUTPUT_FILE = (
    PROJECT_ROOT / "results" / "irt" / "task_parameters.json"
)

VALID_DIFFICULTIES = {
    "easy",
    "medium",
    "hard"
}

VALID_CAPABILITIES = {
    "bug_localization",
    "patch_correctness",
    "multi_file_coordination",
    "test_suite_reasoning"
}


def load_json(path):

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def load_tasks():

    data = load_json(TASKS_FILE)

    if isinstance(data, list):
        return data

    if isinstance(data, dict):
        if isinstance(data.get("tasks"), list):
            return data["tasks"]

    raise ValueError("Unsupported task repository format")


def prepare_parameters():

    print("=" * 60)
    print("AGENT IQ - IRT TASK PARAMETER PREPARATION")
    print("=" * 60)

    tasks = load_tasks()

    print(f"\nTotal benchmark tasks: {len(tasks)}")

    if not tasks:
        raise ValueError("Task repository is empty")

    processed_tasks = []
    task_ids = set()

    # Stage 1: Validate task annotations.
    for task in tasks:

        task_id = (
            task.get("task_id")
            or task.get("instance_id")
        )

        if not task_id:
            raise ValueError("Missing task ID")

        if task_id in task_ids:
            raise ValueError(
                f"Duplicate task ID: {task_id}"
            )

        task_ids.add(task_id)

        metadata = task.get("metadata", task)

        difficulty = metadata.get("difficulty")

        difficulty_score = metadata.get("difficulty_score")

        capabilities = metadata.get("capabilities")

        if difficulty not in VALID_DIFFICULTIES:
            raise ValueError(
                f"Invalid difficulty for {task_id}"
            )

        if (
            type(difficulty_score) not in (int, float)
            or not math.isfinite(difficulty_score)
            or difficulty_score < 0
        ):
            raise ValueError(
                f"Invalid difficulty score for {task_id}"
            )

        if (
            not isinstance(capabilities, list)
            or not capabilities
        ):
            raise ValueError(
                f"Missing capabilities for {task_id}"
            )

        if not set(capabilities).issubset(
            VALID_CAPABILITIES
        ):
            raise ValueError(
                f"Invalid capabilities for {task_id}"
            )

        # Log transformation reduces the influence
        # of very large heuristic difficulty scores.
        transformed_score = math.log1p(
            difficulty_score
        )

        processed_tasks.append({
            "task_id": task_id,
            "difficulty": difficulty,
            "difficulty_score": difficulty_score,
            "transformed_score": transformed_score,
            "capabilities": capabilities
        })

    print("Task annotation validation: PASSED")

    # Stage 2: Calculate normalization statistics.
    transformed_scores = [
        task["transformed_score"]
        for task in processed_tasks
    ]

    mean_score = statistics.mean(
        transformed_scores
    )

    std_score = statistics.pstdev(
        transformed_scores
    )

    if std_score == 0:
        raise ValueError(
            "Difficulty scores have zero variance"
        )

    print("\n--- Normalization Statistics ---")
    print(f"Mean: {mean_score:.6f}")
    print(f"Standard deviation: {std_score:.6f}")

    parameters = []

    # Stage 3: Initialize IRT item parameters.
    for task in processed_tasks:

        b = (
            task["transformed_score"] - mean_score
        ) / std_score

        parameter = {
            "task_id": task["task_id"],
            "difficulty": task["difficulty"],
            "original_difficulty_score": (
                task["difficulty_score"]
            ),
            "capabilities": task["capabilities"],
            "irt_parameters": {
                "a": 1.0,
                "b": round(b, 6)
            },
            "parameter_status": "provisional",
            "empirically_calibrated": False
        }

        parameters.append(parameter)

    # Stage 4: Verify difficulty ordering.
    ordered_parameters = sorted(
        parameters,
        key=lambda item: item[
            "original_difficulty_score"
        ]
    )

    b_values = [
        item["irt_parameters"]["b"]
        for item in ordered_parameters
    ]

    if any(
        first > second
        for first, second in zip(
            b_values, b_values[1:]
        )
    ):
        raise ValueError(
            "IRT difficulty ordering is invalid"
        )

    print("\nDifficulty ordering: PASSED")

    # Stage 5: Validate existing response task IDs.
    response_data = load_json(RESPONSES_FILE)

    responses = response_data["responses"]

    for response in responses:

        if response["task_id"] not in task_ids:
            raise ValueError(
                "Response references unknown task: "
                + response["task_id"]
            )

    print("Response task ID validation: PASSED")

    # Stage 6: Calculate distributions.
    difficulty_counts = Counter(
        item["difficulty"]
        for item in parameters
    )

    capability_counts = Counter(
        capability
        for item in parameters
        for capability in item["capabilities"]
    )

    print("\n--- Difficulty Distribution ---")

    for difficulty in ("easy", "medium", "hard"):
        print(
            f"{difficulty.capitalize()}: "
            f"{difficulty_counts[difficulty]}"
        )

    print("\n--- Capability Distribution ---")

    for capability, count in sorted(
        capability_counts.items()
    ):
        print(f"{capability}: {count}")

    print("\n--- IRT Parameter Statistics ---")
    print("Initial discrimination (a): 1.0")
    print(f"Minimum difficulty (b): {min(b_values):.6f}")
    print(f"Maximum difficulty (b): {max(b_values):.6f}")
    print(
        f"Mean difficulty (b): "
        f"{statistics.mean(b_values):.6f}"
    )
    print(
        f"Standard deviation (b): "
        f"{statistics.pstdev(b_values):.6f}"
    )

    print("\n--- First Five Task Parameters ---")

    for parameter in parameters[:5]:

        print(
            f"\nTask ID: {parameter['task_id']}"
        )

        print(
            f"Difficulty: {parameter['difficulty']}"
        )

        print(
            f"Original score: "
            f"{parameter['original_difficulty_score']}"
        )

        print(
            f"Discrimination (a): "
            f"{parameter['irt_parameters']['a']}"
        )

        print(
            f"Difficulty (b): "
            f"{parameter['irt_parameters']['b']}"
        )

    # Stage 7: Save parameter repository.
    result = {
        "schema_version": 1,
        "model": "2PL",
        "initialization_method": {
            "difficulty": "log1p_population_z_score",
            "discrimination": "fixed_initial_value",
            "initial_discrimination": 1.0,
            "transformed_mean": mean_score,
            "transformed_standard_deviation": std_score
        },
        "total_tasks": len(parameters),
        "provisional_tasks": len(parameters),
        "calibrated_tasks": 0,
        "difficulty_distribution": dict(
            difficulty_counts
        ),
        "capability_distribution": dict(
            capability_counts
        ),
        "items": parameters
    }

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with OUTPUT_FILE.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(result, file, indent=4)

    print("\n--- Calibration Status ---")
    print(f"Provisional tasks: {len(parameters)}")
    print("Empirically calibrated tasks: 0")

    print("\n" + "=" * 60)

    print("IRT parameters saved to:")
    print(OUTPUT_FILE)

    print("\nIRT PARAMETER PREPARATION SUCCESSFUL")

    print("=" * 60)

    return result


if __name__ == "__main__":
    prepare_parameters()