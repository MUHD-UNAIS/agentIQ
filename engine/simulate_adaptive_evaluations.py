import json
import math
import random
import statistics
import hashlib

from pathlib import Path
from collections import Counter

from engine.adaptive_task_selector import load_item_bank

from engine.adaptive_stopping import (
    StoppingPolicy,
    AdaptiveController
)

from engine.irt_model import probability_correct


PROJECT_ROOT = Path(__file__).resolve().parents[1]

OUTPUT_DIR = PROJECT_ROOT / "results" / "cat"

OUTPUT_FILE = (
    OUTPUT_DIR / "adaptive_simulation_report.json"
)

BASE_SEED = 42

ABILITY_LEVELS = [-2, -1, 0, 1, 2]

AGENTS_PER_LEVEL = 20


def item_bank_hash(items):
    """
    Create a reproducible identity for the item bank.
    """

    ordered = sorted(
        items,
        key=lambda item: item["task_id"]
    )

    content = json.dumps(
        ordered,
        sort_keys=True,
        separators=(",", ":")
    )

    return hashlib.sha256(
        content.encode("utf-8")
    ).hexdigest()


def generate_potential_responses(
    items,
    true_theta,
    seed
):
    """
    Generate a fixed synthetic response for every item.
    """

    rng = random.Random(seed)

    responses = {}

    for item in sorted(
        items,
        key=lambda item: item["task_id"]
    ):

        parameters = item["irt_parameters"]

        probability = probability_correct(
            true_theta,
            parameters["a"],
            parameters["b"]
        )

        responses[item["task_id"]] = int(
            rng.random() < probability
        )

    return responses


def simulate_agent(
    agent_id,
    true_theta,
    items,
    policy,
    seed
):

    potential_responses = (
        generate_potential_responses(
            items,
            true_theta,
            seed
        )
    )

    controller = AdaptiveController(
        items,
        policy=policy
    )

    # The controller does not receive the true ability.
    # It only receives responses to selected items.
    while not controller.stopped:

        task = controller.request_task()

        if task is None:
            break

        task_id = task["task_id"]

        response = potential_responses[task_id]

        controller.record_response(
            task_id,
            response
        )

    snapshot = controller.snapshot()

    session = snapshot["session"]

    stopping_decision = snapshot[
        "stopping_decision"
    ]

    if not snapshot["stopped"]:

        raise RuntimeError(
            f"Session did not stop: {agent_id}"
        )

    if stopping_decision is None:

        raise RuntimeError(
            f"Missing stopping decision: {agent_id}"
        )

    estimated_theta = session["current_theta"]

    return {
        "agent_id": agent_id,
        "data_type": "synthetic",
        "calibration_eligible": False,
        "response_seed": seed,
        "true_theta": true_theta,
        "estimated_theta": estimated_theta,
        "error": estimated_theta - true_theta,
        "posterior_sd": session["posterior_sd"],
        "tasks_answered": session["total_responses"],
        "correct_responses": session["correct_responses"],
        "incorrect_responses": (
            session["incorrect_responses"]
        ),
        "stopping_reason": stopping_decision["reason"],
        "precision_target_met": (
            stopping_decision["precision_target_met"]
        ),
        "minimum_tasks_met": (
            stopping_decision["minimum_tasks_met"]
        ),
        "history": session["history"],
        "potential_responses": potential_responses
    }


def calculate_metrics(records):

    errors = [
        record["error"]
        for record in records
    ]

    task_counts = [
        record["tasks_answered"]
        for record in records
    ]

    stopping_reasons = Counter(
        record["stopping_reason"]
        for record in records
    )

    precision_count = sum(
        record["stopping_reason"]
        == "precision_target_reached"
        for record in records
    )

    return {
        "agent_count": len(records),

        "mean_estimated_theta": statistics.mean(
            record["estimated_theta"]
            for record in records
        ),

        "mae": statistics.mean(
            abs(error) for error in errors
        ),

        "rmse": math.sqrt(
            statistics.mean(
                error ** 2 for error in errors
            )
        ),

        "bias": statistics.mean(errors),

        "mean_tasks": statistics.mean(
            task_counts
        ),

        "minimum_tasks": min(task_counts),

        "maximum_tasks": max(task_counts),

        "total_tasks_administered": sum(
            task_counts
        ),

        "mean_posterior_sd": statistics.mean(
            record["posterior_sd"]
            for record in records
        ),

        "precision_stop_rate": (
            precision_count / len(records)
        ),

        "stopping_reasons": dict(
            stopping_reasons
        )
    }


