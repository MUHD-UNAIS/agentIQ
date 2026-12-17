import json
import hashlib

from pathlib import Path
from dataclasses import dataclass, asdict

from agents.base_agent import AgentTask

from sandbox.sandbox_config import SandboxConfig


PROJECT_ROOT = Path(__file__).resolve().parents[1]

ENVIRONMENT_DIR = (
    PROJECT_ROOT / "results" / "environments"
)

AGENT_TASKS_FILE = (
    PROJECT_ROOT
    / "benchmarks"
    / "data"
    / "agent_tasks.json"
)

SUPPORTED_TASK = "astropy__astropy-12907"

REVIEWED_SOURCE_TREE = (
    "507f65ecab7408b900788d937fdad20e5b4e87b8"
)

REVIEWED_GRADING_IMAGE = (
    "sha256:"
    "e082963099ed7d5a5f75a0be46e338be"
    "36faae33b2cba5289a9ddbd505997f1f"
)

REVIEWED_AGENT_IMAGE = (
    "sha256:"
    "580cf50b5b786ddb3519e5a8577eb7de5c"
    "f83c2ae0dcb11588dffefa19fbc298"
)

REVIEWED_GRADING_HEAD = (
    "d350420dae50c80ca33b845734c31428d62af0a8"
)

REVIEWED_AGENT_HEAD = (
    "12e85cfafe1b9b750fcf942d6c49ed69b49a6f65"
)

EXPECTED_ASTROPY_VERSION = (
    "5.1.dev623+gd16bfe05a.d20260815"
)


@dataclass(frozen=True)
class EvaluationProtocol:

    protocol_version: str = "1.0"

    max_commands: int = 20

    max_tool_requests: int = 20

    max_model_turns: int = 30

    max_output_chars: int = 16000

    cpu_limit: int = 2

    memory_limit_mb: int = 4096

    process_limit: int = 256

    command_timeout_seconds: int = 120

    session_timeout_seconds: int = 600

    max_output_bytes: int = 1024 * 1024


    def __post_init__(self):

        numeric_fields = [
            "max_commands",
            "max_tool_requests",
            "max_model_turns",
            "max_output_chars",
            "cpu_limit",
            "memory_limit_mb",
            "process_limit",
            "command_timeout_seconds",
            "session_timeout_seconds",
            "max_output_bytes"
        ]

        for field in numeric_fields:

            value = getattr(self, field)

            if type(value) is not int or value <= 0:

                raise ValueError(
                    f"Invalid protocol parameter: {field}"
                )

        if not self.protocol_version:

            raise ValueError(
                "Missing protocol version"
            )

        if (
            self.command_timeout_seconds
            > self.session_timeout_seconds
        ):

            raise ValueError(
                "Command timeout exceeds session timeout"
            )


    def sandbox_config(self):

        return SandboxConfig(
            cpu_limit=self.cpu_limit,
            memory_limit_mb=self.memory_limit_mb,
            process_limit=self.process_limit,
            timeout_seconds=self.command_timeout_seconds,
            session_timeout_seconds=(
                self.session_timeout_seconds
            ),
            max_output_bytes=self.max_output_bytes
        )


    def to_dict(self):

        return asdict(self)


    @property
    def protocol_id(self):

        return fingerprint(self.to_dict())


def fingerprint(data):
    """
    Generate a deterministic configuration identity.
    """

    encoded = json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False
    ).encode("utf-8")

    return hashlib.sha256(encoded).hexdigest()


def load_json(path):

    with path.open("r", encoding="utf-8") as file:

        return json.load(file)


def require(condition, message):

    if not condition:

        raise ValueError(message)


def load_agent_task(task_id):

    if task_id != SUPPORTED_TASK:

        raise ValueError(
            "Benchmark task has not been reviewed"
        )

    records = load_json(AGENT_TASKS_FILE)

    matches = [
        record
        for record in records
        if record["task_id"] == task_id
    ]

    require(
        len(matches) == 1,
        "Expected exactly one matching agent task"
    )

    return AgentTask.from_record(matches[0])


