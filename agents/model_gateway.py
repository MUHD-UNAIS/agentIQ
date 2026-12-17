from agents.base_agent import AgentTask, AgentRepository


def build_task_payload(task):
    """
    Create the explicit task payload permitted
    to be sent to an AI model.
    """

    if not isinstance(task, AgentTask):

        raise TypeError("Expected an AgentTask")

    if not isinstance(
        task.repository,
        AgentRepository
    ):

        raise TypeError("Invalid agent repository")

    payload = {
        "task_id": task.task_id,
        "title": task.title,
        "problem_statement": task.problem_statement,
        "repository": {
            "name": task.repository.name,
            "base_commit": task.repository.base_commit
        }
    }

    values = [
        payload["task_id"],
        payload["title"],
        payload["problem_statement"],
        payload["repository"]["name"],
        payload["repository"]["base_commit"]
    ]

    if not all(
        isinstance(value, str)
        for value in values
    ):

        raise ValueError(
            "Task payload fields must be strings"
        )

    return payload


class ModelToolGateway:
    """
    Host-side interface for model-generated
    sandbox command requests.
    """

    def __init__(
        self,
        context,
        max_tool_requests=20,
        max_output_chars=16000
    ):

        if (
            type(max_tool_requests) is not int
            or max_tool_requests <= 0
        ):
            raise ValueError(
                "Invalid tool request limit"
            )

        if (
            type(max_output_chars) is not int
            or max_output_chars <= 0
        ):
            raise ValueError(
                "Invalid output limit"
            )

        self._context = context

        self.max_tool_requests = max_tool_requests

        self.max_output_chars = max_output_chars

        self.requests_used = 0

        self.terminated = False


    @property
    def remaining_tool_requests(self):

        return max(
            0,
            self.max_tool_requests - self.requests_used
        )


    def _response(
        self,
        status,
        output="",
        exit_code=None,
        terminal=False,
        output_truncated=False
    ):

        terminal = (
            terminal
            or self.terminated
            or self.remaining_tool_requests == 0
            or self._context.remaining_commands <= 0
        )

        if terminal:

            self.terminated = True

        return {
            "status": status,
            "exit_code": exit_code,
            "output": output,
            "output_truncated": output_truncated,
            "remaining_commands": max(
                0,
                self._context.remaining_commands
            ),
            "remaining_tool_requests": (
                self.remaining_tool_requests
            ),
            "terminal": terminal
        }


    def _validate_request(self, request):

        if not isinstance(request, dict):

            raise ValueError("Expected a request object")

        if set(request) != {"command"}:

            raise ValueError(
                "Only the command field is permitted"
            )

        command = request["command"]

        if not isinstance(command, list) or not command:

            raise ValueError(
                "Command must be a non-empty list"
            )

        if len(command) > 64:

            raise ValueError("Too many command arguments")

        if not all(
            isinstance(argument, str)
            for argument in command
        ):

            raise ValueError(
                "Command arguments must be strings"
            )

        if not command[0].strip():

            raise ValueError("Missing command executable")

        if any(
            "\x00" in argument
            for argument in command
        ):

            raise ValueError(
                "Invalid command characters"
            )

        try:

            command_size = sum(
                len(argument.encode("utf-8"))
                for argument in command
            )

        except UnicodeEncodeError:

            raise ValueError(
                "Invalid command encoding"
            )

        if command_size > 16384:

            raise ValueError(
                "Command exceeds size limit"
            )

        return command.copy()


    def execute(self, request):
        """
        Execute a validated request through AgentContext.
        """

        if (
            self.terminated
            or self.remaining_tool_requests <= 0
            or self._context.remaining_commands <= 0
        ):

            return self._response(
                status="budget_exhausted",
                output="No further tool execution is allowed.",
                terminal=True
            )

        # Count invalid model requests as well.
        self.requests_used += 1

        try:

            command = self._validate_request(
                request
            )

        except ValueError as error:

            return self._response(
                status="invalid_request",
                output=str(error)
            )

        try:

            result = self._context.run_command(
                command
            )

        except Exception:

            # Do not return host exceptions or
            # Python tracebacks to the AI model.
            return self._response(
                status="execution_error",
                output="Sandbox command execution failed.",
                terminal=True
            )

        if not isinstance(result, dict):

            return self._response(
                status="execution_error",
                output="Invalid sandbox execution result.",
                terminal=True
            )

        status = result.get("status")

        allowed_statuses = {
            "completed",
            "failed",
            "timeout",
            "output_limit",
            "error"
        }

        if (
            not isinstance(status, str)
            or status not in allowed_statuses
        ):

            return self._response(
                status="execution_error",
                output="Unknown sandbox execution status.",
                terminal=True
            )

        output = result.get("output", "")

        exit_code = result.get("exit_code")

        if (
            not isinstance(output, str)
            or (
                exit_code is not None
                and type(exit_code) is not int
            )
        ):

            return self._response(
                status="execution_error",
                output="Malformed sandbox result.",
                terminal=True
            )

        output_truncated = (
            len(output) > self.max_output_chars
        )

        if output_truncated:

            output = output[:self.max_output_chars]

        terminal = (
            result.get("session_terminated", False)
            or status in (
                "timeout",
                "output_limit",
                "error"
            )
        )

        # Only these selected result fields
        # are returned to the model.
        return self._response(
            status=status,
            output=output,
            exit_code=exit_code,
            terminal=terminal,
            output_truncated=output_truncated
        )