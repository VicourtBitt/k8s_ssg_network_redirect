import requests

from failover.probe import classify_status, probe


class FakeResponse:
    def __init__(self, status_code):
        self.status_code = status_code
        self.reason = "reason"


class FakeSession:
    def __init__(self, status=None, error=None):
        self._status = status
        self._error = error

    def get(self, url, timeout, allow_redirects):
        if self._error:
            raise self._error
        return FakeResponse(self._status)


def test_classify_status():
    assert classify_status(200) and classify_status(404)
    assert not classify_status(500) and not classify_status(503)


def test_probe_reports_500_as_unhealthy():
    result = probe("http://cms", 1, session=FakeSession(status=500))
    assert not result.healthy and result.status == 500


def test_probe_reports_connection_errors_as_unhealthy():
    result = probe("http://cms", 1, session=FakeSession(error=requests.ConnectionError()))
    assert not result.healthy and result.status is None
    assert result.detail == "ConnectionError"
