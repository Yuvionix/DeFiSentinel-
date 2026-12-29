import importlib.util
from pathlib import Path
import sys

import pytest

SPEC = importlib.util.spec_from_file_location("policy_gate", Path(__file__).resolve().parents[2] / "scripts/policy_gate.py")
gate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(gate)


@pytest.mark.parametrize("decision, flags, expected", [
    ("PASS", [], 0), ("WARN", [], 1), ("WARN", ["--allow-warn"], 0),
    ("WARN", ["--allow-warn", "--fail-on-warn"], 1),
    ("BLOCK", [], 2), ("PENDING", [], 3), ("unknown", [], 3),
])
def test_gate_fails_closed(monkeypatch, decision, flags, expected):
    monkeypatch.setattr(sys, "argv", ["gate", "--api-url", "http://localhost", "--token", "test",
                                    "--scan-id", "e1a6cd81-4201-4b09-af98-a9004dcecc40", *flags])
    monkeypatch.setattr(gate, "_get", lambda url, _: {"decision": decision}
                        if url.endswith("/policy") else {"status": "COMPLETED"})
    assert gate.main() == expected


@pytest.mark.parametrize("url", ["file:///etc/passwd", "http://example.com/api",
                                 "https://user:password@example.com/api", "https://example.com/#fragment"])
def test_gate_rejects_unsafe_urls(url):
    with pytest.raises(ValueError):
        gate._get(url, "test")


def test_gate_cannot_follow_redirect_or_disclose_token(monkeypatch):
    events = []

    class Response:
        status = 302

    class FakeConnection:
        def __init__(self, host, port, timeout, context):
            assert context.check_hostname
            assert context.verify_mode == gate.ssl.CERT_REQUIRED
            events.append(("connect", host))
        def request(self, method, target, headers):
            events.append((method, target, headers))
        def getresponse(self):
            return Response()
        def close(self):
            events.append(("close",))

    monkeypatch.setattr(gate.http.client, "HTTPSConnection", FakeConnection)
    with pytest.raises(ValueError, match="HTTP 302"):
        gate._get("https://example.com/api/v1/scans", "test-token")
    assert events == [("connect", "example.com"),
                      ("GET", "/api/v1/scans", {"Authorization": "Bearer test-token"}),
                      ("close",)]
