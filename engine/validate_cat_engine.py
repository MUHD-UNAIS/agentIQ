import json
import math
import random
import hashlib
import unittest

from pathlib import Path

from engine.adaptive_task_selector import load_item_bank

from engine.adaptive_stopping import StoppingPolicy

from engine.simulate_adaptive_evaluations import (
    item_bank_hash,
    validate_simulation,
    simulate_agent,
    calculate_metrics
)

from engine.compare_selection_strategies import (
    estimate_selected_tasks,
    compare_strategies,
    run_fixed_adaptive
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]

CAT_DIR = PROJECT_ROOT / "results" / "cat"

IRT_DIR = PROJECT_ROOT / "results" / "irt"

OUTPUT_FILE = CAT_DIR / "cat_validation_report.json"


def require(condition, message):

    if not condition:

        raise ValueError(message)


def load_json(path):

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def run_unit_tests():

    modules = [
        "engine.test_adaptive_task_selector",
        "engine.test_adaptive_session",
        "engine.test_adaptive_stopping"
    ]

    suite = unittest.defaultTestLoader.loadTestsFromNames(
        modules
    )

    runner = unittest.TextTestRunner(
        verbosity=1
    )

    result = runner.run(suite)

    require(
        result.wasSuccessful(),
        "Adaptive engine unit tests failed"
    )

    return {
        "tests_run": result.testsRun,
        "failures": len(result.failures),
        "errors": len(result.errors)
    }


