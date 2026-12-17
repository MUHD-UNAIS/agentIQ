import json

from pathlib import Path
from collections import Counter, defaultdict

from engine.irt_model import probability_correct

from engine.capability_estimator import CAPABILITIES


PROJECT_ROOT = Path(__file__).resolve().parents[1]

IRT_DIR = PROJECT_ROOT / "results" / "irt"

OUTPUT_FILE = (
    IRT_DIR / "calibration_readiness_report.json"
)


def load_json(path):

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def validate_items(parameter_data):

    items = parameter_data["items"]

    if not items:
        raise ValueError("No benchmark items available")

    if len(items) != parameter_data["total_tasks"]:
        raise ValueError("Benchmark item count mismatch")

    task_ids = set()

    for item in items:

        task_id = item["task_id"]

        if task_id in task_ids:
            raise ValueError(
                f"Duplicate task ID: {task_id}"
            )

        task_ids.add(task_id)

        parameters = item["irt_parameters"]

        probability_correct(
            0,
            parameters["a"],
            parameters["b"]
        )

        if not item["capabilities"]:
            raise ValueError(
                f"Missing capabilities: {task_id}"
            )

        if not set(item["capabilities"]).issubset(
            CAPABILITIES
        ):
            raise ValueError(
                f"Unknown capability: {task_id}"
            )

    return task_ids


def validate_responses(response_data, task_ids):

    responses = response_data["responses"]

    if len(responses) != response_data["total_responses"]:
        raise ValueError("Response count mismatch")

    run_ids = set()

    for response in responses:

        run_id = response["run_id"]

        if run_id in run_ids:
            raise ValueError(
                f"Duplicate evaluation ID: {run_id}"
            )

        run_ids.add(run_id)

        if response["task_id"] not in task_ids:
            raise ValueError(
                "Response references unknown benchmark task"
            )

        correctness = response["response"]

        if (
            type(correctness) is not int
            or correctness not in (0, 1)
        ):
            raise ValueError("Invalid binary response")

        if response["data_type"] not in (
            "mock",
            "synthetic",
            "unreviewed"
        ):
            raise ValueError("Unknown response data type")

        # Current schema cannot authorize empirical
        # calibration. Future reviewed data will require
        # a separate eligibility protocol.
        if response["calibration_eligible"] is not False:

            raise ValueError(
                "Unauthorized calibration eligibility"
            )

    return responses


def analyze_capability_coverage(items):

    coverage = {
        capability: {
            "easy": 0,
            "medium": 0,
            "hard": 0
        }
        for capability in CAPABILITIES
    }

    capability_task_ids = {
        capability: set()
        for capability in CAPABILITIES
    }

    for item in items:

        difficulty = item["difficulty"]

        for capability in item["capabilities"]:

            coverage[capability][difficulty] += 1

            capability_task_ids[capability].add(
                item["task_id"]
            )

    gaps = []

    for capability, counts in coverage.items():

        for difficulty, count in counts.items():

            if count == 0:

                gaps.append({
                    "capability": capability,
                    "difficulty": difficulty
                })

    identical_groups = defaultdict(list)

    for capability, task_ids in (
        capability_task_ids.items()
    ):

        if task_ids:

            identical_groups[
                tuple(sorted(task_ids))
            ].append(capability)

    identical_coverage = [
        capabilities
        for capabilities in identical_groups.values()
        if len(capabilities) > 1
    ]

    return coverage, gaps, identical_coverage


