
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class Capability(str, Enum):
    BUG_LOCALIZATION = "bug_localization"
    PATCH_CORRECTNESS = "patch_correctness"
    MULTI_FILE_COORDINATION = "multi_file_coordination"
    TEST_SUITE_REASONING = "test_suite_reasoning"


class Difficulty(str, Enum):
    UNANNOTATED = "unannotated"
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class RepositoryInfo(BaseModel):
    name: str
    url: str
    base_commit: str
    version: str
    environment_setup_commit: Optional[str] = None


class GradingInfo(BaseModel):
    reference_patch: str
    test_patch: str
    fail_to_pass: list[str]
    pass_to_pass: list[str]


class TaskMetadata(BaseModel):
    difficulty: Difficulty = Difficulty.UNANNOTATED

    difficulty_score: Optional[float] = None

    discrimination: Optional[float] = Field(
        default=None,
        gt=0
    )

    capabilities: list[Capability] = Field(
        default_factory=list
    )

    reference_patch_lines: int = Field(ge=0)
    test_patch_lines: int = Field(ge=0)
    fail_to_pass_count: int = Field(ge=0)
    pass_to_pass_count: int = Field(ge=0)


class BenchmarkTask(BaseModel):
    task_id: str
    title: str
    source: str = "SWE-bench Lite"
    problem_statement: str
    created_at: Optional[str] = None

    repository: RepositoryInfo
    grading: GradingInfo
    metadata: TaskMetadata

    def agent_view(self):
        return {
            "task_id": self.task_id,
            "title": self.title,
            "problem_statement": self.problem_statement,
            "repository": {
                "name": self.repository.name,
                "base_commit": self.repository.base_commit
            }
        }
