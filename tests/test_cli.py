import contextlib
import dataclasses
import io
import json
import sys
from pathlib import Path

import pydantic
import pytest

from ogc_cite_runner import (
    config,
    exceptions,
    main,
    models,
    teamengine_container,
    teamengine_runner,
)

_DATA_DIR = Path(__file__).parent / "data"
_FAILED_RESULT_PATH = _DATA_DIR / "raw-result-ogcapi-features-1.0-earl.xml"
_TEAMENGINE_URL = "http://localhost:9080/teamengine"
_SUITE = "ogcapi-features-1.0"


@dataclasses.dataclass
class CliResult:
    exit_code: int
    stdout: str
    stderr: str


@pytest.fixture
def run_cli(capsys, monkeypatch):
    # use a wide terminal so that help output does not truncate option names
    monkeypatch.setenv("COLUMNS", "200")

    def _run(argv: list[str]) -> CliResult:
        try:
            returned = main.app.meta(argv)
        except SystemExit as exc:
            code = exc.code
        else:
            code = returned
        if code is None:
            code = 0
        elif not isinstance(code, int):
            code = 1
        captured = capsys.readouterr()
        return CliResult(exit_code=code, stdout=captured.out, stderr=captured.err)

    return _run


@pytest.fixture
def recorded_execution(monkeypatch):
    """Replace the network-bound suite execution with a recorder.

    The recorder returns a parsed result of a failed test suite run.
    """
    calls: list[dict] = []

    def fake_execute_test_suite(context, **kwargs):
        calls.append({"context": context, **kwargs})
        parsed = teamengine_runner.parse_test_suite_result(
            _FAILED_RESULT_PATH.read_text(), context.settings
        )
        return parsed, "serialized-result"

    monkeypatch.setattr(main, "_execute_test_suite", fake_execute_test_suite)
    monkeypatch.delenv("TEAMENGINE_USERNAME", raising=False)
    monkeypatch.delenv("TEAMENGINE_PASSWORD", raising=False)
    return calls


def _execute(*extra: str) -> list[str]:
    return ["execute-test-suite", _TEAMENGINE_URL, _SUITE, *extra]


def _execute_managed(*extra: str) -> list[str]:
    return ["execute-test-suite-managed", _SUITE, *extra]


_MANAGED_TEAMENGINE_URL = "http://127.0.0.1:32768/te2"


@pytest.fixture
def recorded_container(monkeypatch):
    """Replace the teamengine container with a recorder.

    The recorder yields a fixed base URL instead of starting a container.
    """
    calls: list[dict] = []

    @contextlib.contextmanager
    def fake_managed_teamengine(image, **kwargs):
        call = {"image": image, **kwargs, "exited": False}
        calls.append(call)
        try:
            yield _MANAGED_TEAMENGINE_URL
        finally:
            call["exited"] = True

    monkeypatch.setattr(
        main.teamengine_container, "managed_teamengine", fake_managed_teamengine
    )
    return calls


def test_execute_test_suite_passes_positional_arguments(run_cli, recorded_execution):
    run_cli(_execute("--suite-input", "iut", "http://host:5000"))
    assert len(recorded_execution) == 1
    call = recorded_execution[0]
    assert call["teamengine_base_url"] == _TEAMENGINE_URL
    assert call["test_suite_identifier"] == _SUITE


def test_execute_test_suite_repeated_suite_inputs(run_cli, recorded_execution):
    run_cli(
        _execute(
            "--suite-input",
            "iut",
            "http://host.docker.internal:5000",
            "--suite-input",
            "noofcollections",
            "-1",
            "--suite-input",
            "iut",
            "http://other:5000",
        )
    )
    assert recorded_execution[0]["test_suite_inputs"] == {
        "iut": ["http://host.docker.internal:5000", "http://other:5000"],
        "noofcollections": ["-1"],
    }


@pytest.mark.parametrize("value", ["-1", "-2.5", "-abc", "--abc"])
def test_execute_test_suite_suite_input_value_with_leading_hyphen(
    run_cli, recorded_execution, value
):
    run_cli(_execute("--suite-input", "some-input", value))
    assert recorded_execution[0]["test_suite_inputs"] == {"some-input": [value]}