def validate_simulation(records, policy, task_ids):

    checks = {
        "all_estimates_finite": True,
        "task_budget_enforced": True,
        "no_repeated_tasks": True,
        "response_consistency": True,
        "ability_history_consistency": True,
        "stopping_rules_enforced": True,
        "synthetic_data_protection": True
    }

    for record in records:

        history = record["history"]

        count = record["tasks_answered"]

        selected_ids = [
            event["task_id"]
            for event in history
        ]

        # Mathematical validity.
        if not (
            math.isfinite(
                record["estimated_theta"]
            )
            and math.isfinite(
                record["posterior_sd"]
            )
            and record["posterior_sd"] > 0
        ):
            checks["all_estimates_finite"] = False

        # Task budgets.
        if not 0 < count <= policy.max_tasks:

            checks["task_budget_enforced"] = False

        # Duplicate tasks.
        if len(set(selected_ids)) != count:

            checks["no_repeated_tasks"] = False

        # Validate response history.
        if (
            len(history) != count
            or not set(selected_ids).issubset(task_ids)
            or (
                record["correct_responses"]
                + record["incorrect_responses"]
            ) != count
        ):
            checks["response_consistency"] = False

        if set(
            record["potential_responses"]
        ) != task_ids:

            checks["response_consistency"] = False

        correct_count = 0

        previous_theta = 0.0

        for index, event in enumerate(history):

            expected_response = record[
                "potential_responses"
            ][event["task_id"]]

            if event["response"] != expected_response:

                checks["response_consistency"] = False

            correct_count += event["response"]

            if (
                event["step"] != index + 1
                or not math.isclose(
                    event["theta_before"],
                    previous_theta,
                    abs_tol=1e-9
                )
            ):
                checks[
                    "ability_history_consistency"
                ] = False

            previous_theta = event["theta_after"]

        if correct_count != record["correct_responses"]:

            checks["response_consistency"] = False

        if not math.isclose(
            previous_theta,
            record["estimated_theta"],
            abs_tol=1e-9
        ):

            checks[
                "ability_history_consistency"
            ] = False

        # Validate stopping reason.
        reason = record["stopping_reason"]

        if reason == "precision_target_reached":

            if (
                count < policy.min_tasks
                or record["posterior_sd"]
                > policy.target_posterior_sd
            ):
                checks[
                    "stopping_rules_enforced"
                ] = False

        elif reason == "maximum_tasks_reached":

            if count != policy.max_tasks:

                checks[
                    "stopping_rules_enforced"
                ] = False

        elif reason == "item_pool_exhausted":

            if count != len(task_ids):

                checks[
                    "stopping_rules_enforced"
                ] = False

        else:

            checks[
                "stopping_rules_enforced"
            ] = False

        if (
            record["data_type"] != "synthetic"
            or record["calibration_eligible"]
            is not False
        ):
            checks[
                "synthetic_data_protection"
            ] = False

    return checks