def main():

    print("=" * 60)
    print("AGENT IQ - CALIBRATION READINESS CHECK")
    print("=" * 60)

    parameter_data = load_json(
        IRT_DIR / "task_parameters.json"
    )

    response_data = load_json(
        IRT_DIR / "response_records.json"
    )

    simulation_data = load_json(
        IRT_DIR / "synthetic_validation_report.json"
    )

    # Stage 1: Verify existing IRT artifacts.
    items = parameter_data["items"]

    task_ids = validate_items(parameter_data)

    print("\n--- Benchmark Validation ---")

    print(f"Total benchmark tasks: {len(items)}")

    print("IRT item validation: PASSED")

    responses = validate_responses(
        response_data,
        task_ids
    )

    print("Response validation: PASSED")

    print("Calibration data protection: PASSED")

    # Stage 2: Verify synthetic validation results.
    simulation_checks = simulation_data[
        "validation_checks"
    ]

    simulation_passed = (
        simulation_data["status"] == "passed"
        and simulation_data["data_type"] == "synthetic"
        and simulation_data["empirical_calibration"] is False
        and bool(simulation_checks)
        and all(
            value is True
            for value in simulation_checks.values()
        )
        and simulation_data["benchmark_tasks"] == len(items)
    )

    if not simulation_passed:

        raise ValueError(
            "Synthetic model validation is invalid"
        )

    print("\n--- Synthetic Validation ---")

    print(
        f"Synthetic agents: "
        f"{simulation_data['total_synthetic_agents']}"
    )

    print(
        f"Simulation checks: "
        f"{sum(simulation_checks.values())}/"
        f"{len(simulation_checks)}"
    )

    print("Synthetic model validation: PASSED")

    # Stage 3: Audit response data.
    response_counts = Counter(
        response["data_type"]
        for response in responses
    )

    mock_count = response_counts["mock"]

    synthetic_count = response_counts["synthetic"]

    unreviewed_count = response_counts["unreviewed"]

    eligible_count = sum(
        response["calibration_eligible"]
        for response in responses
    )

    pair_counts = Counter(
        (response["agent_name"], response["task_id"])
        for response in responses
    )

    repeated_pairs = sum(
        count > 1
        for count in pair_counts.values()
    )

    print("\n--- Calibration Response Inventory ---")

    print(f"Total recorded responses: {len(responses)}")

    print(f"Mock responses: {mock_count}")

    print(f"Synthetic response records: {synthetic_count}")

    print(f"Unreviewed responses: {unreviewed_count}")

    print(f"Calibration eligible: {eligible_count}")

    print(f"Repeated agent-task pairs: {repeated_pairs}")

    # Stage 4: Audit item calibration.
    calibrated_count = sum(
        item["empirically_calibrated"] is True
        for item in items
    )

    provisional_count = len(items) - calibrated_count

    print("\n--- Item Calibration Status ---")

    print(f"Provisional items: {provisional_count}")

    print(f"Empirically calibrated items: {calibrated_count}")

    # Stage 5: Analyze capability coverage.
    coverage, gaps, identical_coverage = (
        analyze_capability_coverage(items)
    )

    print("\n--- Capability Coverage ---")

    print(
        f"{'Capability':28} "
        f"{'Easy':>6} "
        f"{'Medium':>6} "
        f"{'Hard':>6}"
    )

    print("-" * 50)

    for capability, counts in coverage.items():

        print(
            f"{capability:28} "
            f"{counts['easy']:6} "
            f"{counts['medium']:6} "
            f"{counts['hard']:6}"
        )

    print("\n--- Coverage Warnings ---")

    for gap in gaps:

        print(
            f"WARNING: No {gap['difficulty']} tasks "
            f"for {gap['capability']}"
        )

    for group in identical_coverage:

        print(
            "WARNING: Identical task coverage for "
            + ", ".join(group)
        )

    # Stage 6: Document calibration requirements.
    blockers = [
        "No reviewed empirical response data",
        "Real agent configuration identity unavailable",
        "Common calibration evaluation protocol pending",
        "Benchmark solution leakage review pending",
        "Repeated attempt policy pending",
        "Empirical item parameter estimation pending"
    ]

    future_required_fields = [
        "agent_configuration_id",
        "model_provider",
        "model_identifier",
        "model_version_or_snapshot",
        "agent_configuration_hash",
        "evaluation_protocol_id",
        "attempt_id",
        "task_id",
        "run_id",
        "binary_response",
        "environment_identity",
        "grading_integrity_status",
        "leakage_review_status",
        "calibration_review_status"
    ]

    print("\n--- Calibration Blockers ---")

    for number, blocker in enumerate(
        blockers,
        start=1
    ):

        print(f"{number}. {blocker}")

    report = {
        "schema_version": 1,
        "status": "preparation_complete",
        "empirical_calibration_ready": False,
        "total_tasks": len(items),
        "provisional_items": provisional_count,
        "empirically_calibrated_items": calibrated_count,
        "total_recorded_responses": len(responses),
        "mock_responses": mock_count,
        "synthetic_response_records": synthetic_count,
        "unreviewed_responses": unreviewed_count,
        "calibration_eligible_responses": eligible_count,
        "repeated_agent_task_pairs": repeated_pairs,
        "synthetic_validation": "passed",
        "capability_difficulty_coverage": coverage,
        "coverage_gaps": gaps,
        "identical_capability_coverage": (
            identical_coverage
        ),
        "calibration_blockers": blockers,
        "future_calibration_required_fields": (
            future_required_fields
        ),
        "official_capability_scores_available": False
    }

    with OUTPUT_FILE.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(report, file, indent=4)

    print("\n" + "=" * 60)

    print("Calibration readiness report saved to:")

    print(OUTPUT_FILE)

    print("\nCALIBRATION PREPARATION SUCCESSFUL")

    print("Empirical calibration: NOT READY")

    print("=" * 60)


if __name__ == "__main__":
    main()