def test_execute_test_suite_without_suite_inputs(run_cli, recorded_execution):
    run_cli(_execute())
    assert recorded_execution[0]["test_suite_inputs"] == {}


def test_execute_test_suite_default_credentials(run_cli, recorded_execution):
    run_cli(_execute("--suite-input", "iut", "http://host:5000"))
    call = recorded_execution[0]
    assert _secret(call["teamengine_username"]) == "ogctest"
    assert _secret(call["teamengine_password"]) == "ogctest"


def test_execute_test_suite_credentials_from_options(run_cli, recorded_execution):
    run_cli(
        _execute(
            "--teamengine-username",
            "alice",
            "--teamengine-password",
            "s3cret",
            "--suite-input",
            "iut",
            "http://host:5000",
        )
    )
    call = recorded_execution[0]
    assert isinstance(call["teamengine_username"], pydantic.SecretStr)
    assert isinstance(call["teamengine_password"], pydantic.SecretStr)
    assert call["teamengine_username"].get_secret_value() == "alice"
    assert call["teamengine_password"].get_secret_value() == "s3cret"


def test_execute_test_suite_credentials_from_env(
    run_cli, recorded_execution, monkeypatch
):
    monkeypatch.setenv("TEAMENGINE_USERNAME", "bob")
    monkeypatch.setenv("TEAMENGINE_PASSWORD", "hunter2")
    run_cli(_execute("--suite-input", "iut", "http://host:5000"))
    call = recorded_execution[0]
    assert call["teamengine_username"].get_secret_value() == "bob"
    assert call["teamengine_password"].get_secret_value() == "hunter2"


def test_global_options_reach_context(run_cli, recorded_execution):
    run_cli(
        [
            "--debug",
            "--network-timeout=30",
            *_execute("--suite-input", "iut", "http://host:5000"),
        ]
    )
    context: config.OgcCiteRunnerContext = recorded_execution[0]["context"]
    assert context.debug is True
    assert context.network_timeout_seconds == 30


def test_global_options_defaults(run_cli, recorded_execution):
    run_cli(_execute("--suite-input", "iut", "http://host:5000"))
    context: config.OgcCiteRunnerContext = recorded_execution[0]["context"]
    assert context.debug is False
    assert context.network_timeout_seconds == 120


def test_execute_test_suite_failed_suite_exits_with_error(run_cli, recorded_execution):
    result = run_cli(_execute("--suite-input", "iut", "http://host:5000"))
    assert result.exit_code == 1


@pytest.mark.parametrize("flag", ["-E", "--exit-without-error"])
def test_execute_test_suite_exit_without_error(run_cli, recorded_execution, flag):
    result = run_cli(_execute("--suite-input", "iut", "http://host:5000", flag))
    assert result.exit_code == 0


def test_execute_test_suite_raw_output_exits_zero(run_cli, recorded_execution):
    result = run_cli(
        _execute("--suite-input", "iut", "http://host:5000", "--output-format", "raw")
    )
    assert result.exit_code == 0
    assert "serialized-result" in result.stdout


@pytest.mark.parametrize("output_format", list(models.OutputFormat))
def test_execute_test_suite_output_formats(run_cli, recorded_execution, output_format):
    run_cli(
        _execute(
            "--suite-input",
            "iut",
            "http://host:5000",
            "--output-format",
            output_format.value,
        )
    )
    assert recorded_execution[0]["output_format"] == output_format


def test_execute_test_suite_invalid_output_format(run_cli, recorded_execution):
    result = run_cli(
        _execute("--suite-input", "iut", "http://host:5000", "--output-format", "xml")
    )
    assert result.exit_code != 0
    assert recorded_execution == []


def test_execute_test_suite_serialization_defaults(run_cli, recorded_execution):
    run_cli(_execute("--suite-input", "iut", "http://host:5000"))
    assert recorded_execution[0][
        "serialization_details"
    ] == models.SerializationDetails(
        include_summary=True,
        include_failed_detail=False,
        include_skipped_detail=False,
        include_passed_detail=False,
    )


