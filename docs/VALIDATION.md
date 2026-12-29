# Validation of the live-dashboard update

## Reproduced checks

| Check | Result |
|---|---|
| Backend pytest | 132 passed; 2 warnings (TestClient deprecation and expected duplicate ZIP test) |
| Backend Ruff (repository-configured E4/E7/E9/F rules) | Passed |
| Next.js production build and TypeScript | Passed |
| npm audit --omit=dev | 0 reported vulnerabilities for the locked frontend dependency tree |
| Local demo API | Passed real HTTP registration, project creation, ZIP upload, completed report, SARIF export |
| Local frontend production server | Returned sign-in page over HTTP |

### Measured sample scan

Input: the included `examples/vulnerable-vault/` archive. The local demo used SQLite, an inline Celery task, the built-in static detectors, and an offline-template investigation provider. External scanners and dynamic verification were disabled.

| Output | Observed |
|---|---:|
| Final scan status | COMPLETED |
| Findings | 7 |
| Breakdown | 5 high, 1 medium, 1 low |
| Verified findings | 0 |
| Potential correlated attack paths | 6 |
| Security gaps | 1 |
| Heuristic risk score | 43 / 100 |
| Policy | WARN |
| SARIF results | 7 |
| Local elapsed upload + report retrieval | approximately 0.26 seconds (single run) |

The policy warns on high-severity findings and incomplete analyzer coverage (dynamic verification, Gitleaks and Slither). The synthetic clean Solidity fixture in the integration tests produced no findings but still warned due to incomplete scanning.

These are measured outcomes for small repository fixtures, not generalized detection accuracy, false-positive rate, exploitability, throughput or production benchmarks.

## Regression coverage added

- Real scan of the provided Solidity fixture; risk stage with serialized security gaps.
- Combined report and SARIF checks, including cross-tenant report denial.
- No clean policy PASS from skipped analyzer coverage.
- Strict validation of policy input and version progression.
- Broker enqueue failure becomes a visible failed scan.
- Duplicate queued scan claims cannot both run; completed task redelivery is harmless.
- A passing project-supplied test is not independently verified.
- Duplicate Foundry test names are treated as ambiguous.
- CI gate fails closed on WARN (unless explicitly allowed), BLOCK and unknown decisions.

## Not validated / remaining work

- Docker Compose was not executed in the available environment (Docker was unavailable).
- A browser automation launch could not complete because the local Chromium binary was missing; the production frontend build and HTTP page response were tested, but not a full interactive browser walkthrough.
- External Slither/Gitleaks/Foundry executions, hosted LLM behavior, Python dependency audit, production Alembic migrations, independent sandbox/verification integrity, crash recovery, and production deployment are not validated.
- No independent smart-contract audit, real vulnerability benchmark, or production security guarantee is claimed.

## CI security follow-up (after the live-dashboard update)

Reproduced the failures on enhancement commit `de88af1` and fixed the two
world-writable output directories. The scanner and verification output mounts
remain private; the dedicated Docker runner must use a non-root UID and GID
that match the bind-mount owners. Existing workspace roots must also be private
and runner-owned. The built-in local demo does not require Docker.

| Check | Local result after the fix |
|---|---|
| Ruff | Passed |
| Pytest | 140 passed, 2 warnings |
| Bandit (`bandit -r app`) | 0 unsuppressed findings (previously 12, including 2 high) |
| Semgrep (`semgrep scan --config auto --error`) | 0 blocking findings (previously 12); 516 rules, 112 tracked targets |
| pip-audit (backend CI dependencies) | No known vulnerabilities found; unpublished local backend package cannot be audited through PyPI |

Bandit retains six narrowly scoped reviewed exceptions: two category-label
false positives, the intentional subprocess import and two fixed-argv Docker
calls (no host shell), and the isolated container tmpfs. Semgrep retains two
rule-specific advisory exceptions for HTTPSConnection; both calls explicitly
use certificate and hostname verification with a default SSL context.
No scanner or global security rule was disabled. GitHub Actions references
are pinned to release commit SHAs, and the policy gate rejects unsafe URL
schemes, cleartext non-loopback requests, redirects, and invalid scan IDs.

Docker execution with the new runner identity, actual hosted LLM requests,
and the GitHub-hosted workflow run still require validation. These results
are local checks, not a security audit or production-readiness guarantee.
