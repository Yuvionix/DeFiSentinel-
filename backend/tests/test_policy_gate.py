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
                                    "--scan-id", "sample", *flags])
    monkeypatch.setattr(gate, "_get", lambda url, _: {"decision": decision}
                        if url.endswith("/policy") else {"status": "COMPLETED"})
    assert gate.main() == expected
