import json
import math
import random
import statistics

from pathlib import Path
from collections import Counter

from engine.irt_model import probability_correct

from engine.ability_estimator import estimate_ability

from engine.capability_estimator import (
    CAPABILITIES,
    estimate_capability_profile
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]

IRT_DIR = PROJECT_ROOT / "results" / "irt"

PARAMETERS_FILE = IRT_DIR / "task_parameters.json"

OUTPUT_FILE = (
    IRT_DIR / "synthetic_validation_report.json"
)

RANDOM_SEED = 42

ABILITY_LEVELS = [-2, -1, 0, 1, 2]

AGENTS_PER_LEVEL = 20

SHORT_TEST_LENGTH = 30

RMSE_THRESHOLD = 0.35


def load_parameters():

    with PARAMETERS_FILE.open(
        "r",
        encoding="utf-8"
    ) as file:

        data = json.load(file)

    items = sorted(
        data["items"],
        key=lambda item: item["task_id"]
    )

    if not items:
        raise ValueError("No benchmark items found")

    task_ids = [
        item["task_id"] for item in items
    ]

    if len(task_ids) != len(set(task_ids)):
        raise ValueError("Duplicate benchmark items")

    if len(items) <= SHORT_TEST_LENGTH:
        raise ValueError("Insufficient benchmark items")

    return items


def simulate_responses(true_theta, items, rng):
    """
    Generate binary responses from the IRT model.
    """

    observations = []

    for item in items:

        a = item["irt_parameters"]["a"]

        b = item["irt_parameters"]["b"]

        probability = probability_correct(
            true_theta,
            a,
            b
        )

        response = int(
            rng.random() < probability
        )

        observations.append({
            "task_id": item["task_id"],
            "response": response,
            "a": a,
            "b": b,
            "capabilities": item["capabilities"]
        })

    return observations


def make_result(true_theta, estimate):

    return {
        "true_theta": true_theta,
        "estimated_theta": estimate["theta"],
        "error": (
            estimate["theta"] - true_theta
        ),
        "posterior_sd": (
            estimate["posterior_sd_laplace"]
        )
    }


def calculate_metrics(records):

    if not records:
        raise ValueError("No simulation records")

    errors = [
        record["error"]
        for record in records
    ]

    return {
        "sample_count": len(records),

        "mean_estimated_theta": statistics.mean(
            record["estimated_theta"]
            for record in records
        ),

        "bias": statistics.mean(errors),

        "mae": statistics.mean(
            abs(error)
            for error in errors
        ),

        "rmse": math.sqrt(
            statistics.mean(
                error ** 2
                for error in errors
            )
        ),

        "mean_posterior_sd": statistics.mean(
            record["posterior_sd"]
            for record in records
        )
    }


