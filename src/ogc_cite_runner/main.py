"""CLI Utilities for running CITE tests and parsing their results."""

from builtins import print as stdlib_print
import collections.abc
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
    teamengine_runner,
)

logger = logging.getLogger(__name__)
app = cyclopts.App(name="ogc-cite-runner")


_DEFAULT_OUTPUT_FORMAT = models.OutputFormat.CONSOLE
_DEFAULT_EXIT_WITH_ERROR = True
_DEFAULT_INCLUDE_SUMMARY = True
_DEFAULT_INCLUDE_FAILED = False
_DEFAULT_INCLUDE_SKIPPED = False
_DEFAULT_INCLUDE_PASSED = False
_DEFAULT_TEAMENGINE_USERNAME = pydantic.SecretStr("ogctest")
_DEFAULT_TEAMENGINE_PASSWORD = pydantic.SecretStr("ogctest")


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
_output_format_option = typing.Annotated[
    models.OutputFormat,
    cyclopts.Parameter(help="Output format for the suite execution result report"),
]
_exit_with_error_option = typing.Annotated[
    bool,
    cyclopts.Parameter(
        name=["--exit-with-error", "-e"],
        negative=["--exit-without-error", "-E"],
        help="Exit with an error code of 1 if the test suite has failed.",
    ),
]

_include_summary_option = typing.Annotated[
    bool,
    cyclopts.Parameter(
        name=["--with-summary", "-s"],
        negative=["--without-summary", "-S"],
        help=(
            "Include report section with test execution summary. Note that this does "
            "not apply to the RAW and JSON output formats, as these always "
            "include the full test execution report."
        ),
    ),
]

_include_failed_option = typing.Annotated[
    bool,
    cyclopts.Parameter(
        name=["--with-failed", "-f"],
        negative=["--without-failed", "-F"],
        help=(
            "Include report section detailing failed tests. Note that this does not "
            "apply to the RAW and JSON output formats, as these always include the "
            "full test execution report."
        ),
    ),
]

_include_skipped_option = typing.Annotated[
    bool,
    cyclopts.Parameter(
        name=["--with-skipped", "-k"],
        negative=["--without-skipped", "-K"],
        help=(
            "Include report section detailing skipped tests. Note that this does not "
            "apply to the RAW and JSON output formats, as these always include the "
            "full test execution report."
        ),
    ),
]

