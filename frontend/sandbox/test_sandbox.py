
import json

from sandbox.sandbox_config import SandboxConfig
from sandbox.sandbox_manager import SandboxManager


IMAGE = "busybox:1.37"


def require(condition, message):

    if not condition:
        raise RuntimeError(message)


def main():

    print("=" * 60)
    print("AGENT IQ - SANDBOX MANAGER TEST")
    print("=" * 60)

    config = SandboxConfig(

        cpu_limit=1,

        memory_limit_mb=128,

        process_limit=32,

        timeout_seconds=5
    )

    with SandboxManager(config) as manager:

        # TEST 1: Successful command execution

        print("\n--- Test 1: Successful Execution ---")

        result = manager.run(
            IMAGE,
            ["echo", "Agent IQ sandbox working"]
        )

        print(json.dumps(
            result.to_dict(),
            indent=4
        ))

        require(
            result.status == "completed"
            and result.exit_code == 0
            and "Agent IQ sandbox working" in result.output
            and result.cleanup_success,
            "Successful execution test failed"
        )

        print("TEST 1: PASSED")

        # TEST 2: Failed command execution

        print("\n--- Test 2: Failed Execution ---")

        result = manager.run(
            IMAGE,
            ["sh", "-c", "echo Test failure >&2; exit 7"]
        )

        print(json.dumps(
            result.to_dict(),
            indent=4
        ))

        require(
            result.status == "failed"
            and result.exit_code == 7
            and "Test failure" in result.output
            and result.cleanup_success,
            "Failed execution test failed"
        )

        print("TEST 2: PASSED")

        # TEST 3: Execution timeout

        print("\n--- Test 3: Timeout Enforcement ---")

        result = manager.run(
            IMAGE,
            ["sleep", "30"]
        )

        print(json.dumps(
            result.to_dict(),
            indent=4
        ))

        require(
            result.status == "timeout"
            and result.timed_out
            and result.cleanup_success,
            "Timeout enforcement test failed"
        )

        print("TEST 3: PASSED")

        # TEST 4: Non-root execution

        print("\n--- Test 4: Non-root Execution ---")

        result = manager.run(
            IMAGE,
            ["id", "-u"]
        )

        require(
            result.status == "completed"
            and result.output.strip() == "65534"
            and result.cleanup_success,
            "Non-root execution test failed"
        )

        print("Container user:", result.output.strip())

        print("TEST 4: PASSED")

        # TEST 5: Read-only filesystem

        print("\n--- Test 5: Read-only Filesystem ---")

        result = manager.run(
            IMAGE,
            ["touch", "/agentiq_test.txt"]
        )

        print(result.output.strip())

        require(
            result.status == "failed"
            and result.exit_code != 0
            and "Read-only file system" in result.output
            and result.cleanup_success,
            "Filesystem restriction test failed"
        )

        print("TEST 5: PASSED")

        # TEST 6: Writable temporary filesystem

        print("\n--- Test 6: Temporary Storage ---")

        result = manager.run(
            IMAGE,
            [
                "sh",
                "-c",
                "echo sandbox > /tmp/test.txt; "
                "cat /tmp/test.txt"
            ]
        )

        require(
            result.status == "completed"
            and result.output.strip() == "sandbox"
            and result.cleanup_success,
            "Temporary storage test failed"
        )

        print("TEST 6: PASSED")

        # TEST 7: Verify container cleanup

        print("\n--- Test 7: Container Cleanup ---")

        remaining = manager.client.containers.list(

            all=True,

            filters={
                "label": [
                    "project=agentiq",
                    "purpose=sandbox-execution"
                ]
            }
        )

        print("Remaining sandbox containers:", len(remaining))

        require(
            len(remaining) == 0,
            "Container cleanup test failed"
        )

        print("TEST 7: PASSED")

    print("\n" + "=" * 60)

    print("FINAL RESULT: ALL SANDBOX TESTS PASSED")

    print("Sandbox manager is ready.")

    print("=" * 60)


if __name__ == "__main__":
    main()
