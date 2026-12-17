import json
import math
import random
import hashlib
import statistics

from pathlib import Path

from engine.adaptive_task_selector import load_item_bank

from engine.adaptive_stopping import (
    StoppingPolicy,
    AdaptiveController
)

from engine.ability_estimator import estimate_ability

from engine.simulate_adaptive_evaluations import (
    item_bank_hash
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]

CAT_DIR = PROJECT_ROOT / "results" / "cat"

SOURCE_FILE = (
    CAT_DIR / "adaptive_simulation_report.json"
)

OUTPUT_FILE = (
    CAT_DIR / "strategy_comparison_report.json"
)

FIXED_TASK_BUDGET = 20

RANDOM_ORDER_SEED = 202701


def load_simulation_report():

    raw_data = SOURCE_FILE.read_bytes()

    report = json.loads(raw_data)

    if report["status"] != "passed":

        raise ValueError(
            "Adaptive simulation did not pass"
        )

    if report["data_type"] != "synthetic":

        raise ValueError(
            "Only synthetic simulation data is supported"
        )

    source_hash = hashlib.sha256(
        raw_data
    ).hexdigest()

    return report, source_hash


def estimate_selected_tasks(
    selected_ids,
    potential_responses,
    item_lookup
):

    if len(selected_ids) != len(set(selected_ids)):

        raise ValueError(
            "Repeated task selection detected"
        )

    observations = []

    for task_id in selected_ids:

        item = item_lookup[task_id]

        observations.append({
            "task_id": task_id,
            "response": potential_responses[task_id],
            "a": item["irt_parameters"]["a"],
            "b": item["irt_parameters"]["b"]
        })

    return estimate_ability(observations)


def run_fixed_adaptive(
    items,
    potential_responses,
    task_budget
):

    policy = StoppingPolicy(
        min_tasks=task_budget,
        max_tasks=task_budget,
        target_posterior_sd=0.45
    )

    controller = AdaptiveController(
        items,
        policy=policy
    )

    while not controller.stopped:

        task = controller.request_task()

        if task is None:
            break

        task_id = task["task_id"]

        controller.record_response(
            task_id,
            potential_responses[task_id]
        )

    snapshot = controller.snapshot()

    session = snapshot["session"]

    if not snapshot["stopped"]:

        raise RuntimeError(
            "Fixed-budget adaptive session did not stop"
        )

    if session["total_responses"] != task_budget:

        raise ValueError(
            "Adaptive task budget mismatch"
        )

    if (
        snapshot["stopping_decision"]["reason"]
        != "maximum_tasks_reached"
    ):
        raise ValueError(
            "Unexpected fixed-budget stopping reason"
        )

    selected_ids = [
        event["task_id"]
        for event in session["history"]
    ]

    if len(selected_ids) != len(set(selected_ids)):

        raise ValueError(
            "Repeated adaptive task selection"
        )

    return session["ability_estimate"], selected_ids


def make_result(
    true_theta,
    estimate,
    selected_ids
):

    return {
        "estimated_theta": estimate["theta"],
        "error": estimate["theta"] - true_theta,
        "posterior_sd": (
            estimate["posterior_sd_laplace"]
        ),
        "task_count": len(selected_ids),
        "selected_task_ids": selected_ids
    }


def summarize_results(records, strategy):

    results = [
        record[strategy]
        for record in records
    ]

    errors = [
        result["error"]
        for result in results
    ]

    return {
        "agent_count": len(results),

        "rmse": math.sqrt(
            statistics.mean(
                error ** 2
                for error in errors
            )
        ),

        "mae": statistics.mean(
            abs(error)
            for error in errors
        ),

        "bias": statistics.mean(errors),

        "mean_posterior_sd": statistics.mean(
            result["posterior_sd"]
            for result in results
        ),

        "mean_tasks": statistics.mean(
            result["task_count"]
            for result in results
        ),

        "total_tasks": sum(
            result["task_count"]
            for result in results
        )
    }


def compare_strategies(
    records,
    adaptive_key,
    random_key
):

    adaptive = summarize_results(
        records,
        adaptive_key
    )

    random_metrics = summarize_results(
        records,
        random_key
    )

    # Positive values indicate lower adaptive RMSE.
    if random_metrics["rmse"] > 0:

        rmse_reduction = (
            (
                random_metrics["rmse"]
                - adaptive["rmse"]
            )
            / random_metrics["rmse"]
            * 100
        )

    else:

        rmse_reduction = None

    adaptive_better = 0

    random_better = 0

    ties = 0

    for record in records:

        adaptive_error = abs(
            record[adaptive_key]["error"]
        )

        random_error = abs(
            record[random_key]["error"]
        )

        if math.isclose(
            adaptive_error,
            random_error,
            abs_tol=1e-9
        ):

            ties += 1

        elif adaptive_error < random_error:

            adaptive_better += 1

        else:

            random_better += 1

    return {
        "adaptive": adaptive,
        "random": random_metrics,
        "adaptive_rmse_reduction_percent": (
            rmse_reduction
        ),
        "paired_absolute_error_comparison": {
            "adaptive_better": adaptive_better,
            "random_better": random_better,
            "ties": ties
        }
    }


