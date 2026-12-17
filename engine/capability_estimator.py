import argparse
import json

from pathlib import Path
from collections import defaultdict

from engine.ability_estimator import estimate_ability


PROJECT_ROOT = Path(__file__).resolve().parents[1]

IRT_DIR = PROJECT_ROOT / "results" / "irt"


CAPABILITIES = (
    "bug_localization",
    "patch_correctness",
    "multi_file_coordination",
    "test_suite_reasoning"
)


def load_json(path):

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def estimate_capability_profile(observations):
    """
    Estimate provisional capability-specific ability
    using annotated task outcomes.
    """

    observations = list(observations)

    grouped = {
        capability: []
        for capability in CAPABILITIES
    }

    task_ids = set()

    # Stage 1: Validate and group observations.
    for observation in observations:

        task_id = observation["task_id"]

        if task_id in task_ids:
            raise ValueError(
                f"Repeated task response: {task_id}"
            )

        task_ids.add(task_id)

        capabilities = observation["capabilities"]

        if (
            not isinstance(capabilities, list)
            or not capabilities
        ):
            raise ValueError(
                f"Invalid capabilities for {task_id}"
            )

        for capability in capabilities:

            if capability not in CAPABILITIES:
                raise ValueError(
                    f"Unknown capability: {capability}"
                )

        if len(capabilities) != len(set(capabilities)):
            raise ValueError(
                f"Duplicate capability labels: {task_id}"
            )

        for capability in capabilities:

            grouped[capability].append({
                "task_id": task_id,
                "response": observation["response"],
                "a": observation["a"],
                "b": observation["b"]
            })

    # Stage 2: Estimate overall ability.
    overall_estimate = None

    if observations:

        overall_estimate = estimate_ability(
            observations
        )

    # Stage 3: Estimate capability-specific ability.
    profile = {}

    identical_evidence = defaultdict(list)

    for capability in CAPABILITIES:

        capability_observations = grouped[capability]

        evidence_ids = sorted(
            item["task_id"]
            for item in capability_observations
        )

        if not capability_observations:

            profile[capability] = {
                "status": "no_evidence",
                "task_count": 0,
                "evidence_task_ids": [],
                "ability_estimate": None
            }

            continue

        estimate = estimate_ability(
            capability_observations
        )

        profile[capability] = {
            "status": "provisional_proxy",
            "task_count": len(
                capability_observations
            ),
            "evidence_task_ids": evidence_ids,
            "ability_estimate": estimate
        }

        identical_evidence[
            tuple(evidence_ids)
        ].append(capability)

    # Detect capabilities supported by identical tasks.
    identical_evidence_groups = [
        capabilities
        for capabilities in identical_evidence.values()
        if len(capabilities) > 1
    ]

    shared_evidence_tasks = sum(
        len(observation["capabilities"]) > 1
        for observation in observations
    )

    return {
        "method": "capability_grouped_MAP",
        "measurement_type": "task_outcome_proxy",
        "total_unique_tasks": len(task_ids),
        "shared_evidence_tasks": shared_evidence_tasks,
        "overall_ability_estimate": overall_estimate,
        "capability_profile": profile,
        "identical_evidence_groups": (
            identical_evidence_groups
        ),
        "official_capability_scores": None
    }


def run_demonstration(run_ids):

    print("=" * 60)
    print("AGENT IQ - CAPABILITY ESTIMATION")
    print("=" * 60)

    response_data = load_json(
        IRT_DIR / "response_records.json"
    )

    parameter_data = load_json(
        IRT_DIR / "task_parameters.json"
    )

    parameter_lookup = {
        item["task_id"]: item
        for item in parameter_data["items"]
    }

    observations = []

    agent_names = set()

    # Stage 1: Prepare selected observations.
    for run_id in run_ids:

        matches = [
            response
            for response in response_data["responses"]
            if response["run_id"] == run_id
        ]

        if len(matches) != 1:
            raise ValueError(
                f"Invalid evaluation ID: {run_id}"
            )

        response = matches[0]

        if response["data_type"] != "mock":
            raise ValueError(
                "Only mock responses are allowed "
                "in this demonstration"
            )

        agent_names.add(response["agent_name"])

        task_id = response["task_id"]

        item = parameter_lookup[task_id]

        observations.append({
            "task_id": task_id,
            "response": response["response"],
            "a": item["irt_parameters"]["a"],
            "b": item["irt_parameters"]["b"],
            "capabilities": item["capabilities"]
        })

    if len(agent_names) != 1:
        raise ValueError(
            "All observations must belong "
            "to the same agent"
        )

    agent_name = next(iter(agent_names))

    print("\n--- Evaluation Input ---")
    print(f"Agent: {agent_name}")
    print(f"Selected evaluations: {len(run_ids)}")
    print("Parameter status: provisional")

    # Stage 2: Estimate capabilities.
    result = estimate_capability_profile(
        observations
    )

    print("\n--- Overall Ability ---")

    overall = result["overall_ability_estimate"]

    print(f"Theta: {overall['theta']:.6f}")

    print(
        f"Approximate posterior SD: "
        f"{overall['posterior_sd_laplace']:.6f}"
    )

    # Stage 3: Display capability profile.
    print("\n--- Capability Profile ---")

    for capability, data in result[
        "capability_profile"
    ].items():

        print("\n" + "-" * 60)

        print(f"Capability: {capability}")

        print(
            f"Evidence tasks: {data['task_count']}"
        )

        estimate = data["ability_estimate"]

        if estimate is None:

            print("Ability estimate: N/A")
            print("Status: No evidence available")

            continue

        print(
            f"Estimated theta: "
            f"{estimate['theta']:.6f}"
        )

        print(
            f"Approximate posterior SD: "
            f"{estimate['posterior_sd_laplace']:.6f}"
        )

        print("Status: Provisional proxy")

    # Stage 4: Report shared evidence.
    print("\n--- Evidence Analysis ---")

    print(
        f"Unique tasks: "
        f"{result['total_unique_tasks']}"
    )

    print(
        f"Shared evidence tasks: "
        f"{result['shared_evidence_tasks']}"
    )

    for group in result[
        "identical_evidence_groups"
    ]:

        print(
            "WARNING: Identical evidence for "
            + ", ".join(group)
        )

    print("\nOfficial capability scores: NOT ASSIGNED")

    # Stage 5: Save demonstration results.
    report = {
        "schema_version": 1,
        "agent_name": agent_name,
        "evaluation_ids": run_ids,
        "evaluation_type": "controlled_mock_demo",
        "parameter_status": "provisional",
        "profile": result
    }

    output_file = (
        IRT_DIR / "capability_demo.json"
    )

    with output_file.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(report, file, indent=4)

    print("\n" + "=" * 60)
    print("Capability profile saved to:")
    print(output_file)

    print("\nCAPABILITY ESTIMATION SUCCESSFUL")
    print("=" * 60)

    return report


def main():

    parser = argparse.ArgumentParser(
        description="Agent IQ capability estimator"
    )

    parser.add_argument(
        "--run-id",
        action="append",
        required=True,
        help="Finalized MockAgent evaluation ID"
    )

    args = parser.parse_args()

    run_demonstration(args.run_id)


if __name__ == "__main__":
    main()