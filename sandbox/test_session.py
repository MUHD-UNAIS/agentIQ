
import json

from pathlib import Path

from docker.errors import NotFound

from sandbox.sandbox_config import SandboxConfig
from sandbox.sandbox_manager import SandboxManager
from sandbox.session_manager import SandboxSession


PROJECT_ROOT = Path(__file__).resolve().parent.parent

TASK_ID = "astropy__astropy-12907"

REPORT_FILE = (
    PROJECT_ROOT
    / "results"
    / "environments"
    / f"{TASK_ID}.json"
)

PYTHON = "/opt/miniconda3/envs/testbed/bin/python"

REVIEWED_HEAD = (
    "d350420dae50c80ca33b845734c31428d62af0a8"
)


def require(condition, message):

    if not condition:
        raise RuntimeError(message)


def load_verified_image():

    report = json.loads(
        REPORT_FILE.read_text(encoding="utf-8")
    )

    require(
        report["task_id"] == TASK_ID,
        "Environment task ID mismatch"
    )

    require(
        report["verification_status"] == "passed",
        "Environment smoke test has not passed"
    )

    return report["image_id"]


def main():

    print("=" * 60)
    print("AGENT IQ - SESSION MANAGER TEST")
    print("=" * 60)

    image = load_verified_image()

    print("\nTask ID:", TASK_ID)

    print("Verified image:", image)

    config = SandboxConfig(

        cpu_limit=2,

        memory_limit_mb=4096,

        process_limit=256,

        timeout_seconds=15
    )

    with SandboxManager(config) as manager:

        session = SandboxSession(
            manager,
            image
        )

        with session:

            # TEST 1: Persistent container startup

            print("\n--- Test 1: Session Startup ---")

            state = session.inspect()

            container_id = state["container_id"]

            print("Session ID:", state["session_id"])

            print("Container ID:", container_id)

            print("Status:", state["status"])

            require(
                state["running"],
                "Session startup failed"
            )

            print("TEST 1: PASSED")

            # TEST 2: Sandbox security configuration

            print("\n--- Test 2: Security Configuration ---")

            require(
                state["network_mode"] == "none"
                and state["read_only"]
                and not state["privileged"],
                "Sandbox configuration mismatch"
            )

            result = session.execute(
                ["id", "-u"]
            )

            require(
                result["exit_code"] == 0
                and result["output"].strip() == "65534",
                "Non-root execution failed"
            )

            print("Network:", state["network_mode"])

            print("Read-only:", state["read_only"])

            print("User:", result["output"].strip())

            print("TEST 2: PASSED")

            # TEST 3: Verify repository

            print("\n--- Test 3: Repository Verification ---")

            result = session.execute([
                "git",
                "-c",
                "safe.directory=/testbed",
                "rev-parse",
                "HEAD"
            ])

            print("Repository HEAD:", result["output"].strip())

            require(
                result["exit_code"] == 0
                and result["output"].strip()
                == REVIEWED_HEAD,
                "Repository HEAD mismatch"
            )

            print("TEST 3: PASSED")

            # TEST 4: Python environment

            print("\n--- Test 4: Python Runtime ---")

            result = session.execute([
                PYTHON,
                "--version"
            ])

            print(result["output"].strip())

            require(
                result["exit_code"] == 0,
                "Python execution failed"
            )

            print("TEST 4: PASSED")

            # TEST 5: Create persistent temporary data

            print("\n--- Test 5: Create Session File ---")

            result = session.execute([
                "/bin/bash",
                "-c",
                "echo persistent-session > /tmp/session_test.txt"
            ])

            require(
                result["exit_code"] == 0,
                "Session file creation failed"
            )

            print("Session file created.")

            print("TEST 5: PASSED")

            # TEST 6: Read file in another command

            print("\n--- Test 6: Session Persistence ---")

            result = session.execute([
                "cat",
                "/tmp/session_test.txt"
            ])

            print("File contents:", result["output"].strip())

            require(
                result["exit_code"] == 0
                and result["output"].strip()
                == "persistent-session"
                and result["container_id"] == container_id,
                "Session persistence test failed"
            )

            print("TEST 6: PASSED")

            # TEST 7: Failed command handling

            print("\n--- Test 7: Failed Command ---")

            result = session.execute([
                "/bin/bash",
                "-c",
                "echo intentional-failure >&2; exit 7"
            ])

            print("Exit code:", result["exit_code"])

            require(
                result["exit_code"] == 7
                and session.inspect()["running"],
                "Failed command handling failed"
            )

            print("Session remains active.")

            print("TEST 7: PASSED")

            # TEST 8: Command history

            print("\n--- Test 8: Command History ---")

            history = session.command_history

            require(
                len(history) == 6,
                "Unexpected command history length"
            )

            require(
                all(
                    item["container_id"] == container_id
                    for item in history
                ),
                "Commands used different containers"
            )

            print("Recorded commands:", len(history))

            for item in history:

                print(
                    f"Command {item['command_number']}: "
                    f"{item['command']} "
                    f"-> exit {item['exit_code']}"
                )

            print("TEST 8: PASSED")

            # TEST 9: Stop container

            print("\n--- Test 9: Session Stop ---")

            session.stop()

            state = session.inspect()

            require(
                not state["running"]
                and state["status"] == "exited",
                "Container stop failed"
            )

            print("Container status:", state["status"])

            print("TEST 9: PASSED")

        # TEST 10: Container cleanup

        print("\n--- Test 10: Session Cleanup ---")

        require(
            session.cleanup_success,
            "Session cleanup failed"
        )

        try:

            manager.client.containers.get(
                container_id
            )

            raise RuntimeError(
                "Container still exists"
            )

        except NotFound:

            print("Session container removed.")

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
            "Session containers remain"
        )

        print("TEST 10: PASSED")

    print("\n" + "=" * 60)

    print("FINAL RESULT: ALL SESSION TESTS PASSED")

    print("Persistent evaluation sessions are ready.")

    print("=" * 60)


if __name__ == "__main__":
    main()