def test_execute_test_suite_serialization_long_flags(run_cli, recorded_execution):
    run_cli(
        _execute(
            "--suite-input",
            "iut",
            "http://host:5000",
            "--without-summary",
            "--with-failed",
            "--with-skipped",
            "--with-passed",
        )
    )
    assert recorded_execution[0][
        "serialization_details"
    ] == models.SerializationDetails(
        include_summary=False,
        include_failed_detail=True,
        include_skipped_detail=True,
        include_passed_detail=True,
    )


@pytest.mark.parametrize(
    "flags, expected",
    [
        (["-S"], (False, False, False, False)),
        (["-s", "-f"], (True, True, False, False)),
        (["-k"], (True, False, True, False)),
        (["-p"], (True, False, False, True)),
        (["-S", "-f", "-k", "-p"], (False, True, True, True)),
    ],
)
def test_execute_test_suite_serialization_short_flags(
    run_cli, recorded_execution, flags, expected
):
    run_cli(_execute("--suite-input", "iut", "http://host:5000", *flags))
    summary, failed, skipped, passed = expected
    assert recorded_execution[0][
        "serialization_details"
    ] == models.SerializationDetails(
        include_summary=summary,
        include_failed_detail=failed,
        include_skipped_detail=skipped,
        include_passed_detail=passed,
    )


@pytest.mark.parametrize("flag, expected_exit_code", [("-e", 1), ("-E", 0)])
def test_parse_result_exit_short_flags(run_cli, flag, expected_exit_code):
    result = run_cli(["parse-result", str(_FAILED_RESULT_PATH), flag])
    assert result.exit_code == expected_exit_code


@pytest.mark.parametrize(
    "flags",
    [
        ["--with-failed", "--without-failed"],
        ["-f", "-F"],
        ["--with-summary", "--with-summary"],
    ],
)
def test_execute_test_suite_repeated_flags_are_rejected(
    run_cli, recorded_execution, flags
):
    result = run_cli(_execute("--suite-input", "iut", "http://host:5000", *flags))
    assert result.exit_code != 0
    assert recorded_execution == []


def test_execute_test_suite_missing_arguments(run_cli, recorded_execution):
    result = run_cli(["execute-test-suite", _TEAMENGINE_URL])
    assert result.exit_code != 0
    assert recorded_execution == []


# the suite inputs that the GitHub action builds from its test_session_arguments input
_ACTION_SUITE_INPUT_FLAGS = (
    "--suite-input",
    "iut",
    "http://host.docker.internal:5000",
    "--suite-input",
    "noofcollections",
    "-1",
)


def test_execute_test_suite_as_invoked_by_action(run_cli, recorded_execution):
    # mirrors the invocation in action.yml when the teamengine_url input is set
    result = run_cli(
        [
            "--network-timeout=120",
            *_execute("--output-format=raw", *_ACTION_SUITE_INPUT_FLAGS),
        ]
    )
    assert result.exit_code == 0
    call = recorded_execution[0]
    assert call["teamengine_base_url"] == _TEAMENGINE_URL
    assert call["test_suite_identifier"] == _SUITE
    assert call["output_format"] == models.OutputFormat.RAW
    assert call["test_suite_inputs"] == {
        "iut": ["http://host.docker.internal:5000"],
        "noofcollections": ["-1"],
    }
    assert call["context"].network_timeout_seconds == 120


def test_execute_managed_as_invoked_by_action(
    run_cli, recorded_execution, recorded_container
):
    # mirrors the invocation in action.yml when the teamengine_url input is not set
    result = run_cli(
        [
            "--network-timeout=120",
            *_execute_managed(
                "--teamengine-image",
                "beta",
                "--container-network",
                "some-network",
                "--container-pull-policy",
                "always",
                "--output-format=raw",
                *_ACTION_SUITE_INPUT_FLAGS,
            ),
        ]
    )
    assert result.exit_code == 0
    container_call = recorded_container[0]
    assert container_call["image"] == main._KNOWN_TEAMENGINE_IMAGES["beta"]
    assert container_call["network"] == "some-network"
    assert container_call["pull_policy"] == teamengine_container.PullPolicy.ALWAYS
    assert container_call["exited"] is True
    call = recorded_execution[0]
    assert call["teamengine_base_url"] == _MANAGED_TEAMENGINE_URL
    assert call["test_suite_identifier"] == _SUITE
    assert call["output_format"] == models.OutputFormat.RAW
    assert call["test_suite_inputs"] == {
        "iut": ["http://host.docker.internal:5000"],
        "noofcollections": ["-1"],
    }
    assert call["context"].network_timeout_seconds == 120


