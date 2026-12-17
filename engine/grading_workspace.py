
import json


from contextlib import contextmanager

from docker.errors import NotFound

from sandbox.sandbox_config import SandboxConfig
from sandbox.sandbox_manager import SandboxManager
from sandbox.session_manager import SandboxSession
from sandbox.workspace_manager import WorkspaceManager

from engine.evaluation_runner import (
    SUPPORTED_TASK,
    REVIEWED_IMAGE,
    REVIEWED_HEAD,
    REVIEWED_TREE,
    ENVIRONMENT_DIR
)

from engine.evaluation_profile import (
    validate_evaluation_provenance
)


class GradingWorkspaceManager:

    MODES = {
        "baseline",
        "reference",
        "agent"
    }

    def __init__(self, config=None):

        self.config = config or SandboxConfig(
            cpu_limit=2,
            memory_limit_mb=4096,
            process_limit=256,
            timeout_seconds=120,
            session_timeout_seconds=600,
            max_output_bytes=1024 * 1024
        )

    def verify_environment(self, grading_input):

        task = grading_input.task

        if task.task_id != SUPPORTED_TASK:

            raise ValueError(
                "Grading environment not reviewed for this task"
            )

        report_file = (
            ENVIRONMENT_DIR
            / f"{task.task_id}.json"
        )

        report = json.loads(
            report_file.read_text(encoding="utf-8")
        )

        if report["verification_status"] != "passed":

            raise RuntimeError(
                "Environment verification required"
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
                "Environment image not reviewed"
            )

        validate_evaluation_provenance(
            grading_input.evaluation_metadata,
            task,
            report["image_id"]
        )

        return report["image_id"]

    @staticmethod
    def checked_execute(executor, command):

        result = executor.execute(command)

        if result["exit_code"] != 0:

            raise RuntimeError(
                f"Command failed: {command}\n"
                f"{result['output']}"
            )

        return result["output"].strip()

    def verify_source(self, session):

        head = self.checked_execute(
            session,
            [
                "git",
                "-c",
                "safe.directory=/testbed",
                "rev-parse",
                "HEAD"
            ]
        )

        if head != REVIEWED_HEAD:

            raise RuntimeError(
                "Original source commit mismatch"
            )

        print("Original source verification: PASSED")

    def verify_workspace(self, workspace):

        tree = self.checked_execute(
            workspace,
            [
                "git",
                "rev-parse",
                "HEAD^{tree}"
            ]
        )

        if tree != REVIEWED_TREE:

            raise RuntimeError(
                "Grading workspace tree mismatch"
            )

        if workspace.get_status():

            raise RuntimeError(
                "Initial grading workspace is not clean"
            )

        history_count = self.checked_execute(
            workspace,
            [
                "git",
                "rev-list",
                "--count",
                "HEAD"
            ]
        )

        if history_count != "1":

            raise RuntimeError(
                "Unexpected workspace Git history"
            )

        print("Grading workspace verification: PASSED")

    def verify_runtime(self, workspace):

        output = self.checked_execute(
            workspace,
            [
                workspace.PYTHON,
                "-c",
                (
                    "import astropy; "
                    "import pytest; "
                    "from pathlib import Path; "
                    "assert Path(astropy.__file__)"
                    ".resolve().is_relative_to("
                    "Path('/workspace/repo/astropy')); "
                    "print('Astropy:', astropy.__file__); "
                    "print('Pytest:', pytest.__version__)"
                )
            ]
        )

        print(output)

        self.checked_execute(
            workspace,
            [
                "test",
                "-f",
                "astropy/modeling/tests/test_separable.py"
            ]
        )

        print("Benchmark test file: FOUND")

        print("Grading runtime verification: PASSED")

    @contextmanager
    def open(self, grading_input, mode):

        if mode not in self.MODES:

            raise ValueError(
                f"Invalid grading mode: {mode}"
            )

        image_id = self.verify_environment(
            grading_input
        )

        print(f"\nGrading mode: {mode}")

        with SandboxManager(self.config) as manager:

            session = SandboxSession(
                manager,
                image_id
            )

            with session:

                container_id = session.container.id

                print("Container ID:", container_id)

                self.verify_source(session)

                workspace = WorkspaceManager(
                    session
                )

                workspace.prepare()

                self.verify_workspace(workspace)

                self.verify_runtime(workspace)

                yield workspace, session

            if not session.cleanup_success:

                raise RuntimeError(
                    "Grading session cleanup failed"
                )

            try:

                manager.client.containers.get(
                    container_id
                )

            except NotFound:

                print("Grading container cleanup: PASSED")

            else:

                raise RuntimeError(
                    "Grading container still exists"
                )
    