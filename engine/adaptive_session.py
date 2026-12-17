import json
import random
import uuid

from copy import deepcopy
from pathlib import Path

from engine.adaptive_task_selector import (
    load_item_bank,
    validate_item_bank,
    select_task
)

from engine.ability_estimator import estimate_ability

from engine.irt_model import probability_correct

from engine.capability_estimator import CAPABILITIES


PROJECT_ROOT = Path(__file__).resolve().parents[1]

OUTPUT_DIR = PROJECT_ROOT / "results" / "cat"


class AdaptiveSession:
    """
    Maintain a controlled adaptive evaluation session.

    This implementation supports simulated responses.
    Real agent execution will be integrated separately.
    """

    def __init__(
        self,
        items,
        target_capability=None,
        allowed_task_ids=None
    ):

        self._items = deepcopy(list(items))

        known_task_ids = validate_item_bank(
            self._items
        )

        if (
            target_capability is not None
            and target_capability not in CAPABILITIES
        ):
            raise ValueError(
                "Invalid target capability"
            )

        self.target_capability = target_capability

        if allowed_task_ids is None:

            self._allowed_task_ids = known_task_ids

        else:

            self._allowed_task_ids = set(
                allowed_task_ids
            )

            if not self._allowed_task_ids.issubset(
                known_task_ids
            ):
                raise ValueError(
                    "Unknown allowed task ID"
                )

        self.session_id = uuid.uuid4().hex

        self.mode = "simulation"

        self.status = "active"

        # Standard normal initial prior.
        self.initial_theta = 0.0

        self.current_theta = 0.0

        self.posterior_sd = 1.0

        self._ability_estimate = None

        self._pending_task = None

        self._history = []

        self._observations = []


    @property
    def answered_task_ids(self):

        return {
            observation["task_id"]
            for observation in self._observations
        }


    def request_task(self):
        """
        Select the next informative task.
        """

        if self.status != "active":

            raise RuntimeError(
                f"Cannot request task in state: "
                f"{self.status}"
            )

        selected = select_task(
            self._items,
            theta=self.current_theta,
            answered_task_ids=self.answered_task_ids,
            target_capability=self.target_capability,
            allowed_task_ids=self._allowed_task_ids
        )

        if selected is None:

            self.status = "exhausted"

            return None

        self._pending_task = selected

        self.status = "awaiting_response"

        return deepcopy(selected)


    def record_response(self, task_id, response):
        """
        Record a simulated response and update ability.
        """

        if self.status != "awaiting_response":

            raise RuntimeError(
                "No task is awaiting a response"
            )

        pending = self._pending_task

        if pending["task_id"] != task_id:

            raise ValueError(
                "Response task ID does not match "
                "the selected task"
            )

        if (
            type(response) is not int
            or response not in (0, 1)
        ):
            raise ValueError(
                "Response must be either 0 or 1"
            )

        if task_id in self.answered_task_ids:

            raise ValueError(
                "Task response already recorded"
            )

        observation = {
            "task_id": task_id,
            "response": response,
            "a": pending["a"],
            "b": pending["b"],
            "capabilities": pending["capabilities"]
        }

        # Prepare updated evidence without changing
        # the current session state.
        updated_observations = (
            self._observations + [observation]
        )

        # Re-estimate ability using all responses.
        estimate = estimate_ability(
            updated_observations
        )

        event = {
            "step": len(self._history) + 1,
            "task_id": task_id,
            "difficulty": pending["difficulty"],
            "a": pending["a"],
            "b": pending["b"],
            "capabilities": pending["capabilities"],
            "response": response,
            "theta_before": self.current_theta,
            "theta_after": estimate["theta"],
            "posterior_sd_before": self.posterior_sd,
            "posterior_sd_after": (
                estimate["posterior_sd_laplace"]
            ),
            "item_information_at_selection": (
                pending["information"]
            ),
            "candidate_count": (
                pending["candidate_count"]
            )
        }

        # Commit updated session state only after
        # successful estimation.
        self._observations = updated_observations

        self._ability_estimate = estimate

        self.current_theta = estimate["theta"]

        self.posterior_sd = estimate[
            "posterior_sd_laplace"
        ]

        self._history.append(event)

        self._pending_task = None

        self.status = "active"

        return deepcopy(event)


    def close(self):
        """
        Manually close a completed simulation session.
        """

        if self.status == "awaiting_response":

            raise RuntimeError(
                "Cannot close a session while "
                "a task is awaiting a response"
            )

        if self.status == "active":

            self.status = "closed"


    def snapshot(self):
        """
        Return an independent session state snapshot.
        """

        correct = sum(
            observation["response"]
            for observation in self._observations
        )

        return deepcopy({
            "schema_version": 1,
            "session_id": self.session_id,
            "mode": self.mode,
            "status": self.status,
            "target_capability": self.target_capability,
            "allowed_task_count": len(
                self._allowed_task_ids
            ),
            "initial_theta": self.initial_theta,
            "current_theta": self.current_theta,
            "posterior_sd": self.posterior_sd,
            "total_responses": len(self._observations),
            "correct_responses": correct,
            "incorrect_responses": (
                len(self._observations) - correct
            ),
            "pending_task": self._pending_task,
            "ability_estimate": self._ability_estimate,
            "history": self._history,
            "official_capability_scores": None
        })


