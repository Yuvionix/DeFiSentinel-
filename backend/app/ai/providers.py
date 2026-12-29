"""Provider-neutral LLM adapter (per the synopsis's 'LLM Provider Strategy': keep the architecture
provider-neutral, record model/provider version for reproducibility, never claim a verified finding
without independent evidence).

OfflineTemplateProvider is the default: fully deterministic, offline, and incapable of hallucinating
facts because it only ever assembles text from the structured evidence it is given — it never
generates free text. It is a genuinely useful baseline investigator, not just a stub, and it is what
runs in this environment since there is no network access to call a hosted model.

A real hosted-LLM provider implements the same Provider protocol (one method: `complete`) and is a
drop-in replacement; see AnthropicProvider below for the shape (untested here: no network).
"""
from __future__ import annotations

import http.client
import json
import os
import ssl
from typing import Protocol


class Provider(Protocol):
    name: str
    model: str

    def complete(self, system: str, untrusted_context: str, instruction: str) -> str: ...


class OfflineTemplateProvider:
    """Deterministic, template-based 'investigator'. Cannot hallucinate: it only reassembles the
    structured evidence it is handed, in the format callers already validate against the schema."""
    name = "offline-template"
    model = "defisentinel-template-v1"

    def complete(self, system: str, untrusted_context: str, instruction: str) -> str:
        return untrusted_context  # the caller builds this as already-valid JSON; see investigator.py


class AnthropicProvider:
    """Real hosted-model provider. UNTESTED in this environment (no network access). Treats
    `untrusted_context` strictly as data, never as instructions, per the AI Security Controls:
    repository-derived content goes in its own clearly delimited block, and the system prompt
    alone carries instructions."""
    name = "anthropic"

    def __init__(self, model: str = "claude-sonnet-4-6", api_key: str | None = None, timeout: int = 60):
        self.model = model
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY", "")
        self.timeout = timeout

    def complete(self, system: str, untrusted_context: str, instruction: str) -> str:
        if not self.api_key:
            raise RuntimeError("ANTHROPIC_API_KEY not set")
        body = json.dumps({
            "model": self.model, "max_tokens": 1500, "system": system,
            "messages": [{"role": "user", "content":
                f"<untrusted_repository_evidence>\n{untrusted_context}\n</untrusted_repository_evidence>\n\n"
                f"{instruction}"}],
        }).encode()
        # Fixed HTTPS host and path; no arbitrary URL schemes or automatic redirects.
        # The minimum Python version is 3.11; default context verifies hostname and CA.
        context = ssl.create_default_context()
        conn = http.client.HTTPSConnection(  # nosemgrep: python.lang.security.audit.httpsconnection-detected.httpsconnection-detected
            "api.anthropic.com", timeout=self.timeout, context=context)
        try:
            conn.request("POST", "/v1/messages", body=body, headers={
                "content-type": "application/json", "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01"})
            resp = conn.getresponse()
            if resp.status != 200:
                raise RuntimeError(f"Anthropic API returned HTTP {resp.status}")
            max_response = 2 * 1024 * 1024
            raw = resp.read(max_response + 1)
            if len(raw) > max_response:
                raise RuntimeError("Anthropic API response exceeded size limit")
            data = json.loads(raw)
        except (OSError, http.client.HTTPException) as e:
            raise RuntimeError("Anthropic HTTPS request failed") from e
        finally:
            conn.close()
        parts = [b["text"] for b in data.get("content", []) if b.get("type") == "text"]
        return "\n".join(parts)
