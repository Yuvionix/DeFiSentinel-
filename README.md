# DeFiSentinel

**Evidence-driven security assessment for smart contracts and DeFi projects.**

[![GitHub Actions CI](https://github.com/Yuvionix/DeFiSentinel-/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Yuvionix/DeFiSentinel-/actions/workflows/ci.yml)

DeFiSentinel is a full-stack security console that helps developers identify and prioritize potential vulnerabilities **before releasing smart-contract code**. Upload a project archive, inspect source-level findings and analyzer coverage, review correlated risks, and evaluate a versioned release policy in one workspace.

[Quick start](#quick-start) · [Architecture](#architecture) · [Screenshots](#screenshots) · [Validation](#validation) · [Developer guide](#developer-workflow)

![DeFiSentinel security overview showing a completed sample scan, seven findings, score 43 out of 100, and a WARN release decision](docs/screenshots/security-overview.png)

*Actual local demo with the intentionally vulnerable Solidity vault fixture. The score is heuristic; none of the seven findings were dynamically verified in this run.*

> **Project status:** Working development prototype, not an independent smart-contract audit or a production security guarantee. External verification requires a separately validated isolated runner.

## Why DeFiSentinel?

Static analyzers can produce many disconnected warnings. Developers still need to know what was scanned, where an issue occurs, which evidence supports it, and whether a release should proceed. DeFiSentinel combines these steps into a reproducible review process, with explicit reporting of skipped or failed engines instead of treating missing evidence as safety.

## Features

| Capability | Implementation |
| --- | --- |
| Authenticated workspace | Register, sign in, manage projects and access tenant-scoped scan data using expiring JWTs and role checks. |
| Archive assessment | Validate ZIP limits and paths, record SHA-256, profile project technologies and plan relevant analyzers. |
| Evidence-based findings | Built-in static detectors for Solidity and repository security patterns; normalized, deduplicated findings with severity, source location, confidence and evidence level. |
| Analysis coverage | Report completed, skipped and failed checks; optional external engine adapters and Foundry verification support. |
| Risk intelligence | Correlate potential attack paths, identify security gaps, calculate heuristic risk and rank findings using a NumPy-based ML model. |
| AI-assisted investigation | Deterministic offline evidence-template provider by default; optional hosted LLM adapter. |
| Release decisions | Evaluate configurable, versioned PASS / WARN / BLOCK policies and export JSON or SARIF reports. |
| DevSecOps | GitHub Actions builds, tests and security scans this repository; a conditional consumer workflow can gate releases against a configured DeFiSentinel API. |

## Quick start

### 1. Requirements

- Python 3.11 or newer (Python 3.12 is used in CI)
- Node.js 22 or newer and npm
- Git and a terminal on macOS or Linux

Docker is **not required** for this local demo.

```bash
git clone https://github.com/Yuvionix/DeFiSentinel-.git
cd DeFiSentinel-
```

### 2. Start the backend

From the repository root, in terminal 1:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e "./backend[dev]"
python scripts/run_local_demo.py
```

The API runs at [http://127.0.0.1:8000](http://127.0.0.1:8000). Open [interactive API docs](http://127.0.0.1:8000/docs) or use `curl http://127.0.0.1:8000/healthz` to check liveness.

### 3. Start the frontend

From the repository root, in terminal 2:

```bash
cd frontend
npm ci
npm run dev -- --hostname 127.0.0.1
```

Open **[http://127.0.0.1:3000](http://127.0.0.1:3000)**, create a workspace and sign in.

### 4. Run a sample scan

From the repository root in another terminal, create an archive of the included training fixture:

```bash
(cd examples/vulnerable-vault && zip -r ../../vulnerable-vault.zip .)
```

1. Open **Projects** and create a project.
2. Open **Overview**, select the project, choose `vulnerable-vault.zip` and click **Upload & scan**.
3. Wait for the completed scan; review **Findings**, **Policy** and **Reports**.
4. Download JSON or SARIF after completion.

The fixture is intentionally vulnerable. **Do not deploy it.** The demo uses SQLite, inline Celery tasks and built-in static detectors. External scanners and dynamic verification are disabled, so incomplete coverage is reported. Local data stays in ignored `.demo/`; the session signing key is regenerated on restart. Do not expose this demo to a public network or commit the generated ZIP.

## Architecture

```mermaid
flowchart TD
  UI["Next.js dashboard"] -->|"Authenticated REST requests"| API["FastAPI + tenant-scoped access"]
  API --> DB[("PostgreSQL / demo SQLite")]
  API --> ZIP["ZIP validation, quarantine + SHA-256"]
  ZIP --> Q["Redis / demo inline tasks"]
  Q --> W["Celery scan worker"]
  W --> P["Extract + profile + analyzer plan"]
  P --> A["Static detectors + optional external tools"]
  A --> V["Optional isolated verification"]
  V --> I["Correlate evidence + gaps + risk + ML/AI"]
  I --> G["Versioned release policy"]
  G --> R["Findings + report + JSON/SARIF"]
  R --> DB
  DB --> API
```

### Technology stack

| Layer | Technologies |
| --- | --- |
| Frontend | Next.js, React, TypeScript |
| API and persistence | Python, FastAPI, Pydantic, SQLAlchemy, PostgreSQL (SQLite in demo) |
| Background tasks | Celery, Redis |
| Security analysis | Built-in static detectors; optional Slither, Gitleaks and Foundry integration |
| Intelligence | NumPy logistic regression, heuristic risk, evidence correlation, offline investigation provider |
| Engineering | Docker Compose, pytest, Ruff, Bandit, pip-audit, Gitleaks, Semgrep, GitHub Actions |

## Screenshots

Real screenshots from the local demo, showing the actual scan state and results. Account-email sidebars are omitted in the cropped views.

### Findings and severity filtering

![Findings screen displaying the Solidity vault results and an open severity filter](docs/screenshots/findings.png)

Review source-file locations and detected evidence; filter by severity or search by rule, title or file.

### Analyzer coverage and correlated risks

![Severity distribution, skipped external analyzers, six potential correlated paths and a security gap](docs/screenshots/analyzer-coverage.png)

Coverage indicators make it clear which checks ran. Potential attack paths are not independently demonstrated exploit chains. The missing CI/CD gap refers to the uploaded example project, not the DeFiSentinel repository itself.

### Scan reports and exported evidence

![Completed reports screen showing source SHA-256, JSON and SARIF export controls, severity counts and coverage](docs/screenshots/reports.png)

The report ties results to the source archive hash and provides machine-readable exports.

<details>
<summary>More screenshots: sign-in and project creation</summary>

### Sign-in

![DeFiSentinel sign-in page with workspace registration and API status](docs/screenshots/sign-in.png)

### Projects

![Project creation form and project list before the first project is added](docs/screenshots/projects.png)

</details>

## Validation

### Observed results from the sample vault

| Metric | Observed |
| --- | ---: |
| Scan status | COMPLETED |
| Findings | 7 |
| Severity | 5 high, 1 medium, 1 low |
| Dynamically verified findings | 0 |
| Potential correlated attack paths | 6 |
| Security gaps | 1 |
| Heuristic risk score | 43 / 100 |
| Release policy | WARN |

The policy warns because of high-severity findings and incomplete analyzer coverage. These are results for the included fixture, not a vulnerability detection benchmark or a verified real-world exploit assessment.

### Continuous integration

The security-hardening update was locally validated with **140 passing backend tests**, Ruff, Bandit (zero unsuppressed findings), Semgrep (zero blocking findings), and no known vulnerabilities reported for auditable Python dependencies. The subsequent pull request showed all eight active CI jobs successful across push and PR events, with the conditional DeFiSentinel gate skipped.

| CI job | Checks |
| --- | --- |
| Backend | Ruff, pytest, Bandit, pip-audit |
| Frontend | Locked npm install, Next.js production build |
| Secrets | Gitleaks |
| Static analysis | Semgrep |

See [validation notes](docs/VALIDATION.md) for the evidence, limitations and narrow reviewed security-rule exceptions. CI success is distinct from an independent audit. See the [CI workflow](.github/workflows/ci.yml) and the [conditional policy gate](.github/workflows/defisentinel-gate.yml).

## Developer workflow

Run the same principal checks before opening a pull request:

```bash
# Repository root; activate the Python environment first
source .venv/bin/activate
cd backend
pip install -e ".[dev]" bandit pip-audit
ruff check .
pytest -q
bandit -r app -q
pip-audit

cd ../frontend
npm ci
npm run build
npm audit --omit=dev
```

- Start from an up-to-date branch, create a feature branch and keep commits focused.
- Include relevant tests, a short description, reproduction steps and known limitations in the PR.
- Review the required CI checks and any security findings before merging. Do not bypass a failing scanner.
- Keep real credentials, `.env`, `.venv/`, `node_modules/`, local databases and scan artifacts out of Git.
- When adding screenshots, place authentic, non-sensitive demo captures under `docs/screenshots/` and reference them using relative Markdown paths.

### Project structure

```text
DeFiSentinel-/
├── backend/
│   ├── app/                 # API, auth, scan pipeline, findings, intelligence
│   └── tests/               # Unit and integration regressions
├── frontend/app/            # Dashboard and typed API client
├── examples/vulnerable-vault/ # Intentionally vulnerable test fixture
├── sandbox-images/          # Optional scanner runner image templates
├── scripts/                 # Local demo launcher and policy gate
├── docs/                    # API, model, threat model, validation, screenshots
├── .github/workflows/        # CI and conditional consumer gate
└── docker-compose.yml        # Local multi-service development stack
```

<details>
<summary>Alternative setup: Docker Compose development stack</summary>

From the repository root, with Docker and Compose installed:

```bash
test -e .env || cp .env.example .env
# Edit .env and set JWT_SECRET to a long randomly generated value.
docker compose up -d --build
docker compose ps
```

The stack defines PostgreSQL, Redis, FastAPI, a Celery worker and Next.js. API and dashboard ports are bound to loopback. The API and worker share an artifact volume. External engines remain disabled by default. Do not mount the Docker socket in the application worker. This is a development configuration; Docker execution and production deployment have not been independently validated.

</details>

## Current limitations and roadmap

- **Evidence:** Static detection and correlation are not proof of exploitability. A project-supplied passing test is not independently verified; generated Foundry test runs need separately validated isolation.
- **ML and AI:** The priority model uses a small synthetic dataset; its output is not a calibrated exploit probability. The hosted LLM adapter has not been validated in the demo.
- **Release policy:** PASS is not a security guarantee. Skipped or failed coverage prevents a clean PASS, and the conditional CI gate fails on WARN by default.
- **Production:** A dedicated credential-free sandbox runner, real external-engine testing, versioned database migrations, quotas, retention, crash recovery, deployment security and independent audit are still required.
- **Benchmarking:** Evaluate detector coverage, false positives and ML performance against independently curated Solidity datasets.

## Documentation

- [API reference](docs/API.md) — endpoints, roles and request/response behavior
- [Data model](docs/DATA_MODEL.md) — users, organizations, projects, scans and findings
- [Threat model](docs/THREAT_MODEL.md) — trust boundaries and security assumptions
- [Validation](docs/VALIDATION.md) — test results and known gaps
- [Backlog](docs/BACKLOG.md) — implementation roadmap
- [Architecture decision record](docs/adr/0001-foundation-decisions.md) — foundational design choices

## License

No license file is currently included. Contact the repository owner before redistribution or production use.