def main():

    print("=" * 60)
    print("AGENT IQ - ADAPTIVE SESSION DEMONSTRATION")
    print("=" * 60)

    items = load_item_bank()

    session = AdaptiveSession(items)

    rng = random.Random(42)

    true_theta = 1.0

    demonstration_length = 8

    print("\n--- Session Configuration ---")

    print(f"Session ID: {session.session_id}")

    print(f"Available items: {len(items)}")

    print(f"Initial ability: {session.initial_theta}")

    print(f"Synthetic true ability: {true_theta}")

    print(
        f"Demonstration length: "
        f"{demonstration_length}"
    )

    print("Mode: simulation")

    for step in range(demonstration_length):

        task = session.request_task()

        if task is None:

            print("Item bank exhausted")

            break

        # Generate a synthetic response.
        probability = probability_correct(
            true_theta,
            task["a"],
            task["b"]
        )

        response = int(
            rng.random() < probability
        )

        event = session.record_response(
            task["task_id"],
            response
        )

        print("\n" + "-" * 60)

        print(f"Adaptive step: {step + 1}")

        print(f"Task ID: {event['task_id']}")

        print(
            f"Difficulty parameter: "
            f"{event['b']:.6f}"
        )

        print(f"Response: {response}")

        print(
            f"Previous ability: "
            f"{event['theta_before']:.6f}"
        )

        print(
            f"Updated ability: "
            f"{event['theta_after']:.6f}"
        )

        print(
            f"Approximate posterior SD: "
            f"{event['posterior_sd_after']:.6f}"
        )

    session.close()

    snapshot = session.snapshot()

    print("\n--- Session Summary ---")

    print(f"Status: {snapshot['status']}")

    print(
        f"Tasks answered: "
        f"{snapshot['total_responses']}"
    )

    print(
        f"Correct responses: "
        f"{snapshot['correct_responses']}"
    )

    print(
        f"Incorrect responses: "
        f"{snapshot['incorrect_responses']}"
    )

    print(
        f"Final estimated ability: "
        f"{snapshot['current_theta']:.6f}"
    )

    print(
        f"Final posterior SD: "
        f"{snapshot['posterior_sd']:.6f}"
    )

    print(
        f"Unique tasks: "
        f"{len(session.answered_task_ids)}"
    )

    if (
        len(session.answered_task_ids)
        != snapshot["total_responses"]
    ):
        raise ValueError(
            "Task repetition detected"
        )

    print("Task repetition prevention: PASSED")

    report = {
        "data_type": "synthetic",
        "parameter_status": "provisional",
        "synthetic_true_theta": true_theta,
        "random_seed": 42,
        "demonstration_length": demonstration_length,
        "session": snapshot
    }

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    output_file = (
        OUTPUT_DIR / "session_demo.json"
    )

    with output_file.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(report, file, indent=4)

    print("\n" + "=" * 60)

    print("Adaptive session report saved to:")

    print(output_file)

    print("\nADAPTIVE SESSION SUCCESSFUL")

    print("=" * 60)


if __name__ == "__main__":
    main()