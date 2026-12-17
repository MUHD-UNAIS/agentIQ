
from engine.grading_inputs import (
    GradingInputLoader,
    SUPPORTED_TASK,
    DEFAULT_RUN_ID
)

from engine.grading_workspace import (
    GradingWorkspaceManager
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
            "Evaluation containers remain"
        )

        print(
            "Remaining evaluation containers:",
            len(remaining)
        )


def main():

    print("=" * 60)

    print("AGENT IQ - GRADING WORKSPACE TEST")

    print("=" * 60)

    loader = GradingInputLoader()

    grading_input = loader.load(
        SUPPORTED_TASK,
        DEFAULT_RUN_ID
    )

    grader = GradingWorkspaceManager()

    # TEST 1: Verify grading environment.

    print("\n--- Test 1: Environment Verification ---")

    image = grader.verify_environment(
        grading_input
    )

    print("Verified image:", image)

    print("TEST 1: PASSED")

    # TEST 2: Initial cleanup.

    print("\n--- Test 2: Initial Cleanup ---")

    verify_cleanup(grader.config)

    print("TEST 2: PASSED")

    container_ids = []

    source_trees = []

    modes = [
        "baseline",
        "reference",
        "agent"
    ]

    # TESTS 3, 4 and 5:
    # Prepare the three independent grading modes.

    for number, mode in enumerate(modes, start=3):

        print(
            f"\n--- Test {number}: "
            f"{mode.title()} Workspace ---"
        )

        with grader.open(
            grading_input,
            mode
        ) as (workspace, session):

            container_ids.append(
                session.container.id
            )

            tree = grader.checked_execute(
                workspace,
                [
                    "git",
                    "rev-parse",
                    "HEAD^{tree}"
                ]
            )

            source_trees.append(tree)

            require(
                workspace.get_status() == "",
                "Grading workspace is not clean"
            )

            # Verify that previous markers do not exist.

            for previous_mode in modes:

                result = workspace.execute([
                    "test",
                    "!",
                    "-e",
                    f"agentiq_{previous_mode}_marker.txt"
                ])

                require(
                    result["exit_code"] == 0,
                    "Previous grading session data leaked"
                )

            # Create a marker for this session.

            result = workspace.execute([
                "touch",
                f"agentiq_{mode}_marker.txt"
            ])

            require(
                result["exit_code"] == 0,
                "Could not write to grading workspace"
            )

            print("Workspace is writable.")

            print("Previous session markers absent.")

        require(
            session.cleanup_success,
            "Grading session cleanup failed"
        )

        print(f"TEST {number}: PASSED")

    # TEST 6: Verify independent containers.

    print("\n--- Test 6: Container Independence ---")

    require(
        len(set(container_ids)) == 3,
        "Grading containers were reused"
    )

    print("Unique grading containers:", len(set(container_ids)))

    print("TEST 6: PASSED")

    # TEST 7: Verify identical initial source trees.

    print("\n--- Test 7: Source Reproducibility ---")

    require(
        len(set(source_trees)) == 1,
        "Grading workspaces have different source trees"
    )

    print("Identical source tree:", source_trees[0])

    print("TEST 7: PASSED")

    # TEST 8: Reject invalid grading mode.

    print("\n--- Test 8: Invalid Grading Mode ---")

    try:

        with grader.open(
            grading_input,
            "invalid_mode"
        ):

            raise AssertionError(
                "Invalid grading mode accepted"
            )

    except ValueError as error:

        require(
            "Invalid grading mode" in str(error),
            "Unexpected error"
        )

        print("Expected rejection:", error)

    print("TEST 8: PASSED")

    # TEST 9: Cleanup after an exception.

    print("\n--- Test 9: Failure Cleanup ---")

    failed_session = None

    try:

        with grader.open(
            grading_input,
            "baseline"
        ) as (workspace, session):

            failed_session = session

            raise RuntimeError(
                "Intentional grading failure"
            )

    except RuntimeError as error:

        require(
            str(error) == "Intentional grading failure",
            "Unexpected grading error"
        )

        print("Expected failure detected.")

    require(
        failed_session is not None
        and failed_session.cleanup_success,
        "Failed grading session was not cleaned up"
    )

    verify_cleanup(grader.config)

    print("TEST 9: PASSED")

    # TEST 10: Final cleanup.

    print("\n--- Test 10: Final Cleanup ---")

    verify_cleanup(grader.config)

    print("TEST 10: PASSED")

    print("\n" + "=" * 60)

    print(
        "FINAL RESULT: ALL GRADING WORKSPACE TESTS PASSED"
    )

    print("Independent grading environments are ready.")

    print("=" * 60)


if __name__ == "__main__":
    main()
