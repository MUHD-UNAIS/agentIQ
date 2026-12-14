
import docker

from docker.types import LogConfig

from docker.errors import (
    DockerException,
    ImageNotFound,
    ContainerError
)


def main():

    print("=" * 60)
    print("AGENT IQ - DOCKER ENVIRONMENT CHECK")
    print("=" * 60)

    client = None

    try:

        print("\nConnecting to Docker Engine...")

        client = docker.from_env(timeout=60)

        if not client.ping():

            raise RuntimeError(
                "Docker Engine ping failed"
            )

        print("Docker connection: PASSED")

        # Get Docker version information

        version = client.version()

        print("\n--- Docker Version Information ---")

        print(
            "Python Docker SDK:",
            docker.__version__
        )

        print(
            "Docker Engine:",
            version.get("Version")
        )

        print(
            "API Version:",
            version.get("ApiVersion")
        )

        print(
            "Operating System:",
            version.get("Os")
        )

        print(
            "Architecture:",
            version.get("Arch")
        )

        # Get Docker system information

        info = client.info()

        print("\n--- Docker System Information ---")

        print(
            "Operating System:",
            info.get("OperatingSystem")
        )

        print(
            "Container OS Type:",
            info.get("OSType")
        )

        print(
            "Available CPUs:",
            info.get("NCPU")
        )

        memory_bytes = info.get("MemTotal", 0)

        memory_gib = memory_bytes / (1024 ** 3)

        print(
            "Available Memory:",
            f"{memory_gib:.2f} GiB"
        )

        print(
            "Total Containers:",
            info.get("Containers")
        )

        print(
            "Running Containers:",
            info.get("ContainersRunning")
        )

        print(
            "Available Images:",
            info.get("Images")
        )

        # SWE-bench requires Linux containers

        if info.get("OSType") != "linux":

            raise RuntimeError(
                "Switch Docker Desktop "
                "to Linux containers."
            )

        print("\nLinux container mode: PASSED")

        # Check availability of the hello-world image

        image_name = "hello-world:latest"

        print("\nChecking test image...")

        try:

            client.images.get(image_name)

            print("Test image already available.")

        except ImageNotFound:

            print("Downloading test image...")

            client.images.pull(image_name)

            print("Image download completed.")

        # Run a test container with basic restrictions

        print("\nCreating test container...")

        
        output = client.containers.run(

            image=image_name,

            detach=False,

            remove=True,

            stdout=True,

            stderr=True,

            log_config=LogConfig(
                type="json-file"
            ),

            network_disabled=True,

            read_only=True,

            cap_drop=["ALL"],

            security_opt=[
                "no-new-privileges:true"
            ],

            user="65534:65534",

            mem_limit="128m",

            pids_limit=32,

            labels={
                "project": "agentiq",
                "purpose": "connectivity-check"
            }
        )

        if output is None:

            raise RuntimeError(
                "Container returned no logs. "
                "Check Docker logging configuration."
            )

        message = output.decode(
            "utf-8",
            errors="replace"
        )


        message = output.decode(
            "utf-8",
            errors="replace"
        )

        print("\n--- Container Output ---")

        print(message.strip())

        if "Hello from Docker!" not in message:

            raise RuntimeError(
                "Unexpected container output"
            )

        print("\nContainer execution: PASSED")

        # Verify automatic container cleanup

        remaining = client.containers.list(
            all=True,
            filters={
                "label": [
                    "project=agentiq",
                    "purpose=connectivity-check"
                ]
            }
        )

        if remaining:

            raise RuntimeError(
                "Test container cleanup failed"
            )

        print("Container cleanup: PASSED")

        print("\n" + "=" * 60)

        print("FINAL RESULT: DOCKER CHECK PASSED")

        print(
            "Docker environment is ready "
            "for sandbox development."
        )

        print("=" * 60)

    except ContainerError as error:

        print("\nContainer execution failed:")
        print(error)

        raise SystemExit(1)

    except DockerException as error:

        print("\nDocker operation failed:")
        print(error)

        print(
            "\nEnsure Docker Desktop is running "
            "and Linux containers are enabled."
        )

        raise SystemExit(1)

    except RuntimeError as error:

        print("\nEnvironment check failed:")
        print(error)

        raise SystemExit(1)

    finally:

        if client is not None:
            client.close()


if __name__ == "__main__":
    main()
