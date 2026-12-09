"""Utilities for running teamengine as a local container."""

import collections.abc
import contextlib
import dataclasses
import enum
import logging
import secrets
import shutil
import signal
import subprocess
import threading

from rich.console import Console

from . import exceptions

logger = logging.getLogger(__name__)

TEAMENGINE_CONTAINER_PORT = 8080


class ContainerEngine(str, enum.Enum):
    DOCKER = "docker"
    PODMAN = "podman"


class PullPolicy(str, enum.Enum):
    ALWAYS = "always"
    MISSING = "missing"
    NEVER = "never"


@dataclasses.dataclass(frozen=True)
class TeamengineImageContext:
    """Relevant context info about a teamengine image."""

    uri: str
    path: str


@contextlib.contextmanager
def managed_teamengine(
    image: TeamengineImageContext,
    status_console: Console,
    *,
    engine: ContainerEngine = ContainerEngine.DOCKER,
    network: str | None = None,
    pull_policy: PullPolicy = PullPolicy.MISSING,
) -> collections.abc.Iterator[str]:
    """Run a teamengine container for the duration of the context.

    The container gets a unique name and publishes teamengine on an ephemeral
    port of the loopback interface, so that several containers can run side
    by side. Inside the container, the host is reachable as
    `host.docker.internal`. When `network` is provided, the container is also
    attached to that network, which makes other containers on it reachable by
    their name.

    The context yields the base URL of teamengine, for example
    `http://127.0.0.1:32768/te2`. teamengine may still be starting up when
    the URL is yielded.

    The container is stopped and removed when the context exits, including
    when it exits because of an exception or of a SIGTERM signal received by
    the main thread. While the context is active, the first SIGTERM signal
    raises `SystemExit` in the main thread, with exit code 143. Further SIGTERM
    signals are ignored, so that they do not interrupt the removal of the
    container.

    Raises:
        OgcCiteRunnerException: The container engine executable is not
            available, or the container cannot be started or inspected.
    """
    executable = shutil.which(engine.value)
    if executable is None:
        raise exceptions.OgcCiteRunnerException(
            f"Could not find the {engine.value!r} executable. Make sure that "
            f"it is installed and is available on the PATH."
        )
    container_name = f"ogc-cite-runner-teamengine-{secrets.token_hex(4)}"
    run_command = [
        executable,
        "run",
        "--detach",
        "--rm",
        f"--pull={pull_policy.value}",
        f"--name={container_name}",
        "--add-host=host.docker.internal:host-gateway",
        f"--publish=127.0.0.1::{TEAMENGINE_CONTAINER_PORT}",
    ]
    if network is not None:
        run_command.append(f"--network={network}")
    run_command.append(image.uri)
    with _sigterm_raises_system_exit():
        status_console.print(
            f"Starting teamengine container {container_name!r} from image "
            f"{image.uri!r}..."
        )
        # the container must be stopped even when the start command is
        # interrupted, as the container may already have been created
        container_may_exist = True
        try:
            try:
                # stderr not captured - image pull progress remains visible
                logger.debug("Starting teamengine container...")
                _run_engine_command(run_command)
            except exceptions.OgcCiteRunnerException:
                container_may_exist = False
                raise
            host_port = _get_published_port(executable, container_name)
            yield f"http://127.0.0.1:{host_port}{image.path}"
        finally:
            if container_may_exist:
                status_console.print(
                    f"Stopping teamengine container {container_name!r}..."
                )
                _stop_container(executable, container_name)


def _run_engine_command(command: list[str]) -> str:
    logger.debug(f"Running {command=}")
    try:
        completed = subprocess.run(
            command, check=True, stdout=subprocess.PIPE, text=True
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        raise exceptions.OgcCiteRunnerException(
            f"Could not run command {command}"
        ) from exc
    return completed.stdout


def _get_published_port(executable: str, container_name: str) -> int:
    logger.debug("Finding host port published by teamengine container...")
    output = _run_engine_command(
        [executable, "port", container_name, f"{TEAMENGINE_CONTAINER_PORT}/tcp"],
    )
    # output has one 'address:port' line per published address, for example
    # '127.0.0.1:32768'
    first_line = output.strip().splitlines()[0] if output.strip() else ""
    try:
        return int(first_line.rpartition(":")[2])
    except ValueError as exc:
        raise exceptions.OgcCiteRunnerException(
            f"Could not parse the host port published by the teamengine "
            f"container from {output!r}"
        ) from exc


def _stop_container(executable: str, container_name: str) -> None:
    command = [executable, "stop", container_name]
    logger.debug(f"Running {command=}")
    try:
        subprocess.run(
            command,
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
        )
    except subprocess.CalledProcessError as exc:
        logger.warning(
            f"Could not stop teamengine container {container_name!r}: "
            f"{exc.stderr.strip()}"
        )
    except OSError as exc:
        logger.warning(f"Could not stop teamengine container {container_name!r}: {exc}")


@contextlib.contextmanager
def _sigterm_raises_system_exit() -> collections.abc.Iterator[None]:
    if threading.current_thread() is not threading.main_thread():
        yield
        return

    received = False

    def _handler(signum, frame):
        # only the first signal raises, so that the cleanup it triggers is not
        # interrupted by a repeated signal, such as one forwarded by a parent
        # process that has also received it
        nonlocal received
        if not received:
            received = True
            raise SystemExit(128 + signum)

    previous_handler = signal.signal(signal.SIGTERM, _handler)
    try:
        yield
    finally:
        signal.signal(signal.SIGTERM, previous_handler)
