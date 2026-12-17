import math


def validate_parameters(theta, a, b):
    """
    Validate IRT ability and item parameters.
    """

    parameters = {
        "theta": theta,
        "a": a,
        "b": b
    }

    for name, value in parameters.items():

        if type(value) not in (int, float):
            raise ValueError(
                f"{name} must be numeric"
            )

        if not math.isfinite(value):
            raise ValueError(
                f"{name} must be finite"
            )

    if a <= 0:
        raise ValueError(
            "Discrimination must be greater than zero"
        )


def logistic_argument(theta, a, b):

    validate_parameters(theta, a, b)

    z = a * (theta - b)

    if not math.isfinite(z):
        raise ValueError(
            "Invalid logistic argument"
        )

    return z


def sigmoid(z):
    """
    Numerically stable logistic sigmoid.
    """

    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))

    exp_z = math.exp(z)

    return exp_z / (1.0 + exp_z)


def probability_correct(theta, a, b):
    """
    Calculate probability of successful task resolution
    using the 2PL IRT model.
    """

    z = logistic_argument(theta, a, b)

    return sigmoid(z)


def probability_incorrect(theta, a, b):
    """
    Calculate probability of task failure.
    """

    z = logistic_argument(theta, a, b)

    return sigmoid(-z)


def softplus(z):
    """
    Numerically stable log(1 + exp(z)).
    """

    return max(z, 0.0) + math.log1p(
        math.exp(-abs(z))
    )


def log_response_probability(theta, a, b, response):
    """
    Calculate log probability of an observed response.

    response = 1: successful task resolution
    response = 0: unsuccessful task resolution
    """

    if type(response) is not int or response not in (0, 1):
        raise ValueError(
            "Response must be either 0 or 1"
        )

    z = logistic_argument(theta, a, b)

    if response == 1:
        return -softplus(-z)

    return -softplus(z)


def item_information(theta, a, b):
    """
    Calculate Fisher information for a benchmark item.

    Higher information means the task is more informative
    about an agent at the specified ability level.
    """

    z = logistic_argument(theta, a, b)

    p = sigmoid(z)
    q = sigmoid(-z)

    return a * a * p * q