def main():

    print("=" * 60)
    print("AGENT IQ - SYNTHETIC IRT MODEL VALIDATION")
    print("=" * 60)

    items = load_parameters()

    rng = random.Random(RANDOM_SEED)

    total_agents = (
        len(ABILITY_LEVELS) * AGENTS_PER_LEVEL
    )

    print("\n--- Simulation Configuration ---")

    print(f"Benchmark tasks: {len(items)}")

    print(f"Ability levels: {ABILITY_LEVELS}")

    print(f"Agents per level: {AGENTS_PER_LEVEL}")

    print(f"Total synthetic agents: {total_agents}")

    print(f"Random seed: {RANDOM_SEED}")

    print(f"Short test length: {SHORT_TEST_LENGTH}")

    print(
        f"Full test length: {len(items)}"
    )

    print(
        f"Overall full-test RMSE threshold: "
        f"{RMSE_THRESHOLD}"
    )

    full_results = []
    short_results = []

    synthetic_agents = []

    capability_results = {
        capability: []
        for capability in CAPABILITIES
    }

    level_results = []

    capability_counts = Counter(
        capability
        for item in items
        for capability in item["capabilities"]
    )

    all_finite = True

    capability_counts_valid = True

    identical_evidence_valid = True

    # Stage 1: Simulate and estimate agent abilities.
    for true_theta in ABILITY_LEVELS:

        group_records = []

        print("\n" + "-" * 60)

        print(f"Simulating true ability: {true_theta}")

        for agent_number in range(AGENTS_PER_LEVEL):

            observations = simulate_responses(
                true_theta,
                items,
                rng
            )

            # Estimate ability from the full benchmark.
            profile = estimate_capability_profile(
                observations
            )

            full_estimate = profile[
                "overall_ability_estimate"
            ]

            full_record = make_result(
                true_theta,
                full_estimate
            )

            full_results.append(full_record)

            group_records.append(full_record)

            # Estimate ability from a random subset
            # of the same response set.
            short_observations = rng.sample(
                observations,
                SHORT_TEST_LENGTH
            )

            short_estimate = estimate_ability(
                short_observations
            )

            short_record = make_result(
                true_theta,
                short_estimate
            )

            short_results.append(short_record)

            capability_estimates = {}

            # Collect capability estimation metrics.
            for capability in CAPABILITIES:

                capability_data = profile[
                    "capability_profile"
                ][capability]

                if (
                    capability_data["task_count"]
                    != capability_counts[capability]
                ):
                    capability_counts_valid = False

                estimate = capability_data[
                    "ability_estimate"
                ]

                if estimate is None:
                    capability_counts_valid = False
                    continue

                capability_record = make_result(
                    true_theta,
                    estimate
                )

                capability_results[
                    capability
                ].append(capability_record)

                capability_estimates[
                    capability
                ] = estimate["theta"]

                if not math.isfinite(
                    estimate["theta"]
                ):
                    all_finite = False

            # Bug localization and patch correctness
            # use identical evidence in our benchmark.
            bug_theta = capability_estimates.get(
                "bug_localization"
            )

            patch_theta = capability_estimates.get(
                "patch_correctness"
            )

            if (
                bug_theta is None
                or patch_theta is None
                or not math.isclose(
                    bug_theta,
                    patch_theta,
                    abs_tol=1e-9
                )
            ):
                identical_evidence_valid = False

            if not math.isfinite(
                full_estimate["theta"]
            ):
                all_finite = False

            if not math.isfinite(
                short_estimate["theta"]
            ):
                all_finite = False

            synthetic_agents.append({
                "agent_id": (
                    f"synthetic-{true_theta}-"
                    f"{agent_number + 1}"
                ),
                "true_theta": true_theta,
                "full_estimate": full_record,
                "short_estimate": short_record,
                "capability_estimates": (
                    capability_estimates
                ),
                "data_type": "synthetic",
                "calibration_eligible": False
            })

        group_metrics = calculate_metrics(
            group_records
        )

        level_results.append({
            "true_theta": true_theta,
            **group_metrics
        })

        print(
            f"Agents simulated: "
            f"{len(group_records)}"
        )

        print(
            f"Mean estimated theta: "
            f"{group_metrics['mean_estimated_theta']:.6f}"
        )

        print(
            f"Group RMSE: "
            f"{group_metrics['rmse']:.6f}"
        )

    # Stage 2: Calculate aggregate metrics.
    full_metrics = calculate_metrics(full_results)

    short_metrics = calculate_metrics(short_results)

    capability_metrics = {}

    for capability in CAPABILITIES:

        capability_metrics[capability] = (
            calculate_metrics(
                capability_results[capability]
            )
        )

    print("\n--- Overall Estimation Accuracy ---")

    print(
        f"Full-test RMSE: "
        f"{full_metrics['rmse']:.6f}"
    )

    print(
        f"Full-test MAE: "
        f"{full_metrics['mae']:.6f}"
    )

    print(
        f"Full-test bias: "
        f"{full_metrics['bias']:.6f}"
    )

    print(
        f"Short-test RMSE: "
        f"{short_metrics['rmse']:.6f}"
    )

    print(
        f"Full-test mean posterior SD: "
        f"{full_metrics['mean_posterior_sd']:.6f}"
    )

    print(
        f"Short-test mean posterior SD: "
        f"{short_metrics['mean_posterior_sd']:.6f}"
    )

    print("\n--- Capability Estimation Metrics ---")

    for capability, metrics in (
        capability_metrics.items()
    ):

        print(
            f"{capability}: "
            f"RMSE={metrics['rmse']:.6f}, "
            f"Mean SD={metrics['mean_posterior_sd']:.6f}"
        )

    # Stage 3: Validation checks.
    estimated_means = [
        group["mean_estimated_theta"]
        for group in level_results
    ]

    ability_ordering = all(
        first < second
        for first, second in zip(
            estimated_means,
            estimated_means[1:]
        )
    )

    checks = {
        "all_estimates_finite": all_finite,

        "synthetic_agent_count": (
            len(synthetic_agents) == total_agents
        ),

        "ability_group_ordering": ability_ordering,

        "overall_accuracy_threshold": (
            full_metrics["rmse"] <= RMSE_THRESHOLD
        ),

        "longer_test_accuracy_improvement": (
            full_metrics["rmse"]
            < short_metrics["rmse"]
        ),

        "longer_test_uncertainty_reduction": (
            full_metrics["mean_posterior_sd"]
            < short_metrics["mean_posterior_sd"]
        ),

        "capability_evidence_counts": (
            capability_counts_valid
        ),

        "identical_evidence_consistency": (
            identical_evidence_valid
        )
    }

    print("\n--- Validation Checks ---")

    for name, passed in checks.items():

        status = "PASSED" if passed else "FAILED"

        print(f"{name}: {status}")

    success = all(checks.values())

    # Stage 4: Save separate synthetic report.
    report = {
        "schema_version": 1,
        "validation_type": "synthetic_model_recovery",
        "data_type": "synthetic",
        "empirical_calibration": False,
        "random_seed": RANDOM_SEED,
        "ability_levels": ABILITY_LEVELS,
        "agents_per_level": AGENTS_PER_LEVEL,
        "total_synthetic_agents": total_agents,
        "benchmark_tasks": len(items),
        "total_simulated_responses": (
            total_agents * len(items)
        ),
        "short_test_length": SHORT_TEST_LENGTH,
        "rmse_threshold": RMSE_THRESHOLD,
        "level_results": level_results,
        "full_test_metrics": full_metrics,
        "short_test_metrics": short_metrics,
        "capability_metrics": capability_metrics,
        "validation_checks": checks,
        "synthetic_agents": synthetic_agents,
        "status": "passed" if success else "failed"
    }

    with OUTPUT_FILE.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(report, file, indent=4)

    print("\n" + "=" * 60)

    print("Synthetic validation report saved to:")

    print(OUTPUT_FILE)

    print(
        f"\nPassed checks: "
        f"{sum(checks.values())}/{len(checks)}"
    )

    if not success:

        print("SYNTHETIC VALIDATION FAILED")

        raise SystemExit(1)

    print("SYNTHETIC IRT VALIDATION SUCCESSFUL")

    print("=" * 60)


if __name__ == "__main__":
    main()