import pytest
import requests

from planner.services import http
from planner.services.errors import UpstreamUnavailable


class Response:
    def __init__(self, status, body=None):
        self.status_code, self.body = status, body

    def json(self):
        if self.body is None:
            raise ValueError
        return self.body


def serve(monkeypatch, *outcomes):
    calls, queue = [], list(outcomes)

    def get(*args, **kwargs):
        calls.append(kwargs)
        outcome = queue.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(http.session, "get", get)
    return calls


def test_retries_once_then_succeeds(monkeypatch):
    calls = serve(monkeypatch, requests.Timeout(), Response(200, {"ok": 1}))
    assert http.get_json("https://example.test", {}) == {"ok": 1}
    assert len(calls) == 2 and calls[0]["timeout"] > 0


@pytest.mark.parametrize(
    "outcomes",
    [[Response(502), Response(502)], [Response(429)], [Response(200, None)]],
)
def test_gives_up_with_a_domain_error(monkeypatch, outcomes):
    serve(monkeypatch, *outcomes)
    with pytest.raises(UpstreamUnavailable):
        http.get_json("https://example.test", {})