def main():

    print("=" * 60)
    print("AGENT IQ - FULL ADAPTIVE SIMULATION")
    print("=" * 60)

    items = load_item_bank()

    task_ids = {
        item["task_id"]
        for item in items
    }

    policy = StoppingPolicy(
        min_tasks=10,
        max_tasks=30,
        target_posterior_sd=0.45
    )

    total_agents = (
        len(ABILITY_LEVELS) * AGENTS_PER_LEVEL
    )

    print("\n--- Simulation Configuration ---")

    print(f"Benchmark items: {len(items)}")

    print(f"Synthetic agents: {total_agents}")

    print(f"Ability levels: {ABILITY_LEVELS}")

    print(f"Minimum tasks: {policy.min_tasks}")

    print(f"Maximum tasks: {policy.max_tasks}")

    print(
        f"Target posterior SD: "
        f"{policy.target_posterior_sd}"
    )

    records = []

    level_results = []

    # Stage 1: Simulate complete CAT sessions.
    for true_theta in ABILITY_LEVELS:

        group = []

        print("\n" + "-" * 60)

        print(
            f"Simulating agents with ability: "
            f"{true_theta}"
        )

        for _ in range(AGENTS_PER_LEVEL):

            agent_index = len(records) + 1

            record = simulate_agent(
                agent_id=(
                    f"cat-synthetic-{agent_index:03d}"
                ),
                true_theta=true_theta,
                items=items,
                policy=policy,
                seed=BASE_SEED + agent_index
            )

            records.append(record)

            group.append(record)

        metrics = calculate_metrics(group)

        level_results.append({
            "true_theta": true_theta,
            **metrics
        })

        print(f"Agents evaluated: {len(group)}")

        print(
            f"Mean estimated ability: "
            f"{metrics['mean_estimated_theta']:.6f}"
        )

        print(
            f"Average tasks: "
            f"{metrics['mean_tasks']:.2f}"
        )

        print(
            f"RMSE: "
            f"{metrics['rmse']:.6f}"
        )

        print(
            f"Mean posterior SD: "
            f"{metrics['mean_posterior_sd']:.6f}"
        )

    # Stage 2: Calculate aggregate performance.
    metrics = calculate_metrics(records)

    print("\n--- Aggregate Simulation Results ---")

    print(
        f"Total agents evaluated: "
        f"{metrics['agent_count']}"
    )

    print(
        f"Total tasks administered: "
        f"{metrics['total_tasks_administered']}"
    )

    print(
        f"Mean tasks per agent: "
        f"{metrics['mean_tasks']:.2f}"
    )

    print(
        f"Minimum tasks observed: "
        f"{metrics['minimum_tasks']}"
    )

    print(
        f"Maximum tasks observed: "
        f"{metrics['maximum_tasks']}"
    )

    print(f"RMSE: {metrics['rmse']:.6f}")

    print(f"MAE: {metrics['mae']:.6f}")

    print(f"Bias: {metrics['bias']:.6f}")

    print(
        f"Mean posterior SD: "
        f"{metrics['mean_posterior_sd']:.6f}"
    )

    print(
        f"Precision stopping rate: "
        f"{metrics['precision_stop_rate'] * 100:.2f}%"
    )

    print("\n--- Stopping Reason Distribution ---")

    for reason, count in metrics[
        "stopping_reasons"
    ].items():

        print(f"{reason}: {count}")

    # Stage 3: Validate all sessions.
    checks = validate_simulation(
        records,
        policy,
        task_ids
    )

    checks["agent_count_validation"] = (
        len(records) == total_agents
    )

    print("\n--- Validation Checks ---")

    for name, passed in checks.items():

        status = "PASSED" if passed else "FAILED"

        print(f"{name}: {status}")

    success = all(checks.values())

    # Stage 4: Save cohort and simulation results.
    report = {
        "schema_version": 1,
        "data_type": "synthetic",
        "parameter_status": "provisional",
        "item_bank_sha256": item_bank_hash(items),
        "benchmark_items": len(items),
        "base_seed": BASE_SEED,
        "ability_levels": ABILITY_LEVELS,
        "agents_per_level": AGENTS_PER_LEVEL,
        "total_agents": total_agents,
        "potential_responses_generated": (
            total_agents * len(items)
        ),
        "stopping_policy": {
            "min_tasks": policy.min_tasks,
            "max_tasks": policy.max_tasks,
            "target_posterior_sd": (
                policy.target_posterior_sd
            )
        },
        "level_results": level_results,
        "aggregate_metrics": metrics,
        "validation_checks": checks,
        "synthetic_agents": records,
        "status": "passed" if success else "failed"
    }

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    with OUTPUT_FILE.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(report, file, indent=4)

    print("\n" + "=" * 60)

    print("Adaptive simulation report saved to:")

    print(OUTPUT_FILE)

    print(
        f"\nPassed checks: "
        f"{sum(checks.values())}/{len(checks)}"
    )

    if not success:

        print("ADAPTIVE SIMULATION FAILED")

        raise SystemExit(1)

    print("FULL ADAPTIVE SIMULATION SUCCESSFUL")

    print("=" * 60)


if __name__ == "__main__":
    main()