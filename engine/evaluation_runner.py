
import json
import uuid
import base64
import hashlib
import shutil
import time
import argparse

from pathlib import Path
from datetime import datetime, timezone

from docker.errors import NotFound

from sandbox.sandbox_config import SandboxConfig
from sandbox.sandbox_manager import SandboxManager
from sandbox.session_manager import SandboxSession
from sandbox.workspace_manager import WorkspaceManager

from agents.base_agent import AgentTask
from agents.agent_context import AgentContext
from agents.mock_agent import MockAgent

from engine.evaluation_recorder import EvaluationRecorder

from engine.evaluation_profile import (
    EvaluationProtocol,
    build_evaluation_profile
)


PROJECT_ROOT = Path(__file__).resolve().parent.parent

AGENT_TASKS_FILE = (
    PROJECT_ROOT
    / "benchmarks"
    / "data"
    / "agent_tasks.json"
)

ENVIRONMENT_DIR = (
    PROJECT_ROOT
    / "results"
    / "environments"
)

SUPPORTED_TASK = "astropy__astropy-12907"

REVIEWED_HEAD = (
    "d350420dae50c80ca33b845734c31428d62af0a8"
)

REVIEWED_TREE = (
    "507f65ecab7408b900788d937fdad20e5b4e87b8"
)

REVIEWED_IMAGE = (
    "sha256:"
    "e082963099ed7d5a5f75a0be46e338be36"
    "faae33b2cba5289a9ddbd505997f1f"
)


