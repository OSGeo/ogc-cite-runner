"""CLI Utilities for running CITE tests and parsing their results."""

from builtins import print as stdlib_print
import collections.abc
import dataclasses
import logging
import sys
import typing
from pathlib import Path

import cyclopts
import httpx
import pydantic

from . import (
    config,
    exceptions,
    models,
    teamengine_container,
    teamengine_runner,
)

logger = logging.getLogger(__name__)
app = cyclopts.App(name="ogc-cite-runner")


_DEFAULT_TEAMENGINE_USERNAME = pydantic.SecretStr("ogctest")
_DEFAULT_TEAMENGINE_PASSWORD = pydantic.SecretStr("ogctest")
_KNOWN_TEAMENGINE_IMAGES: dict[str, teamengine_container.TeamengineImageContext] = {
    "beta": teamengine_container.TeamengineImageContext(
        uri="ogccite/teamengine-beta:1.0-SNAPSHOT",
        path="/te2",
    ),
    "production": teamengine_container.TeamengineImageContext(
        uri="ogccite/teamengine-production:1.0-SNAPSHOT",
        path="/teamengine",
    ),
}

_managed_teamengine_group = cyclopts.Group(
    "Managed teamengine",
    help="Options for the teamengine container that is started for the test run.",
)


@cyclopts.Parameter(name="*")
@dataclasses.dataclass(frozen=True)
class ResultOptions:
    """Command-line options that control the result report and the exit code.

    Attributes:
        output_format: Format of the result report.
        include_summary: Whether the report includes the execution summary.
        include_failed: Whether the report details failed tests.
        include_skipped: Whether the report details skipped tests.
        include_passed: Whether the report details passed tests.
        exit_with_error: Whether the exit code is 1 when the test suite has
            failed.
    """

    output_format: typing.Annotated[
        models.OutputFormat,
        cyclopts.Parameter(help="Output format for the suite execution result report"),
    ] = models.OutputFormat.CONSOLE
    include_summary: typing.Annotated[
        bool,
        cyclopts.Parameter(
            name=["--with-summary", "-s"],
            negative=["--without-summary", "-S"],
            help=(
                "Include report section with test execution summary. Note that "
                "this does not apply to the RAW and JSON output formats, as "
                "these always include the full test execution report."
            ),
        ),
    ] = True
    include_failed: typing.Annotated[
        bool,
        cyclopts.Parameter(
            name=["--with-failed", "-f"],
            negative=["--without-failed", "-F"],
            help=(
                "Include report section detailing failed tests. Note that this "
                "does not apply to the RAW and JSON output formats, as these "
                "always include the full test execution report."
            ),
        ),
    ] = False
    include_skipped: typing.Annotated[
        bool,
        cyclopts.Parameter(
            name=["--with-skipped", "-k"],
            negative=["--without-skipped", "-K"],
            help=(
                "Include report section detailing skipped tests. Note that this "
                "does not apply to the RAW and JSON output formats, as these "
                "always include the full test execution report."
            ),
        ),
    ] = False
    include_passed: typing.Annotated[
        bool,
        cyclopts.Parameter(
            name=["--with-passed", "-p"],
            negative=["--without-passed", "-P"],
            help=(
                "Include report section detailing passed tests. Note that this "
                "does not apply to the RAW and JSON output formats, as these "
                "always include the full test execution report."
            ),
        ),
    ] = False
    exit_with_error: typing.Annotated[
        bool,
        cyclopts.Parameter(
            name=["--exit-with-error", "-e"],
            negative=["--exit-without-error", "-E"],
            help="Exit with an error code of 1 if the test suite has failed.",
        ),
    ] = True

    def get_result_serialization_details(self) -> models.SerializationDetails:
        """Build the serialization details that correspond to these options."""
        return models.SerializationDetails(
            include_summary=self.include_summary,
            include_failed_detail=self.include_failed,
            include_skipped_detail=self.include_skipped,
            include_passed_detail=self.include_passed,
        )