def test_parse_result_from_file(run_cli):
    result = run_cli(["parse-result", str(_FAILED_RESULT_PATH)])
    assert result.exit_code == 1
    assert result.stdout.strip() != ""


def test_parse_result_exit_without_error(run_cli):
    result = run_cli(["parse-result", str(_FAILED_RESULT_PATH), "-E"])
    assert result.exit_code == 0


def test_parse_result_json_output(run_cli):
    result = run_cli(
        ["parse-result", str(_FAILED_RESULT_PATH), "--output-format", "json"]
    )
    parsed = json.loads(result.stdout)
    assert parsed["passed"] is False


def test_parse_result_from_stdin(run_cli, monkeypatch):
    monkeypatch.setattr(sys, "stdin", io.StringIO(_FAILED_RESULT_PATH.read_text()))
    result = run_cli(["parse-result", "-", "--output-format", "json"])
    parsed = json.loads(result.stdout)
    assert parsed["passed"] is False


@pytest.mark.parametrize(
    "flags",
    [
        ["--with-failed"],
        ["--with-skipped", "--with-passed"],
        ["--without-summary"],
    ],
)
def test_parse_result_markdown_with_section_flags(run_cli, flags):
    result = run_cli(
        [
            "parse-result",
            str(_FAILED_RESULT_PATH),
            "--output-format",
            "markdown",
            "-E",
            *flags,
        ]
    )
    assert result.exit_code == 0
    assert result.stdout.strip() != ""


def test_app_help_lists_commands(run_cli):
    result = run_cli(["--help"])
    assert result.exit_code == 0
    for command in (
        "parse-result",
        "execute-test-suite",
        "execute-test-suite-managed",
    ):
        assert command in result.stdout
    for option in ("--debug", "--network-timeout"):
        assert option in result.stdout


@pytest.mark.parametrize(
    "command, options",
    [
        (
            "execute-test-suite",
            [
                "--suite-input",
                "--teamengine-username",
                "--teamengine-password",
                "--output-format",
                "--with-summary",
                "--with-failed",
                "--with-skipped",
                "--with-passed",
                "--exit-with-error",
            ],
        ),
        (
            "execute-test-suite-managed",
            [
                "--teamengine-image",
                "--teamengine-path",
                "--container-engine",
                "--container-network",
                "--container-pull-policy",
                "--suite-input",
                "--teamengine-username",
                "--output-format",
                "--with-summary",
                "--exit-with-error",
            ],
        ),
        (
            "parse-result",
            [
                "--output-format",
                "--with-summary",
                "--exit-with-error",
            ],
        ),
    ],
)
def test_command_help_lists_options(run_cli, command, options):
    result = run_cli([command, "--help"])
    assert result.exit_code == 0
    for option in options:
        assert option in result.stdout


def test_execute_managed_defaults(run_cli, recorded_execution, recorded_container):
    result = run_cli(_execute_managed("--suite-input", "iut", "http://host:5000"))
    assert result.exit_code == 1
    assert len(recorded_container) == 1
    container_call = recorded_container[0]
    assert container_call["image"] == teamengine_container.TeamengineImageContext(
        uri="ogccite/teamengine-beta:1.0-SNAPSHOT", path="/te2"
    )
    assert container_call["engine"] == teamengine_container.ContainerEngine.DOCKER
    assert container_call["network"] is None
    assert container_call["pull_policy"] == teamengine_container.PullPolicy.MISSING
    assert container_call["exited"] is True
    execution_call = recorded_execution[0]
    assert execution_call["teamengine_base_url"] == _MANAGED_TEAMENGINE_URL
    assert execution_call["test_suite_identifier"] == _SUITE
    assert execution_call["test_suite_inputs"] == {"iut": ["http://host:5000"]}
    assert _secret(execution_call["teamengine_username"]) == "ogctest"


