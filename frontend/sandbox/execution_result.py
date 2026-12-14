
from dataclasses import dataclass, asdict
from typing import Optional


@dataclass
class ExecutionResult:

    container_id: Optional[str]

    image: str

    command: list[str]

    status: str

    exit_code: Optional[int]

    output: str

    duration_seconds: float

    timed_out: bool

    oom_killed: bool

    cleanup_success: bool

    error: Optional[str] = None

    def to_dict(self):

        return asdict(self)