_context_parameter = typing.Annotated[
    config.OgcCiteRunnerContext,
    # not parsed from the command line - injected by the meta app
    cyclopts.Parameter(parse=False),
]
_test_suite_identifier_argument = typing.Annotated[
    str,
    cyclopts.Parameter(help="Identifier of the test suite. Ex: ogcapi-features-1.0"),
]
_teamengine_base_url_argument = typing.Annotated[
    str,
    cyclopts.Parameter(
        help="Base URL of teamengine service. Ex: http://localhost:8080/teamengine"
    ),
]
_teamengine_username_option = typing.Annotated[
    pydantic.SecretStr,
    cyclopts.Parameter(
        help="Username for authenticating with teamengine",
        env_var="TEAMENGINE_USERNAME",
    ),
]
_teamengine_password_option = typing.Annotated[
    pydantic.SecretStr,
    cyclopts.Parameter(
        help="Password for authenticating with teamengine",
        env_var="TEAMENGINE_PASSWORD",
    ),
]
_suite_input_option = typing.Annotated[
    collections.abc.Sequence[tuple[str, str]],
    cyclopts.Parameter(
        negative="",
        # accept any value, even one starting with a hyphen (negative numbers are accepted regardless)
        allow_leading_hyphen=True,
        show_default=False,
        metavar="NAME VALUE",
        help=(
            "Input name and value separated by a space. Can be specified "
            "multiple times. Ex: --suite-input iut http://host.docker.internal:5000"
        ),
    ),
]
_teamengine_image_option = typing.Annotated[
    str,
    cyclopts.Parameter(
        group=_managed_teamengine_group,
        help=(
            "Container image providing teamengine. Either one of "
            f"{', '.join(repr(name) for name in _KNOWN_TEAMENGINE_IMAGES)} "
            "or a full image reference. A full image reference also requires "
            "--teamengine-path."
        ),
    ),
]
_teamengine_path_option = typing.Annotated[
    str | None,
    cyclopts.Parameter(
        group=_managed_teamengine_group,
        help=(
            "URL path where teamengine is served inside the container. Required "
            "when --teamengine-image is a full image reference, and not "
            "accepted otherwise, as the paths of the "
            f"{', '.join(repr(name) for name in _KNOWN_TEAMENGINE_IMAGES)} "
            "images are already known."
        ),
    ),
]
_container_engine_option = typing.Annotated[
    teamengine_container.ContainerEngine,
    cyclopts.Parameter(
        group=_managed_teamengine_group,
        help="Container engine used to run teamengine",
    ),
]
_container_network_option = typing.Annotated[
    str | None,
    cyclopts.Parameter(
        group=_managed_teamengine_group,
        help=(
            "Network to attach the teamengine container to, which makes other "
            "containers on that network reachable by their name"
        ),
    ),
]
_container_pull_policy_option = typing.Annotated[
    teamengine_container.PullPolicy,
    cyclopts.Parameter(
        group=_managed_teamengine_group,
        help=(
            "When to pull the teamengine image. Use 'always' to get the most "
            "recent version of an image whose tag is reused, such as the "
            "'1.0-SNAPSHOT' tag of the 'beta' and 'production' images."
        ),
    ),
]


@app.meta.default
def _meta(
    *tokens: typing.Annotated[
        str, cyclopts.Parameter(show=False, allow_leading_hyphen=True)
    ],
    debug: typing.Annotated[
        bool, cyclopts.Parameter(help="Enable debug logging")
    ] = False,
    network_timeout: typing.Annotated[
        int, cyclopts.Parameter(help="Timeout, in seconds, for network requests")
    ] = 120,
) -> typing.Any:
    """Run OGC CITE test suites and parse their results."""
    # handle global options and then dispatch to the requested command
    command, bound, ignored = app.parse_args(tokens)
    extra_kwargs = {}
    if "context" in ignored:
        context = config.get_context(
            debug=debug,
            network_timeout_seconds=network_timeout,
        )
        config.configure_logging(rich_console=context.status_console, debug=debug)
        extra_kwargs["context"] = context
    return command(*bound.args, **bound.kwargs, **extra_kwargs)


@app.command(name="parse-result")
def parse_test_result(
    test_suite_result: typing.Annotated[
        Path,
        cyclopts.Parameter(
            allow_leading_hyphen=True,
            help="Suite execution result. Use '-' to read from stdin",
        ),
    ],
    /,
    *,
    context: _context_parameter,
    result_options: ResultOptions = ResultOptions(),
) -> int:
    """Parse a test suite execution result."""
    context.status_console.print("Parsing test suite execution results...")
    if str(test_suite_result) == "-":
        raw_result = sys.stdin.read()
    else:
        raw_result = test_suite_result.read_text()
    parsed = teamengine_runner.parse_test_suite_result(raw_result, context.settings)
    context.status_console.print(
        f"Serializing parsed results to {result_options.output_format}..."
    )
    serialized = teamengine_runner.serialize_suite_result(
        parsed,
        result_options.output_format,
        serialization_details=result_options.get_result_serialization_details(),
        context=context,
    )
    _print_serialized(context, serialized, result_options.output_format)
    return _get_exit_code(parsed, result_options.exit_with_error)


