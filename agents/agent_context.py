
import time
from copy import deepcopy


class AgentContext:

    def __init__(
        self,
        workspace,
        max_commands=20
    ):

        if not workspace.prepared:
            raise RuntimeError(
                "Workspace must be prepared"
            )

        if type(max_commands) is not int or max_commands <= 0:
            raise ValueError(
                "max_commands must be a positive integer"
            )

        self._workspace = workspace

        self.max_commands = max_commands

        self.commands_executed = 0

        self._action_history = []

    @property
    def remaining_commands(self):

        return (
            self.max_commands
            - self.commands_executed
        )

    @property
    def action_history(self):

        return deepcopy(self._action_history)

    def run_command(self, command):

        if (
            not isinstance(command, list)
            or not command
            or not all(
                isinstance(item, str)
                for item in command
            )
        ):
            raise ValueError(
                "Command must be a non-empty list of strings"
            )

        if self.remaining_commands <= 0:
            raise RuntimeError(
                "Agent command budget exceeded"
            )

        self.commands_executed += 1

        action_number = self.commands_executed

        start_time = time.monotonic()

        try:

            result = self._workspace.execute(command)

            action = {
                "action_number": action_number,
                "command": command.copy(),
                "working_directory":
                    result["working_directory"],
                "exit_code": result["exit_code"],
                "output": result["output"],
                "status": result["status"],
                "duration_seconds":
                    result["duration_seconds"]
            }

            self._action_history.append(action)

            return result

        except Exception as error:

            self._action_history.append({
                "action_number": action_number,
                "command": command.copy(),
                "exit_code": None,
                "output": "",
                "status": "error",
                "error": str(error),
                "duration_seconds": round(
                    time.monotonic() - start_time,
                    4
                )
            })

            raise
