from sandbox.command_runner import run_bounded_command
import time
import uuid


from docker.errors import NotFound
from docker.types import LogConfig


class SandboxSession:

    def __init__(self, manager, image):

        self.manager = manager
        self.client = manager.client
        self.config = manager.config

        self.image = image
        self.container = None

        self.session_id = uuid.uuid4().hex
        self.container_name = f"agentiq-session-{self.session_id}"

        self.command_history = []

        self.cleanup_success = False
        self._session_deadline = None

    def start(self):

        if self.container is not None:
            raise RuntimeError("Session already created")

        local_image = self.client.images.get(self.image)

        memory_limit = (
            self.config.memory_limit_mb * 1024 * 1024
        )

        try:

            self.container = self.client.containers.create(

                image=local_image.id,

                entrypoint=["/bin/bash", "-c"],

                command=["exec sleep infinity"],

                name=self.container_name,

                detach=True,

                auto_remove=False,

                network_mode="none",

                read_only=True,

                privileged=False,

                cap_drop=["ALL"],

                security_opt=[
                    "no-new-privileges:true"
                ],

                user="65534:65534",

                mem_limit=memory_limit,

                memswap_limit=memory_limit,

                nano_cpus=(
                    self.config.cpu_limit * 1_000_000_000
                ),

                pids_limit=self.config.process_limit,

                working_dir="/testbed",

                init=True,

                use_config_proxy=False,

                tmpfs={
                    "/tmp": (
                        "rw,noexec,nosuid,nodev,"
                        "size=64m,mode=1777"
                    ),
                    "/workspace": (
                        "rw,exec,nosuid,nodev,"
                        "size=1024m,mode=1777"
                    )
                },

                environment={
                    "HOME": "/tmp",
                    "TMPDIR": "/tmp",
                    "PYTHONDONTWRITEBYTECODE": "1",
                    "GIT_OPTIONAL_LOCKS": "0",
                    "HYPOTHESIS_STORAGE_DIRECTORY":
                        "/tmp/.hypothesis",
                    "XDG_CACHE_HOME": "/tmp/.cache",
                    "XDG_CONFIG_HOME": "/tmp/.config"
                },

                log_config=LogConfig(

                    type="json-file",

                    config={
                        "max-size": "1m",
                        "max-file": "2"
                    }
                ),

                labels={
                    "project": "agentiq",
                    "purpose": "evaluation-session",
                    "session_id": self.session_id
                }
            )

            self.container.start()

            self.container.reload()

            if not self.container.attrs["State"]["Running"]:

                raise RuntimeError(
                    "Session container failed to start"
                )
            self.cleanup_success = False

            self._session_deadline = (
                time.monotonic()
                + self.config.session_timeout_seconds
            )

            return self.container.id

        except BaseException:

            self.close()

            raise

    def inspect(self):

        if self.container is None:
            raise RuntimeError("No active session")

        self.container.reload()

        state = self.container.attrs["State"]

        host_config = self.container.attrs["HostConfig"]

        return {
            "session_id": self.session_id,
            "container_id": self.container.id,
            "status": state["Status"],
            "running": state["Running"],
            "exit_code": state.get("ExitCode"),
            "network_mode": host_config["NetworkMode"],
            "read_only": host_config["ReadonlyRootfs"],
            "privileged": host_config["Privileged"],
            "memory_limit": host_config["Memory"],
            "cpu_limit": host_config["NanoCpus"],
            "commands_executed": len(self.command_history)
        }

    
    def execute(self, command, workdir="/testbed"):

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

        if self.container is None:

            raise RuntimeError(
                "No active session"
            )

        remaining_session_time = (
            self._session_deadline
            - time.monotonic()
        )

        if remaining_session_time <= 0:

            self.close()

            raise RuntimeError(
                "Session time budget exceeded"
            )

        self.container.reload()

        if not self.container.attrs["State"]["Running"]:

            raise RuntimeError(
                "Session container is not running"
            )

        remaining_session_time = (
            self._session_deadline
            - time.monotonic()
        )

        if remaining_session_time <= 0:

            self.close()

            raise RuntimeError(
                "Session time budget exceeded"
            )

        container_id = self.container.id

        effective_timeout = min(
            self.config.timeout_seconds,
            remaining_session_time
        )

        try:

            result = run_bounded_command(

                container_id=container_id,

                command=command,

                workdir=workdir,

                timeout_seconds=effective_timeout,

                max_output_bytes=(
                    self.config.max_output_bytes
                )
            )

        except Exception:

            self.close()

            raise

        execution = {

            "session_id": self.session_id,

            "container_id": container_id,

            "command_number": (
                len(self.command_history) + 1
            ),

            "command": command.copy(),

            "working_directory": workdir,

            **result
        }

        self.command_history.append(execution)

        if result["status"] in (
            "timeout",
            "output_limit",
            "error"
        ):

            # Terminate the whole evaluation session.

            self.close()

            execution["session_terminated"] = True

            execution["cleanup_success"] = (
                self.cleanup_success
            )

        else:

            execution["session_terminated"] = False

        return execution


    def stop(self):

        if self.container is None:
            return

        self.container.reload()

        if self.container.attrs["State"]["Running"]:

            self.container.stop(timeout=2)

    def close(self):

        try:

            container = self.container

            if container is None:

                try:

                    container = self.client.containers.get(
                        self.container_name
                    )

                except NotFound:

                    self.cleanup_success = True
                    return

            container.remove(
                force=True,
                v=True
            )

            self.cleanup_success = True

            self.container = None

        except NotFound:

            self.cleanup_success = True

            self.container = None

        except Exception:

            self.cleanup_success = False

            raise

    def __enter__(self):

        self.start()

        return self

    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback
    ):

        self.close()
