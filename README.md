# DeFiSentinel

**Evidence-driven security assessment for smart contracts and DeFi projects.**

DeFiSentinel helps developers find and prioritize potential security problems before deploying a protocol. It ingests a ZIP archive, validates and extracts it, profiles relevant technologies, runs security checks, correlates evidence, assigns a heuristic risk score, and evaluates a release policy. The dashboard now uses authenticated, real API data rather than illustrative metrics.

> Development and educational tool, not a certified smart-contract audit or a production security guarantee. Review evidence, engine coverage, and limitations before making a release decision.

## What you can do

- Register a workspace and sign in with an expiring bearer token.
- Create a project, submit a ZIP, and monitor its scan lifecycle.
- Review findings by severity, evidence, location, confidence, and remediation.
- Inspect security gaps, analyzer coverage, correlated attack paths and policy reasons.
- Review ML priority and evidence-grounded investigations for selected findings.
- Export a completed report as JSON or SARIF for further review or CI integrations.

## Quick demo — no Docker required (macOS/Linux)

Requirements: Python 3.11+ and Node.js 22+, plus npm.

Terminal 1, from the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e "./backend[dev]"
python scripts/run_local_demo.py
```

Terminal 2:

```bash
cd frontend
npm ci
npm run dev -- --hostname 127.0.0.1
```

Open **http://127.0.0.1:3000**. Register a new account, create a project, then upload a ZIP containing the example project. To make the ZIP from the root:

```bash
(cd examples/vulnerable-vault && zip -r ../../vulnerable-vault.zip .)
```

The local demo binds only to loopback, keeps SQLite and artifacts under ignored `.demo/`, generates a new session-signing secret at startup and uses synchronous scan tasks. It deliberately disables external engines and dynamic verification; the UI shows the resulting coverage gaps. For another demo, sign in to the existing account or create a new one. Never expose this demo server to a public network.

## Docker Compose development stack

```bash
cp .env.example .env
# Set JWT_SECRET to a long, randomly generated value (e.g. openssl rand -hex 32).
docker compose up -d --build
docker compose ps
```

- Dashboard: http://localhost:3000
- API docs: http://localhost:8000/docs
- Process liveness: http://localhost:8000/healthz

The default stack uses PostgreSQL, Redis, FastAPI, a Celery worker and a production-built Next.js frontend. The API and worker share the artifact volume. Ports are bound to loopback for local development. External scanners and Foundry are **disabled by default**. Do not mount a Docker socket into the application worker. A dedicated credential-free runner and a validated isolation boundary are required before running untrusted project code.

## Architecture

```
Next.js dashboard
    │ Authenticated REST API
    ▼
FastAPI / tenant-scoped RBAC ─── PostgreSQL (SQLite for local demo)
    │ ZIP validation / quarantine
    ▼
Celery worker ───────────────── Redis (inline tasks for local demo)
    │
    ├─ Profile & analyzer plan
    ├─ Static security detectors → normalized findings
    ├─ Optional isolated verification
    ├─ Evidence correlation & security gaps
    ├─ Heuristic risk + ML priority + investigation
    └─ Versioned policy → report / SARIF / CI gate
```

### Interpretation of evidence

- **Suspected / detected:** static findings, not demonstrated exploitability.
- **Observed:** corroborating evidence, not proof of an end-to-end exploit.
- **Verified:** generated verification test reports successful reproduction; the current runner/harness is not independently audited. A project-supplied annotated test alone is never promoted to verified.
- **ML priority:** ranking signal trained on a small synthetic dataset, not a calibrated probability of exploitation.
- **Investigation:** the default offline-template provider assembles structured evidence deterministically. A hosted LLM adapter exists but is not required or validated in the demo.
- **PASS / WARN / BLOCK:** configured policy outcomes, not a guarantee of safety. Missing/skipped/failed analyzer coverage prevents a clean PASS. The CI gate fails on WARN by default; use `--allow-warn` only for a deliberate, reviewed exception.

## Verification

```bash
cd backend
pip install -e ".[dev]"
ruff check .
pytest -q
cd ../frontend
npm ci
npm run build
npm audit --omit=dev
```

The integration tests upload the included Solidity fixture, execute the actual built-in analysis pipeline, and retrieve the resulting report and SARIF. They also test tenant isolation, incomplete coverage, invalid policy input, broker failure, and release gate decisions. See [validation notes](docs/VALIDATION.md) for the measured sample outcome and remaining gaps.

## Repository layout

- `frontend/app/` — live security dashboard and API client
- `backend/app/` — auth, models, scan workflow, analysis, policy and report endpoints
- `backend/tests/` — unit and integration regressions
- `sandbox-images/` — scanner images for a future dedicated runner
- `examples/vulnerable-vault/` — intentionally vulnerable local fixture
- `scripts/` — local demo launcher and CI gate
- `docs/` — API, architecture, threat model and validation notes

## Further improvements before production

1. Integrate and independently test a dedicated isolated scanner runner with genuine Foundry and Slither executions.
2. Create versioned Alembic migrations and deployment secrets, readiness checks, quotas, retention, rate limits and worker crash recovery.
3. Benchmark vulnerability coverage and false positives on a labeled, independently curated Solidity corpus.
4. Evaluate ML on held-out real data, and validate AI-generated recommendations against evidence.
5. Independently audit security boundaries and harden verification against project-controlled dependencies, configs and test-name collisions.

See [API reference](docs/API.md) and [threat model](docs/THREAT_MODEL.md). No license file was present at the time of this update; consult the repository owner before redistribution or production use.