@app.command
def execute_test_suite_from_github_actions(
    teamengine_base_url: _teamengine_base_url_argument,
    test_suite_identifier: _test_suite_identifier_argument,
    suite_input: typing.Annotated[
        list[str],
        cyclopts.Parameter(
            help=(
                "Space-separated list of inputs to be passed to teamengine. Each "
                "input must be formatted as key=value. Ex: "
                "iut=http://host.docker.internal:5000 noofcollections=-1"
            ),
        ),
    ],
    /,
    *,
    context: _context_parameter,
    teamengine_username: _teamengine_username_option = _DEFAULT_TEAMENGINE_USERNAME,
    teamengine_password: _teamengine_password_option = _DEFAULT_TEAMENGINE_PASSWORD,
    result_options: ResultOptions = ResultOptions(),
) -> int:
    """Execute a CITE test suite via github actions.

    This command presents a simpler interface to run the
    `execute-test-suite` command, making it easier to run as a github action.
    """
    parsed, serialized = _execute_test_suite(
        context,
        teamengine_base_url=teamengine_base_url,
        test_suite_identifier=test_suite_identifier,
        teamengine_username=teamengine_username,
        teamengine_password=teamengine_password,
        test_suite_inputs=_group_suite_inputs(
            raw_input.partition("=")[::2] for raw_input in suite_input
        ),
        output_format=result_options.output_format,
        serialization_details=result_options.get_result_serialization_details(),
    )
    return _finish_execution(context, parsed, serialized, result_options)


@app.command
def execute_test_suite(
    teamengine_base_url: _teamengine_base_url_argument,
    test_suite_identifier: _test_suite_identifier_argument,
    /,
    *,
    context: _context_parameter,
    teamengine_username: _teamengine_username_option = _DEFAULT_TEAMENGINE_USERNAME,
    teamengine_password: _teamengine_password_option = _DEFAULT_TEAMENGINE_PASSWORD,
    suite_input: _suite_input_option = (),
    result_options: ResultOptions = ResultOptions(),
) -> int:
    """Execute a CITE test suite on an existing teamengine instance."""
    parsed, serialized = _execute_test_suite(
        context,
        teamengine_base_url=teamengine_base_url,
        test_suite_identifier=test_suite_identifier,
        teamengine_username=teamengine_username,
        teamengine_password=teamengine_password,
        test_suite_inputs=_group_suite_inputs(suite_input),
        output_format=result_options.output_format,
        serialization_details=result_options.get_result_serialization_details(),
    )
    return _finish_execution(context, parsed, serialized, result_options)


@app.command
def execute_test_suite_managed(
    test_suite_identifier: _test_suite_identifier_argument,
    /,
    *,
    context: _context_parameter,
    teamengine_image: _teamengine_image_option = "beta",
    teamengine_path: _teamengine_path_option = None,
    container_engine: _container_engine_option = (
        teamengine_container.ContainerEngine.DOCKER
    ),
    container_network: _container_network_option = None,
    container_pull_policy: _container_pull_policy_option = (
        teamengine_container.PullPolicy.MISSING
    ),
    teamengine_username: _teamengine_username_option = _DEFAULT_TEAMENGINE_USERNAME,
    teamengine_password: _teamengine_password_option = _DEFAULT_TEAMENGINE_PASSWORD,
    suite_input: _suite_input_option = (),
    result_options: ResultOptions = ResultOptions(),
) -> int:
    """Execute a CITE test suite on a teamengine container started for the run.

    The container is started before the test suite is executed and is stopped
    and removed afterward, regardless of the outcome.
    """
    if (image_reference := _KNOWN_TEAMENGINE_IMAGES.get(teamengine_image)) is not None:
        if teamengine_path is not None:
            logger.critical(
                f"The --teamengine-path option cannot be used with the "
                f"{teamengine_image!r} image, whose path is {image_reference.path!r}."
            )
            raise SystemExit(1)
    elif teamengine_path is None:
        logger.critical(
            f"The URL path of teamengine inside image {teamengine_image!r} "
            f"is unknown. Use the --teamengine-path option."
        )
        raise SystemExit(1)
    else:
        image_reference = teamengine_container.TeamengineImageContext(
            uri=teamengine_image, path="/" + teamengine_path.strip("/")
        )
    try:
        with teamengine_container.managed_teamengine(
            image_reference,
            engine=container_engine,
            network=container_network,
            pull_policy=container_pull_policy,
            status_console=context.status_console,
        ) as teamengine_base_url:
            parsed, serialized = _execute_test_suite(
                context,
                teamengine_base_url=teamengine_base_url,
                test_suite_identifier=test_suite_identifier,
                teamengine_username=teamengine_username,
                teamengine_password=teamengine_password,
                test_suite_inputs=_group_suite_inputs(suite_input),
                output_format=result_options.output_format,
                serialization_details=result_options.get_result_serialization_details(),
            )
    except exceptions.OgcCiteRunnerException as exc:
        logger.critical(exc, exc_info=context.debug)
        raise SystemExit(1)
    return _finish_execution(context, parsed, serialized, result_options)