def print_comparison(title, comparison):

    adaptive = comparison["adaptive"]

    random_metrics = comparison["random"]

    print("\n--- " + title + " ---")

    print(
        f"{'Metric':25} "
        f"{'Adaptive':>12} "
        f"{'Random':>12}"
    )

    print("-" * 52)

    metrics = [
        ("RMSE", "rmse"),
        ("MAE", "mae"),
        ("Bias", "bias"),
        ("Mean posterior SD", "mean_posterior_sd"),
        ("Mean tasks", "mean_tasks"),
        ("Total tasks", "total_tasks")
    ]

    for label, key in metrics:

        print(
            f"{label:25} "
            f"{adaptive[key]:12.6f} "
            f"{random_metrics[key]:12.6f}"
        )

    reduction = comparison[
        "adaptive_rmse_reduction_percent"
    ]

    if reduction is not None:

        print(
            f"\nAdaptive RMSE reduction: "
            f"{reduction:.2f}%"
        )

    paired = comparison[
        "paired_absolute_error_comparison"
    ]

    print(
        f"Adaptive better: "
        f"{paired['adaptive_better']} agents"
    )

    print(
        f"Random better: "
        f"{paired['random_better']} agents"
    )

    print(f"Ties: {paired['ties']} agents")


def main():

    print("=" * 60)
    print("AGENT IQ - ADAPTIVE VS RANDOM SELECTION")
    print("=" * 60)

    source, source_hash = load_simulation_report()

    items = load_item_bank()

    if item_bank_hash(items) != source[
        "item_bank_sha256"
    ]:

        raise ValueError(
            "Benchmark item bank has changed"
        )

    item_lookup = {
        item["task_id"]: item
        for item in items
    }

    task_ids = sorted(item_lookup)

    if FIXED_TASK_BUDGET > len(task_ids):

        raise ValueError(
            "Fixed task budget exceeds item pool"
        )

    synthetic_agents = source["synthetic_agents"]

    if not synthetic_agents:

        raise ValueError(
            "No synthetic agents available"
        )

    print("\n--- Comparison Configuration ---")

    print(f"Benchmark items: {len(items)}")

    print(
        f"Synthetic agents: "
        f"{len(synthetic_agents)}"
    )

    print(f"Fixed task budget: {FIXED_TASK_BUDGET}")

    print("Item bank identity: VERIFIED")

    records = []

    seen_agents = set()

    checks = {
        "item_bank_identity": True,
        "synthetic_cohort_integrity": True,
        "source_estimate_reproducibility": True,
        "identical_response_evidence": True,
        "matched_task_budget": True,
        "fixed_task_budget": True,
        "no_repeated_tasks": True,
        "finite_estimates": True
    }

    # Stage 1: Run paired comparisons.
    for index, agent in enumerate(
        synthetic_agents,
        start=1
    ):

        agent_id = agent["agent_id"]

        if agent_id in seen_agents:

            raise ValueError(
                f"Duplicate synthetic agent: {agent_id}"
            )

        seen_agents.add(agent_id)

        if (
            agent["data_type"] != "synthetic"
            or agent["calibration_eligible"] is not False
        ):
            raise ValueError(
                "Invalid synthetic cohort record"
            )

        true_theta = agent["true_theta"]

        potential = agent["potential_responses"]

        if set(potential) != set(task_ids):

            raise ValueError(
                "Potential response task IDs mismatch"
            )

        if any(
            type(response) is not int
            or response not in (0, 1)
            for response in potential.values()
        ):
            raise ValueError(
                "Invalid potential response"
            )

        history = agent["history"]

        matched_ids = [
            event["task_id"]
            for event in history
        ]

        matched_budget = len(matched_ids)

        if matched_budget != agent["tasks_answered"]:

            raise ValueError(
                "Source task count mismatch"
            )

        for event in history:

            if (
                event["response"]
                != potential[event["task_id"]]
            ):
                checks[
                    "identical_response_evidence"
                ] = False

        # Reproduce the original adaptive estimate.
        matched_adaptive_estimate = (
            estimate_selected_tasks(
                matched_ids,
                potential,
                item_lookup
            )
        )

        if not math.isclose(
            matched_adaptive_estimate["theta"],
            agent["estimated_theta"],
            abs_tol=1e-8
        ):
            checks[
                "source_estimate_reproducibility"
            ] = False

        # Generate a random task order independent
        # of response outcomes.
        rng = random.Random(
            RANDOM_ORDER_SEED + index
        )

        random_order = rng.sample(
            task_ids,
            len(task_ids)
        )

        # Experiment 1: matched session lengths.
        matched_random_ids = (
            random_order[:matched_budget]
        )

        matched_random_estimate = (
            estimate_selected_tasks(
                matched_random_ids,
                potential,
                item_lookup
            )
        )

        # Experiment 2: fixed equal task budgets.
        fixed_adaptive_estimate, fixed_adaptive_ids = (
            run_fixed_adaptive(
                items,
                potential,
                FIXED_TASK_BUDGET
            )
        )

        fixed_random_ids = (
            random_order[:FIXED_TASK_BUDGET]
        )

        fixed_random_estimate = (
            estimate_selected_tasks(
                fixed_random_ids,
                potential,
                item_lookup
            )
        )

        record = {
            "agent_id": agent_id,
            "true_theta": true_theta,

            "matched_adaptive": make_result(
                true_theta,
                matched_adaptive_estimate,
                matched_ids
            ),

            "matched_random": make_result(
                true_theta,
                matched_random_estimate,
                matched_random_ids
            ),

            "fixed_adaptive": make_result(
                true_theta,
                fixed_adaptive_estimate,
                fixed_adaptive_ids
            ),

            "fixed_random": make_result(
                true_theta,
                fixed_random_estimate,
                fixed_random_ids
            )
        }

        if (
            record["matched_adaptive"]["task_count"]
            != record["matched_random"]["task_count"]
        ):

            checks["matched_task_budget"] = False

        if not (
            record["fixed_adaptive"]["task_count"]
            == record["fixed_random"]["task_count"]
            == FIXED_TASK_BUDGET
        ):

            checks["fixed_task_budget"] = False

        for strategy in (
            "matched_adaptive",
            "matched_random",
            "fixed_adaptive",
            "fixed_random"
        ):

            result = record[strategy]

            selected = result["selected_task_ids"]

            if len(selected) != len(set(selected)):

                checks[
                    "no_repeated_tasks"
                ] = False

            if not math.isfinite(
                result["estimated_theta"]
            ):

                checks[
                    "finite_estimates"
                ] = False

        records.append(record)

        if index % 20 == 0:

            print(
                f"Compared agents: "
                f"{index}/{len(synthetic_agents)}"
            )

    # Stage 2: Aggregate comparison results.
    matched_comparison = compare_strategies(
        records,
        "matched_adaptive",
        "matched_random"
    )

    fixed_comparison = compare_strategies(
        records,
        "fixed_adaptive",
        "fixed_random"
    )

    print_comparison(
        "Experiment 1: Matched Session Length",
        matched_comparison
    )

    print_comparison(
        "Experiment 2: Fixed 20-Task Budget",
        fixed_comparison
    )

    # Stage 3: Compare performance by ability level.
    level_comparisons = []

    print("\n--- Fixed Budget Results by Ability ---")

    for theta in sorted(
        set(record["true_theta"] for record in records)
    ):

        group = [
            record
            for record in records
            if record["true_theta"] == theta
        ]

        comparison = compare_strategies(
            group,
            "fixed_adaptive",
            "fixed_random"
        )

        level_comparisons.append({
            "true_theta": theta,
            **comparison
        })

        print(
            f"Theta={theta:+d} | "
            f"Adaptive RMSE="
            f"{comparison['adaptive']['rmse']:.6f} | "
            f"Random RMSE="
            f"{comparison['random']['rmse']:.6f}"
        )

    checks["synthetic_cohort_integrity"] = (
        len(records) == source["total_agents"]
    )

    # Stage 4: Validate comparison fairness.
    print("\n--- Comparison Validation ---")

    for name, passed in checks.items():

        status = "PASSED" if passed else "FAILED"

        print(f"{name}: {status}")

    success = all(checks.values())

    # Stage 5: Save comparison report.
    report = {
        "schema_version": 1,
        "data_type": "synthetic",
        "parameter_status": "provisional",
        "source_simulation_sha256": source_hash,
        "item_bank_sha256": source[
            "item_bank_sha256"
        ],
        "total_agents": len(records),
        "fixed_task_budget": FIXED_TASK_BUDGET,
        "random_order_seed": RANDOM_ORDER_SEED,
        "matched_budget_comparison": (
            matched_comparison
        ),
        "fixed_budget_comparison": (
            fixed_comparison
        ),
        "fixed_budget_ability_groups": (
            level_comparisons
        ),
        "paired_agent_results": records,
        "validation_checks": checks,
        "status": "passed" if success else "failed"
    }

    with OUTPUT_FILE.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(report, file, indent=4)

    print("\n" + "=" * 60)

    print("Strategy comparison report saved to:")

    print(OUTPUT_FILE)

    print(
        f"\nPassed checks: "
        f"{sum(checks.values())}/{len(checks)}"
    )

    if not success:

        print("STRATEGY COMPARISON FAILED")

        raise SystemExit(1)

    print("STRATEGY COMPARISON SUCCESSFUL")

    print("=" * 60)


if __name__ == "__main__":
    main()