def validate_environment_reports(
    task,
    original_report,
    agent_report
):

    # Verify task identity.
    require(
        task.task_id == SUPPORTED_TASK,
        "Unsupported benchmark task"
    )

    require(
        original_report["task_id"] == task.task_id,
        "Original environment task mismatch"
    )

    require(
        agent_report["task_id"] == task.task_id,
        "Agent environment task mismatch"
    )

    # Verify original environment.
    require(
        original_report["verification_status"] == "passed",
        "Original environment validation failed"
    )

    require(
        original_report["expected_base_commit"]
        == task.repository.base_commit,
        "Benchmark base commit mismatch"
    )

    require(
        original_report["image_id"]
        == REVIEWED_GRADING_IMAGE,
        "Unreviewed grading image"
    )

    # Verify agent-facing environment.
    require(
        agent_report["status"] == "passed",
        "Agent-facing image validation failed"
    )

    require(
        agent_report["original_image_id"]
        == REVIEWED_GRADING_IMAGE,
        "Agent image parent identity mismatch"
    )

    require(
        agent_report["agent_image_id"]
        == REVIEWED_AGENT_IMAGE,
        "Unreviewed agent image"
    )

    require(
        READ_ONLY_IMAGE_PAIR(
            agent_report
        ),
        "Image identities must be different"
    )

    require(
        agent_report["original_source_commit"]
        == REVIEWED_GRADING_HEAD,
        "Original source commit mismatch"
    )

    require(
        agent_report["agent_source_commit"]
        == REVIEWED_AGENT_HEAD,
        "Agent source commit mismatch"
    )

    require(
        agent_report["source_tree"]
        == REVIEWED_SOURCE_TREE,
        "Verified source tree mismatch"
    )

    require(
        agent_report["agent_git_history_count"] == 1,
        "Unexpected agent repository history"
    )

    # Require all reviewed image tests to pass.
    require(
        agent_report["total_tests"] == 10
        and agent_report["passed_tests"] == 10
        and agent_report["passed_test_numbers"]
        == list(range(1, 11)),
        "Incomplete agent image validation"
    )

    require(
        agent_report["known_original_commits_excluded"]
        is True,
        "Original history exclusion failed"
    )

    require(
        agent_report["workspace_validation"] == "passed",
        "Workspace validation failed"
    )

    require(
        agent_report["expected_astropy_version"]
        == EXPECTED_ASTROPY_VERSION,
        "Unexpected Astropy runtime version"
    )

    require(
        agent_report["runtime_version_validation"]
        == "passed",
        "Runtime version validation failed"
    )

    require(
        agent_report["distribution_version_validation"]
        == "passed",
        "Distribution validation failed"
    )

    require(
        agent_report["public_test_execution"] == "passed",
        "Public repository tests failed"
    )

    require(
        agent_report["container_cleanup"] == "passed",
        "Image validation cleanup failed"
    )

    require(
        agent_report["private_benchmark_patch_applied"]
        is False,
        "Private benchmark patch detected"
    )

    require(
        agent_report["real_agent_execution_enabled"]
        is False,
        "Unexpected real-agent execution permission"
    )


def READ_ONLY_IMAGE_PAIR(agent_report):

    return (
        agent_report["original_image_id"]
        != agent_report["agent_image_id"]
    )


def build_evaluation_profile(
    task_id=SUPPORTED_TASK,
    protocol=None
):

    if protocol is None:

        protocol = EvaluationProtocol()

    task = load_agent_task(task_id)

    original_report = load_json(
        ENVIRONMENT_DIR / f"{task_id}.json"
    )

    agent_report = load_json(
        ENVIRONMENT_DIR / f"agent_{task_id}.json"
    )

    validate_environment_reports(
        task,
        original_report,
        agent_report
    )

    profile = {
        "schema_version": 1,

        "task_id": task.task_id,

        "repository": task.repository.name,

        "benchmark_base_commit": (
            task.repository.base_commit
        ),

        "source_tree": REVIEWED_SOURCE_TREE,

        "execution_environment": {
            "image_id": REVIEWED_AGENT_IMAGE,
            "source_commit": REVIEWED_AGENT_HEAD,
            "role": "agent_execution"
        },

        "grading_environment": {
            "image_id": REVIEWED_GRADING_IMAGE,
            "source_commit": REVIEWED_GRADING_HEAD,
            "role": "trusted_grading"
        },

        "expected_astropy_version": (
            EXPECTED_ASTROPY_VERSION
        ),

        "protocol": protocol.to_dict(),

        "protocol_id": protocol.protocol_id,

        "evaluation_mode": "controlled_clean_mock",

        "real_agent_execution_enabled": False,

        "calibration_eligible": False
    }

    profile["profile_id"] = fingerprint(profile)

    return profile