class EvaluationRunner:

    def __init__(self, config=None):

        self.config = config or SandboxConfig()

        self.recorder = EvaluationRecorder()


    def load_task(self, task_id):

        if task_id != SUPPORTED_TASK:

            raise ValueError(
                "Only the reviewed Astropy task "
                "is supported in this development stage"
            )

        records = json.loads(
            AGENT_TASKS_FILE.read_text(
                encoding="utf-8"
            )
        )

        matches = [
            record
            for record in records
            if record["task_id"] == task_id
        ]

        if len(matches) != 1:

            raise ValueError(
                "Expected exactly one matching task"
            )

        return AgentTask.from_record(matches[0])


    def load_environment(self, task):

        report_file = (
            ENVIRONMENT_DIR
            / f"{task.task_id}.json"
        )

        if not report_file.is_file():

            raise FileNotFoundError(
                "Environment report not found"
            )

        report = json.loads(
            report_file.read_text(
                encoding="utf-8"
            )
        )

        if report["verification_status"] != "passed":

            raise RuntimeError(
                "Environment verification has not passed"
            )

        if report["task_id"] != task.task_id:

            raise RuntimeError(
                "Environment task mismatch"
            )

        if (
            report["expected_base_commit"]
            != task.repository.base_commit
        ):

            raise RuntimeError(
                "Environment base commit mismatch"
            )

        if report["image_id"] != REVIEWED_IMAGE:

            raise RuntimeError(
                "Docker image has not been reviewed"
            )

        return report


    def verify_source(
        self,
        session,
        expected_head=REVIEWED_HEAD
    ):

        result = session.execute([
            "git",
            "-c",
            "safe.directory=/testbed",
            "rev-parse",
            "HEAD"
        ])

        if (
            result["exit_code"] != 0
            or result["output"].strip()
            != expected_head
        ):

            raise RuntimeError(
                "Source repository verification failed"
            )

        print("Reviewed source commit: PASSED")


    def verify_workspace(self, workspace):

        result = workspace.execute([
            "git",
            "rev-parse",
            "HEAD^{tree}"
        ])

        if (
            result["exit_code"] != 0
            or result["output"].strip()
            != REVIEWED_TREE
        ):

            raise RuntimeError(
                "Workspace tree verification failed"
            )

        if workspace.get_status():

            raise RuntimeError(
                "Initial workspace is not clean"
            )

        print("Workspace verification: PASSED")


    def verify_artifacts(self, saved):

        run_dir = Path(
            saved["run_directory"]
        )

        metadata = json.loads(
            (run_dir / "evaluation.json")
            .read_text(encoding="utf-8")
        )

        actions = json.loads(
            (run_dir / "actions.json")
            .read_text(encoding="utf-8")
        )

        patch = (
            run_dir / "solution.patch"
        ).read_bytes()

        if (
            hashlib.sha256(patch).hexdigest()
            != metadata["patch_sha256"]
        ):

            raise RuntimeError(
                "Saved patch integrity check failed"
            )

        if len(patch) != metadata["patch_size_bytes"]:

            raise RuntimeError(
                "Saved patch size mismatch"
            )

        if len(actions) != metadata["actions_recorded"]:

            raise RuntimeError(
                "Saved action count mismatch"
            )

        print("Artifact integrity: PASSED")


    def run(
        self,
        task_id,
        max_commands=20,
        evaluation_mode="controlled_mock"
    ):

        if evaluation_mode not in (
            "controlled_mock",
            "controlled_clean_mock"
        ):

            raise ValueError(
                "Unsupported evaluation mode"
            )

        if (
            type(max_commands) is not int
            or max_commands <= 0
        ):

            raise ValueError(
                "Command budget must be a positive integer"
            )

        started_at = time.monotonic()

        print("=" * 60)

        print("AGENT IQ - EVALUATION RUNNER")

        print("=" * 60)

        # Stage 1: Load benchmark task.

        print("\n--- Stage 1: Task Loading ---")

        task = self.load_task(task_id)

        print("Task ID:", task.task_id)

        print("Repository:", task.repository.name)

        print("Base commit:", task.repository.base_commit)

        # Stage 2: Verify execution environment.

        print("\n--- Stage 2: Environment Loading ---")

        environment = self.load_environment(task)

        evaluation_profile = None

        expected_head = REVIEWED_HEAD

        image_id = environment["image_id"]

        if evaluation_mode == "controlled_clean_mock":

            protocol = EvaluationProtocol(
                max_commands=max_commands,
                max_tool_requests=max_commands,
                cpu_limit=self.config.cpu_limit,
                memory_limit_mb=self.config.memory_limit_mb,
                process_limit=self.config.process_limit,
                command_timeout_seconds=self.config.timeout_seconds,
                session_timeout_seconds=(
                    self.config.session_timeout_seconds
                ),
                max_output_bytes=self.config.max_output_bytes
            )

            evaluation_profile = build_evaluation_profile(
                task_id,
                protocol
            )

            image_id = evaluation_profile[
                "execution_environment"
            ]["image_id"]

            expected_head = evaluation_profile[
                "execution_environment"
            ]["source_commit"]

            print(
                "Trusted grading image:",
                evaluation_profile[
                    "grading_environment"
                ]["image_id"]
            )

            print(
                "Evaluation profile:",
                evaluation_profile["profile_id"]
            )

        print("Docker image:", image_id)

        print("Environment verification: PASSED")

        # Only the trusted mock adapter is enabled.

        agent = MockAgent()

        print("Evaluation mode:", evaluation_mode)

        print("Agent:", agent.name)

        with SandboxManager(self.config) as manager:

            session = SandboxSession(
                manager,
                image_id
            )

            with session:

                # Stage 3: Start evaluation container.

                print("\n--- Stage 3: Sandbox Startup ---")

                container_id = session.container.id

                print("Session ID:", session.session_id)

                print("Container ID:", container_id)

                self.verify_source(
                    session,
                    expected_head=expected_head
                )

                # Stage 4: Prepare isolated workspace.

                print("\n--- Stage 4: Workspace Preparation ---")

                workspace = WorkspaceManager(session)

                workspace.prepare()

                self.verify_workspace(workspace)

                # Stage 5: Execute agent.

                print("\n--- Stage 5: Agent Execution ---")

                context = AgentContext(
                    workspace,
                    max_commands=max_commands
                )

                agent_result = agent.run(
                    task,
                    context
                )

                print("\nAgent execution result:")

                print(json.dumps(
                    agent_result.to_dict(),
                    indent=4
                ))

                if session.container is None:

                    raise RuntimeError(
                        "Session terminated before "
                        "patch collection"
                    )

                # Stage 6: Save execution evidence.

                print("\n--- Stage 6: Evaluation Recording ---")

                saved = self.recorder.save_run(
                    task=task,
                    agent_result=agent_result,
                    context=context,
                    workspace=workspace,
                    image_id=image_id,
                    evaluation_mode=evaluation_mode,
                    evaluation_profile=evaluation_profile
                )

                print("Evaluation ID:", saved["run_id"])

                print(
                    "Artifacts saved to:",
                    saved["run_directory"]
                )

            # Stage 7: Verify container cleanup.

            print("\n--- Stage 7: Container Cleanup ---")

            if not session.cleanup_success:

                raise RuntimeError(
                    "Session cleanup failed"
                )

            try:

                manager.client.containers.get(
                    container_id
                )

            except NotFound:

                print("Container removal: PASSED")

            else:

                raise RuntimeError(
                    "Evaluation container still exists"
                )

        # Stage 8: Verify persisted artifacts.

        print("\n--- Stage 8: Artifact Verification ---")

        self.verify_artifacts(saved)

        total_duration = round(
            time.monotonic() - started_at,
            4
        )

        summary = {

            "run_id": saved["run_id"],

            "task_id": task.task_id,

            "agent_name": agent.name,

            "evaluation_mode": evaluation_mode,

            "status": agent_result.status,

            "commands_executed":
                agent_result.commands_executed,

            "command_budget": max_commands,

            "remaining_commands":
                context.remaining_commands,

            "patch_available":
                saved["metadata"]["patch_available"],

            "patch_size_bytes":
                saved["metadata"]["patch_size_bytes"],

            "patch_sha256":
                saved["metadata"]["patch_sha256"],

            "agent_duration_seconds":
                agent_result.duration_seconds,

            "total_duration_seconds":
                total_duration,

            "cleanup_success": True,

            "grading_status": "pending",

            "resolved": None,

            "capability_scores": None,

            "run_directory":
                saved["run_directory"]
        }

        if evaluation_profile is not None:

            summary.update({
                "execution_image_id": image_id,

                "grading_image_id": (
                    evaluation_profile[
                        "grading_environment"
                    ]["image_id"]
                ),

                "profile_id": (
                    evaluation_profile["profile_id"]
                ),

                "protocol_id": (
                    evaluation_profile["protocol_id"]
                )
            })

        print("\n" + "=" * 60)

        print("EVALUATION SUMMARY")

        print("=" * 60)

        print(json.dumps(summary, indent=4))

        return summary


