
import base64
import hashlib


class PatchApplicationError(RuntimeError):

    pass


class PatchManager:

    TEST_FILE = (
        "astropy/modeling/tests/test_separable.py"
    )

    MAX_PATCH_BYTES = 48 * 1024

    MODES = {
        "baseline",
        "reference",
        "agent"
    }

    @staticmethod
    def checked_execute(workspace, command):

        result = workspace.execute(command)

        if result["exit_code"] != 0:

            raise RuntimeError(
                f"Command failed: {command}\n"
                f"{result['output']}"
            )

        return result["output"].strip()

    def apply_patch(self, workspace, patch, patch_name):

        if not isinstance(patch, bytes):

            raise TypeError(
                "Patch must be supplied as bytes"
            )

        if not patch:

            print(f"{patch_name}: No changes")

            return {
                "name": patch_name,
                "status": "empty",
                "size_bytes": 0,
                "sha256": hashlib.sha256(
                    patch
                ).hexdigest()
            }

        if len(patch) > self.MAX_PATCH_BYTES:

            raise ValueError(
                "Patch exceeds current transfer limit"
            )

        encoded_patch = base64.b64encode(
            patch
        ).decode("ascii")

        script = r"""
set -euo pipefail

PATCH_FILE=$(mktemp /tmp/agentiq-patch.XXXXXX)

trap 'rm -f "$PATCH_FILE"' EXIT

printf '%s' "$1" | base64 -d > "$PATCH_FILE"

# Verify patch applicability.

if ! git apply --check --index --whitespace=nowarn "$PATCH_FILE"; then

    echo "PATCH_CHECK_FAILED"

    exit 21

fi

# Apply the validated patch.

git apply --index --whitespace=nowarn "$PATCH_FILE"

echo "PATCH_APPLICATION_PASSED"
"""

        result = workspace.execute([
            "/bin/bash",
            "-c",
            script,
            "patch-application",
            encoded_patch
        ])

        if (
            result["exit_code"] == 21
            and "PATCH_CHECK_FAILED" in result["output"]
        ):

            raise PatchApplicationError(
                f"{patch_name} cannot be applied:\n"
                + result["output"]
            )

        if (
            result["exit_code"] != 0
            or "PATCH_APPLICATION_PASSED"
            not in result["output"]
        ):

            raise RuntimeError(
                f"{patch_name} application failed:\n"
                + result["output"]
            )

        print(f"{patch_name}: APPLIED")

        print("Patch size:", len(patch), "bytes")

        return {
            "name": patch_name,
            "status": "applied",
            "size_bytes": len(patch),
            "sha256": hashlib.sha256(
                patch
            ).hexdigest()
        }

    def get_changed_files(self, workspace):

        output = self.checked_execute(
            workspace,
            [
                "git",
                "diff",
                "--cached",
                "--name-only",
                "--no-renames"
            ]
        )

        return output.splitlines() if output else []

    def verify_test_protection(self, workspace):

        # The benchmark test file must remain unchanged
        # until the official test patch is applied.

        output = self.checked_execute(
            workspace,
            [
                "git",
                "diff",
                "--name-only",
                workspace.get_baseline_commit(),
                "--",
                self.TEST_FILE
            ]
        )

        if output:

            raise PatchApplicationError(
                "Solution modifies the protected "
                "benchmark test file"
            )

        print("Benchmark test protection: PASSED")

    def get_test_hash(self, workspace):

        output = self.checked_execute(
            workspace,
            [
                "sha256sum",
                self.TEST_FILE
            ]
        )

        return output.split()[0]

    def prepare(self, workspace, grading_input, mode):

        if mode not in self.MODES:

            raise ValueError(
                f"Invalid grading mode: {mode}"
            )

        if not workspace.prepared:

            raise RuntimeError(
                "Workspace must be prepared"
            )

        if workspace.get_status():

            raise RuntimeError(
                "Grading workspace must start clean"
            )

        grading = grading_input.task.grading

        patches = []

        original_test_hash = self.get_test_hash(
            workspace
        )

        # Stage 1: Apply the appropriate solution.

        if mode == "baseline":

            print("Baseline: No solution patch applied")

        elif mode == "reference":

            patches.append(
                self.apply_patch(
                    workspace,
                    grading.reference_patch.encode("utf-8"),
                    "Reference solution patch"
                )
            )

        elif mode == "agent":

            patches.append(
                self.apply_patch(
                    workspace,
                    grading_input.agent_patch,
                    "Agent solution patch"
                )
            )

        solution_files = self.get_changed_files(
            workspace
        )

        # Stage 2: Protect the benchmark test file.

        self.verify_test_protection(workspace)

        # Stage 3: Apply the official benchmark tests.

        patches.append(
            self.apply_patch(
                workspace,
                grading.test_patch.encode("utf-8"),
                "Benchmark test patch"
            )
        )

        # Stage 4: Verify final workspace state.

        changed_files = self.get_changed_files(
            workspace
        )

        if self.TEST_FILE not in changed_files:

            raise RuntimeError(
                "Benchmark test file was not updated"
            )

        final_test_hash = self.get_test_hash(
            workspace
        )

        if original_test_hash == final_test_hash:

            raise RuntimeError(
                "Benchmark test content did not change"
            )

        unstaged = self.checked_execute(
            workspace,
            [
                "git",
                "diff",
                "--name-only"
            ]
        )

        if unstaged:

            raise RuntimeError(
                "Unexpected unstaged modifications"
            )

        print("\nChanged files:")

        for filename in changed_files:

            print(" -", filename)

        print(
            "Benchmark test SHA-256:",
            final_test_hash
        )

        print("GRADING_PATCH_PREPARATION_PASSED")

        return {
            "mode": mode,
            "status": "prepared",
            "patches": patches,
            "solution_files": solution_files,
            "changed_files": changed_files,
            "test_file": self.TEST_FILE,
            "test_sha256": final_test_hash
        }