def main():

    print("=" * 60)
    print("AGENT IQ - FINAL CAT ENGINE VALIDATION")
    print("=" * 60)

    passed_tests = []

    # Test 1: Regression testing.
    print("\n--- Test 1: Adaptive Engine Unit Tests ---")

    unit_results = run_unit_tests()

    print(
        f"Unit tests passed: "
        f"{unit_results['tests_run']}"
    )

    passed_tests.append(1)

    print("TEST 1: PASSED")

    # Test 2: Artifact integrity.
    print("\n--- Test 2: Simulation Artifact Integrity ---")

    simulation_file = (
        CAT_DIR / "adaptive_simulation_report.json"
    )

    comparison_file = (
        CAT_DIR / "strategy_comparison_report.json"
    )

    simulation_bytes = simulation_file.read_bytes()

    simulation = json.loads(simulation_bytes)

    comparison = load_json(comparison_file)

    simulation_hash = hashlib.sha256(
        simulation_bytes
    ).hexdigest()

    require(
        comparison["source_simulation_sha256"]
        == simulation_hash,
        "Source simulation hash mismatch"
    )

    for report in (simulation, comparison):

        require(
            report["status"] == "passed",
            "Previous validation did not pass"
        )

        require(
            report["data_type"] == "synthetic",
            "Non-synthetic data detected"
        )

        checks = report["validation_checks"]

        require(
            bool(checks)
            and all(
                value is True
                for value in checks.values()
            ),
            "Previous validation checks failed"
        )

    print("Simulation report integrity: VERIFIED")

    passed_tests.append(2)

    print("TEST 2: PASSED")

    # Test 3: Item bank consistency.
    print("\n--- Test 3: Benchmark Item Bank Identity ---")

    items = load_item_bank()

    bank_hash = item_bank_hash(items)

    require(
        simulation["item_bank_sha256"] == bank_hash,
        "Simulation item bank mismatch"
    )

    require(
        comparison["item_bank_sha256"] == bank_hash,
        "Comparison item bank mismatch"
    )

    item_lookup = {
        item["task_id"]: item
        for item in items
    }

    task_ids = sorted(item_lookup)

    print(f"Verified benchmark items: {len(items)}")

    passed_tests.append(3)

    print("TEST 3: PASSED")

    # Test 4: Verify the synthetic cohort.
    print("\n--- Test 4: Synthetic Cohort Integrity ---")

    agents = simulation["synthetic_agents"]

    paired_records = comparison[
        "paired_agent_results"
    ]

    agent_lookup = {
        agent["agent_id"]: agent
        for agent in agents
    }

    paired_lookup = {
        record["agent_id"]: record
        for record in paired_records
    }

    require(
        len(agent_lookup)
        == len(agents)
        == simulation["total_agents"],
        "Invalid synthetic cohort size"
    )

    require(
        len(paired_lookup)
        == len(paired_records)
        == comparison["total_agents"],
        "Invalid comparison cohort size"
    )

    require(
        set(agent_lookup) == set(paired_lookup),
        "Comparison cohort mismatch"
    )

    for agent_id, agent in agent_lookup.items():

        require(
            agent["data_type"] == "synthetic"
            and agent["calibration_eligible"] is False,
            "Invalid synthetic agent data"
        )

        require(
            agent["true_theta"]
            == paired_lookup[agent_id]["true_theta"],
            "True ability mismatch"
        )

        potential = agent["potential_responses"]

        require(
            set(potential) == set(task_ids),
            "Invalid potential response inventory"
        )

        require(
            all(
                type(response) is int
                and response in (0, 1)
                for response in potential.values()
            ),
            "Invalid synthetic response"
        )

    print(f"Verified synthetic agents: {len(agents)}")

    passed_tests.append(4)

    print("TEST 4: PASSED")

    # Test 5: Validate adaptive session histories.
    print("\n--- Test 5: Adaptive Session Validation ---")

    policy = StoppingPolicy(
        **simulation["stopping_policy"]
    )

    session_checks = validate_simulation(
        agents,
        policy,
        set(task_ids)
    )

    require(
        all(session_checks.values()),
        "Adaptive session validation failed"
    )

    print("Response histories: VERIFIED")

    print("Task budgets: VERIFIED")

    print("Stopping rules: VERIFIED")

    passed_tests.append(5)

    print("TEST 5: PASSED")

    # Test 6: Reproduce all comparison estimates.
    print("\n--- Test 6: Ability Estimate Reproducibility ---")

    fixed_budget = comparison["fixed_task_budget"]

    reproduced_estimates = 0

    for record in paired_records:

        agent = agent_lookup[
            record["agent_id"]
        ]

        potential = agent["potential_responses"]

        original_ids = [
            event["task_id"]
            for event in agent["history"]
        ]

        require(
            record["matched_adaptive"][
                "selected_task_ids"
            ] == original_ids,
            "Original adaptive history mismatch"
        )

        require(
            record["matched_adaptive"]["task_count"]
            == record["matched_random"]["task_count"]
            == agent["tasks_answered"],
            "Matched task budget mismatch"
        )

        require(
            record["fixed_adaptive"]["task_count"]
            == record["fixed_random"]["task_count"]
            == fixed_budget,
            "Fixed task budget mismatch"
        )

        for strategy in (
            "matched_adaptive",
            "matched_random",
            "fixed_adaptive",
            "fixed_random"
        ):

            stored = record[strategy]

            selected_ids = stored[
                "selected_task_ids"
            ]

            require(
                len(selected_ids)
                == len(set(selected_ids))
                == stored["task_count"],
                "Invalid selected task list"
            )

            estimate = estimate_selected_tasks(
                selected_ids,
                potential,
                item_lookup
            )

            require(
                math.isclose(
                    estimate["theta"],
                    stored["estimated_theta"],
                    abs_tol=1e-8
                ),
                "Ability estimate mismatch"
            )

            require(
                math.isclose(
                    estimate["posterior_sd_laplace"],
                    stored["posterior_sd"],
                    abs_tol=1e-8
                ),
                "Posterior SD mismatch"
            )

            require(
                math.isclose(
                    estimate["theta"]
                    - agent["true_theta"],
                    stored["error"],
                    abs_tol=1e-8
                ),
                "Estimation error mismatch"
            )

            reproduced_estimates += 1

    print(
        f"Reproduced estimates: "
        f"{reproduced_estimates}"
    )

    print("Equal task budgets: VERIFIED")

    passed_tests.append(6)

    print("TEST 6: PASSED")

    # Test 7: Reproduce random selection.
    print("\n--- Test 7: Random Selection Reproducibility ---")

    random_seed = comparison["random_order_seed"]

    for index, agent in enumerate(
        agents,
        start=1
    ):

        record = paired_lookup[
            agent["agent_id"]
        ]

        rng = random.Random(
            random_seed + index
        )

        order = rng.sample(
            task_ids,
            len(task_ids)
        )

        matched_count = agent["tasks_answered"]

        require(
            order[:matched_count]
            == record["matched_random"][
                "selected_task_ids"
            ],
            "Matched random selection mismatch"
        )

        require(
            order[:fixed_budget]
            == record["fixed_random"][
                "selected_task_ids"
            ],
            "Fixed random selection mismatch"
        )

    print("Random task selections: REPRODUCED")

    passed_tests.append(7)

    print("TEST 7: PASSED")

    # Test 8: Replay adaptive selections.
    print("\n--- Test 8: Adaptive Selection Replay ---")

    replayed_levels = set()

    for agent in agents:

        true_theta = agent["true_theta"]

        if true_theta in replayed_levels:

            continue

        replayed_levels.add(true_theta)

        replay = simulate_agent(
            agent_id=agent["agent_id"],
            true_theta=true_theta,
            items=items,
            policy=policy,
            seed=agent["response_seed"]
        )

        require(
            replay["potential_responses"]
            == agent["potential_responses"],
            "Synthetic response replay mismatch"
        )

        require(
            replay["history"] == agent["history"],
            "Adaptive history replay mismatch"
        )

        require(
            replay["stopping_reason"]
            == agent["stopping_reason"],
            "Stopping reason replay mismatch"
        )

        record = paired_lookup[
            agent["agent_id"]
        ]

        estimate, selected_ids = run_fixed_adaptive(
            items,
            agent["potential_responses"],
            fixed_budget
        )

        require(
            selected_ids
            == record["fixed_adaptive"][
                "selected_task_ids"
            ],
            "Fixed adaptive replay mismatch"
        )

        require(
            math.isclose(
                estimate["theta"],
                record["fixed_adaptive"][
                    "estimated_theta"
                ],
                abs_tol=1e-8
            ),
            "Fixed adaptive estimate mismatch"
        )

    print(
        f"Ability levels replayed: "
        f"{len(replayed_levels)}"
    )

    print("Adaptive selection replay: VERIFIED")

    passed_tests.append(8)

    print("TEST 8: PASSED")

    # Test 9: Recalculate experimental metrics.
    print("\n--- Test 9: Comparison Metric Validation ---")

    recalculated_simulation = calculate_metrics(
        agents
    )

    require(
        recalculated_simulation
        == simulation["aggregate_metrics"],
        "Simulation aggregate metrics mismatch"
    )

    matched = compare_strategies(
        paired_records,
        "matched_adaptive",
        "matched_random"
    )

    fixed = compare_strategies(
        paired_records,
        "fixed_adaptive",
        "fixed_random"
    )

    require(
        matched
        == comparison["matched_budget_comparison"],
        "Matched comparison metric mismatch"
    )

    require(
        fixed
        == comparison["fixed_budget_comparison"],
        "Fixed comparison metric mismatch"
    )

    print("Aggregate metrics: REPRODUCED")

    print(
        f"Matched-budget RMSE reduction: "
        f"{matched['adaptive_rmse_reduction_percent']:.2f}%"
    )

    print(
        f"Fixed-budget RMSE reduction: "
        f"{fixed['adaptive_rmse_reduction_percent']:.2f}%"
    )

    passed_tests.append(9)

    print("TEST 9: PASSED")

    # Test 10: Calibration data separation.
    print("\n--- Test 10: Empirical Data Protection ---")

    responses = load_json(
        IRT_DIR / "response_records.json"
    )

    readiness = load_json(
        IRT_DIR / "calibration_readiness_report.json"
    )

    require(
        readiness["empirical_calibration_ready"]
        is False,
        "Unexpected calibration readiness status"
    )

    for response in responses["responses"]:

        require(
            response["calibration_eligible"] is False,
            "Unauthorized calibration record"
        )

        require(
            response["data_type"] != "synthetic",
            "Synthetic response leaked into "
            "evaluation response repository"
        )

    print("Synthetic data separation: VERIFIED")

    print("Empirical calibration: PENDING")

    print("Official capability scores: NOT ASSIGNED")

    passed_tests.append(10)

    print("TEST 10: PASSED")

    # Save final Phase 7 validation results.
    report = {
        "schema_version": 1,
        "phase": 7,
        "status": "passed",
        "unit_test_results": unit_results,
        "total_integration_tests": 10,
        "passed_integration_tests": len(passed_tests),
        "passed_test_numbers": passed_tests,
        "benchmark_items": len(items),
        "synthetic_agents": len(agents),
        "reproduced_ability_estimates": (
            reproduced_estimates
        ),
        "replayed_ability_levels": len(replayed_levels),
        "mean_adaptive_tasks": (
            simulation["aggregate_metrics"]["mean_tasks"]
        ),
        "matched_budget_rmse_reduction_percent": (
            matched["adaptive_rmse_reduction_percent"]
        ),
        "fixed_budget_rmse_reduction_percent": (
            fixed["adaptive_rmse_reduction_percent"]
        ),
        "empirical_calibration_ready": False,
        "real_agent_execution_validated": False,
        "limitations": [
            "Simulation-based validation only",
            "Provisional IRT item parameters",
            "Single synthetic cohort",
            "Capability coverage gaps",
            "Real agent integration pending",
            "Benchmark leakage prevention pending",
            "Persistent adaptive session recovery pending"
        ]
    }

    with OUTPUT_FILE.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(report, file, indent=4)

    print("\n" + "=" * 60)
    print("FINAL CAT ENGINE VALIDATION SUMMARY")
    print("=" * 60)

    print(json.dumps(report, indent=4))

    print("\nValidation report saved to:")

    print(OUTPUT_FILE)

    print("\nFINAL RESULT: ALL CAT ENGINE TESTS PASSED")

    print(
        "Controlled adaptive testing engine is ready."
    )

    print("=" * 60)


if __name__ == "__main__":
    main()