def validate_evaluation_provenance(
    metadata,
    task,
    reviewed_grading_image
):

    mode = metadata.get(
        "evaluation_mode",
        "controlled_mock"
    )

    # Preserve compatibility with legacy evaluations.
    if mode == "controlled_mock":

        dual_fields = {
            "execution_image_id",
            "grading_image_id",
            "evaluation_profile",
            "profile_id",
            "protocol_id"
        }

        require(
            not dual_fields.intersection(metadata),
            "Unexpected dual-environment metadata"
        )

        require(
            metadata["image_id"] == reviewed_grading_image,
            "Evaluation and grading image mismatch"
        )

        return

    # Only the new controlled mock mode is permitted.
    require(
        mode == "controlled_clean_mock",
        "Unsupported evaluation mode"
    )

    profile = metadata["evaluation_profile"]

    require(
        profile["real_agent_execution_enabled"] is False,
        "Unauthorized real agent execution"
    )

    require(
        profile["calibration_eligible"] is False,
        "Unauthorized calibration eligibility"
    )

    # Rebuild the expected configuration from
    # the currently reviewed environment reports.
    protocol = EvaluationProtocol(
        **profile["protocol"]
    )

    expected_profile = build_evaluation_profile(
        task.task_id,
        protocol
    )

    require(
        profile == expected_profile,
        "Evaluation profile verification failed"
    )

    require(
        profile["benchmark_base_commit"]
        == task.repository.base_commit,
        "Evaluation base commit mismatch"
    )

    require(
        metadata["profile_id"]
        == profile["profile_id"],
        "Evaluation profile ID mismatch"
    )

    require(
        metadata["protocol_id"]
        == profile["protocol_id"],
        "Evaluation protocol ID mismatch"
    )

    require(
        metadata["image_id"]
        == metadata["execution_image_id"]
        == profile["execution_environment"]["image_id"],
        "Agent execution image mismatch"
    )

    require(
        metadata["grading_image_id"]
        == profile["grading_environment"]["image_id"]
        == reviewed_grading_image,
        "Trusted grading image mismatch"
    )

    require(
        metadata["command_budget"]
        == protocol.max_commands,
        "Command budget mismatch"
    )

    require(
        metadata["agent_result"]["agent_name"]
        == "MockAgent",
        "Unexpected agent for controlled mode"
    )

    require(
        metadata["calibration_eligible"] is False,
        "Controlled evaluation cannot be calibration data"
    )

def main():

    print("=" * 60)
    print("AGENT IQ - EVALUATION CONFIGURATION PROTOCOL")
    print("=" * 60)

    profile = build_evaluation_profile()

    print("\n--- Benchmark Task ---")

    print(f"Task ID: {profile['task_id']}")

    print(f"Repository: {profile['repository']}")

    print(f"Source tree: {profile['source_tree']}")

    print("\n--- Agent Execution Environment ---")

    print(
        profile["execution_environment"]["image_id"]
    )

    print("Agent image verification: PASSED")

    print("\n--- Trusted Grading Environment ---")

    print(
        profile["grading_environment"]["image_id"]
    )

    print("Grading image verification: PASSED")

    print("\n--- Evaluation Protocol ---")

    for name, value in profile["protocol"].items():

        print(f"{name}: {value}")

    print("\n--- Configuration Identity ---")

    print(f"Protocol ID: {profile['protocol_id']}")

    print(f"Profile ID: {profile['profile_id']}")

    print("Configuration fingerprint: GENERATED")

    print("\n--- Execution Permissions ---")

    print("Real agent execution: DISABLED")

    print("Calibration eligibility: FALSE")

    output_file = (
        ENVIRONMENT_DIR
        / f"evaluation_profile_{profile['task_id']}.json"
    )

    with output_file.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(profile, file, indent=4)

    print("\n" + "=" * 60)

    print("Evaluation profile saved to:")

    print(output_file)

    print("\nEVALUATION PROFILE CREATION SUCCESSFUL")

    print("=" * 60)


if __name__ == "__main__":
    main()