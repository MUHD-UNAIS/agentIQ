
import json

from pathlib import Path

from sandbox.sandbox_config import SandboxConfig
from sandbox.sandbox_manager import SandboxManager
from sandbox.session_manager import SandboxSession
from sandbox.workspace_manager import WorkspaceManager


PROJECT_ROOT = Path(__file__).resolve().parent.parent

TASK_ID = "astropy__astropy-12907"

REPORT_FILE = (
    PROJECT_ROOT
    / "results"
    / "environments"
    / f"{TASK_ID}.json"
)

REVIEWED_HEAD = (
    "d350420dae50c80ca33b845734c31428d62af0a8"
)


def require(condition, message):

    if not condition:
        raise RuntimeError(message)


def main():

    print("=" * 60)
    print("AGENT IQ - WORKSPACE MANAGER TEST")
    print("=" * 60)

    report = json.loads(
        REPORT_FILE.read_text(encoding="utf-8")
    )

    require(
        report["task_id"] == TASK_ID,
        "Task ID mismatch"
    )

    require(
        report["verification_status"] == "passed",
        "Environment verification required"
    )

    image = report["image_id"]

    config = SandboxConfig(
        cpu_limit=2,
        memory_limit_mb=4096,
        process_limit=256,
        timeout_seconds=120
    )

    print("\nTask ID:", TASK_ID)

    with SandboxManager(config) as manager:

        session = SandboxSession(
            manager,
            image
        )

        with session:

            # TEST 1: Verify original source.

            print("\n--- Test 1: Original Repository ---")

            result = session.execute([
                "git",
                "-c",
                "safe.directory=/testbed",
                "rev-parse",
                "HEAD"
            ])

            require(
                result["exit_code"] == 0
                and result["output"].strip()
                == REVIEWED_HEAD,
                "Original repository mismatch"
            )

            print("TEST 1: PASSED")

            workspace = WorkspaceManager(session)

            # TEST 2: Prepare workspace.

            print("\n--- Test 2: Workspace Preparation ---")

            information = workspace.prepare()

            print(json.dumps(
                information,
                indent=4
            ))

            require(
                workspace.prepared,
                "Workspace preparation failed"
            )

            print("TEST 2: PASSED")

            # TEST 3: Clean initial repository.

            print("\n--- Test 3: Clean Git Baseline ---")

            require(
                workspace.get_status() == "",
                "Workspace is not clean"
            )

            result = workspace.execute([
                "git",
                "rev-list",
                "--count",
                "HEAD"
            ])

            require(
                result["exit_code"] == 0
                and result["output"].strip() == "1",
                "Unexpected Git history"
            )

            print("Git history: 1 commit")

            print("TEST 3: PASSED")

            # TEST 4: Verify workspace Python runtime.

            print("\n--- Test 4: Astropy Runtime ---")

            result = workspace.execute([
                workspace.PYTHON,
                "-c",
                (
                    "import astropy; "
                    "from astropy.time import Time; "
                    "from astropy.wcs import WCS; "
                    "print(astropy.__file__); "
                    "print(astropy.__version__)"
                )
            ])

            print(result["output"].strip())

            require(
                result["exit_code"] == 0
                and "/workspace/repo/astropy/"
                in result["output"],
                "Workspace Astropy import failed"
            )

            print("TEST 4: PASSED")

            # TEST 5: Verify Pytest.

            print("\n--- Test 5: Pytest Verification ---")

            result = workspace.execute([
                workspace.PYTHON,
                "-m",
                "pytest",
                "-o",
                "cache_dir=/tmp/.pytest_cache",
                "--version"
            ])

            print(result["output"].strip())

            require(
                result["exit_code"] == 0
                and "pytest" in result["output"],
                "Workspace Pytest verification failed"
            )

            print("TEST 5: PASSED")

            # TEST 6: Modify a tracked file.

            print("\n--- Test 6: Source Modification ---")

            result = workspace.execute([
                "/bin/bash",
                "-c",
                (
                    "printf '\\n# Agent IQ workspace test\\n' "
                    ">> pyproject.toml"
                )
            ])

            require(
                result["exit_code"] == 0,
                "Workspace is not writable"
            )

            print(workspace.get_status())

            require(
                "pyproject.toml" in workspace.get_status(),
                "Modified file not detected"
            )

            print("TEST 6: PASSED")

            # TEST 7: Capture changes.

            print("\n--- Test 7: Git Diff Capture ---")

            patch = workspace.get_diff()

            print(patch)

            require(
                "+# Agent IQ workspace test" in patch,
                "Git diff capture failed"
            )

            print("TEST 7: PASSED")

            # TEST 8: Original source remains unchanged.

            print("\n--- Test 8: Original Data Protection ---")

            result = session.execute([
                "git",
                "-c",
                "safe.directory=/testbed",
                "status",
                "--porcelain",
                "--untracked-files=no"
            ])

            require(
                result["exit_code"] == 0
                and result["output"].strip() == "",
                "Original repository changed"
            )

            result = session.execute([
                "touch",
                "/testbed/agentiq_write_test"
            ])

            require(
                result["exit_code"] != 0,
                "Original repository is writable"
            )

            print("Original source protected.")

            print("TEST 8: PASSED")

            # TEST 9: Restore workspace.

            print("\n--- Test 9: Workspace Restoration ---")

            result = workspace.execute([
                "git",
                "restore",
                "--source=HEAD",
                "--staged",
                "--worktree",
                "pyproject.toml"
            ])

            require(
                result["exit_code"] == 0
                and workspace.get_status() == ""
                and workspace.get_diff() == "",
                "Workspace restoration failed"
            )

            print("Workspace restored to baseline.")

            print("TEST 9: PASSED")

            # Create a marker to test session isolation.

            result = workspace.execute([
                "touch",
                "agentiq_session_marker.txt"
            ])

            require(
                result["exit_code"] == 0,
                "Could not create session marker"
            )

        require(
            session.cleanup_success,
            "First session cleanup failed"
        )

        # TEST 10: Fresh session isolation.

        print("\n--- Test 10: Session Isolation ---")

        with SandboxSession(manager, image) as new_session:

            result = new_session.execute([
                "test",
                "!",
                "-e",
                "/workspace/repo"
            ])

            require(
                result["exit_code"] == 0,
                "Previous workspace still exists"
            )

            new_workspace = WorkspaceManager(
                new_session
            )

            new_workspace.prepare()

            result = new_workspace.execute([
                "test",
                "!",
                "-e",
                "agentiq_session_marker.txt"
            ])

            require(
                result["exit_code"] == 0
                and new_workspace.get_status() == "",
                "Previous session data leaked"
            )

            print("Fresh workspace is clean.")

        require(
            new_session.cleanup_success,
            "Second session cleanup failed"
        )

        print("TEST 10: PASSED")

        # TEST 11: Container cleanup.

        print("\n--- Test 11: Final Cleanup ---")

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
            "Session cleanup incomplete"
        )

        print("TEST 11: PASSED")

    print("\n" + "=" * 60)

    print("FINAL RESULT: ALL WORKSPACE TESTS PASSED")

    print("Writable evaluation workspaces are ready.")

    print("=" * 60)


if __name__ == "__main__":
    main()
