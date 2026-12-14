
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
            raise RuntimeError("No active session")

        self.container.reload()

        if not self.container.attrs["State"]["Running"]:

            raise RuntimeError(
                "Session container is not running"
            )

        start_time = time.monotonic()

        # Initial timeout protection for trusted commands.
        # Full session timeout enforcement comes later.

        wrapped_command = [

            "timeout",

            "--kill-after=2s",

            f"{self.config.timeout_seconds}s",

            *command
        ]

        try:

            result = self.container.exec_run(

                cmd=wrapped_command,

                stdout=True,

                stderr=True,

                stdin=False,

                tty=False,

                privileged=False,

                user="65534:65534",

                workdir=workdir
            )

        except Exception:

            # Do not leave the session running after an
            # unexpected execution infrastructure error.

            self.close()

            raise

        output = (result.output or b"").decode(
            "utf-8",
            errors="replace"
        )

        duration = time.monotonic() - start_time

        execution = {
            "session_id": self.session_id,
            "container_id": self.container.id,
            "command_number":
                len(self.command_history) + 1,
            "command": command.copy(),
            "working_directory": workdir,
            "exit_code": result.exit_code,
            "output": output,
            "duration_seconds": round(duration, 4),
            "status": (
                "completed"
                if result.exit_code == 0
                else "failed"
            )
        }

        self.command_history.append(execution)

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
