
import argparse
import json
import re

from pathlib import Path

from docker.errors import ImageNotFound

from sandbox.sandbox_config import SandboxConfig
from sandbox.sandbox_manager import SandboxManager


PROJECT_ROOT = Path(__file__).resolve().parent.parent

TASKS_FILE = (
    PROJECT_ROOT / "benchmarks" / "data" / "tasks.json"
)

ENVIRONMENT_DIR = (
    PROJECT_ROOT / "results" / "environments"
)


class EnvironmentBuilder:

    def __init__(self, manager):

        self.manager = manager


    def load_task(self, task_id):

        with TASKS_FILE.open(
            "r", encoding="utf-8"
        ) as file:

            tasks = json.load(file)

        for task in tasks:

            if task["task_id"] == task_id:
                return task

        raise ValueError(
            f"Benchmark task not found: {task_id}"
        )


    def get_image_name(self, task_id):

        if not re.fullmatch(
            r"[a-zA-Z0-9_.-]+__[a-zA-Z0-9_.-]+",
            task_id
        ):

            raise ValueError("Invalid task ID")

        image_id = task_id.lower().replace(
            "__", "_1776_"
        )

        return (
            f"swebench/sweb.eval.x86_64."
            f"{image_id}:latest"
        )


    def prepare_environment(self, task_id):

        task = self.load_task(task_id)

        image_name = self.get_image_name(task_id)

        base_commit = task["repository"]["base_commit"]

        if not re.fullmatch(
            r"[0-9a-fA-F]{40}", base_commit
        ):
            raise ValueError("Invalid base commit")

        print("\n--- Selected Benchmark Task ---")

        print("Task ID:", task_id)

        print(
            "Repository:",
            task["repository"]["name"]
        )

        print(
            "Difficulty:",
            task["metadata"]["difficulty"]
        )

        print("Expected base commit:", base_commit)

        print("\n--- Docker Image ---")

        print("Image:", image_name)

        try:

            image = self.manager.client.images.get(
                image_name
            )

        except ImageNotFound:

            print("\nRequired image is not available.")

            print("Run the following command:")

            print(f"docker pull {image_name}")

            raise SystemExit(1)

        print("Image availability: PASSED")

        print("Image ID:", image.id)

        architecture = image.attrs.get("Architecture")

        print("Image architecture:", architecture)

        if architecture != "amd64":
            raise RuntimeError(
                "Unexpected image architecture"
            )

        image_size = image.attrs.get("Size", 0)

        print(
            "Image size:",
            f"{image_size / (1024 ** 3):.2f} GiB"
        )

        # Verify the historical repository and runtime.
        # No reference patch or hidden tests are supplied.

        verification_script = """
set -eu

export HOME=/tmp
export PYTHONDONTWRITEBYTECODE=1
export GIT_OPTIONAL_LOCKS=0

export TMPDIR=/tmp
export HYPOTHESIS_STORAGE_DIRECTORY=/tmp/.hypothesis
export XDG_CACHE_HOME=/tmp/.cache
export XDG_CONFIG_HOME=/tmp/.config

mkdir -p /tmp/.hypothesis
mkdir -p /tmp/.cache
mkdir -p /tmp/.config

BASE_COMMIT="$1"

echo "--- Repository Verification ---"

test -d /testbed

cd /testbed

echo "Workspace: $(pwd)"

HEAD_COMMIT=$(git -c safe.directory=/testbed rev-parse HEAD)

echo "Current HEAD: $HEAD_COMMIT"
echo "Expected base commit: $BASE_COMMIT"

git -c safe.directory=/testbed \
    cat-file -e "${BASE_COMMIT}^{commit}"

if [ "$HEAD_COMMIT" = "$BASE_COMMIT" ]; then

    echo "BASE_COMMIT_STATUS=exact"

elif git -c safe.directory=/testbed \
    merge-base --is-ancestor "$BASE_COMMIT" HEAD; then

    echo "BASE_COMMIT_STATUS=ancestor"

echo "--- Changes Between Base Commit and HEAD ---"

echo "Total changed files:"

git -c safe.directory=/testbed diff --name-only "$BASE_COMMIT" HEAD | wc -l

echo "First 15 changed files:"

git -c safe.directory=/testbed diff --name-status "$BASE_COMMIT" HEAD | head -n 15

echo "Content change summary:"

git -c safe.directory=/testbed diff --shortstat "$BASE_COMMIT" HEAD

echo "First 15 file mode changes:"

git -c safe.directory=/testbed diff --summary "$BASE_COMMIT" HEAD | head -n 15


echo "--- Additional Commit History ---"

git -c safe.directory=/testbed \
    log --oneline "$BASE_COMMIT"..HEAD

echo "--- Actual Content Changes ---"

git -c safe.directory=/testbed \
    diff --raw --no-abbrev --no-renames "$BASE_COMMIT" HEAD \
    | awk '$3 != $4 {print}'

echo "--- Content Change Statistics ---"

git -c safe.directory=/testbed \
    diff --numstat --no-renames "$BASE_COMMIT" HEAD \
    | awk '$1 != "0" || $2 != "0" {print}'

echo "--- Actual Content Patch ---"

git -c safe.directory=/testbed \
    diff --numstat --no-renames "$BASE_COMMIT" HEAD \
    | while IFS=$'\\t' read -r added deleted path; do

        if [ "$added" != "0" ] || [ "$deleted" != "0" ]; then

            echo "Changed content file: $path"

            git -c safe.directory=/testbed \
                diff --no-ext-diff "$BASE_COMMIT" HEAD -- "$path"

        fi

    done


else

    echo "BASE_COMMIT_STATUS=mismatch"
    exit 10

fi

echo "--- Tracked Workspace Changes ---"

git -c safe.directory=/testbed \
    status --porcelain --untracked-files=no

echo "--- Python Environment ---"

PYTHON=/opt/miniconda3/envs/testbed/bin/python

test -x "$PYTHON"

"$PYTHON" --version

echo "--- Astropy Verification ---"

"$PYTHON" -c \
    "import astropy; print('Astropy:', astropy.__version__); print('Import path:', astropy.__file__)"

echo "--- Pytest Verification ---"

"$PYTHON" -m pytest -o cache_dir=/tmp/.pytest_cache --version

echo "ENVIRONMENT_SMOKE_TEST_PASSED"
"""

        print("\nRunning environment verification...")

        result = self.manager.run(

            image=image.id,

            command=[
                "/bin/bash",
                "-c",
                verification_script,
                "environment-check",
                base_commit
            ]
        )

        print("\n--- Environment Output ---")

        print(result.output.strip())

        print("\n--- Execution Summary ---")

        print("Status:", result.status)

        print("Exit code:", result.exit_code)

        print(
            "Duration:",
            f"{result.duration_seconds:.2f} seconds"
        )

        print("Cleanup successful:", result.cleanup_success)

        if result.error:
            print("Error:", result.error)

        passed = (

            result.status == "completed"

            and result.exit_code == 0

            and result.cleanup_success

            and "ENVIRONMENT_SMOKE_TEST_PASSED"
            in result.output
        )

        exact_commit = (
            "BASE_COMMIT_STATUS=exact"
            in result.output
        )

        ancestor_commit = (
            "BASE_COMMIT_STATUS=ancestor"
            in result.output
        )

        if exact_commit:

            commit_status = "exact"

        elif ancestor_commit:

            commit_status = "ancestor_review_required"

        else:

            commit_status = "unverified"

        report = {

            "task_id": task_id,

            "repository": task["repository"]["name"],

            "source": task["source"],

            "expected_base_commit": base_commit,

            "commit_status": commit_status,

            "image_name": image_name,

            "image_id": image.id,

            "image_digests": image.attrs.get(
                "RepoDigests", []
            ),

            "architecture": architecture,

            "image_size_bytes": image_size,

            "workspace": "/testbed",

            "verification_status": (
                "passed" if passed else "failed"
            ),

            "agent_execution_approved": False,

            "execution": result.to_dict()
        }

        ENVIRONMENT_DIR.mkdir(
            parents=True,
            exist_ok=True
        )

        report_file = (
            ENVIRONMENT_DIR / f"{task_id}.json"
        )

        report_file.write_text(
            json.dumps(
                report,
                indent=4,
                ensure_ascii=False
            ),
            encoding="utf-8"
        )

        print("\nVerification report saved to:")

        print(report_file)

        if not passed:

            print("\nENVIRONMENT VERIFICATION FAILED")

            raise SystemExit(1)

        print("Repository commit status:", commit_status)

        if ancestor_commit:

            print(
                "WARNING: Review image setup changes "
                "before agent evaluation."
            )

        print("\nENVIRONMENT SMOKE TEST PASSED")

        return report


def main():

    parser = argparse.ArgumentParser(

        description="Agent IQ Benchmark Environment Builder"
    )

    parser.add_argument(

        "--task-id",

        default="astropy__astropy-12907"
    )

    args = parser.parse_args()

    print("=" * 60)

    print("AGENT IQ - BENCHMARK ENVIRONMENT BUILDER")

    print("=" * 60)

    config = SandboxConfig(

        cpu_limit=2,

        memory_limit_mb=4096,

        process_limit=256,

        timeout_seconds=120
    )

    with SandboxManager(config) as manager:

        builder = EnvironmentBuilder(manager)

        builder.prepare_environment(args.task_id)

    print("=" * 60)


if __name__ == "__main__":
    main()
