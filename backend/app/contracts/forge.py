from __future__ import annotations

import json
import re


def parse_forge_json(text: str) -> dict[str, str] | None:
    """Map test function name -> status ('Success' | 'Failure' | 'Skipped') from `forge test --json`."""
    data = None
    try:
        data = json.loads(text)
    except ValueError:
        for line in reversed(text.strip().splitlines()):
            try:
                data = json.loads(line)
                break
            except ValueError:
                continue
    if not isinstance(data, dict):
        return None
    out: dict[str, str] = {}
    for suite in data.values():
        if not isinstance(suite, dict):
            continue
        for tname, r in (suite.get("test_results") or {}).items():
            name = re.sub(r"\(.*\)$", "", tname)
            # A same-named test in two suites is ambiguous, never proof of verification.
            out[name] = "Ambiguous" if name in out else str((r or {}).get("status", ""))
    return out
