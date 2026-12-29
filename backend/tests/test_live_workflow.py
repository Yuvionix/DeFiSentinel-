"""Integration regression: real ZIP upload -> real static pipeline -> evidence/report."""
from pathlib import Path

import pytest

from app.core.config import get_settings
from app.workers import tasks
from tests.conftest import register
from tests.test_api import make_zip

BASE = Path(__file__).resolve().parents[2]


@pytest.fixture
def local_worker(client, monkeypatch, tmp_path):
    settings = get_settings()
    monkeypatch.setattr(settings, "artifact_dir", str(tmp_path / "artifacts"))
    monkeypatch.setattr(settings, "workspace_dir", str(tmp_path / "workspaces"))
    monkeypatch.setattr(settings, "sandbox_enabled", False)
    monkeypatch.setattr(tasks, "SessionLocal", client.session_factory)
    return client


def submit(client, files, email="owner@example.com"):
    headers = register(client, email)
    project = client.post("/api/v1/projects", json={"name": "Audit target"}, headers=headers).json()
    response = client.post(f"/api/v1/projects/{project['id']}/scans", headers=headers,
                           files={"file": ("target.zip", make_zip(files), "application/zip")})
    assert response.status_code == 202, response.text
    return headers, response.json()["id"]


def test_vulnerable_vault_real_workflow(local_worker):
    client = local_worker
    source = (BASE / "examples/vulnerable-vault/src/Vault.sol").read_bytes()
    headers, sid = submit(client, {"src/Vault.sol": source,
                                  "foundry.toml": b"[profile.default]\nsrc = 'src'\n"})
    assert tasks.run_scan.run(sid) == "COMPLETED"
    r = client.get(f"/api/v1/scans/{sid}/report", headers=headers)
    assert r.status_code == 200
    report = r.json()
    assert report["scan"]["status"] == "COMPLETED"
    assert "artifact_path" not in report["scan"]
    assert report["summary"]["total"] == len(report["findings"]) > 0
    assert report["summary"]["risk"]["overall_risk_score"] > 0
    assert report["security_gaps"]
    assert report["priority"]
    assert report["investigations"]
    assert report["policy"]["decision"] in ("WARN", "BLOCK")
    assert report["summary"]["verification"]["detail"] == "sandbox disabled"
    assert report["summary"]["by_evidence"]["verified"] == 0
    assert any(f["rule_id"] == "sol.reentrancy-eth" for f in report["findings"])
    assert tasks.run_scan.run(sid) == "COMPLETED"  # duplicate task must not corrupt result
    assert client.get(f"/api/v1/scans/{sid}/sarif", headers=headers).json()["version"] == "2.1.0"
    other = register(client, "other@example.com")
    assert client.get(f"/api/v1/scans/{sid}/report", headers=other).status_code == 404


def test_clean_example_cannot_pass_on_incomplete_coverage(local_worker):
    client = local_worker
    safe = b"pragma solidity 0.8.20; contract Sample { function x() external pure returns(uint) { return 1; } }"
    headers, sid = submit(client, {"src/Sample.sol": safe})
    assert tasks.run_scan.run(sid) == "COMPLETED"
    report = client.get(f"/api/v1/scans/{sid}/report", headers=headers).json()
    assert report["summary"]["total"] == 0
    assert report["policy"]["decision"] == "WARN"
    assert any("Incomplete analyzer coverage" in r for r in report["policy"]["reasons"])


@pytest.mark.parametrize("rules", [{"block_on": None}, {"block_on": {"finding_severity_at_least": "typo"}},
                                   {"warn_on": {"security_gaps_at_least": -1}}, {"unknown_rule": True}])
def test_invalid_policy_is_rejected(client, rules):
    headers = register(client, "policy@example.com")
    assert client.put("/api/v1/policy", headers=headers, json=rules).status_code == 422
    assert client.get("/api/v1/policy", headers=headers).json()["is_default"]


def test_enqueue_failure_visible_as_failed(local_worker, monkeypatch):
    client = local_worker
    monkeypatch.setattr(get_settings(), "enqueue_scans", True)
    def unavailable(_):
        raise RuntimeError("broker refused")
    monkeypatch.setattr(tasks.run_scan, "delay", unavailable)
    headers, sid = submit(client, {"README.md": b"example"})
    scan = client.get(f"/api/v1/scans/{sid}", headers=headers).json()
    assert scan["status"] == "FAILED"
    assert "enqueue" in scan["error"]
    assert client.get(f"/api/v1/scans/{sid}/policy", headers=headers).json()["decision"] == "PENDING"
