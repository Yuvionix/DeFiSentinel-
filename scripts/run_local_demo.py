#!/usr/bin/env python3
"""Run a loopback-only demo without Docker, PostgreSQL or Redis.

Uses SQLite and synchronous Celery tasks. Only static built-in detectors run.
For a real deployment use separate workers and a dedicated sandbox runner.
"""
import os
from pathlib import Path
import secrets
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
state = ROOT / ".demo"
state.mkdir(mode=0o700, exist_ok=True)
# Explicitly isolate demo data from any configured production systems.
os.environ.update({
    "APP_ENV": "dev",
    "JWT_SECRET": secrets.token_urlsafe(48),
    "DATABASE_URL": f"sqlite:///{state / 'sentinel.db'}",
    "ARTIFACT_DIR": str(state / "artifacts"),
    "WORKSPACE_DIR": str(state / "workspaces"),
    "CORS_ALLOWED_ORIGINS": "http://localhost:3000,http://127.0.0.1:3000",
    "REDIS_URL": "memory://",
    "ENQUEUE_SCANS": "true",
    "SANDBOX_ENABLED": "false",
})

from app.workers.celery_app import celery
import uvicorn

# Demo only: executes the scan inline, no broker or result service needed.
celery.conf.update(task_always_eager=True, task_store_eager_result=False, result_backend="cache+memory://")
if __name__ == "__main__":
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000)
