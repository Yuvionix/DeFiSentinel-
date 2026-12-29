# API v1

Interactive OpenAPI: `http://localhost:8000/docs`. All paths except `/healthz` use the `/api/v1` prefix.

| Method | Path | Minimum role |
|---|---|---|
| POST | /auth/register, /auth/login | public |
| GET | /auth/me | member |
| POST | /auth/members | admin |
| POST | /projects | developer |
| GET | /projects, /projects/{id} | viewer |
| POST | /projects/{id}/scans (multipart `file`, ZIP) | developer |
| GET | /projects/{id}/scans, /scans/{id} | viewer |
| GET | /scans/{id}/findings?severity=&category= | viewer |
| GET | /scans/{id}/summary, /scans/{id}/profile | viewer |
| GET | /scans/{id}/priority, /scans/{id}/investigations | viewer |
| GET | /scans/{id}/attack-paths, /scans/{id}/evidence-chains, /scans/{id}/security-gaps | viewer |
| GET | /scans/{id}/policy, /scans/{id}/sarif | viewer |
| GET | /scans/{id}/report | viewer |
| GET | /policy | viewer |
| PUT | /policy | admin |
| GET | /healthz (no API prefix) | public |

Use `Authorization: Bearer <token>` for protected endpoints. Multi-organization users can select a membership with `X-Org-Id`; the dashboard currently uses the API's default membership. Tenant-owned objects return 404 when requested by another tenant.

## Combined scan report

`GET /api/v1/scans/{id}/report` returns scan state and SHA-256, summary counts, engine statuses, verification status, normalized findings, profile, analyzer plan, correlated paths, gaps, priority rankings, investigations, and the completed policy decision (null before completion). The response does not include the quarantine path. While active, intermediate evidence may be incomplete; poll until terminal state. The dashboard enables report downloads only after completion.

## Policy rules

PUT replaces the current override with a validated ruleset; unspecified values get defaults. Unknown keys, invalid severity/evidence labels, negative or zero count thresholds, and null nested objects are rejected with HTTP 422. The default policy is v1; new changes start at v2. Existing customized rules retain their recorded version. The gate script fails on WARN unless explicitly passed `--allow-warn`, BLOCK, missing/unrecognized decisions, and scan failures.

Example override:

```json
{"block_on":{"finding_severity_at_least":"high"}}
```

This changes the severity threshold while keeping all other default controls. The final policy also considers incomplete analyzer coverage.
