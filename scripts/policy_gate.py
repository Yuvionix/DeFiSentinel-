#!/usr/bin/env python3
"""CI/CD policy gate: polls a DeFiSentinel scan and exits with a code CI can act on.

Exit codes: 0 = PASS (or explicitly allowed WARN), 1 = WARN, 2 = BLOCK, 3 = error/timeout.
Usage: policy_gate.py --api-url https://sentinel.example.com --token $TOKEN --scan-id <uuid>
       [--fail-on-warn] [--timeout 1800] [--poll 10]
"""
from __future__ import annotations

import argparse
import http.client
import json
import ssl
import sys
import time
from urllib.parse import urlsplit
from uuid import UUID

TERMINAL = {"COMPLETED", "FAILED", "DEAD_LETTER"}


def _get(url: str, token: str) -> dict:
    # Use HTTPS for remote deployments. Plain HTTP is only for a loopback demo.
    # http.client never follows redirects, so bearer tokens stay at the chosen origin.
    parsed = urlsplit(url)
    if not parsed.hostname or parsed.username or parsed.password or parsed.fragment:
        raise ValueError("API URL must not contain credentials or fragments")
    if parsed.scheme == "https":
        # Explicit certificate and hostname verification; Python 3.11+ in the project.
        context = ssl.create_default_context()
        conn = http.client.HTTPSConnection(  # nosemgrep: python.lang.security.audit.httpsconnection-detected.httpsconnection-detected
            parsed.hostname, parsed.port, timeout=30, context=context)
    elif parsed.scheme == "http" and parsed.hostname in ("127.0.0.1", "::1", "localhost"):
        conn = http.client.HTTPConnection(parsed.hostname, parsed.port, timeout=30)
    else:
        raise ValueError("API URL must use HTTPS (HTTP permitted only for loopback)")
    try:
        target = parsed.path or "/"
        if parsed.query:
            target += "?" + parsed.query
        conn.request("GET", target, headers={"Authorization": f"Bearer {token}"})
        resp = conn.getresponse()
        if resp.status != 200:
            raise ValueError(f"API returned HTTP {resp.status}")
        limit = 2 * 1024 * 1024
        raw = resp.read(limit + 1)
        if len(raw) > limit:
            raise ValueError("API response exceeded size limit")
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError("API response must be a JSON object")
        return data
    finally:
        conn.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--api-url", required=True)
    ap.add_argument("--token", required=True)
    ap.add_argument("--scan-id", required=True)
    ap.add_argument("--timeout", type=int, default=1800)
    ap.add_argument("--poll", type=int, default=10)
    ap.add_argument("--fail-on-warn", action="store_true", help="Deprecated; WARN fails by default")
    ap.add_argument("--allow-warn", action="store_true", help="Explicitly permit WARN")
    args = ap.parse_args()

    base = args.api_url.rstrip("/")
    try:
        args.scan_id = str(UUID(args.scan_id))
    except ValueError:
        print("policy_gate: scan ID must be a UUID", file=sys.stderr)
        return 3
    deadline = time.time() + args.timeout
    while True:
        try:
            scan = _get(f"{base}/api/v1/scans/{args.scan_id}", args.token)
        except (http.client.HTTPException, ValueError, OSError) as e:
            print(f"policy_gate: error contacting API: {e}", file=sys.stderr)
            return 3
        status = scan.get("status")
        if status in TERMINAL:
            break
        if time.time() > deadline:
            print(f"policy_gate: timed out waiting for scan (last status: {status})", file=sys.stderr)
            return 3
        time.sleep(args.poll)

    if status != "COMPLETED":
        print(f"policy_gate: scan did not complete (status={status}, error={scan.get('error', '')})",
              file=sys.stderr)
        return 3

    try:
        policy = _get(f"{base}/api/v1/scans/{args.scan_id}/policy", args.token)
        decision, reasons = policy.get("decision"), policy.get("reasons", [])
    except (http.client.HTTPException, ValueError, OSError) as e:
        print(f"policy_gate: unable to retrieve decision: {e}", file=sys.stderr)
        return 3
    print(f"DeFiSentinel policy decision: {decision}")
    for r in reasons:
        print(f"  - {r}")
    print(f"SARIF report: {base}/api/v1/scans/{args.scan_id}/sarif")

    if decision == "BLOCK":
        return 2
    if decision == "WARN":
        return 0 if args.allow_warn and not args.fail_on_warn else 1
    if decision == "PASS":
        return 0
    print("policy_gate: no recognized final decision", file=sys.stderr)
    return 3


if __name__ == "__main__":
    sys.exit(main())
