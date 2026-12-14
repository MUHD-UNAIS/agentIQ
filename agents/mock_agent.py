
import time

from agents.base_agent import BaseAgent, AgentResult


class MockAgent(BaseAgent):

    @property
    def name(self):

        return "MockAgent"

    def run(self, task, context):

        start_time = time.monotonic()

        initial_commands = context.commands_executed

        def finish(status, summary):

            return AgentResult(
                agent_name=self.name,
                task_id=task.task_id,
                status=status,
                summary=summary,
                commands_executed=(
                    context.commands_executed
                    - initial_commands
                ),
                duration_seconds=round(
                    time.monotonic() - start_time,
                    4
                )
            )

        print("\nAgent:", self.name)

        print("Received task:", task.task_id)

        print("\n[Agent Action 1] Inspect repository")

        result = context.run_command([
            "git",
            "status",
            "--porcelain"
        ])

        if result["exit_code"] != 0:
            return finish(
                "failed",
                "Repository inspection failed"
            )

        if result["output"].strip():
            return finish(
                "failed",
                "Initial workspace is not clean"
            )

        print("Repository is clean.")

        print("\n[Agent Action 2] Modify source file")

        result = context.run_command([
            "/bin/bash",
            "-c",
            (
                "printf '\\n# Agent IQ mock agent test\\n' "
                ">> pyproject.toml"
            )
        ])

        if result["exit_code"] != 0:
            return finish(
                "failed",
                "File modification failed"
            )

        print("Mock modification completed.")

        print("\n[Agent Action 3] Verify modification")

        result = context.run_command([
            "git",
            "status",
            "--porcelain"
        ])

        if result["exit_code"] != 0:
            return finish(
                "failed",
                "Modification verification failed"
            )

        print(result["output"].strip())

        if "pyproject.toml" not in result["output"]:
            return finish(
                "failed",
                "Expected modification not found"
            )

        return finish(
            "completed",
            "Mock workflow completed; no bug fix attempted."
        )