def test_execute_managed_container_options(
    run_cli, recorded_execution, recorded_container
):
    run_cli(
        _execute_managed(
            "--teamengine-image",
            "production",
            "--container-engine",
            "podman",
            "--container-network",
            "my-network",
            "--container-pull-policy",
            "always",
        )
    )
    container_call = recorded_container[0]
    assert container_call["image"] == teamengine_container.TeamengineImageContext(
        uri="ogccite/teamengine-production:1.0-SNAPSHOT", path="/teamengine"
    )
    assert container_call["engine"] == teamengine_container.ContainerEngine.PODMAN
    assert container_call["network"] == "my-network"
    assert container_call["pull_policy"] == teamengine_container.PullPolicy.ALWAYS


def test_execute_managed_custom_image(run_cli, recorded_execution, recorded_container):
    run_cli(
        _execute_managed(
            "--teamengine-image",
            "registry.example.com/te:2",
            "--teamengine-path",
            "teamengine",
        )
    )
    assert recorded_container[0][
        "image"
    ] == teamengine_container.TeamengineImageContext(
        uri="registry.example.com/te:2", path="/teamengine"
    )


def test_execute_managed_custom_image_requires_path(
    run_cli, recorded_execution, recorded_container, caplog
):
    result = run_cli(
        _execute_managed("--teamengine-image", "registry.example.com/te:2")
    )
    assert result.exit_code == 1
    assert "--teamengine-path" in caplog.text
    assert recorded_container == []
    assert recorded_execution == []


@pytest.mark.parametrize("image", ["beta", "production"])
def test_execute_managed_known_image_rejects_path(
    run_cli, recorded_execution, recorded_container, caplog, image
):
    result = run_cli(
        _execute_managed("--teamengine-image", image, "--teamengine-path", "/other")
    )
    assert result.exit_code == 1
    assert "--teamengine-path" in caplog.text
    assert recorded_container == []
    assert recorded_execution == []


def test_execute_managed_result_options(
    run_cli, recorded_execution, recorded_container
):
    result = run_cli(
        _execute_managed("--output-format", "markdown", "--with-failed", "-E")
    )
    assert result.exit_code == 0
    call = recorded_execution[0]
    assert call["output_format"] == models.OutputFormat.MARKDOWN
    assert call["serialization_details"].include_failed_detail is True


def test_execute_managed_rejects_teamengine_url(
    run_cli, recorded_execution, recorded_container
):
    result = run_cli(["execute-test-suite-managed", _TEAMENGINE_URL, _SUITE])
    assert result.exit_code != 0
    assert recorded_container == []


def test_execute_managed_container_error(
    run_cli, recorded_execution, monkeypatch, caplog
):
    @contextlib.contextmanager
    def failing_managed_teamengine(image, **kwargs):
        raise exceptions.OgcCiteRunnerException(
            "Could not find the 'docker' executable"
        )
        yield

    monkeypatch.setattr(
        main.teamengine_container, "managed_teamengine", failing_managed_teamengine
    )
    result = run_cli(_execute_managed())
    assert result.exit_code == 1
    assert "Could not find the 'docker' executable" in caplog.text
    assert recorded_execution == []


def test_execute_test_suite_timeout_shows_hint(run_cli, monkeypatch, caplog):
    def timing_out_execute_test_suite(*args, **kwargs):
        raise exceptions.TeamengineTimeoutError(
            f"Timed out waiting for teamengine to finish executing test suite {_SUITE!r}"
        )

    monkeypatch.setattr(
        main.teamengine_runner, "wait_for_teamengine_to_be_ready", lambda *a: True
    )
    monkeypatch.setattr(
        main.teamengine_runner, "execute_test_suite", timing_out_execute_test_suite
    )
    result = run_cli(["--network-timeout=30", *_execute()])
    assert result.exit_code == 1
    assert "Timed out waiting for teamengine" in caplog.text
    assert "network timeout was 30s" in caplog.text
    assert "--network-timeout" in caplog.text
    assert "network_timeout_seconds" in caplog.text


def _secret(value: pydantic.SecretStr | str) -> str:
    return value.get_secret_value() if isinstance(value, pydantic.SecretStr) else value
