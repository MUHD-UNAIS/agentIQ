import json

from pathlib import Path

from docker.errors import NotFound

from sandbox.sandbox_config import SandboxConfig

from sandbox.sandbox_manager import SandboxManager

from sandbox.session_manager import SandboxSession

from sandbox.workspace_manager import WorkspaceManager


PROJECT_ROOT = Path(__file__).resolve().parents[1]

OUTPUT_DIR = PROJECT_ROOT / "results" / "environments"

SOURCE_IMAGE = (
    "sha256:"
    "e082963099ed7d5a5f75a0be46e338be"
    "36faae33b2cba5289a9ddbd505997f1f"
)

AGENT_IMAGE = (
    "sha256:580cf50b5b786ddb3519e5a8577eb7de5cf83c2ae0dcb11588dffefa19fbc298"
)

AGENT_IMAGE_TAG = "agentiq-agent:astropy-12907"

ORIGINAL_HEAD = (
    "d350420dae50c80ca33b845734c31428d62af0a8"
)

BENCHMARK_BASE = (
    "d16bfe05a744909de4b27f5875fe0d4ed41ce607"
)

EXPECTED_TREE = (
    "507f65ecab7408b900788d937fdad20e5b4e87b8"
)

PYTHON = "/opt/miniconda3/envs/testbed/bin/python"

EXPECTED_ASTROPY_VERSION = (
    "5.1.dev623+gd16bfe05a.d20260815"
)

def require(condition, message):

    if not condition:

        raise RuntimeError(message)


def execute_success(session, command, workdir="/testbed"):

    result = session.execute(
        command,
        workdir=workdir
    )

    require(
        result["exit_code"] == 0,
        f"Command failed: {command}\n"
        f"{result['output']}"
    )

    return result["output"].strip()


def source_git(session, *arguments):

    return execute_success(
        session,
        [
            "git",
            "-c",
            "safe.directory=/testbed",
            *arguments
        ]
    )


def verify_container_removed(client, container_id):

    try:

        client.containers.get(container_id)

    except NotFound:

        return True

    return False


