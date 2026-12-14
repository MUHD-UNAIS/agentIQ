
import time
import queue
import threading

import docker


def run_bounded_command(
    container_id,
    command,
    workdir,
    timeout_seconds,
    max_output_bytes
):

    output = bytearray()

    output_lock = threading.Lock()

    cancelled = threading.Event()

    outcomes = queue.Queue(maxsize=1)

    started_at = time.monotonic()

    deadline = started_at + timeout_seconds

    def worker():

        client = None
        stream = None

        try:

            # Separate client for the execution thread.

            client = docker.from_env(timeout=30)

            if cancelled.is_set():
                return

            execution = client.api.exec_create(

                container=container_id,

                cmd=command,

                stdout=True,

                stderr=True,

                stdin=False,

                tty=False,

                privileged=False,

                user="65534:65534",

                workdir=workdir
            )

            exec_id = execution["Id"]

            if cancelled.is_set():
                return

            stream = client.api.exec_start(

                exec_id,

                stream=True,

                tty=False,

                demux=False
            )

            for chunk in stream:

                if cancelled.is_set():
                    return

                with output_lock:

                    remaining = (
                        max_output_bytes - len(output)
                    )

                    output.extend(chunk[:remaining])

                    exceeded = len(chunk) > remaining

                if exceeded:

                    outcomes.put_nowait({
                        "status": "output_limit",
                        "exit_code": None,
                        "error": None
                    })

                    return

            # Retrieve final command exit code.

            while not cancelled.is_set():

                state = client.api.exec_inspect(
                    exec_id
                )

                if not state["Running"]:

                    exit_code = state["ExitCode"]

                    outcomes.put_nowait({
                        "status": (
                            "completed"
                            if exit_code == 0
                            else "failed"
                        ),
                        "exit_code": exit_code,
                        "error": None
                    })

                    return

                time.sleep(0.05)

        except Exception as error:

            if not cancelled.is_set():

                try:

                    outcomes.put_nowait({
                        "status": "error",
                        "exit_code": None,
                        "error": (
                            f"{type(error).__name__}: "
                            f"{error}"
                        )
                    })

                except queue.Full:

                    pass

        finally:

            if stream is not None:

                try:
                    stream.close()
                except Exception:
                    pass

            if client is not None:

                try:
                    client.close()
                except Exception:
                    pass

    thread = threading.Thread(
        target=worker,
        daemon=True
    )

    thread.start()

    try:

        remaining_time = max(
            0,
            deadline - time.monotonic()
        )

        result = outcomes.get(
            timeout=remaining_time
        )

    except queue.Empty:

        result = {
            "status": "timeout",
            "exit_code": None,
            "error": None
        }

    finally:

        cancelled.set()

    with output_lock:

        raw_output = bytes(output)

    result["output"] = raw_output.decode(
        "utf-8",
        errors="replace"
    )

    result["output_bytes"] = len(raw_output)

    result["output_truncated"] = (
        result["status"] == "output_limit"
    )

    result["timed_out"] = (
        result["status"] == "timeout"
    )

    result["duration_seconds"] = round(
        time.monotonic() - started_at,
        4
    )

    return result
