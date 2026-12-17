import json
import math

from pathlib import Path

from engine.irt_model import (
    probability_correct,
    item_information
)

from engine.capability_estimator import CAPABILITIES


PROJECT_ROOT = Path(__file__).resolve().parents[1]

PARAMETERS_FILE = (
    PROJECT_ROOT
    / "results"
    / "irt"
    / "task_parameters.json"
)

OUTPUT_DIR = PROJECT_ROOT / "results" / "cat"


def validate_item_bank(items):

    task_ids = set()

    for item in items:

        task_id = item["task_id"]

        if not isinstance(task_id, str) or not task_id:
            raise ValueError("Invalid task ID")

        if task_id in task_ids:
            raise ValueError(
                f"Duplicate item: {task_id}"
            )

        task_ids.add(task_id)

        parameters = item["irt_parameters"]

        probability_correct(
            0,
            parameters["a"],
            parameters["b"]
        )

        capabilities = item["capabilities"]

        if (
            not isinstance(capabilities, list)
            or not capabilities
        ):
            raise ValueError(
                f"Invalid capability annotations: {task_id}"
            )

        if not set(capabilities).issubset(
            CAPABILITIES
        ):
            raise ValueError(
                f"Unknown capability: {task_id}"
            )

    return task_ids


def load_item_bank():

    with PARAMETERS_FILE.open(
        "r",
        encoding="utf-8"
    ) as file:

        data = json.load(file)

    items = data["items"]

    if len(items) != data["total_tasks"]:
        raise ValueError("Item count mismatch")

    if not items:
        raise ValueError("Item bank is empty")

    validate_item_bank(items)

    return items


def select_task(
    items,
    theta,
    answered_task_ids=None,
    target_capability=None,
    allowed_task_ids=None
):
    """
    Select an available item using maximum information.

    answered_task_ids:
        Previously attempted tasks to exclude.

    target_capability:
        Optional capability-specific task filter.

    allowed_task_ids:
        Optional restriction to an approved item pool.
    """

    if (
        type(theta) not in (int, float)
        or not math.isfinite(theta)
    ):
        raise ValueError("Invalid ability estimate")

    items = list(items)

    known_task_ids = validate_item_bank(items)

    answered = set(
        answered_task_ids or []
    )

    if not answered.issubset(known_task_ids):
        raise ValueError(
            "Unknown previously answered task"
        )

    if (
        target_capability is not None
        and target_capability not in CAPABILITIES
    ):
        raise ValueError(
            "Invalid target capability"
        )

    if allowed_task_ids is None:

        allowed = known_task_ids

    else:

        allowed = set(allowed_task_ids)

        if not allowed.issubset(known_task_ids):

            raise ValueError(
                "Unknown allowed task ID"
            )

    candidates = []

    # Stage 1: Identify available tasks.
    for item in items:

        task_id = item["task_id"]

        # Exclude previously attempted tasks.
        if task_id in answered:
            continue

        # Restrict selection to the allowed pool.
        if task_id not in allowed:
            continue

        # Apply optional capability filtering.
        if (
            target_capability is not None
            and target_capability
            not in item["capabilities"]
        ):
            continue

        parameters = item["irt_parameters"]

        a = parameters["a"]
        b = parameters["b"]

        information = item_information(
            theta,
            a,
            b
        )

        probability = probability_correct(
            theta,
            a,
            b
        )

        if not math.isfinite(information):
            raise ValueError(
                f"Invalid item information: {task_id}"
            )

        candidates.append({
            "task_id": task_id,
            "difficulty": item["difficulty"],
            "capabilities": item["capabilities"],
            "a": a,
            "b": b,
            "information": information,
            "expected_success_probability": (
                probability
            ),
            "difficulty_distance": abs(theta - b)
        })

    # Stage 2: Handle exhausted item pools.
    if not candidates:

        return None

    # Stage 3: Rank tasks by information.
    # Ties are resolved deterministically.
    candidates.sort(
        key=lambda candidate: (
            -candidate["information"],
            candidate["difficulty_distance"],
            candidate["task_id"]
        )
    )

    selected = candidates[0].copy()

    selected["candidate_count"] = len(candidates)

    selected["selection_method"] = (
        "maximum_item_information"
    )

    selected["current_theta"] = theta

    selected["target_capability"] = (
        target_capability
    )

    return selected


def print_selection(selection):

    if selection is None:

        print("No eligible task available")

        return

    print(f"Task ID: {selection['task_id']}")

    print(f"Difficulty: {selection['difficulty']}")

    print(
        f"Difficulty parameter (b): "
        f"{selection['b']:.6f}"
    )

    print(
        f"Item information: "
        f"{selection['information']:.6f}"
    )

    print(
        f"Predicted success: "
        f"{selection['expected_success_probability'] * 100:.2f}%"
    )

    print(
        f"Available candidates: "
        f"{selection['candidate_count']}"
    )


def main():

    print("=" * 60)
    print("AGENT IQ - ADAPTIVE TASK SELECTOR")
    print("=" * 60)

    items = load_item_bank()

    print(f"\nTotal benchmark items: {len(items)}")

    print("Item bank validation: PASSED")

    results = []

    # Demonstrate task selection at different abilities.
    for theta in [-2, -1, 0, 1, 2]:

        print("\n" + "-" * 60)

        print(f"Agent ability: {theta}")

        selection = select_task(
            items,
            theta
        )

        print_selection(selection)

        results.append(selection)

    # Demonstrate capability-specific selection.
    print("\n--- Capability-Specific Selection ---")

    capability_selection = select_task(
        items,
        theta=0,
        target_capability="multi_file_coordination"
    )

    print_selection(capability_selection)

    # Demonstrate previously attempted task exclusion.
    print("\n--- Task Repetition Prevention ---")

    first = select_task(
        items,
        theta=0
    )

    second = select_task(
        items,
        theta=0,
        answered_task_ids={
            first["task_id"]
        }
    )

    if second is None:
        raise ValueError("No alternative task available")

    if first["task_id"] == second["task_id"]:
        raise ValueError("Repeated task selected")

    print(f"First task: {first['task_id']}")

    print(f"Next task: {second['task_id']}")

    print("Task repetition prevention: PASSED")

    # Save a simulation-only selection demonstration.
    report = {
        "schema_version": 1,
        "mode": "selection_demonstration",
        "parameter_status": "provisional",
        "total_items": len(items),
        "ability_level_selections": results,
        "capability_selection": capability_selection,
        "first_task": first,
        "next_task": second,
        "real_agent_execution": False
    }

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    output_file = (
        OUTPUT_DIR / "selection_demo.json"
    )

    with output_file.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(report, file, indent=4)

    print("\n" + "=" * 60)

    print("Selection demonstration saved to:")

    print(output_file)

    print("\nADAPTIVE TASK SELECTION SUCCESSFUL")

    print("=" * 60)


if __name__ == "__main__":
    main()