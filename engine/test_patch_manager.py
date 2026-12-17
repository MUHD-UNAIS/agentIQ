
import json

from dataclasses import replace

from engine.grading_inputs import (
    GradingInputLoader,
    SUPPORTED_TASK,
    DEFAULT_RUN_ID
)

from engine.grading_workspace import (
    GradingWorkspaceManager
)

from engine.patch_manager import (
    PatchManager,
    PatchApplicationError
)

from sandbox.sandbox_manager import SandboxManager


def require(condition, message):

    if not condition:

        raise RuntimeError(message)


def verify_cleanup(config):

    with SandboxManager(config) as manager:

        remaining = manager.client.containers.list(
            all=True,
            filters={
                "label": [
                    "project=agentiq",
                    "purpose=evaluation-session"
                ]
            }
        )

        require(
            len(remaining) == 0,
            "Grading containers remain"
        )

        print(
            "Remaining containers:",
            len(remaining)
        )


def main():

    print("=" * 60)
    print("AGENT IQ - PATCH MANAGER TEST")
    print("=" * 60)

    loader = GradingInputLoader()

    grading_input = loader.load(
        SUPPORTED_TASK,
        DEFAULT_RUN_ID
    )

    grader = GradingWorkspaceManager()

    patch_manager = PatchManager()

    results = {}

    # TEST 1: Baseline preparation.

    print("\n--- Test 1: Baseline Patch Application ---")

    with grader.open(
        grading_input,
        "baseline"
    ) as (workspace, session):

        baseline = patch_manager.prepare(
            workspace,
            grading_input,
            "baseline"
        )

        require(
            baseline["solution_files"] == [],
            "Baseline contains a solution patch"
        )

        require(
            baseline["changed_files"] == [
                patch_manager.TEST_FILE
            ],
            "Unexpected baseline modifications"
        )

        results["baseline"] = baseline

    print("TEST 1: PASSED")

    # TEST 2: Reference solution preparation.

    print("\n--- Test 2: Reference Patch Application ---")

    with grader.open(
        grading_input,
        "reference"
    ) as (workspace, session):

        reference = patch_manager.prepare(
            workspace,
            grading_input,
            "reference"
        )

        require(
            len(reference["solution_files"]) > 0,
            "Reference solution was not applied"
        )

        require(
            len(reference["patches"]) == 2,
            "Incorrect reference patch count"
        )

        results["reference"] = reference

    print("TEST 2: PASSED")

    # TEST 3: Agent solution preparation.

    print("\n--- Test 3: Agent Patch Application ---")

    with grader.open(
        grading_input,
        "agent"
    ) as (workspace, session):

        agent = patch_manager.prepare(
            workspace,
            grading_input,
            "agent"
        )

        require(
            agent["solution_files"] == [
                "pyproject.toml"
            ],
            "Unexpected mock agent modifications"
        )

        result = workspace.execute([
            "grep",
            "-F",
            "# Agent IQ mock agent test",
            "pyproject.toml"
        ])

        require(
            result["exit_code"] == 0,
            "Saved agent modification not found"
        )

        results["agent"] = agent

    print("TEST 3: PASSED")

    # TEST 4: Compare official benchmark tests.

    print("\n--- Test 4: Benchmark Test Consistency ---")

    hashes = {
        result["test_sha256"]
        for result in results.values()
    }

    require(
        len(hashes) == 1,
        "Benchmark test files differ between modes"
    )

    print("All three benchmark test files are identical.")

    print("Test file hash:", next(iter(hashes)))

    print("TEST 4: PASSED")

    # TEST 5: Verify solution separation.

    print("\n--- Test 5: Solution Separation ---")

    require(
        baseline["solution_files"] == [],
        "Baseline unexpectedly contains a solution"
    )

    require(
        set(reference["solution_files"])
        != set(agent["solution_files"]),
        "Reference and agent modifications are identical"
    )

    print("Baseline, reference and agent changes separated.")

    print("TEST 5: PASSED")

    # TEST 6: Reject an invalid patch.

    print("\n--- Test 6: Invalid Patch Rejection ---")

    with grader.open(
        grading_input,
        "baseline"
    ) as (workspace, session):

        try:

            patch_manager.apply_patch(
                workspace,
                b"This is not a valid Git patch\n",
                "Invalid test patch"
            )

        except PatchApplicationError:

            print("Invalid patch correctly rejected.")

        else:

            raise RuntimeError(
                "Invalid patch was accepted"
            )

        require(
            workspace.get_status() == "",
            "Invalid patch modified the workspace"
        )

        print("Workspace remains unchanged.")

    print("TEST 6: PASSED")

    # TEST 7: Verify benchmark test protection.

    print("\n--- Test 7: Benchmark Test Protection ---")

    # Construct a synthetic submission that attempts
    # to change the protected benchmark test file.

    tampered_input = replace(
        grading_input,
        agent_patch=(
            grading_input.task.grading.test_patch
            .encode("utf-8")
        )
    )

    with grader.open(
        tampered_input,
        "agent"
    ) as (workspace, session):

        try:

            patch_manager.prepare(
                workspace,
                tampered_input,
                "agent"
            )

        except PatchApplicationError as error:

            require(
                "protected benchmark test file"
                in str(error),
                "Unexpected patch rejection"
            )

            print("Protected test modification rejected.")

        else:

            raise RuntimeError(
                "Test protection failed"
            )

    print("TEST 7: PASSED")

    # TEST 8: Verify empty solution handling.

    print("\n--- Test 8: Empty Solution Handling ---")

    with grader.open(
        grading_input,
        "agent"
    ) as (workspace, session):

        empty_input = replace(
            grading_input,
            agent_patch=b""
        )

        result = patch_manager.prepare(
            workspace,
            empty_input,
            "agent"
        )

        require(
            result["solution_files"] == [],
            "Empty solution modified source code"
        )

        require(
            result["test_sha256"]
            == baseline["test_sha256"],
            "Empty solution test mismatch"
        )

        print("Empty solution correctly handled.")

    print("TEST 8: PASSED")

    # TEST 9: Final cleanup.

    print("\n--- Test 9: Final Cleanup ---")

    verify_cleanup(grader.config)

    print("TEST 9: PASSED")

    # Display patch preparation summary.

    print("\n" + "=" * 60)
    print("PATCH PREPARATION SUMMARY")
    print("=" * 60)

    print(json.dumps(results, indent=4))

    print("\nFINAL RESULT: ALL PATCH MANAGER TESTS PASSED")

    print("Benchmark patches are ready for test execution.")

    print("=" * 60)


if __name__ == "__main__":
    main()
