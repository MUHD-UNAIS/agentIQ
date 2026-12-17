import json
from pathlib import Path
from collections import Counter


PROJECT_ROOT = Path(__file__).resolve().parents[1]

EVALUATIONS_DIR = PROJECT_ROOT / "results" / "evaluations"

OUTPUT_DIR = PROJECT_ROOT / "results" / "irt"

OUTPUT_FILE = OUTPUT_DIR / "response_records.json"


def load_json(path):
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def build_response_dataset():

    print("=" * 60)
    print("AGENT IQ - RESPONSE DATASET BUILDER")
    print("=" * 60)

    if not EVALUATIONS_DIR.exists():
        raise FileNotFoundError(
            f"Evaluation directory not found: {EVALUATIONS_DIR}"
        )

    responses = []
    skipped_ungraded = 0
    total_evaluations = 0

    for run_dir in sorted(EVALUATIONS_DIR.iterdir()):

        if not run_dir.is_dir():
            continue

        if run_dir.name.startswith("."):
            continue

        evaluation_file = run_dir / "evaluation.json"

        if not evaluation_file.exists():
            continue

        total_evaluations += 1

        evaluation = load_json(evaluation_file)

        # Only finalized, graded evaluations are usable.
        if evaluation.get("grading_status") != "graded":
            skipped_ungraded += 1
            continue

        grading_file = run_dir / "grading_result.json"

        if not grading_file.exists():
            raise FileNotFoundError(
                f"Missing grading result: {run_dir.name}"
            )

        grading = load_json(grading_file)

        score = grading["score"]

        # Verify evaluation identifiers.
        run_id = evaluation["run_id"]
        task_id = evaluation["task_id"]

        agent_name = evaluation["agent_result"]["agent_name"]

        if run_id != run_dir.name:
            raise ValueError("Evaluation directory ID mismatch")

        if grading["run_id"] != run_id:
            raise ValueError("Grading run ID mismatch")

        if grading["task_id"] != task_id:
            raise ValueError("Grading task ID mismatch")

        if grading["agent_name"] != agent_name:
            raise ValueError("Agent name mismatch")

        if score["run_id"] != run_id:
            raise ValueError("Score run ID mismatch")

        if score["task_id"] != task_id:
            raise ValueError("Score task ID mismatch")

        if score["status"] != "graded":
            raise ValueError("Invalid finalized score status")

        # Verify patch identity.
        if (
            evaluation["patch_sha256"]
            != grading["agent_patch_sha256"]
        ):
            raise ValueError("Agent patch hash mismatch")

        # Extract binary task correctness.
        correctness = score["binary_correctness"]

        if type(correctness) is not int or correctness not in (0, 1):
            raise ValueError(
                f"Invalid binary correctness: {correctness}"
            )

        if evaluation["binary_correctness"] != correctness:
            raise ValueError("Correctness score mismatch")

        resolved = score["resolved"]

        if type(resolved) is not bool:
            raise ValueError("Invalid resolved value")

        if int(resolved) != correctness:
            raise ValueError("Resolved and correctness mismatch")

        if evaluation["resolved"] is not resolved:
            raise ValueError("Evaluation resolved mismatch")

        # MockAgent responses are development data only.
        is_mock = agent_name.casefold() == "mockagent"

        response = {
            "run_id": run_id,
            "agent_name": agent_name,
            "task_id": task_id,
            "response": correctness,
            "resolved": resolved,
            "data_type": (
                "mock" if is_mock else "unreviewed"
            ),
            "calibration_eligible": False,
            "graded_at": evaluation.get("graded_at")
        }

        responses.append(response)

    # Identify repeated attempts without treating them
    # as independent calibration observations.
    attempt_counts = Counter(
        (record["agent_name"], record["task_id"])
        for record in responses
    )

    repeated_pairs = sum(
        count > 1 for count in attempt_counts.values()
    )

    agent_counts = Counter(
        record["agent_name"] for record in responses
    )

    response_counts = Counter(
        record["response"] for record in responses
    )

    mock_count = sum(
        record["data_type"] == "mock"
        for record in responses
    )

    unique_tasks = {
        record["task_id"] for record in responses
    }

    dataset = {
        "schema_version": 1,
        "total_evaluations": total_evaluations,
        "total_responses": len(responses),
        "skipped_ungraded": skipped_ungraded,
        "unique_agents": len(agent_counts),
        "unique_tasks": len(unique_tasks),
        "unique_agent_task_pairs": len(attempt_counts),
        "repeated_agent_task_pairs": repeated_pairs,
        "mock_responses": mock_count,
        "calibration_eligible_responses": 0,
        "responses": responses
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    with OUTPUT_FILE.open("w", encoding="utf-8") as file:
        json.dump(dataset, file, indent=4)

    print("\n--- Evaluation Summary ---")
    print(f"Total evaluations: {total_evaluations}")
    print(f"Graded responses: {len(responses)}")
    print(f"Skipped ungraded: {skipped_ungraded}")
    print(f"Unique agents: {len(agent_counts)}")
    print(f"Unique tasks: {len(unique_tasks)}")

    print("\n--- Agent Distribution ---")

    for agent, count in agent_counts.items():
        print(f"{agent}: {count} responses")

    print("\n--- Response Distribution ---")
    print(f"Correct responses (1): {response_counts[1]}")
    print(f"Incorrect responses (0): {response_counts[0]}")

    print("\n--- Attempt Validation ---")
    print(f"Unique agent-task pairs: {len(attempt_counts)}")
    print(f"Repeated agent-task pairs: {repeated_pairs}")

    print("\n--- Calibration Readiness ---")
    print(f"Mock responses: {mock_count}")
    print("Calibration eligible responses: 0")
    print("Empirical IRT calibration: PENDING")

    print("\n" + "=" * 60)
    print("Response dataset saved to:")
    print(OUTPUT_FILE)
    print("\nRESPONSE DATASET BUILD SUCCESSFUL")
    print("=" * 60)

    return dataset


if __name__ == "__main__":
    build_response_dataset()