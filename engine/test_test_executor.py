import json

from engine.grading_inputs import (
    GradingInputLoader,
    SUPPORTED_TASK,
    DEFAULT_RUN_ID
)

from engine.grading_workspace import (
    GradingWorkspaceManager
)

from engine.patch_manager import PatchManager

from engine.test_executor import TestExecutor

from sandbox.sandbox_manager import SandboxManager


SYNTHETIC_TESTS = """
import pytest


def test_success():

    assert 2 + 2 == 4


def test_failure():

    assert 2 + 2 == 5


@pytest.mark.skip(reason="Intentional skip")
def test_skipped():

    pass


@pytest.fixture
def broken_fixture():

    raise RuntimeError("Intentional fixture error")


def test_fixture_error(broken_fixture):

    pass
"""


def require(condition, message):

    if not condition:

        raise RuntimeError(message)


def main():

    print("=" * 60)

    print("AGENT IQ - TEST EXECUTOR VALIDATION")

    print("=" * 60)

    loader = GradingInputLoader()

    grading_input = loader.load(
        SUPPORTED_TASK,
        DEFAULT_RUN_ID
    )

    grader = GradingWorkspaceManager()

    patch_manager = PatchManager()

    executor = TestExecutor()

    with grader.open(
        grading_input,
        "baseline"
    ) as (workspace, session):

        # TEST 1: Prepare synthetic test cases.

        print("\n--- Test 1: Synthetic Test Preparation ---")

        filename = "test_agentiq_sample.py"

        creation = workspace.execute([

            workspace.PYTHON,

            "-c",

            (
                "import sys; "
                "from pathlib import Path; "
                "Path(sys.argv[1]).write_text(sys.argv[2])"
            ),

            filename,

            SYNTHETIC_TESTS
        ])

        require(
            creation["exit_code"] == 0,
            "Synthetic test creation failed"
        )

        print("TEST 1: PASSED")

        # TEST 2: Successful test execution.

        print("\n--- Test 2: Passing Test Detection ---")

        result = executor.execute(
            workspace,
            [f"{filename}::test_success"]
        )

        require(
            result["status"] == "completed"
            and result["counts"]["passed"] == 1
            and result["pytest_exit_code"] == 0,
            "Passing test detection failed"
        )

        print("Passing test correctly identified.")

        print("TEST 2: PASSED")

        # TEST 3: Failed test detection.

        print("\n--- Test 3: Failed Test Detection ---")

        result = executor.execute(
            workspace,
            [f"{filename}::test_failure"]
        )

        require(
            result["status"] == "completed"
            and result["counts"]["failed"] == 1
            and result["pytest_exit_code"] == 1,
            "Failed test detection failed"
        )

        print("Failed assertion correctly identified.")

        print("TEST 3: PASSED")

        # TEST 4: Skipped test detection.

        print("\n--- Test 4: Skipped Test Detection ---")

        result = executor.execute(
            workspace,
            [f"{filename}::test_skipped"]
        )

        require(
            result["status"] == "inconclusive"
            and result["counts"]["skipped"] == 1,
            "Skipped test detection failed"
        )

        print("Skipped test correctly identified.")

        print("TEST 4: PASSED")

        # TEST 5: Fixture error detection.

        print("\n--- Test 5: Fixture Error Detection ---")

        result = executor.execute(
            workspace,
            [f"{filename}::test_fixture_error"]
        )

        require(
            result["status"] == "inconclusive"
            and result["counts"]["error"] == 1,
            "Fixture error detection failed"
        )

        print("Fixture error correctly identified.")

        print("TEST 5: PASSED")

        # TEST 6: Missing test detection.

        print("\n--- Test 6: Missing Test Detection ---")

        result = executor.execute(
            workspace,
            [f"{filename}::test_does_not_exist"]
        )

        require(
            result["status"] == "inconclusive"
            and result["counts"]["missing"] == 1,
            "Missing test detection failed"
        )

        print("Missing test correctly identified.")

        print("TEST 6: PASSED")

    # Use a new independent grading workspace
    # for the real benchmark tests.

    with grader.open(
        grading_input,
        "baseline"
    ) as (workspace, session):

        # TEST 7: Prepare official benchmark tests.

        print("\n--- Test 7: Benchmark Test Preparation ---")

        preparation = patch_manager.prepare(
            workspace,
            grading_input,
            "baseline"
        )

        require(
            preparation["status"] == "prepared",
            "Benchmark preparation failed"
        )

        print("TEST 7: PASSED")

        # TEST 8: Execute actual benchmark tests.

        print("\n--- Test 8: Benchmark Test Execution ---")

        result = executor.execute_benchmark(
            workspace,
            grading_input
        )

        print("\nPytest output:")

        print(result["output"])

        print("\nIndividual test outcomes:")

        for item in result["results"]:

            print(
                f"[{item['group']}] "
                f"{item['status'].upper()} "
                f"{item['test_id']}"
            )

        print("\nResult counts:")

        print(json.dumps(
            result["counts"],
            indent=4
        ))

        expected_count = (

            len(grading_input.task.grading.fail_to_pass)

            + len(grading_input.task.grading.pass_to_pass)
        )

        require(
            result["requested_tests"]
            == expected_count,
            "Unexpected benchmark test count"
        )

        require(
            result["collected_tests"]
            == expected_count,
            "Benchmark collection mismatch"
        )

        require(
            result["status"] == "completed",
            "Benchmark test run was inconclusive"
        )

        require(
            len(result["results"])
            == expected_count,
            "Incomplete benchmark results"
        )

        print(
            "Pytest exit code:",
            result["pytest_exit_code"]
        )

        print(
            "Execution duration:",
            result["duration_seconds"],
            "seconds"
        )

        print("TEST 8: PASSED")

        # TEST 9: Verify test group assignment.

        print("\n--- Test 9: Test Group Verification ---")

        fail_to_pass = [

            item

            for item in result["results"]

            if item["group"] == "FAIL_TO_PASS"
        ]

        pass_to_pass = [

            item

            for item in result["results"]

            if item["group"] == "PASS_TO_PASS"
        ]

        require(
            {item["test_id"] for item in fail_to_pass}
            == set(
                grading_input.task.grading.fail_to_pass
            ),
            "FAIL_TO_PASS assignment mismatch"
        )

        require(
            {item["test_id"] for item in pass_to_pass}
            == set(
                grading_input.task.grading.pass_to_pass
            ),
            "PASS_TO_PASS assignment mismatch"
        )

        print("FAIL_TO_PASS tests:", len(fail_to_pass))

        print("PASS_TO_PASS tests:", len(pass_to_pass))

        print("TEST 9: PASSED")

        # Report observed group outcomes.

        print("\n--- Observed Benchmark Results ---")

        for name, items in [

            ("FAIL_TO_PASS", fail_to_pass),

            ("PASS_TO_PASS", pass_to_pass)
        ]:

            passed = sum(
                item["status"] == "passed"
                for item in items
            )

            failed = sum(
                item["status"] == "failed"
                for item in items
            )

            print(
                f"{name}: "
                f"{passed} passed, "
                f"{failed} failed"
            )

    # TEST 10: Verify container cleanup.

    print("\n--- Test 10: Final Cleanup ---")

    with SandboxManager(grader.config) as manager:

        remaining = manager.client.containers.list(
            all=True,
            filters={
                "label": [
                    "project=agentiq",
                    "purpose=evaluation-session"
                ]
            }
        )

        print(
            "Remaining containers:",
            len(remaining)
        )

        require(
            len(remaining) == 0,
            "Grading containers remain"
        )

    print("TEST 10: PASSED")

    print("\n" + "=" * 60)

    print("FINAL RESULT: ALL TEST EXECUTOR TESTS PASSED")

    print("Benchmark test execution system is ready.")

    print("=" * 60)


if __name__ == "__main__":
    main()