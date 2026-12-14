
import json

from pathlib import Path

from sandbox.sandbox_config import SandboxConfig
from sandbox.sandbox_manager import SandboxManager
from sandbox.session_manager import SandboxSession
from sandbox.workspace_manager import WorkspaceManager

from agents.base_agent import AgentTask
from agents.agent_context import AgentContext
from agents.mock_agent import MockAgent


PROJECT_ROOT = Path(__file__).resolve().parent.parent

TASK_ID = "astropy__astropy-12907"

AGENT_TASKS_FILE = (
    PROJECT_ROOT
    / "benchmarks"
    / "data"
    / "agent_tasks.json"
)

REPORT_FILE = (
    PROJECT_ROOT
    / "results"
    / "environments"
    / f"{TASK_ID}.json"
)


def require(condition, message):

    if not condition:
        raise RuntimeError(message)


def load_agent_task():

    records = json.loads(
        AGENT_TASKS_FILE.read_text(
            encoding="utf-8"
        )
    )

    matches = [
        record
        for record in records
        if record["task_id"] == TASK_ID
    ]

    require(
        len(matches) == 1,
        "Expected exactly one matching task"
    )

    return AgentTask.from_record(matches[0])


def main():

    print("=" * 60)
    print("AGENT IQ - AGENT INTERFACE TEST")
    print("=" * 60)

    # TEST 1: Load agent-visible task.

    print("\n--- Test 1: Agent Task Loading ---")

    task = load_agent_task()

    print("Task ID:", task.task_id)
    print("Repository:", task.repository.name)
    print("Base commit:", task.repository.base_commit)

    require(
        bool(task.problem_statement.strip()),
        "Problem statement is empty"
    )

    print("TEST 1: PASSED")

    # TEST 2: Validate agent-visible fields.

    print("\n--- Test 2: Agent Data Filtering ---")

    payload = task.to_dict()

    require(
        set(payload) == {
            "task_id",
            "title",
            "problem_statement",
            "repository"
        },
        "Unexpected agent task fields"
    )

    require(
        set(payload["repository"]) == {
            "name",
            "base_commit"
        },
        "Unexpected repository fields"
    )

    print("Private metadata excluded from task payload.")

    print("TEST 2: PASSED")

    # Load verified Docker image.

    report = json.loads(
        REPORT_FILE.read_text(
            encoding="utf-8"
        )
    )

    require(
        report["verification_status"] == "passed",
        "Environment verification required"
    )

    require(
        report["task_id"] == task.task_id,
        "Environment task mismatch"
    )

    require(
        report["expected_base_commit"]
        == task.repository.base_commit,
        "Environment base commit mismatch"
    )

    image = report["image_id"]

    config = SandboxConfig(
        cpu_limit=2,
        memory_limit_mb=4096,
        process_limit=256,
        timeout_seconds=120
    )

    with SandboxManager(config) as manager:

        session = SandboxSession(
            manager,
            image
        )

        with session:

            # TEST 3: Prepare agent workspace.

            print("\n--- Test 3: Workspace Preparation ---")

            workspace = WorkspaceManager(session)

            workspace.prepare()

            require(
                workspace.prepared,
                "Workspace preparation failed"
            )

            print("TEST 3: PASSED")

            # TEST 4: Execute mock agent.

            print("\n--- Test 4: Agent Execution ---")

            context = AgentContext(
                workspace,
                max_commands=5
            )

            agent = MockAgent()

            result = agent.run(
                task,
                context
            )

            print("\n--- Agent Result ---")

            print(json.dumps(
                result.to_dict(),
                indent=4
            ))

            require(
                result.status == "completed"
                and result.task_id == TASK_ID
                and result.commands_executed == 3,
                "Agent execution failed"
            )

            print("TEST 4: PASSED")

            # TEST 5: Verify generated modification.

            print("\n--- Test 5: Source Change Verification ---")

            patch = workspace.get_diff()

            require(
                "+# Agent IQ mock agent test" in patch,
                "Agent modification not captured"
            )

            print("Agent-generated change detected.")

            print("TEST 5: PASSED")

            # TEST 6: Command accounting.

            print("\n--- Test 6: Command Accounting ---")

            require(
                context.commands_executed == 3
                and context.remaining_commands == 2,
                "Command accounting failed"
            )

            print(
                "Commands executed:",
                context.commands_executed
            )

            print(
                "Remaining commands:",
                context.remaining_commands
            )

            print("TEST 6: PASSED")

            # TEST 7: Enforce command budget.

            print("\n--- Test 7: Command Budget Enforcement ---")

            for _ in range(2):

                command_result = context.run_command([
                    "true"
                ])

                require(
                    command_result["exit_code"] == 0,
                    "Budget test command failed"
                )

            require(
                context.remaining_commands == 0,
                "Budget calculation failed"
            )

            history_length = len(
                session.command_history
            )

            try:

                context.run_command(["true"])

            except RuntimeError as error:

                require(
                    str(error)
                    == "Agent command budget exceeded",
                    "Unexpected execution error"
                )

                print("Additional command blocked.")

            else:

                raise RuntimeError(
                    "Command budget was not enforced"
                )

            require(
                len(session.command_history)
                == history_length,
                "Blocked command reached the sandbox"
            )

            print("TEST 7: PASSED")

            # TEST 8: Verify original repository.

            print("\n--- Test 8: Original Data Protection ---")

            original = session.execute([
                "git",
                "-c",
                "safe.directory=/testbed",
                "status",
                "--porcelain",
                "--untracked-files=no"
            ])

            require(
                original["exit_code"] == 0
                and original["output"].strip() == "",
                "Original repository modified"
            )

            print("Original repository is unchanged.")

            print("TEST 8: PASSED")

        # TEST 9: Verify cleanup.

        print("\n--- Test 9: Session Cleanup ---")

        require(
            session.cleanup_success,
            "Session cleanup failed"
        )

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
            "Remaining session containers:",
            len(remaining)
        )

        require(
            len(remaining) == 0,
            "Containers remain after execution"
        )

        print("TEST 9: PASSED")

    print("\n" + "=" * 60)

    print("FINAL RESULT: ALL AGENT INTERFACE TESTS PASSED")

    print("Standard agent interface is ready.")

    print("=" * 60)


if __name__ == "__main__":
    main()