def main():

    print("=" * 60)
    print("AGENT IQ - AGENT-FACING IMAGE VALIDATION")
    print("=" * 60)

    config = SandboxConfig()

    passed_tests = []

    container_ids = []

    with SandboxManager(config) as manager:

        # Test 1: Image identity.
        print("\n--- Test 1: Image Identity ---")

        source = manager.client.images.get(
            SOURCE_IMAGE
        )

        agent = manager.client.images.get(
            AGENT_IMAGE_TAG
        )

        require(
            source.id == SOURCE_IMAGE,
            "Original image identity mismatch"
        )

        require(
            agent.id == AGENT_IMAGE,
            "Agent-facing image identity mismatch"
        )

        require(
            source.id != agent.id,
            "Original and agent images must differ"
        )

        print("Original image: VERIFIED")

        print("Agent image: VERIFIED")

        passed_tests.append(1)

        print("TEST 1: PASSED")

        # Create a session from the agent image.
        with SandboxSession(
            manager,
            AGENT_IMAGE
        ) as session:

            container_ids.append(
                session.container.id
            )

            # Test 2: Sandbox restrictions.
            print("\n--- Test 2: Sandbox Security ---")

            inspection = session.inspect()

            require(
                inspection["network_mode"] == "none",
                "Network isolation failed"
            )

            require(
                inspection["read_only"] is True,
                "Root filesystem is writable"
            )

            require(
                inspection["privileged"] is False,
                "Privileged container detected"
            )

            user = execute_success(
                session,
                ["id", "-u"]
            )

            require(
                user == "65534",
                "Unexpected container user"
            )

            execute_success(
                session,
                [
                    "/bin/bash",
                    "-c",
                    "test ! -e /var/run/docker.sock"
                ]
            )

            print("Network disabled: VERIFIED")

            print("Read-only root filesystem: VERIFIED")

            print("Non-root user: VERIFIED")

            print("Docker socket unavailable: VERIFIED")

            passed_tests.append(2)

            print("TEST 2: PASSED")

            # Test 3: Source snapshot verification.
            print("\n--- Test 3: Source Snapshot ---")

            source_head = source_git(
                session,
                "rev-parse",
                "HEAD"
            )

            source_tree = source_git(
                session,
                "rev-parse",
                "HEAD^{tree}"
            )

            history_count = source_git(
                session,
                "rev-list",
                "--all",
                "--count"
            )

            require(
                source_tree == EXPECTED_TREE,
                "Agent-facing source tree mismatch"
            )

            require(
                history_count == "1",
                "Unexpected Git history count"
            )

            require(
                source_head != ORIGINAL_HEAD,
                "Original source commit still active"
            )

            require(
                source_git(
                    session, "remote"
                ) == "",
                "Unexpected Git remote"
            )

            require(
                source_git(
                    session, "status", "--porcelain"
                ) == "",
                "Agent source repository is not clean"
            )

            print(f"New source commit: {source_head}")

            print(f"Source tree: {source_tree}")

            print(f"Git history: {history_count} commit")

            print("Source tree preservation: PASSED")

            passed_tests.append(3)

            print("TEST 3: PASSED")

            # Test 4: Known original history exclusion.
            print("\n--- Test 4: Original History Exclusion ---")

            for old_commit in (
                ORIGINAL_HEAD,
                BENCHMARK_BASE
            ):

                result = session.execute([
                    "git",
                    "-c",
                    "safe.directory=/testbed",
                    "cat-file",
                    "-e",
                    f"{old_commit}^{{commit}}"
                ])

                require(
                    result["exit_code"] == 128,
                    "Original commit accessible or "
                    "unexpected Git result"
                )

                require(
                    not result.get(
                        "session_terminated", False
                    ),
                    "Session terminated during Git check"
                )

                print(
                    f"Original commit unavailable: "
                    f"{old_commit}"
                )

            execute_success(
                session,
                [
                    "/bin/bash",
                    "-c",
                    "test ! -e "
                    "/testbed/.git/objects/info/alternates"
                ]
            )

            print("Git alternate database: ABSENT")

            passed_tests.append(4)

            print("TEST 4: PASSED")

            # Test 5: Host mount and credential checks.
            print("\n--- Test 5: Host Data Protection ---")

            session.container.reload()

            mounts = session.container.attrs.get(
                "Mounts",
                []
            )

            require(
                all(
                    mount.get("Type") == "tmpfs"
                    for mount in mounts
                ),
                "Unexpected container mount"
            )

            secret_check = """
import os
import sys

secret_names = (
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "AZURE_OPENAI_API_KEY",
    "HF_TOKEN",
    "GITHUB_TOKEN",
    "AWS_ACCESS_KEY_ID",
    "AWS_SECRET_ACCESS_KEY"
)

present = [
    name for name in secret_names
    if os.environ.get(name)
]

if present:
    print("Unexpected credential variables detected")
    sys.exit(1)

print("Known credential variables absent")
"""

            print(
                execute_success(
                    session,
                    [
                        PYTHON,
                        "-c",
                        secret_check
                    ]
                )
            )

            print("Host storage mount check: PASSED")

            passed_tests.append(5)

            print("TEST 5: PASSED")

            # Test 6: Existing workspace preparation.
            print("\n--- Test 6: Workspace Preparation ---")

            workspace = WorkspaceManager(session)

            workspace_information = workspace.prepare()

            require(
                workspace_information["status"]
                == "prepared",
                "Workspace preparation failed"
            )

            require(
                workspace.get_status() == "",
                "Prepared workspace is not clean"
            )

            tree_result = workspace.execute([
                "git",
                "rev-parse",
                "HEAD^{tree}"
            ])

            require(
                tree_result["exit_code"] == 0
                and tree_result["output"].strip()
                == EXPECTED_TREE,
                "Writable workspace tree mismatch"
            )

            print("Workspace source tree: VERIFIED")

            print("Workspace clean baseline: VERIFIED")

            passed_tests.append(6)

            print("TEST 6: PASSED")


            # Test 7: Runtime validation.
            print("\n--- Test 7: Astropy Runtime ---")

            runtime_result = workspace.execute([
                PYTHON,
                "-c",
                (
                    "import astropy; "
                    "from importlib import metadata; "
                    "print(astropy.__file__); "
                    "print('Reported version:', astropy.__version__); "
                    "print('Distribution version:', "
                    "metadata.version('astropy'))"
                )
            ])

            print(runtime_result["output"].strip())

            require(
                runtime_result["exit_code"] == 0,
                "Astropy import failed"
            )

            require(
                "/workspace/repo/astropy/"
                in runtime_result["output"],
                "Astropy imported from unexpected location"
            )

            require(
                f"Reported version: {EXPECTED_ASTROPY_VERSION}"
                in runtime_result["output"].splitlines(),
                "Astropy runtime version mismatch"
            )

            require(
                f"Distribution version: {EXPECTED_ASTROPY_VERSION}"
                in runtime_result["output"].splitlines(),
                "Astropy distribution version mismatch"
            )

            print("Astropy runtime version: VERIFIED")

            print("Distribution metadata: VERIFIED")

            passed_tests.append(7)

            print("TEST 7: PASSED")

            # Test 8: Existing repository tests.
            print("\n--- Test 8: Public Repository Tests ---")

            test_result = workspace.execute([
                PYTHON,
                "-m",
                "pytest",
                "-q",
                "astropy/modeling/tests/test_separable.py"
            ])

            print(test_result["output"].strip())

            require(
                test_result["exit_code"] == 0,
                "Existing repository tests failed"
            )

            # No private benchmark test patch is applied.
            print("Public repository test execution: PASSED")

            passed_tests.append(8)

            print("TEST 8: PASSED")

            # Test 9: Workspace write test.
            print("\n--- Test 9: Workspace Write Access ---")

            write_result = workspace.execute([
                "/bin/bash",
                "-c",
                (
                    "set -e; "
                    "probe=$(mktemp .agentiq-probe.XXXXXX); "
                    "test -f \"$probe\"; "
                    "rm -f \"$probe\""
                )
            ])

            require(
                write_result["exit_code"] == 0,
                "Workspace is not writable"
            )

            require(
                source_git(
                    session, "rev-parse", "HEAD^{tree}"
                ) == EXPECTED_TREE,
                "Original source snapshot changed"
            )

            print("Workspace write access: VERIFIED")

            print("Source snapshot identity: VERIFIED")

            passed_tests.append(9)

            print("TEST 9: PASSED")

        # Test 10: Verify original image and cleanup.
        print("\n--- Test 10: Original Image Protection ---")

        with SandboxSession(
            manager,
            SOURCE_IMAGE
        ) as original_session:

            container_ids.append(
                original_session.container.id
            )

            original_head = source_git(
                original_session,
                "rev-parse",
                "HEAD"
            )

            original_tree = source_git(
                original_session,
                "rev-parse",
                "HEAD^{tree}"
            )

            require(
                original_head == ORIGINAL_HEAD,
                "Original image source changed"
            )

            require(
                original_tree == EXPECTED_TREE,
                "Original image tree changed"
            )

        for container_id in container_ids:

            require(
                verify_container_removed(
                    manager.client,
                    container_id
                ),
                "Temporary container was not removed"
            )

        print("Original benchmark image: UNCHANGED")

        print("Validation containers removed: VERIFIED")

        passed_tests.append(10)

        print("TEST 10: PASSED")

    # Save validation report separately from the
    # original benchmark environment report.
    report = {
        "schema_version": 1,
        "task_id": "astropy__astropy-12907",
        "original_image_id": SOURCE_IMAGE,
        "agent_image_id": AGENT_IMAGE,
        "original_source_commit": ORIGINAL_HEAD,
        "agent_source_commit": source_head,
        "source_tree": EXPECTED_TREE,
        "agent_git_history_count": 1,
        "total_tests": 10,
        "passed_tests": len(passed_tests),
        "passed_test_numbers": passed_tests,
        "known_original_commits_excluded": True,
        "workspace_validation": "passed",

        "expected_astropy_version": EXPECTED_ASTROPY_VERSION,
        "runtime_version_validation": "passed",
        "distribution_version_validation": "passed",

        "public_test_execution": "passed",
        "container_cleanup": "passed",
        
        "private_benchmark_patch_applied": False,
        "real_agent_execution_enabled": False,
        "status": "passed",
        "limitations": [
            "Single benchmark environment validated",
            "Known repository history checks only",
            "Underlying image layers retain original data",
            "Full solution leakage audit pending",
            "Real agent execution pending"
        ]
    }

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    output_file = (
        OUTPUT_DIR
        / "agent_astropy__astropy-12907.json"
    )

    with output_file.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(report, file, indent=4)

    print("\n" + "=" * 60)

    print("AGENT-FACING IMAGE VALIDATION SUMMARY")

    print("=" * 60)

    print(json.dumps(report, indent=4))

    print("\nValidation report saved to:")

    print(output_file)

    print("\nFINAL RESULT: ALL AGENT IMAGE TESTS PASSED")

    print("=" * 60)


if __name__ == "__main__":
    main()