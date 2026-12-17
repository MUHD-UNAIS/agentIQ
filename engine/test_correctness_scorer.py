
import json

from pathlib import Path
from copy import deepcopy

from engine.correctness_scorer import CorrectnessScorer


PROJECT_ROOT = Path(__file__).resolve().parent.parent

RUN_ID = "4e547e48eebf47bda01694e2322146ab"

BASELINE_ID = "5853e1cb90bb436899d93ce1fd4ac8ab"

REFERENCE_ID = "0878fbb8252042748a146f29d7ce08bc"

AGENT_ID = "ccee77ed93eb478a8f4ce3e45353f0ad"


def require(condition, message):

    if not condition:

        raise RuntimeError(message)


def load_report(experiment_id):

    path = (
        PROJECT_ROOT
        / "results"
        / "grading"
        / RUN_ID
        / experiment_id
        / "grading_report.json"
    )

    return json.loads(
        path.read_text(encoding="utf-8")
    )


def expect_rejection(function):

    try:

        function()

    except ValueError as error:

        print("Expected rejection:", error)

    else:

        raise RuntimeError(
            "Invalid grading data was accepted"
        )


def main():

    print("=" * 60)

    print("AGENT IQ - CORRECTNESS SCORER TEST")

    print("=" * 60)

    scorer = CorrectnessScorer()

    # TEST 1: Load actual grading reports.

    print("\n--- Test 1: Grading Report Loading ---")

    baseline = load_report(BASELINE_ID)

    reference = load_report(REFERENCE_ID)

    agent = load_report(AGENT_ID)

    print("Baseline:", BASELINE_ID)

    print("Reference:", REFERENCE_ID)

    print("Agent:", AGENT_ID)

    print("TEST 1: PASSED")

    # TEST 2: Score actual Mock Agent results.

    print("\n--- Test 2: Actual Agent Scoring ---")

    result = scorer.score(
        baseline,
        reference,
        agent
    )

    require(
        result["status"] == "graded"
        and result["binary_correctness"] == 0
        and result["resolved"] is False,
        "Incorrect Mock Agent resolution"
    )

    print(json.dumps(result, indent=4))

    print("TEST 2: PASSED")

    # TEST 3: Verify numerical metrics.

    print("\n--- Test 3: Metric Verification ---")

    metrics = result["metrics"]

    require(
        metrics["bug_fix_success_rate"] == 0.0
        and metrics["regression_preservation_rate"] == 1.0
        and metrics["overall_test_pass_rate"] == 0.866667
        and metrics["improvement_over_baseline"] == 0.0,
        "Incorrect correctness metrics"
    )

    print("All actual metrics are correct.")

    print("TEST 3: PASSED")

    # The remaining tests use synthetic copies.
    # They do not modify the saved grading reports.

    # TEST 4: Simulate a fully correct solution.

    print("\n--- Test 4: Fully Correct Solution ---")

    perfect = deepcopy(agent)

    for item in perfect["test_execution"]["results"]:

        item["status"] = "passed"

    result = scorer.score(
        baseline,
        reference,
        perfect
    )

    require(
        result["resolved"] is True
        and result["binary_correctness"] == 1
        and result["metrics"]["overall_test_pass_rate"] == 1.0,
        "Correct solution scoring failed"
    )

    print("Resolved: True")

    print("Binary correctness: 1")

    print("TEST 4: PASSED")

    # TEST 5: Simulate a partial bug fix.

    print("\n--- Test 5: Partial Bug Fix ---")

    partial = deepcopy(agent)

    for item in partial["test_execution"]["results"]:

        if item["group"] == "FAIL_TO_PASS":

            item["status"] = "passed"

            break

    result = scorer.score(
        baseline,
        reference,
        partial
    )

    require(
        result["resolved"] is False
        and result["binary_correctness"] == 0
        and result["metrics"]["bug_fix_success_rate"] == 0.5,
        "Partial solution scoring failed"
    )

    print("Bug-fix success: 50%")

    print("Binary correctness: 0")

    print("TEST 5: PASSED")

    # TEST 6: Simulate a regression.

    print("\n--- Test 6: Regression Detection ---")

    regression = deepcopy(perfect)

    for item in regression["test_execution"]["results"]:

        if item["group"] == "PASS_TO_PASS":

            item["status"] = "failed"

            break

    result = scorer.score(
        baseline,
        reference,
        regression
    )

    require(
        result["resolved"] is False
        and result["binary_correctness"] == 0
        and result["metrics"]["bug_fix_success_rate"] == 1.0
        and result["pass_to_pass"]["failed"] == 1,
        "Regression scoring failed"
    )

    print("Bug fixed, but regression detected.")

    print("TEST 6: PASSED")

    # TEST 7: Inconclusive evaluation.

    print("\n--- Test 7: Inconclusive Evaluation ---")

    inconclusive = deepcopy(agent)

    inconclusive["test_execution"]["status"] = (
        "inconclusive"
    )

    result = scorer.score(
        baseline,
        reference,
        inconclusive
    )

    require(
        result["status"] == "inconclusive"
        and result["binary_correctness"] is None
        and result["resolved"] is None,
        "Inconclusive result incorrectly scored"
    )

    print("No correctness score assigned.")

    print("TEST 7: PASSED")

    # TEST 8: Reject an invalid baseline.

    print("\n--- Test 8: Invalid Baseline ---")

    invalid_baseline = deepcopy(baseline)

    for item in invalid_baseline["test_execution"]["results"]:

        if item["group"] == "FAIL_TO_PASS":

            item["status"] = "passed"

            break

    expect_rejection(
        lambda: scorer.score(
            invalid_baseline,
            reference,
            agent
        )
    )

    print("TEST 8: PASSED")

    # TEST 9: Reject an invalid reference.

    print("\n--- Test 9: Invalid Reference ---")

    invalid_reference = deepcopy(reference)

    invalid_reference["test_execution"]["results"][0][
        "status"
    ] = "failed"

    expect_rejection(
        lambda: scorer.score(
            baseline,
            invalid_reference,
            agent
        )
    )

    print("TEST 9: PASSED")

    # TEST 10: Reject inconsistent benchmark tests.

    print("\n--- Test 10: Benchmark Consistency ---")

    mismatched = deepcopy(agent)

    mismatched["patch_preparation"]["test_sha256"] = (
        "invalid_hash"
    )

    expect_rejection(
        lambda: scorer.score(
            baseline,
            reference,
            mismatched
        )
    )

    print("TEST 10: PASSED")

    print("\n" + "=" * 60)

    print("FINAL RESULT: ALL CORRECTNESS TESTS PASSED")

    print("Correctness scoring engine is ready.")

    print("=" * 60)


if __name__ == "__main__":
    main()
