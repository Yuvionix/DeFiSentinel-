# Sandbox engine images

Each image wraps ONE scanner, pinned by version, and must work **fully offline** (the sandbox runs
with `--network none`): bake rules and vulnerability databases in at build time.

| Image | Bakes in | Build |
|---|---|---|
| `defisentinel/semgrep` | pinned Semgrep + rules at `/opt/rules` | `make image ENGINE=semgrep VERSION=<x.y.z>` |
| `defisentinel/bandit` | pinned Bandit | `make image ENGINE=bandit VERSION=<x.y.z>` |
| `defisentinel/checkov` | pinned Checkov | `make image ENGINE=checkov VERSION=<x.y.z>` |
| `defisentinel/gitleaks` | official Gitleaks image | `make image ENGINE=gitleaks VERSION=<x.y.z>` |
| `defisentinel/slither` | Slither + pre-installed solc (UNVERIFIED template) | `make image ENGINE=slither VERSION=<x.y.z>` |
| `defisentinel/foundry` | Foundry + pre-installed solc (UNVERIFIED template) | `make image ENGINE=foundry VERSION=<tag>` |
| `defisentinel/trivy` | official Trivy + offline DB | `make image ENGINE=trivy VERSION=<x.y.z>` |

Versions are deliberately **required build args** (no defaults): pick the current release, record it,
and pin the base image digest for reproducibility. The scan's metadata should record the versions used.
Images default to user 65534, and the runner overrides this with its own non-root UID/GID to access private bind mounts. Never add secrets or credentials to images. Use a dedicated unprivileged runner; the root filesystem stays read-only. Test filesystem ownership and Docker user mappings before enabling the external engines.
