import argparse
import json
import math

from pathlib import Path

from engine.irt_model import (
    probability_correct,
    log_response_probability,
    item_information
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]

IRT_DIR = PROJECT_ROOT / "results" / "irt"


def estimate_ability(
    observations,
    tolerance=1e-8,
    max_iterations=200
):
    """
    Estimate agent ability using MAP estimation
    with a standard normal prior.
    """

    observations = list(observations)

    if not observations:
        raise ValueError(
            "At least one response is required"
        )

    if tolerance <= 0 or not math.isfinite(tolerance):
        raise ValueError("Invalid tolerance")

    if max_iterations <= 0:
        raise ValueError("Invalid iteration limit")

    task_ids = set()

    # Validate observations.
    for observation in observations:

        task_id = observation["task_id"]
        response = observation["response"]

        a = observation["a"]
        b = observation["b"]

        if not isinstance(task_id, str) or not task_id:
            raise ValueError("Invalid task ID")

        if task_id in task_ids:
            raise ValueError(
                f"Repeated task response: {task_id}"
            )

        task_ids.add(task_id)

        if type(response) is not int or response not in (0, 1):
            raise ValueError(
                f"Invalid response for {task_id}"
            )

        # Reuse the IRT model parameter validation.
        probability_correct(0, a, b)

    # MAP objective derivative.
    def gradient(theta):

        terms = []

        for observation in observations:

            a = observation["a"]
            b = observation["b"]

            response = observation["response"]

            p = probability_correct(theta, a, b)

            terms.append(a * (response - p))

        return math.fsum(terms) - theta

    # Establish a search interval for the MAP estimate.
    total_discrimination = math.fsum(
        item["a"] for item in observations
    )

    bound = total_discrimination + 1.0

    if not math.isfinite(bound):
        raise ValueError("Invalid optimization bounds")

    lower = -bound
    upper = bound

    # Bisection optimization.
    converged = False

    for iteration in range(1, max_iterations + 1):

        theta = (lower + upper) / 2.0

        derivative = gradient(theta)

        if (
            abs(derivative) <= tolerance
            or upper - lower <= tolerance
        ):
            converged = True
            break

        if derivative > 0:
            lower = theta
        else:
            upper = theta

    if not converged:
        raise RuntimeError(
            "Ability estimation did not converge"
        )

    # Calculate information at estimated ability.
    total_information = math.fsum(
        item_information(
            theta,
            observation["a"],
            observation["b"]
        )
        for observation in observations
    )

    # Local posterior uncertainty approximation.
    # The added 1.0 represents prior precision.
    posterior_sd = 1.0 / math.sqrt(
        1.0 + total_information
    )

    log_likelihood = math.fsum(
        log_response_probability(
            theta,
            observation["a"],
            observation["b"],
            observation["response"]
        )
        for observation in observations
    )

    log_posterior = (
        log_likelihood - (theta ** 2) / 2.0
    )

    correct_count = sum(
        observation["response"]
        for observation in observations
    )

    return {
        "method": "MAP",
        "theta": theta,
        "posterior_sd_laplace": posterior_sd,
        "test_information": total_information,
        "log_likelihood": log_likelihood,
        "log_posterior_up_to_constant": log_posterior,
        "total_responses": len(observations),
        "correct_responses": correct_count,
        "incorrect_responses": (
            len(observations) - correct_count
        ),
        "prior": {
            "distribution": "normal",
            "mean": 0.0,
            "standard_deviation": 1.0
        },
        "iterations": iteration,
        "converged": converged
    }


def load_json(path):

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def run_demonstration(run_id):

    print("=" * 60)
    print("AGENT IQ - ABILITY ESTIMATION")
    print("=" * 60)

    response_data = load_json(
        IRT_DIR / "response_records.json"
    )

    parameter_data = load_json(
        IRT_DIR / "task_parameters.json"
    )

    parameters = {
        item["task_id"]: item
        for item in parameter_data["items"]
    }

    matches = [
        response
        for response in response_data["responses"]
        if response["run_id"] == run_id
    ]

    if len(matches) != 1:
        raise ValueError(
            "Expected exactly one matching evaluation"
        )

    response = matches[0]

    # This command is a controlled mock demonstration.
    if response["data_type"] != "mock":
        raise ValueError(
            "Only mock responses are allowed "
            "in this demonstration"
        )

    task_id = response["task_id"]

    item = parameters[task_id]

    a = item["irt_parameters"]["a"]
    b = item["irt_parameters"]["b"]

    observation = {
        "task_id": task_id,
        "response": response["response"],
        "a": a,
        "b": b
    }

    print("\n--- Evaluation Input ---")
    print(f"Agent: {response['agent_name']}")
    print(f"Task ID: {task_id}")
    print(f"Response: {response['response']}")
    print(f"Difficulty (b): {b:.6f}")
    print(f"Discrimination (a): {a:.6f}")

    print("\nEstimating ability...")

    estimate = estimate_ability([observation])

    result = {
        "schema_version": 1,
        "run_id": run_id,
        "agent_name": response["agent_name"],
        "task_id": task_id,
        "evaluation_type": "controlled_mock_demo",
        "parameter_status": "provisional",
        "official_capability_score": None,
        "ability_estimate": estimate
    }

    print("\n--- Ability Estimation Result ---")

    print(
        f"Estimated theta: "
        f"{estimate['theta']:.6f}"
    )

    print(
        f"Approximate posterior SD: "
        f"{estimate['posterior_sd_laplace']:.6f}"
    )

    print(
        f"Test information: "
        f"{estimate['test_information']:.6f}"
    )

    print(
        f"Iterations: "
        f"{estimate['iterations']}"
    )

    print(
        f"Converged: "
        f"{estimate['converged']}"
    )

    print("\n--- Estimation Status ---")
    print("Data source: MockAgent")
    print("Parameters: Provisional")
    print("Official capability score: NOT ASSIGNED")

    output_file = (
        IRT_DIR / "ability_demo.json"
    )

    with output_file.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(result, file, indent=4)

    print("\n" + "=" * 60)
    print("Demonstration result saved to:")
    print(output_file)

    print("\nABILITY ESTIMATION SUCCESSFUL")
    print("=" * 60)

    return result


def main():

    parser = argparse.ArgumentParser(
        description="Agent IQ MAP ability estimator"
    )

    parser.add_argument(
        "--run-id",
        required=True,
        help="Finalized MockAgent evaluation ID"
    )

    args = parser.parse_args()

    run_demonstration(args.run_id)


if __name__ == "__main__":
    main()