def main():

    parser = argparse.ArgumentParser(

        description="Agent IQ Evaluation Runner"
    )

    parser.add_argument(

        "--task-id",

        default=SUPPORTED_TASK
    )

    parser.add_argument(

        "--max-commands",

        type=int,

        default=20
    )

    parser.add_argument(
        "--evaluation-mode",
        choices=[
            "controlled_mock",
            "controlled_clean_mock"
        ],
        default="controlled_mock"
    )

    args = parser.parse_args()

    config = SandboxConfig(

        cpu_limit=2,

        memory_limit_mb=4096,

        process_limit=256,

        timeout_seconds=120,

        session_timeout_seconds=600,

        max_output_bytes=1024 * 1024
    )

    runner = EvaluationRunner(config)

    try:

        summary = runner.run(
            task_id=args.task_id,
            max_commands=args.max_commands,
            evaluation_mode=args.evaluation_mode
        )

    except Exception as error:

        print("\nEVALUATION FAILED")

        print(f"{type(error).__name__}: {error}")

        raise SystemExit(1)

    if summary["status"] != "completed":

        print("\nAGENT EXECUTION FAILED")

        raise SystemExit(1)

    print("\nFINAL RESULT: CONTROLLED EVALUATION PASSED")

    print("Evaluation artifacts are ready for future grading.")

    print("=" * 60)


if __name__ == "__main__":
    main()
