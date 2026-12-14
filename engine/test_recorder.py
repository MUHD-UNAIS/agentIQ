
import json
import hashlib
import base64

from pathlib import Path

from sandbox.sandbox_config import SandboxConfig
from sandbox.sandbox_manager import SandboxManager
from sandbox.session_manager import SandboxSession
from sandbox.workspace_manager import WorkspaceManager

from agents.base_agent import AgentTask
from agents.agent_context import AgentContext
from agents.mock_agent import MockAgent

from engine.evaluation_recorder import EvaluationRecorder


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


def load_task():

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
    print("AGENT IQ - EVALUATION RECORDER TEST")
    print("=" * 60)

    task = load_task()

    report = json.loads(
        REPORT_FILE.read_text(
            encoding="utf-8"
        )
    )

    require(
        report["verification_status"] == "passed"
        and report["task_id"] == task.task_id
        and report["expected_base_commit"]
        == task.repository.base_commit,
        "Environment verification required"
    )

    image_id = report["image_id"]

    config = SandboxConfig(
        cpu_limit=2,
        memory_limit_mb=4096,
        process_limit=256,
        timeout_seconds=120
    )

    recorder = EvaluationRecorder()

    with SandboxManager(config) as manager:

        session = SandboxSession(
            manager,
            image_id
        )

        with session:

            workspace = WorkspaceManager(session)

            workspace.prepare()

            # TEST 1: Execute the mock agent.

            print("\n--- Test 1: Agent Execution ---")

            context = AgentContext(
                workspace,
                max_commands=10
            )

            agent = MockAgent()

            result = agent.run(
                task,
                context
            )

            require(
                result.status == "completed",
                "Mock agent failed"
            )

            print("TEST 1: PASSED")

            # TEST 2: Verify agent-only action history.

            print("\n--- Test 2: Action Collection ---")

            actions = context.action_history

            require(
                len(actions) == 3,
                "Unexpected action history length"
            )

            require(
                [item["action_number"] for item in actions]
                == [1, 2, 3],
                "Incorrect action numbering"
            )

            for action in actions:

                print(
                    f"Action {action['action_number']}: "
                    f"{action['command']} "
                    f"-> exit {action['exit_code']}"
                )

            print("TEST 2: PASSED")

            # TEST 3: Capture the mock agent patch.

            print("\n--- Test 3: Patch Collection ---")

            patch = recorder.capture_patch(
                workspace
            )

            require(
                b"+# Agent IQ mock agent test" in patch,
                "Expected patch content missing"
            )

            print("Patch size:", len(patch), "bytes")

            print("TEST 3: PASSED")

            # TEST 4: Save the evaluation.

            print("\n--- Test 4: Save Evaluation ---")

            saved = recorder.save_run(
                task=task,
                agent_result=result,
                context=context,
                workspace=workspace,
                image_id=image_id
            )

            run_dir = Path(
                saved["run_directory"]
            )

            print("Evaluation ID:", saved["run_id"])

            print("Evaluation directory:", run_dir)

            for filename in [
                "evaluation.json",
                "actions.json",
                "solution.patch"
            ]:

                require(
                    (run_dir / filename).is_file(),
                    f"Missing artifact: {filename}"
                )

                print(filename, "created")

            print("TEST 4: PASSED")

            # TEST 5: Verify persisted data.

            print("\n--- Test 5: Record Integrity ---")

            metadata = json.loads(
                (run_dir / "evaluation.json")
                .read_text(encoding="utf-8")
            )

            saved_actions = json.loads(
                (run_dir / "actions.json")
                .read_text(encoding="utf-8")
            )

            saved_patch = (
                run_dir / "solution.patch"
            ).read_bytes()

            require(
                metadata["task_id"] == TASK_ID
                and metadata["commands_executed"] == 3
                and saved_actions == actions
                and saved_patch == patch,
                "Saved evaluation data mismatch"
            )

            require(
                hashlib.sha256(saved_patch).hexdigest()
                == metadata["patch_sha256"],
                "Patch hash mismatch"
            )

            require(
                len(saved_patch)
                == metadata["patch_size_bytes"],
                "Patch size mismatch"
            )

            require(
                metadata["grading_status"] == "pending"
                and metadata["resolved"] is None
                and metadata["capability_scores"] is None,
                "Unexpected grading information"
            )

            print("Patch SHA-256:", metadata["patch_sha256"])

            print("TEST 5: PASSED")

            # The remaining workspace changes are test
            # fixtures, not part of the saved agent run.

            # TEST 6: Capture newly created files.

            print("\n--- Test 6: New File Capture ---")

            change = workspace.execute([
                workspace.PYTHON,
                "-c",
                (
                    "from pathlib import Path; "
                    "Path('agentiq_new_file.txt')"
                    ".write_text('new file\\n'); "
                    "Path('agentiq_binary.dat')"
                    ".write_bytes(bytes([0, 1, 255]))"
                )
            ])

            require(
                change["exit_code"] == 0,
                "New file creation failed"
            )

            expanded_patch = recorder.capture_patch(
                workspace
            )

            require(
                b"agentiq_new_file.txt" in expanded_patch
                and b"+new file" in expanded_patch
                and b"agentiq_binary.dat" in expanded_patch
                and b"GIT binary patch" in expanded_patch,
                "New file capture failed"
            )

            print("New text and binary files captured.")

            print("TEST 6: PASSED")

            # TEST 7: Capture deleted files.

            print("\n--- Test 7: Deleted File Capture ---")

            change = workspace.execute([
                "rm",
                "docs/Makefile"
            ])

            require(
                change["exit_code"] == 0,
                "File deletion failed"
            )

            expanded_patch = recorder.capture_patch(
                workspace
            )

            require(
                b"diff --git a/docs/Makefile b/docs/Makefile"
                in expanded_patch
                and b"deleted file mode" in expanded_patch,
                "Deleted file capture failed"
            )

            print("Deleted file captured.")

            print("TEST 7: PASSED")

            # TEST 8: Check the normal Git index.

            print("\n--- Test 8: Git Index Protection ---")

            staged = workspace.execute([
                "git",
                "diff",
                "--cached",
                "--name-only"
            ])

            require(
                staged["exit_code"] == 0
                and staged["output"].strip() == "",
                "Patch collector modified the real Git index"
            )

            print("Original staging area unchanged.")

            print("TEST 8: PASSED")

            # TEST 9: Validate patch applicability.

            print("\n--- Test 9: Patch Applicability ---")

            encoded_patch = base64.b64encode(
                expanded_patch
            ).decode("ascii")

            check = workspace.execute([
                "/bin/bash",
                "-c",
                (
                    'set -euo pipefail; '
                    'printf "%s" "$1" | base64 -d | '
                    'git apply --cached --check -'
                ),
                "patch-check",
                encoded_patch
            ])

            require(
                check["exit_code"] == 0,
                "Generated patch cannot be applied: "
                + check["output"]
            )

            print("Patch applies to the baseline index.")

            print("TEST 9: PASSED")

        # TEST 10: Verify persistence after cleanup.

        print("\n--- Test 10: Artifact Persistence ---")

        require(
            session.cleanup_success,
            "Session cleanup failed"
        )

        require(
            (run_dir / "evaluation.json").is_file()
            and (run_dir / "actions.json").is_file()
            and (run_dir / "solution.patch").read_bytes()
            == saved_patch,
            "Saved artifacts missing after cleanup"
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

        require(
            len(remaining) == 0,
            "Evaluation containers remain"
        )

        print("Saved artifacts remain available.")

        print("Remaining session containers:", len(remaining))

        print("TEST 10: PASSED")

    print("\n" + "=" * 60)

    print("Evaluation artifacts saved to:")

    print(run_dir)

    print("\nFINAL RESULT: ALL RECORDER TESTS PASSED")

    print("Evaluation recording system is ready.")

    print("=" * 60)


if __name__ == "__main__":
    main()
