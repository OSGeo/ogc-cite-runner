import httpx2
import pytest

from ogc_cite_runner import (
    exceptions,
    teamengine_runner,
)

_TEAMENGINE_URL = "http://localhost:9080/teamengine"
_SUITE = "ogcapi-features-1.0"


def _client(handler) -> httpx2.Client:
    return httpx2.Client(transport=httpx2.MockTransport(handler))


def test_execute_test_suite_returns_response_text():
    client = _client(lambda request: httpx2.Response(200, text="<result/>"))
    result = teamengine_runner.execute_test_suite(client, _TEAMENGINE_URL, _SUITE)
    assert result == "<result/>"


def test_execute_test_suite_timeout_raises_runner_exception():
    def handler(request):
        raise httpx2.ReadTimeout("timed out", request=request)

    with pytest.raises(exceptions.TeamengineTimeoutError):
        teamengine_runner.execute_test_suite(_client(handler), _TEAMENGINE_URL, _SUITE)


def test_execute_test_suite_connection_error_raises_runner_exception():
    def handler(request):
        raise httpx2.ConnectError("connection refused", request=request)

    with pytest.raises(exceptions.OgcCiteRunnerException, match="connection refused"):
        teamengine_runner.execute_test_suite(_client(handler), _TEAMENGINE_URL, _SUITE)


def test_execute_test_suite_http_error_status_raises_runner_exception():
    client = _client(lambda request: httpx2.Response(500))
    with pytest.raises(exceptions.OgcCiteRunnerException, match="500"):
        teamengine_runner.execute_test_suite(client, _TEAMENGINE_URL, _SUITE)
