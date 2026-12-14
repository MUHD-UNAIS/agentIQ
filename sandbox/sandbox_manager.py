
import time
import uuid

import docker

from docker.types import LogConfig
from docker.errors import NotFound

from sandbox.sandbox_config import SandboxConfig
from sandbox.execution_result import ExecutionResult


class SandboxManager:

    def __init__(self, config=None):

        self.config = config or SandboxConfig()

        self.client = docker.from_env(timeout=30)

        try:

            if not self.client.ping():
                raise RuntimeError(
                    "Docker Engine connection failed"
                )

        except Exception:

            self.client.close()
            raise


    def run(self, image: str, command: list[str]):

        if not command or not all(
            isinstance(item, str)
            for item in command
        ):

            raise ValueError(
                "Command must be a non-empty list of strings"
            )

        container = None

        container_id = None

        status = "error"

        exit_code = None

        output = ""

        timed_out = False

        oom_killed = False

        cleanup_success = False

        error = None

        run_id = uuid.uuid4().hex

        start_time = time.monotonic()

        memory_limit = (
            self.config.memory_limit_mb * 1024 * 1024
        )

        try:

            # Only execute images already available locally.

            local_image = self.client.images.get(image)

            # Create a restricted execution container.

            container = self.client.containers.create(

                image=local_image.id,

                command=command,

                name=f"agentiq-{run_id}",

                detach=True,

                auto_remove=False,

                network_disabled=True,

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

                tmpfs={
                    "/tmp": (
                        "rw,noexec,nosuid,nodev,"
                        "size=64m,mode=1777"
                    )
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
                    "purpose": "sandbox-execution",
                    "run_id": run_id
                }
            )

            container_id = container.id

            # Start execution.

            container.start()

            deadline = (
                time.monotonic()
                + self.config.timeout_seconds
            )

            # Monitor execution and enforce timeout.

            while True:

                container.reload()

                state = container.attrs["State"]

                if not state["Running"]:
                    break

                if time.monotonic() >= deadline:

                    timed_out = True

                    try:
                        container.kill()

                    except docker.errors.APIError:

                        container.reload()

                        if container.attrs["State"]["Running"]:
                            raise

                    break

                time.sleep(0.25)

            # Retrieve final container state.

            container.reload()

            state = container.attrs["State"]

            exit_code = state.get("ExitCode")

            oom_killed = state.get(
                "OOMKilled", False
            )

            # Capture recent execution logs.

            logs = container.logs(

                stdout=True,

                stderr=True,

                tail=self.config.log_tail
            )

            output = logs.decode(
                "utf-8",
                errors="replace"
            )

            # Determine execution status.

            if timed_out:

                status = "timeout"

            elif oom_killed:

                status = "oom_killed"

            elif exit_code == 0:

                status = "completed"

            else:

                status = "failed"

        except Exception as exc:

            status = "error"

            error = (
                f"{type(exc).__name__}: {exc}"
            )

        finally:

            # Always attempt container cleanup.

            if container is not None:

                try:

                    container.remove(
                        force=True,
                        v=True
                    )

                    cleanup_success = True

                except NotFound:

                    cleanup_success = True

                except Exception as cleanup_error:

                    cleanup_success = False

                    message = (
                        f"Cleanup failed: {cleanup_error}"
                    )

                    error = (
                        f"{error}; {message}"
                        if error else message
                    )

            else:

                # No known container was created.

                cleanup_success = True

            if not cleanup_success:

                status = "error"

        duration = (
            time.monotonic() - start_time
        )

        return ExecutionResult(

            container_id=container_id,

            image=image,

            command=command,

            status=status,

            exit_code=exit_code,

            output=output,

            duration_seconds=round(duration, 4),

            timed_out=timed_out,

            oom_killed=oom_killed,

            cleanup_success=cleanup_success,

            error=error
        )


    def close(self):

        self.client.close()


    def __enter__(self):

        return self


    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback
    ):

        self.close()
