export const API = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");
export type User = { id: string; email: string; org_id: string; role: string };
export type Project = { id: string; name: string; description: string; created_at: string };
export type Scan = { id: string; project_id: string; status: string; source_sha256: string; error: string; created_at: string; updated_at: string };
export type Finding = {
  fingerprint: string; title: string; rule_id: string; severity: string; evidence_level: string;
  category: string; tool: string; file_path: string; line: number; confidence: string; remediation: string;
  cwe: string; extra: { verification?: { status: string; method?: string; detail?: string; reason?: string } };
};
export type Decision = { decision: string; reasons: string[]; policy_version: number };
export type Report = {
  scan: Scan;
  summary: {
    total: number; by_severity: Record<string, number>; by_evidence: Record<string, number>;
    risk: { overall_risk_score: number } | null; attack_path_counts: Record<string, number>;
    engines: Record<string, { status: string; detail?: string; findings?: number }>;
    verification: { status: string; detail?: string; verified?: number; attempted?: number } | null;
  };
  policy: Decision | null;
  findings: Finding[];
  attack_paths: { id: string; label: string; component: string; function: string; impact: string; steps: string[] }[];
  security_gaps: { id: string; title: string; severity: string; detail: string; recommendation: string }[];
  priority: { fingerprint: string; priority_score: number; top_factors: { feature: string; contribution: number }[] }[];
  investigations: { finding_fingerprint: string; root_cause: string; impact: string; remediation: string; provider: string; model: string; evidence: string[] }[];
  analyzer_plan: { analyzer: string; tool: string; reason: string }[];
  profile: Record<string, unknown> | null;
};
export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) { super(message); this.status = status; }
}
export async function request<T>(path: string, token = "", options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (options.body && !(options.body instanceof FormData)) headers.set("Content-Type", "application/json");
  const res = await fetch(`${API}/api/v1${path}`, { ...options, headers, cache: "no-store" });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    const detail = body?.detail;
    throw new ApiError(res.status, typeof detail === "string" ? detail :
      Array.isArray(detail) ? detail.map((d: { msg: string }) => d.msg).join("; ") : `Request failed (${res.status})`);
  }
  return res.json() as Promise<T>;
}
export const terminal = (status: string) => ["COMPLETED", "FAILED", "DEAD_LETTER"].includes(status);
export const stages = ["CREATED", "QUEUED", "PREPARING", "ANALYZING", "VERIFYING", "CORRELATING", "RISK_ASSESSMENT", "POLICY_EVALUATION", "COMPLETED"];
