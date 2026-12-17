import json
import uuid
import base64
import hashlib
import shutil
import time

from pathlib import Path
from datetime import datetime, timezone
from engine.evaluation_profile import (
    validate_evaluation_provenance
)


PROJECT_ROOT = Path(__file__).resolve().parent.parent

RUNS_DIR = PROJECT_ROOT / "results" / "evaluations"


class EvaluationRecorder:

    def __init__(self, output_dir=RUNS_DIR):

        self.output_dir = Path(output_dir)

        self.output_dir.mkdir(
            parents=True,
            exist_ok=True
        )

    @staticmethod
    def capture_patch(workspace):

        if not workspace.prepared:

            raise RuntimeError(
                "Workspace must be prepared"
            )

        baseline = workspace.get_baseline_commit()

        script = r"""
set -euo pipefail

TEMP_DIR=$(mktemp -d)

trap 'rm -rf "$TEMP_DIR"' EXIT

export GIT_INDEX_FILE="$TEMP_DIR/index"

# Initialize a temporary index from the original baseline.

git read-tree "$1"

# Include modified, deleted and new non-ignored files.

git add -A -- .

# Generate the patch without changing the real Git index.

git diff \
    --cached \
    --binary \
    --full-index \
    --no-ext-diff \
    --no-textconv \
    --no-color \
    --no-renames \
    --src-prefix=a/ \
    --dst-prefix=b/ \
    "$1" -- | base64 -w 0
"""

        result = workspace.execute([
            "/bin/bash",
            "-c",
            script,
            "patch-collector",
            baseline
        ])

        if result["exit_code"] != 0:

            raise RuntimeError(
                "Patch collection failed: "
                + result["output"]
            )

        try:

            patch = base64.b64decode(
                result["output"].strip(),
                validate=True
            )

        except Exception as error:

            raise RuntimeError(
                "Invalid encoded patch"
            ) from error

        return patch

    @staticmethod
    def write_json(path, data):

        path.write_text(
            json.dumps(
                data,
                indent=4,
                ensure_ascii=False,
                allow_nan=False
            ),
            encoding="utf-8"
        )


    
    @staticmethod
    def publish_directory(
        temp_dir,
        run_dir,
        max_attempts=8
    ):

        for attempt in range(max_attempts):

            try:

                temp_dir.rename(run_dir)

                return

            except PermissionError:

                if attempt == max_attempts - 1:
                    raise

                delay = min(
                    0.25 * (2 ** attempt),
                    2.0
                )

                print(
                    "Temporary directory access denied. "
                    f"Retrying ({attempt + 1}/{max_attempts - 1})..."
                )

                time.sleep(delay)
    
    def save_run(
        self,
        task,
        agent_result,
        context,
        workspace,
        image_id,
        evaluation_mode="controlled_mock",
        evaluation_profile=None
    ):

        if evaluation_mode not in (
            "controlled_mock",
            "controlled_clean_mock"
        ):

            raise ValueError("Invalid evaluation mode")

        if evaluation_mode == "controlled_mock":

            if evaluation_profile is not None:

                raise ValueError(
                    "Unexpected dual-environment profile"
                )

        elif evaluation_profile is None:

            raise ValueError(
                "Dual-environment evaluation profile is required"
            )

        if agent_result.task_id != task.task_id:

            raise ValueError(
                "Agent result task mismatch"
            )

        actions = context.action_history

        if len(actions) != context.commands_executed:

            raise ValueError(
                "Action history count mismatch"
            )

        if (
            agent_result.commands_executed
            != context.commands_executed
        ):

            raise ValueError(
                "Agent result command count mismatch"
            )

        expected_numbers = list(
            range(1, len(actions) + 1)
        )

        actual_numbers = [
            action["action_number"]
            for action in actions
        ]

        if actual_numbers != expected_numbers:

            raise ValueError(
                "Invalid action numbering"
            )

        patch = self.capture_patch(workspace)

        patch_hash = hashlib.sha256(
            patch
        ).hexdigest()

        run_id = uuid.uuid4().hex

        run_dir = self.output_dir / run_id

        temp_dir = self.output_dir / f".{run_id}.tmp"

        temp_dir.mkdir(exist_ok=False)

        metadata = {

            "run_id": run_id,

            "task_id": task.task_id,

            "repository": task.repository.name,

            "expected_base_commit":
                task.repository.base_commit,

            "workspace_baseline_commit":
                workspace.get_baseline_commit(),

            "image_id": image_id,

            "created_at": datetime.now(
                timezone.utc
            ).isoformat(),

            "agent_result": agent_result.to_dict(),

            "command_budget": context.max_commands,

            "commands_executed":
                context.commands_executed,

            "remaining_commands":
                context.remaining_commands,

            "actions_recorded": len(actions),

            "patch_available": bool(patch),

            "patch_size_bytes": len(patch),

            "patch_sha256": patch_hash,

            "grading_status": "pending",

            "resolved": None,

            "capability_scores": None,

            "artifacts": {
                "actions": "actions.json",
                "patch": "solution.patch"
            }
        }

        if evaluation_mode == "controlled_clean_mock":

            metadata.update({
                "evaluation_mode": evaluation_mode,

                # image_id continues to represent the
                # actual image used for agent execution.
                "execution_image_id": image_id,

                "grading_image_id": (
                    evaluation_profile[
                        "grading_environment"
                    ]["image_id"]
                ),

                "protocol_id": (
                    evaluation_profile["protocol_id"]
                ),

                "profile_id": (
                    evaluation_profile["profile_id"]
                ),

                "evaluation_profile": evaluation_profile,

                "calibration_eligible": False
            })

        try:

            if evaluation_mode == "controlled_clean_mock":

                validate_evaluation_provenance(
                    metadata,
                    task,
                    metadata["grading_image_id"]
                )
    
            self.write_json(
                temp_dir / "evaluation.json",
                metadata
            )

            self.write_json(
                temp_dir / "actions.json",
                actions
            )

            (temp_dir / "solution.patch").write_bytes(
                patch
            )

            # Publish the completed evaluation directory.

            self.publish_directory(
                temp_dir,
                run_dir
            )

        except Exception:

            shutil.rmtree(
                temp_dir,
                ignore_errors=True
            )

            raise

        return {
            "run_id": run_id,
            "run_directory": str(run_dir),
            "metadata": metadata
        }
