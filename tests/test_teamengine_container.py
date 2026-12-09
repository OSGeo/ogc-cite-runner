import io
import signal
import subprocess

import pytest
from rich.console import Console

from ogc_cite_runner import exceptions, teamengine_container
from ogc_cite_runner.teamengine_container import (
    ContainerEngine,
    PullPolicy,
    TeamengineImageContext,
)

_IMAGE = TeamengineImageContext(uri="ogccite/teamengine-beta:1.0-SNAPSHOT", path="/te2")
_CONSOLE = Console(file=io.StringIO())


class FakeEngine:
    """Stand-in for `subprocess.run` that records container engine commands."""

    def __init__(self, port_output="127.0.0.1:32768\n"):
        self.commands: list[list[str]] = []
        self.port_output = port_output
        self.fail_on: set[str] = set()

    def __call__(self, command, **kwargs):
        self.commands.append(command)
        subcommand = command[1]
        if subcommand in self.fail_on:
            raise subprocess.CalledProcessError(
                125, command, output="", stderr="engine error"
            )
        stdout = self.port_output if subcommand == "port" else "container-id\n"
        return subprocess.CompletedProcess(command, 0, stdout=stdout, stderr="")

    def subcommands(self) -> list[str]:
        return [command[1] for command in self.commands]

    def find(self, subcommand: str) -> list[str]:
        return next(c for c in self.commands if c[1] == subcommand)


@pytest.fixture
def fake_engine(monkeypatch):
    engine = FakeEngine()
    monkeypatch.setattr(
        teamengine_container.shutil, "which", lambda name: f"/usr/bin/{name}"
    )
    monkeypatch.setattr(teamengine_container.subprocess, "run", engine)
    return engine


def test_managed_teamengine_lifecycle(fake_engine):
    with teamengine_container.managed_teamengine(_IMAGE, _CONSOLE) as base_url:
        assert base_url == "http://127.0.0.1:32768/te2"
        assert fake_engine.subcommands() == ["run", "port"]
    assert fake_engine.subcommands() == ["run", "port", "stop"]
    run_command = fake_engine.find("run")
    container_name = next(
        arg.partition("=")[2] for arg in run_command if arg.startswith("--name=")
    )
    assert container_name.startswith("ogc-cite-runner-teamengine-")
    assert fake_engine.find("port")[2] == container_name
    assert fake_engine.find("stop") == ["/usr/bin/docker", "stop", container_name]


def test_managed_teamengine_run_arguments(fake_engine):
    with teamengine_container.managed_teamengine(
        _IMAGE,
        _CONSOLE,
        engine=ContainerEngine.PODMAN,
        network="my-network",
        pull_policy=PullPolicy.ALWAYS,
    ):
        pass
    run_command = fake_engine.find("run")
    assert run_command[0] == "/usr/bin/podman"
    assert run_command[-1] == _IMAGE.uri
    for expected in (
        "--detach",
        "--rm",
        "--pull=always",
        "--add-host=host.docker.internal:host-gateway",
        "--publish=127.0.0.1::8080",
        "--network=my-network",
    ):
        assert expected in run_command


def test_managed_teamengine_without_network(fake_engine):
    with teamengine_container.managed_teamengine(_IMAGE, _CONSOLE):
        pass
    assert not any(arg.startswith("--network") for arg in fake_engine.find("run"))


def test_managed_teamengine_stops_container_on_error(fake_engine):
    with pytest.raises(RuntimeError):
        with teamengine_container.managed_teamengine(_IMAGE, _CONSOLE):
            raise RuntimeError("boom")
    assert fake_engine.subcommands()[-1] == "stop"


def test_managed_teamengine_stops_container_when_port_lookup_fails(fake_engine):
    fake_engine.port_output = "unexpected"
    with pytest.raises(exceptions.OgcCiteRunnerException):
        with teamengine_container.managed_teamengine(_IMAGE, _CONSOLE):
            pytest.fail("context must not be entered")
    assert fake_engine.subcommands() == ["run", "port", "stop"]


def test_managed_teamengine_failed_start_does_not_stop(fake_engine):
    fake_engine.fail_on.add("run")
    with pytest.raises(exceptions.OgcCiteRunnerException):
        with teamengine_container.managed_teamengine(_IMAGE, _CONSOLE):
            pytest.fail("context must not be entered")
    assert fake_engine.subcommands() == ["run"]


def test_managed_teamengine_failed_stop_is_not_raised(fake_engine, caplog):
    fake_engine.fail_on.add("stop")
    with teamengine_container.managed_teamengine(_IMAGE, _CONSOLE):
        pass
    assert "Could not stop teamengine container" in caplog.text


def test_managed_teamengine_missing_engine(monkeypatch):
    monkeypatch.setattr(teamengine_container.shutil, "which", lambda name: None)
    with pytest.raises(exceptions.OgcCiteRunnerException, match="podman"):
        with teamengine_container.managed_teamengine(
            _IMAGE, _CONSOLE, engine=ContainerEngine.PODMAN
        ):
            pytest.fail("context must not be entered")


def test_managed_teamengine_sigterm_stops_container(fake_engine):
    previous_handler = signal.getsignal(signal.SIGTERM)
    with pytest.raises(SystemExit) as exc_info:
        with teamengine_container.managed_teamengine(_IMAGE, _CONSOLE):
            signal.raise_signal(signal.SIGTERM)
    assert exc_info.value.code == 128 + signal.SIGTERM
    assert fake_engine.subcommands()[-1] == "stop"
    assert signal.getsignal(signal.SIGTERM) == previous_handler


def test_managed_teamengine_repeated_sigterm_does_not_interrupt_cleanup(
    fake_engine, monkeypatch
):
    original_engine = teamengine_container.subprocess.run

    def engine_receiving_sigterm_on_stop(command, **kwargs):
        if command[1] == "stop":
            signal.raise_signal(signal.SIGTERM)
        return original_engine(command, **kwargs)

    monkeypatch.setattr(
        teamengine_container.subprocess, "run", engine_receiving_sigterm_on_stop
    )
    with pytest.raises(SystemExit):
        with teamengine_container.managed_teamengine(_IMAGE, _CONSOLE):
            signal.raise_signal(signal.SIGTERM)
    assert fake_engine.subcommands()[-1] == "stop"
