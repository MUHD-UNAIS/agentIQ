
import argparse
import json
import re
import subprocess
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent

TASKS_FILE = (
    PROJECT_ROOT / "benchmarks" / "data" / "tasks.json"
)

WORKSPACE_DIR = PROJECT_ROOT / "workspaces"


def run_command(command, cwd=None):

    result = subprocess.run(
        command,
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=600
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"Command failed: {' '.join(command)}\n"
            f"{result.stderr}"
        )

    return result.stdout.strip()


def load_task(task_id):

    with TASKS_FILE.open("r", encoding="utf-8") as file:
        tasks = json.load(file)

    for task in tasks:
        if task["task_id"] == task_id:
            return task

    raise ValueError(f"Task not found: {task_id}")


def prepare_repository(task):

    task_id = task["task_id"]
    repository = task["repository"]

    repo_url = repository["url"]
    base_commit = repository["base_commit"]

    if not re.fullmatch(r"[A-Za-z0-9_.-]+", task_id):
        raise ValueError("Invalid task ID")

    if task_id in {".", ".."}:
        raise ValueError("Invalid workspace name")

    if not re.fullmatch(r"[0-9a-fA-F]{40}", base_commit):
        raise ValueError("Invalid base commit")

    WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)

    workspace = WORKSPACE_DIR / task_id

    print("\nPreparing repository...")
    print("Task ID:", task_id)
    print("Repository:", repository["name"])
    print("Base commit:", base_commit)

    if not workspace.exists():

        print("\nInitializing Git workspace...")

        run_command([
            "git", "init", str(workspace)
        ])

        run_command([
            "git", "remote", "add",
            "origin", repo_url
        ], cwd=workspace)

    else:

        print("\nExisting workspace found.")

        existing_url = run_command([
            "git", "remote", "get-url", "origin"
        ], cwd=workspace)

        if existing_url != repo_url:
            raise RuntimeError("Repository URL mismatch")

        status = run_command([
            "git", "status", "--porcelain"
        ], cwd=workspace)

        if status:
            raise RuntimeError(
                "Workspace contains local changes. "
                "Please preserve or remove them manually."
            )

    print("\nFetching required commit...")

    run_command([
        "git", "fetch", "--depth", "1",
        "origin", base_commit
    ], cwd=workspace)

    print("Checking out base commit...")

    run_command([
        "git", "checkout", "--detach", base_commit
    ], cwd=workspace)

    current_commit = run_command([
        "git", "rev-parse", "HEAD"
    ], cwd=workspace)

    if current_commit.lower() != base_commit.lower():
        raise RuntimeError("Base commit verification failed")

    print("\nRepository prepared successfully!")
    print("Expected commit:", base_commit)
    print("Current commit: ", current_commit)
    print("Commit verification: PASSED")
    print("Workspace:", workspace)

    return workspace


def main():

    parser = argparse.ArgumentParser(
        description="Agent IQ Repository Manager"
    )

    parser.add_argument(
        "--task-id",
        default="astropy__astropy-12907"
    )

    args = parser.parse_args()

    print("=" * 60)
    print("AGENT IQ - REPOSITORY MANAGER")
    print("=" * 60)

    task = load_task(args.task_id)

    prepare_repository(task)

    print("\nRepository preparation completed!")


if __name__ == "__main__":
    main()