def _group_suite_inputs(
    suite_inputs: collections.abc.Iterable[tuple[str, str]],
) -> dict[str, list[str]]:
    grouped = {}
    for param_name, param_value in suite_inputs:
        grouped.setdefault(param_name, []).append(param_value)
    return grouped


def _finish_execution(
    context: config.OgcCiteRunnerContext,
    parsed: models.TestSuiteResult | None,
    serialized: str,
    result_options: ResultOptions,
) -> int:
    if result_options.output_format == models.OutputFormat.RAW:
        logger.debug("Outputting raw response, as returned by teamengine...")
    _print_serialized(context, serialized, result_options.output_format)
    return (
        0
        if result_options.output_format == models.OutputFormat.RAW
        else _get_exit_code(parsed, result_options.exit_with_error)
    )


def _print_serialized(
    context: config.OgcCiteRunnerContext,
    serialized: str,
    output_format: models.OutputFormat,
) -> None:
    if output_format.print_pretty():
        context.result_console.print(serialized)
    else:
        stdlib_print(serialized)


def _execute_test_suite(
    context: config.OgcCiteRunnerContext,
    teamengine_base_url: str,
    test_suite_identifier: str,
    teamengine_username: pydantic.SecretStr,
    teamengine_password: pydantic.SecretStr,
    test_suite_inputs: dict[str, list[str]],
    output_format: models.OutputFormat,
    serialization_details: models.SerializationDetails,
) -> tuple[models.TestSuiteResult | None, str]:
    logger.debug(f"{locals()=}")
    client = httpx.Client(timeout=context.network_timeout_seconds)
    base_url = teamengine_base_url.strip("/")
    context.status_console.print("Checking if teamengine is ready...")
    if teamengine_runner.wait_for_teamengine_to_be_ready(client, base_url):
        context.status_console.print(
            f"Asking teamengine to execute test suite {test_suite_identifier!r}..."
        )
        try:
            raw_result = teamengine_runner.execute_test_suite(
                client,
                base_url,
                test_suite_identifier,
                test_suite_arguments=test_suite_inputs,
                teamengine_username=teamengine_username,
                teamengine_password=teamengine_password,
            )
        except exceptions.TeamengineTimeoutError as exc:
            logger.critical(
                f"{exc} (network timeout was {context.network_timeout_seconds}s). "
                f"Test suites that make many requests to the implementation under "
                f"test may take a long time to run - consider increasing the "
                f"network timeout with the '--network-timeout' CLI option or, when "
                f"running as a GitHub action, the 'network_timeout_seconds' input",
                exc_info=context.debug,
            )
            raise SystemExit(1)
        except exceptions.OgcCiteRunnerException as exc:
            logger.critical(
                f"Unable to collect test suite execution results: {exc}",
                exc_info=context.debug,
            )
            raise SystemExit(1)
        else:
            context.status_console.print(
                "Received teamengine execution result in EARL format"
            )
            parsed = None
            if output_format == models.OutputFormat.RAW:
                context.status_console.print(
                    "Outputting raw response, as returned by teamengine..."
                )
                serialized = raw_result
            else:
                context.status_console.print("Parsing test suite execution results...")
                parsed = teamengine_runner.parse_test_suite_result(
                    raw_result, context.settings
                )
                context.status_console.print(
                    f"Serializing parsed results to {output_format}..."
                )
                serialized = teamengine_runner.serialize_suite_result(
                    parsed,
                    output_format,
                    serialization_details,
                    context,
                )
            return parsed, serialized
    else:
        logger.critical("teamengine service is not available")
        raise SystemExit(1)


def _get_exit_code(
    parsed: models.TestSuiteResult, exit_with_error_on_suite_failed_result: bool
) -> int:
    return 0 if parsed.passed else (1 if exit_with_error_on_suite_failed_result else 0)
