
from dataclasses import dataclass


@dataclass(frozen=True)
class SandboxConfig:

    cpu_limit: int = 2

    memory_limit_mb: int = 4096

    process_limit: int = 256

    timeout_seconds: int = 600

    log_tail: int = 1000

    def __post_init__(self):

        for name in (
            "cpu_limit",
            "memory_limit_mb",
            "process_limit",
            "timeout_seconds",
            "log_tail"
        ):

            value = getattr(self, name)

            if type(value) is not int or value <= 0:

                raise ValueError(
                    f"{name} must be a positive integer"
                )
