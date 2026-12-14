
from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict


@dataclass(frozen=True)
class AgentRepository:

    name: str
    base_commit: str


@dataclass(frozen=True)
class AgentTask:

    task_id: str
    title: str
    problem_statement: str
    repository: AgentRepository

    @classmethod
    def from_record(cls, record):

        allowed_fields = {
            "task_id",
            "title",
            "problem_statement",
            "repository"
        }

        if set(record) != allowed_fields:
            raise ValueError(
                "Unexpected agent-visible task fields"
            )

        repository = record["repository"]

        if set(repository) != {"name", "base_commit"}:
            raise ValueError(
                "Unexpected repository fields"
            )

        return cls(
            task_id=record["task_id"],
            title=record["title"],
            problem_statement=record["problem_statement"],
            repository=AgentRepository(
                name=repository["name"],
                base_commit=repository["base_commit"]
            )
        )

    def to_dict(self):

        return asdict(self)


@dataclass
class AgentResult:

    agent_name: str
    task_id: str
    status: str
    summary: str
    commands_executed: int
    duration_seconds: float

    def to_dict(self):

        return asdict(self)


class BaseAgent(ABC):

    @property
    @abstractmethod
    def name(self) -> str:

        pass

    @abstractmethod
    def run(
        self,
        task: AgentTask,
        context
    ) -> AgentResult:

        pass
