import json
import math
import random

from pathlib import Path
from copy import deepcopy
from dataclasses import dataclass, asdict

from engine.adaptive_session import AdaptiveSession

from engine.adaptive_task_selector import load_item_bank

from engine.irt_model import probability_correct


PROJECT_ROOT = Path(__file__).resolve().parents[1]

OUTPUT_DIR = PROJECT_ROOT / "results" / "cat"


@dataclass(frozen=True)
class StoppingPolicy:

    min_tasks: int = 10

    max_tasks: int = 30

    target_posterior_sd: float = 0.45


    def __post_init__(self):

        if (
            type(self.min_tasks) is not int
            or self.min_tasks <= 0
        ):
            raise ValueError(
                "Minimum tasks must be a positive integer"
            )

        if (
            type(self.max_tasks) is not int
            or self.max_tasks < self.min_tasks
        ):
            raise ValueError(
                "Maximum tasks must be at least "
                "the minimum task count"
            )

        if (
            type(self.target_posterior_sd)
            not in (int, float)
            or not math.isfinite(
                self.target_posterior_sd
            )
            or not 0 < self.target_posterior_sd <= 1
        ):
            raise ValueError(
                "Invalid posterior SD target"
            )


    def evaluate(self, snapshot):
        """
        Evaluate stopping conditions using session state.
        """

        count = snapshot["total_responses"]

        posterior_sd = snapshot["posterior_sd"]

        status = snapshot["status"]

        if type(count) is not int or count < 0:

            raise ValueError(
                "Invalid response count"
            )

        if (
            not math.isfinite(posterior_sd)
            or posterior_sd <= 0
        ):
            raise ValueError(
                "Invalid posterior SD"
            )

        minimum_met = count >= self.min_tasks

        precision_met = (
            posterior_sd <= self.target_posterior_sd
        )

        maximum_met = count >= self.max_tasks

        stop = False

        reason = "continue"

        # Never interrupt a pending task.
        if status == "awaiting_response":

            reason = "awaiting_response"

        # Candidate pool exhausted.
        elif status == "exhausted":

            stop = True

            reason = "item_pool_exhausted"

        elif status == "closed":

            stop = True

            reason = "session_closed"

        elif status != "active":

            raise ValueError(
                f"Unknown session status: {status}"
            )

        # Enforce the maximum task budget.
        elif maximum_met:

            stop = True

            reason = "maximum_tasks_reached"

        # Uncertainty-based adaptive stopping.
        elif minimum_met and precision_met:

            stop = True

            reason = "precision_target_reached"

        return {
            "stop": stop,
            "reason": reason,
            "tasks_completed": count,
            "posterior_sd": posterior_sd,
            "minimum_tasks_met": minimum_met,
            "precision_target_met": precision_met,
            "maximum_tasks_met": maximum_met
        }


class AdaptiveController:
    """
    Apply automatic stopping rules to an adaptive session.
    """

    def __init__(
        self,
        items,
        policy=None,
        target_capability=None,
        allowed_task_ids=None
    ):

        self.policy = (
            policy if policy is not None
            else StoppingPolicy()
        )

        self.session = AdaptiveSession(
            items,
            target_capability=target_capability,
            allowed_task_ids=allowed_task_ids
        )

        self._stop_decision = None


    @property
    def stopped(self):

        return self._stop_decision is not None


    def _apply_stopping_policy(self):

        if self.stopped:

            return deepcopy(
                self._stop_decision
            )

        decision = self.policy.evaluate(
            self.session.snapshot()
        )

        if decision["stop"]:

            self.session.close()

            self._stop_decision = deepcopy(
                decision
            )

        return decision


    def request_task(self):

        if self.stopped:

            return None

        decision = self._apply_stopping_policy()

        if decision["stop"]:

            return None

        task = self.session.request_task()

        if task is None:

            self._apply_stopping_policy()

        return task


    def record_response(self, task_id, response):

        if self.stopped:

            raise RuntimeError(
                "Adaptive evaluation has already stopped"
            )

        event = self.session.record_response(
            task_id,
            response
        )

        decision = self._apply_stopping_policy()

        return {
            "event": event,
            "stopping_decision": deepcopy(decision)
        }


    def snapshot(self):

        return {
            "mode": "simulation",
            "stopping_policy": asdict(self.policy),
            "stopped": self.stopped,
            "stopping_decision": deepcopy(
                self._stop_decision
            ),
            "session": self.session.snapshot()
        }


def main():

    print("=" * 60)
    print("AGENT IQ - AUTOMATIC ADAPTIVE STOPPING")
    print("=" * 60)

    items = load_item_bank()

    policy = StoppingPolicy(
        min_tasks=10,
        max_tasks=30,
        target_posterior_sd=0.45
    )

    controller = AdaptiveController(
        items,
        policy=policy
    )

    rng = random.Random(42)

    true_theta = 1.0

    print("\n--- Stopping Configuration ---")

    print(f"Minimum tasks: {policy.min_tasks}")

    print(f"Maximum tasks: {policy.max_tasks}")

    print(
        f"Target posterior SD: "
        f"{policy.target_posterior_sd}"
    )

    print(f"Synthetic true ability: {true_theta}")

    print("\n--- Adaptive Evaluation ---")

    while not controller.stopped:

        task = controller.request_task()

        if task is None:

            break

        probability = probability_correct(
            true_theta,
            task["a"],
            task["b"]
        )

        response = int(
            rng.random() < probability
        )

        result = controller.record_response(
            task["task_id"],
            response
        )

        event = result["event"]

        decision = result["stopping_decision"]

        print(
            f"Step {event['step']:02d} | "
            f"Response={response} | "
            f"Theta={event['theta_after']:.6f} | "
            f"SD={event['posterior_sd_after']:.6f} | "
            f"Decision={decision['reason']}"
        )

    snapshot = controller.snapshot()

    session = snapshot["session"]

    decision = snapshot["stopping_decision"]

    if not snapshot["stopped"] or decision is None:

        raise RuntimeError(
            "Evaluation ended without a stopping decision"
        )

    if session["total_responses"] > policy.max_tasks:

        raise RuntimeError(
            "Maximum task budget exceeded"
        )

    print("\n--- Final Evaluation Summary ---")

    print(f"Status: {session['status']}")

    print(f"Stopping reason: {decision['reason']}")

    print(
        f"Tasks answered: "
        f"{session['total_responses']}"
    )

    print(
        f"Correct responses: "
        f"{session['correct_responses']}"
    )

    print(
        f"Incorrect responses: "
        f"{session['incorrect_responses']}"
    )

    print(
        f"Final estimated ability: "
        f"{session['current_theta']:.6f}"
    )

    print(
        f"Final posterior SD: "
        f"{session['posterior_sd']:.6f}"
    )

    print(
        f"Minimum tasks met: "
        f"{decision['minimum_tasks_met']}"
    )

    print(
        f"Precision target met: "
        f"{decision['precision_target_met']}"
    )

    print("Task budget enforcement: PASSED")

    report = {
        "schema_version": 1,
        "data_type": "synthetic",
        "parameter_status": "provisional",
        "synthetic_true_theta": true_theta,
        "random_seed": 42,
        "evaluation": snapshot
    }

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    output_file = (
        OUTPUT_DIR / "stopping_demo.json"
    )

    with output_file.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(report, file, indent=4)

    print("\n" + "=" * 60)

    print("Stopping demonstration saved to:")

    print(output_file)

    print("\nADAPTIVE STOPPING SUCCESSFUL")

    print("=" * 60)


if __name__ == "__main__":
    main()