_include_passed_option = typing.Annotated[
    bool,
    cyclopts.Parameter(
        name=["--with-passed", "-p"],
        negative=["--without-passed", "-P"],
        help=(
            "Include report section detailing passed tests. Note that this does not "
            "apply to the RAW and JSON output formats, as these always include the "
            "full test execution report."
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
    output_format: _output_format_option = _DEFAULT_OUTPUT_FORMAT,
    include_summary: _include_summary_option = _DEFAULT_INCLUDE_SUMMARY,
    include_failed: _include_failed_option = _DEFAULT_INCLUDE_FAILED,
    include_skipped: _include_skipped_option = _DEFAULT_INCLUDE_SKIPPED,
    include_passed: _include_passed_option = _DEFAULT_INCLUDE_PASSED,
    exit_with_error: _exit_with_error_option = _DEFAULT_EXIT_WITH_ERROR,
) -> int:
    """Parse a test suite execution result."""
    context.status_console.print("Parsing test suite execution results...")
    if str(test_suite_result) == "-":
        raw_result = sys.stdin.read()
    else:
        raw_result = test_suite_result.read_text()
    parsed = teamengine_runner.parse_test_suite_result(raw_result, context.settings)
    context.status_console.print(f"Serializing parsed results to {output_format}...")
    serialized = teamengine_runner.serialize_suite_result(
        parsed,
        output_format,
        serialization_details=models.SerializationDetails(
            include_summary=include_summary,
            include_failed_detail=include_failed,
            include_skipped_detail=include_skipped,
            include_passed_detail=include_passed,
        ),
        context=context,
    )
    if output_format.print_pretty():
        context.result_console.print(serialized)
    else:
        stdlib_print(serialized)
    return _get_exit_code(parsed, exit_with_error)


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
    output_format: _output_format_option = _DEFAULT_OUTPUT_FORMAT,
    include_summary: _include_summary_option = _DEFAULT_INCLUDE_SUMMARY,
    include_failed: _include_failed_option = _DEFAULT_INCLUDE_FAILED,
    include_skipped: _include_skipped_option = _DEFAULT_INCLUDE_SKIPPED,
    include_passed: _include_passed_option = _DEFAULT_INCLUDE_PASSED,
    exit_with_error: _exit_with_error_option = _DEFAULT_EXIT_WITH_ERROR,
) -> int:
    """Execute a CITE test suite via github actions.

    This command presents a simpler interface to run the
    `execute-test-suite` command, making it easier to run as a github action.
    """
    suite_inputs = {}
    for raw_suite_input in suite_input:
        param_name, param_value = raw_suite_input.partition("=")[::2]
        param_values = suite_inputs.setdefault(param_name, [])
        param_values.append(param_value)
    parsed, serialized = _execute_test_suite(
        context,
        teamengine_base_url=teamengine_base_url,
        test_suite_identifier=test_suite_identifier,
        teamengine_username=teamengine_username,
        teamengine_password=teamengine_password,
        test_suite_inputs=suite_inputs,
        output_format=output_format,
        serialization_details=models.SerializationDetails(
            include_summary=include_summary,
            include_failed_detail=include_failed,
            include_skipped_detail=include_skipped,
            include_passed_detail=include_passed,
        ),
    )
    if output_format.print_pretty():
        context.result_console.print(serialized)
    else:
        stdlib_print(serialized)
    return (
        0
        if output_format == models.OutputFormat.RAW
        else _get_exit_code(parsed, exit_with_error)
    )


@app.command
def execute_test_suite(
    teamengine_base_url: _teamengine_base_url_argument,
    test_suite_identifier: _test_suite_identifier_argument,
    /,
    *,
    context: _context_parameter,
    teamengine_username: _teamengine_username_option = _DEFAULT_TEAMENGINE_USERNAME,
    teamengine_password: _teamengine_password_option = _DEFAULT_TEAMENGINE_PASSWORD,
    suite_input: typing.Annotated[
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
    ] = (),
    output_format: _output_format_option = _DEFAULT_OUTPUT_FORMAT,
    include_summary: _include_summary_option = _DEFAULT_INCLUDE_SUMMARY,
    include_failed: _include_failed_option = _DEFAULT_INCLUDE_FAILED,
    include_skipped: _include_skipped_option = _DEFAULT_INCLUDE_SKIPPED,
    include_passed: _include_passed_option = _DEFAULT_INCLUDE_PASSED,
    exit_with_error: _exit_with_error_option = _DEFAULT_EXIT_WITH_ERROR,
) -> int:
    """Execute a CITE test suite."""
    suite_inputs = {}
    for param_name, param_value in suite_input:
        param_values = suite_inputs.setdefault(param_name, [])
        param_values.append(param_value)
    parsed, serialized = _execute_test_suite(
        context,
        teamengine_base_url=teamengine_base_url,
        test_suite_identifier=test_suite_identifier,
        teamengine_username=teamengine_username,
        teamengine_password=teamengine_password,
        test_suite_inputs=suite_inputs,
        output_format=output_format,
        serialization_details=models.SerializationDetails(
            include_summary=include_summary,
            include_failed_detail=include_failed,
            include_skipped_detail=include_skipped,
            include_passed_detail=include_passed,
        ),
    )
    if output_format == models.OutputFormat.RAW:
        logger.debug("Outputting raw response, as returned by teamengine...")
    if output_format.print_pretty():
        context.result_console.print(serialized)
    else:
        stdlib_print(serialized)
    return (
        0
        if output_format == models.OutputFormat.RAW
        else _get_exit_code(parsed, exit_with_error)
    )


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
        except exceptions.OgcCiteRunnerException:
            logger.exception("Unable to collect test suite execution results")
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
