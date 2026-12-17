import unittest

from agents.base_agent import (
    AgentTask,
    AgentRepository
)

from agents.agent_context import AgentContext

from agents.model_gateway import (
    build_task_payload,
    ModelToolGateway
)


class FakeWorkspace:

    prepared = True

    def __init__(self):

        self.commands = []

        self.output = "Command executed"

        self.status = "completed"

        self.raise_error = False

    def execute(self, command):

        self.commands.append(command)

        if self.raise_error:

            raise RuntimeError(
                "PRIVATE_HOST_EXCEPTION"
            )

        return {
            "working_directory": "/workspace/repo",
            "status": self.status,
            "exit_code": 0,
            "output": self.output,
            "duration_seconds": 0.01,

            # These fields must not be forwarded.
            "container_id": "private-container-id",
            "host_debug": "PRIVATE_HOST_METADATA",

            "session_terminated": (
                self.status == "timeout"
            )
        }


class TestModelGateway(unittest.TestCase):

    def setUp(self):

        self.workspace = FakeWorkspace()

        self.context = AgentContext(
            self.workspace,
            max_commands=3
        )

        self.gateway = ModelToolGateway(
            self.context,
            max_tool_requests=3,
            max_output_chars=100
        )

    def test_01_task_payload(self):

        task = AgentTask(
            task_id="synthetic-task",
            title="Example issue",
            problem_statement="Correct the software issue",
            repository=AgentRepository(
                name="example/repository",
                base_commit="example-commit"
            )
        )

        payload = build_task_payload(task)

        self.assertEqual(
            set(payload),
            {
                "task_id",
                "title",
                "problem_statement",
                "repository"
            }
        )

        self.assertEqual(
            set(payload["repository"]),
            {"name", "base_commit"}
        )

    def test_02_private_task_field_rejection(self):

        record = {
            "task_id": "example",
            "title": "Example issue",
            "problem_statement": "Fix issue",
            "repository": {
                "name": "example/repo",
                "base_commit": "commit"
            },
            "reference_patch": "PRIVATE_SOLUTION"
        }

        with self.assertRaises(ValueError):

            AgentTask.from_record(record)

    def test_03_valid_command(self):

        response = self.gateway.execute({
            "command": ["git", "status"]
        })

        self.assertEqual(
            response["status"],
            "completed"
        )

        self.assertEqual(
            len(self.workspace.commands),
            1
        )

        self.assertEqual(
            response["remaining_commands"],
            2
        )

    def test_04_invalid_request(self):

        response = self.gateway.execute({
            "command": "git status"
        })

        self.assertEqual(
            response["status"],
            "invalid_request"
        )

        self.assertEqual(
            len(self.workspace.commands),
            0
        )

    def test_05_extra_fields_rejected(self):

        response = self.gateway.execute({
            "command": ["echo", "test"],
            "host_execution": True
        })

        self.assertEqual(
            response["status"],
            "invalid_request"
        )

        self.assertEqual(
            len(self.workspace.commands),
            0
        )

    def test_06_request_budget(self):

        for _ in range(3):

            self.gateway.execute({
                "invalid": True
            })

        response = self.gateway.execute({
            "command": ["echo", "blocked"]
        })

        self.assertEqual(
            response["status"],
            "budget_exhausted"
        )

        self.assertTrue(response["terminal"])

        self.assertEqual(
            len(self.workspace.commands),
            0
        )

    def test_07_private_result_filtering(self):

        response = self.gateway.execute({
            "command": ["echo", "test"]
        })

        self.assertNotIn(
            "container_id",
            response
        )

        self.assertNotIn(
            "host_debug",
            response
        )

        self.assertNotIn(
            "PRIVATE_HOST_METADATA",
            str(response)
        )

    def test_08_output_truncation(self):

        self.workspace.output = "x" * 200

        response = self.gateway.execute({
            "command": ["echo", "test"]
        })

        self.assertEqual(
            len(response["output"]),
            100
        )

        self.assertTrue(
            response["output_truncated"]
        )

    def test_09_exception_filtering(self):

        self.workspace.raise_error = True

        response = self.gateway.execute({
            "command": ["echo", "test"]
        })

        self.assertEqual(
            response["status"],
            "execution_error"
        )

        self.assertNotIn(
            "PRIVATE_HOST_EXCEPTION",
            response["output"]
        )

        self.assertTrue(response["terminal"])

    def test_10_session_termination(self):

        self.workspace.status = "timeout"

        first = self.gateway.execute({
            "command": ["sleep", "10"]
        })

        self.assertTrue(first["terminal"])

        second = self.gateway.execute({
            "command": ["echo", "blocked"]
        })

        self.assertEqual(
            second["status"],
            "budget_exhausted"
        )

        self.assertEqual(
            len(self.workspace.commands),
            1
        )


if __name__ == "__main__":

    print("=" * 60)
    print("AGENT IQ - MODEL TOOL GATEWAY TEST")
    print("=" * 60)

    unittest.main(verbosity=2)