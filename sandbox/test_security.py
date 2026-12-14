
import json
import time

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


def require(condition, message):

    if not condition:
        raise RuntimeError(message)


def verify_removed(manager, container_id):

    try:

        manager.client.containers.get(
            container_id
        )

    except NotFound:

        return

    raise RuntimeError(
        "Container was not removed"
    )


def main():

    print("=" * 60)

    print("AGENT IQ - SANDBOX SECURITY TEST")

    print("=" * 60)

    report = json.loads(
        REPORT_FILE.read_text(
            encoding="utf-8"
        )
    )

    require(
        report["verification_status"] == "passed",
        "Verified environment required"
    )

    image = report["image_id"]

    config = SandboxConfig(

        cpu_limit=1,

        memory_limit_mb=256,

        process_limit=32,

        timeout_seconds=5,

        session_timeout_seconds=120,

        max_output_bytes=4096
    )

    with SandboxManager(config) as manager:

        with SandboxSession(manager, image) as session:

            # TEST 1: CPU restriction.

            print("\n--- Test 1: CPU Limit ---")

            session.container.reload()

            host = session.container.attrs["HostConfig"]

            require(
                host["NanoCpus"] == 1_000_000_000,
                "CPU limit mismatch"
            )

            print("Configured CPU limit: 1 CPU")

            print("TEST 1: PASSED")

            # TEST 2: Memory and swap restriction.

            print("\n--- Test 2: Memory and Swap ---")

            expected_memory = 256 * 1024 * 1024

            require(
                host["Memory"] == expected_memory
                and host["MemorySwap"] == expected_memory,
                "Memory or swap configuration mismatch"
            )

            print("Memory limit: 256 MiB")

            print("Swap disabled.")

            print("TEST 2: PASSED")

            # TEST 3: Process restriction.

            print("\n--- Test 3: Process Limit ---")

            require(
                host["PidsLimit"] == 32,
                "Process limit mismatch"
            )

            print("Process limit: 32")

            print("TEST 3: PASSED")

            # TEST 4: Network isolation.

            print("\n--- Test 4: Network Isolation ---")

            require(
                host["NetworkMode"] == "none",
                "Network is enabled"
            )

            result = session.execute([
                PYTHON,
                "-c",
                (
                    "import socket; "
                    "print(','.join("
                    "name for _, name "
                    "in socket.if_nameindex()))"
                )
            ])

            require(
                result["exit_code"] == 0
                and result["output"].strip() == "lo",
                "Unexpected network interfaces"
            )

            print("Only loopback interface is available.")

            print("TEST 4: PASSED")

            # TEST 5: Privilege restrictions.

            print("\n--- Test 5: Privilege Restrictions ---")

            require(
                not host["Privileged"]
                and host["ReadonlyRootfs"]
                and "ALL" in (
                    host.get("CapDrop") or []
                )
                and "no-new-privileges:true" in (
                    host.get("SecurityOpt") or []
                ),
                "Security configuration mismatch"
            )

            result = session.execute([
                PYTHON,
                "-c",
                (
                    "import os; "
                    "assert os.getuid() == 65534; "
                    "print(os.getuid())"
                )
            ])

            require(
                result["exit_code"] == 0
                and result["output"].strip() == "65534",
                "Non-root verification failed"
            )

            print("Non-root execution verified.")

            print("TEST 5: PASSED")

            # TEST 6: Host mount protection.

            print("\n--- Test 6: Host Mount Protection ---")

            mounts = session.container.attrs.get(
                "Mounts", []
            )

            require(
                not any(
                    mount["Type"] in ("bind", "volume")
                    for mount in mounts
                ),
                "Unexpected host or volume mount"
            )

            result = session.execute([
                "/bin/bash",
                "-c",
                (
                    "test ! -e /var/run/docker.sock "
                    "&& test ! -e /run/docker.sock"
                )
            ])

            require(
                result["exit_code"] == 0,
                "Docker socket exposed"
            )

            print("No host directory mounts.")

            print("Docker socket is unavailable.")

            print("TEST 6: PASSED")

            # TEST 7: Read-only source protection.

            print("\n--- Test 7: Filesystem Protection ---")

            result = session.execute([
                "touch",
                "/testbed/security_test.txt"
            ])

            require(
                result["status"] == "failed",
                "Original repository is writable"
            )

            result = session.execute([
                "touch",
                "/workspace/security_test.txt"
            ])

            require(
                result["status"] == "completed",
                "Temporary workspace is not writable"
            )

            print("Original filesystem protected.")

            print("Workspace remains writable.")

            print("TEST 7: PASSED")

        # TEST 8: Command timeout.

        print("\n--- Test 8: Command Timeout ---")

        with SandboxSession(manager, image) as session:

            container_id = session.container.id

            result = session.execute([
                "/bin/bash",
                "-c",
                "sleep 30 & wait"
            ])

            print("Status:", result["status"])

            print(
                "Duration:",
                result["duration_seconds"]
            )

            require(
                result["status"] == "timeout"
                and result["timed_out"]
                and result["session_terminated"]
                and session.cleanup_success,
                "Timeout enforcement failed"
            )

            verify_removed(
                manager,
                container_id
            )

            print("Timed-out container removed.")

        print("TEST 8: PASSED")

        # TEST 9: Output limit.

        print("\n--- Test 9: Output Limit ---")

        with SandboxSession(manager, image) as session:

            container_id = session.container.id

            result = session.execute([
                PYTHON,
                "-c",
                "print('X' * 8192)"
            ])

            print("Status:", result["status"])

            print(
                "Captured output bytes:",
                result["output_bytes"]
            )

            require(
                result["status"] == "output_limit"
                and result["output_truncated"]
                and result["output_bytes"] == 4096
                and result["session_terminated"]
                and session.cleanup_success,
                "Output limit enforcement failed"
            )

            verify_removed(
                manager,
                container_id
            )

        print("TEST 9: PASSED")

        # TEST 10: Session-wide deadline.

        print("\n--- Test 10: Session Deadline ---")

        short_config = SandboxConfig(

            cpu_limit=1,

            memory_limit_mb=256,

            process_limit=32,

            timeout_seconds=10,

            session_timeout_seconds=2,

            max_output_bytes=4096
        )

        with SandboxManager(short_config) as short_manager:

            with SandboxSession(
                short_manager,
                image
            ) as short_session:

                container_id = short_session.container.id

                time.sleep(2.2)

                try:

                    short_session.execute(["true"])

                except RuntimeError as error:

                    require(
                        str(error)
                        == "Session time budget exceeded",
                        "Unexpected session error"
                    )

                    print("Expired session rejected.")

                else:

                    raise RuntimeError(
                        "Expired session was not blocked"
                    )

                require(
                    short_session.cleanup_success,
                    "Expired session cleanup failed"
                )

                verify_removed(
                    short_manager,
                    container_id
                )

        print("TEST 10: PASSED")

        # TEST 11: Final cleanup.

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
            "Session containers remain"
        )

        print("TEST 11: PASSED")

    print("\n" + "=" * 60)

    print("FINAL RESULT: ALL SECURITY TESTS PASSED")

    print("Sandbox resource controls verified.")

    print("=" * 60)


if __name__ == "__main__":
    main()
