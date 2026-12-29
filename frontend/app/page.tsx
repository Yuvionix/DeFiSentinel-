"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { API, ApiError, Project, Report, Scan, User, request, stages, terminal } from "./api";

const severities = ["critical", "high", "medium", "low", "info"];
const formatDate = (value: string) => new Date(/Z$|[+-]\d\d:\d\d$/.test(value) ? value : value + "Z").toLocaleString();
const message = (err: unknown) => err instanceof Error ? err.message : "Something went wrong.";
function Tag({ value }: { value: string }) {
  return <span className={`tag ${value.toLowerCase()}`}>{value.replaceAll("_", " ")}</span>;
}
function Empty({ children }: { children: React.ReactNode }) { return <div className="empty">{children}</div>; }
function download(name: string, data: unknown, type = "application/json") {
  const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type }));
  const anchor = document.createElement("a");
  anchor.href = url; anchor.download = name; anchor.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export default function Home() {
  const [token, setToken] = useState("");
  const [user, setUser] = useState<User | null>(null);
  const [health, setHealth] = useState("checking");
  const [register, setRegister] = useState(false);
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState("");
  const [scans, setScans] = useState<Scan[]>([]);
  const [scanId, setScanId] = useState("");
  const [report, setReport] = useState<Report | null>(null);
  const [tab, setTab] = useState("Overview");
  const [severity, setSeverity] = useState("all");
  const [query, setQuery] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const project = projects.find(p => p.id === projectId);
  const active = scans.find(s => s.id === scanId);
  const canWrite = !!user && user.role !== "viewer";

  const logout = useCallback(() => {
    setToken(""); setUser(null); setProjects([]); setProjectId(""); setScans([]); setScanId("");
    setReport(null); setFile(null); setTab("Overview"); setError(""); setSeverity("all"); setQuery("");
  }, []);
  const handleError = useCallback((err: unknown) => {
    if (err instanceof ApiError && err.status === 401) { logout(); setError("Session expired. Sign in again."); }
    else setError(message(err));
  }, [logout]);

  useEffect(() => {
    const controller = new AbortController();
    const check = () => fetch(`${API}/healthz`, { signal: controller.signal, cache: "no-store" })
      .then(r => { if (!r.ok) throw new Error(); setHealth("online"); })
      .catch(() => { if (!controller.signal.aborted) setHealth("offline"); });
    void check(); const timer = setInterval(check, 15000);
    return () => { controller.abort(); clearInterval(timer); };
  }, []);
  useEffect(() => {
    if (!token) return;
    const controller = new AbortController();
    request<Project[]>("/projects", token, { signal: controller.signal }).then(rows => {
      if (controller.signal.aborted) return;
      setProjects(rows);
      setProjectId(old => rows.some(p => p.id === old) ? old : rows[0]?.id ?? "");
    }).catch(e => { if (!controller.signal.aborted) handleError(e); });
    return () => controller.abort();
  }, [token, refresh, handleError]);
  useEffect(() => {
    if (!token || !projectId) return;
    const controller = new AbortController();
    request<Scan[]>(`/projects/${projectId}/scans`, token, { signal: controller.signal }).then(rows => {
      if (controller.signal.aborted) return;
      setScans(rows); setScanId(old => rows.some(s => s.id === old) ? old : rows[0]?.id ?? "");
    }).catch(e => { if (!controller.signal.aborted) handleError(e); });
    return () => controller.abort();
  }, [token, projectId, refresh, handleError]);
  useEffect(() => {
    if (!token || !scanId) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    setLoading(true);
    async function poll() {
      try {
        const next = await request<Report>(`/scans/${scanId}/report`, token, { signal: controller.signal });
        if (controller.signal.aborted) return;
        setReport(next); setScans(old => old.map(s => s.id === next.scan.id ? next.scan : s));
        if (!terminal(next.scan.status)) timer = setTimeout(poll, 2500);
      } catch (err) { if (!controller.signal.aborted) handleError(err); }
      finally { if (!controller.signal.aborted) setLoading(false); }
    }
    void poll();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [token, scanId, refresh, handleError]);

  async function authenticate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError("");
    const values = new FormData(event.currentTarget);
    try {
      const body = { email: values.get("email"), password: values.get("password"), ...(register ? { org_name: values.get("org") } : {}) };
      const result = await request<{access_token: string}>(register ? "/auth/register" : "/auth/login", "", { method: "POST", body: JSON.stringify(body) });
      const me = await request<User>("/auth/me", result.access_token);
      setUser(me); setToken(result.access_token);
    } catch (err) { setError(message(err)); } finally { setBusy(false); }
  }
  function chooseProject(id: string) { if (id === projectId) return; setProjectId(id); setScans([]); setScanId(""); setReport(null); setFile(null); setError(""); }
  function chooseScan(id: string) { setScanId(id); setReport(null); setSeverity("all"); setQuery(""); setError(""); }
  async function createProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError("");
    const form = event.currentTarget, values = new FormData(form);
    try {
      const row = await request<Project>("/projects", token, { method: "POST", body: JSON.stringify({ name: String(values.get("name")).trim(), description: String(values.get("description")).trim() }) });
      setProjects(old => [row, ...old]); chooseProject(row.id); form.reset(); setTab("Overview");
    } catch (err) { handleError(err); } finally { setBusy(false); }
  }
  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!file || !projectId) return;
    const form = event.currentTarget;
    setBusy(true); setError("");
    try {
      const data = new FormData(); data.append("file", file);
      const row = await request<Scan>(`/projects/${projectId}/scans`, token, { method: "POST", body: data });
      setScans(old => [row, ...old]); chooseScan(row.id); setFile(null); form.reset();
    } catch (err) { handleError(err); } finally { setBusy(false); }
  }
  async function exportSarif() {
    if (!scanId || !report || report.scan.status !== "COMPLETED") return;
    try { const data = await request<unknown>(`/scans/${scanId}/sarif`, token); download(`defisentinel-${scanId}.sarif`, data, "application/sarif+json"); }
    catch (err) { handleError(err); }
  }
  const summary = report?.summary;
  const audit = report?.scan;
  const findings = report?.findings.filter(f => (severity === "all" || f.severity === severity) &&
    [f.title, f.rule_id, f.file_path, f.category].some(v => v.toLowerCase().includes(query.toLowerCase()))) ?? [];
  const brand = <div className="brand"><span className="brandmark">D<span>·</span></span><div>DeFiSentinel<small>SECURITY CONSOLE</small></div></div>;

  if (!user) return <main className="auth-shell">
    <div className="auth-intro">{brand}<p className="kicker">SMART CONTRACT SECURITY</p><h1>Know the risk.<br/>Ship with evidence.</h1>
      <p>Assess project archives, review findings and evaluate release policies in one security workspace.</p>
      <div className="auth-principles"><span>01 &nbsp; Static assessment</span><span>02 &nbsp; Evidence review</span><span>03 &nbsp; Release decision</span></div>
    </div>
    <section className="auth-form panel"><div className="status-line"><i className={health}/>{health === "online" ? "API reachable" : `API ${health}`}</div>
      <h2>{register ? "Create a workspace" : "Sign in to your workspace"}</h2>
      <form onSubmit={authenticate}>
        {register && <label>Organization<input name="org" required maxLength={200} autoComplete="organization"/></label>}
        <label>Email<input name="email" type="email" required autoComplete="email"/></label>
        <label>Password<input name="password" type="password" required minLength={register ? 12 : undefined} maxLength={128} autoComplete={register ? "new-password" : "current-password"}/></label>
        {error && <p className="error" role="alert">{error}</p>}
        <button className="primary" disabled={busy}>{busy ? "Please wait…" : register ? "Create workspace" : "Sign in"}</button>
      </form>
      <button className="link" disabled={busy} onClick={() => {setRegister(!register); setError("");}}>{register ? "Already registered? Sign in" : "New here? Create an account"}</button>
      <small>Session stays in memory and is cleared when the page is reloaded.</small>
    </section>
  </main>;

  return <main className="shell">
    <aside className="sidebar">{brand}
      <div className="nav-label">WORKSPACE</div>
      <nav>{["Overview", "Projects", "Findings", "Policy", "Reports"].map(t => <button key={t} className={tab === t ? "selected" : ""} onClick={() => setTab(t)}>{t}</button>)}</nav>
      <div className="side-footer"><div className="status-line"><i className={health}/> API {health}</div><strong className="email">{user.email}</strong><small>{user.role}</small><button onClick={logout} disabled={busy}>Sign out</button></div>
    </aside>
    <div className="workspace">
      <header><div><p className="kicker">SECURITY WORKSPACE / {tab.toUpperCase()}</p><h1>{tab === "Overview" ? "Security overview" : tab}</h1></div><button disabled={busy} onClick={() => {setError(""); setRefresh(n => n + 1);}}>Refresh data</button></header>
      {error && <div className="error" role="alert">{error}<button onClick={() => setError("")}>Dismiss</button></div>}
      <section className="toolbar panel">
        <label>Project<select value={projectId} disabled={busy} onChange={e => chooseProject(e.target.value)}><option value="">Select a project</option>{projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
        <label>Scan<select value={scanId} disabled={busy || !scans.length} onChange={e => chooseScan(e.target.value)}><option value="">Select a scan</option>{scans.map(s => <option key={s.id} value={s.id}>{formatDate(s.created_at)} · {s.status}</option>)}</select></label>
        <button onClick={() => setTab("Projects")}>Manage projects</button>
      </section>
      {tab === "Projects" ? <section className="split">
        <div className="panel"><h2>Create project</h2>{canWrite ? <form onSubmit={createProject}>
          <label>Project name<input name="name" required maxLength={200}/></label><label>Description<textarea name="description" maxLength={2000} rows={3}/></label>
          <button className="primary" disabled={busy}>Create project</button>
        </form> : <Empty>Your role can view projects but cannot create them.</Empty>}</div>
        <div className="panel"><h2>Your projects</h2>{projects.length ? projects.map(p => <button className="project-card" disabled={busy} key={p.id} onClick={() => {chooseProject(p.id); setTab("Overview");}}><strong>{p.name}</strong><small>{p.description || "No description"}</small></button>) : <Empty>No projects yet.</Empty>}</div>
      </section> : <>
        {!project && <section className="panel"><Empty>Select or create a project to start a real security assessment. <button className="primary" onClick={() => setTab("Projects")}>Open projects</button></Empty></section>}
        {project && tab === "Overview" && <>
          <section className="stats">
            {[["Project scans", scans.length], ["Selected scan findings", summary?.total], ["Verified findings", summary?.by_evidence.verified], ["Risk score / 100", summary?.risk?.overall_risk_score]].map(([name, val]) => <div className="panel stat" key={name}><span>{name}</span><strong>{val ?? "—"}</strong></div>)}
          </section>
          <section className="split">
            <div className="panel"><div className="section-title"><h2>New scan</h2><small>{project.name}</small></div>
              {canWrite ? <form onSubmit={upload}><label className="upload">Project archive<input key={projectId} type="file" accept=".zip,application/zip" onChange={e => {setError(""); const f = e.target.files?.[0]; if (f && (!f.name.toLowerCase().endsWith(".zip") || f.size > 50 * 1024 * 1024)) {setError("Choose a ZIP file up to 50 MiB."); setFile(null); e.target.value = ""; } else setFile(f ?? null);}}/><small>{file ? `${file.name} · ${(file.size/1024).toFixed(1)} KiB` : "ZIP only · up to 50 MiB by default"}</small></label>
              <button className="primary" disabled={!file || busy}>{busy ? "Uploading…" : "Upload & scan"}</button></form> : <Empty>Your role cannot submit scans.</Empty>}
            </div>
            <div className="panel"><div className="section-title"><h2>Release posture</h2>{report?.policy && <Tag value={report.policy.decision}/>}</div>
              {report?.policy ? <><p>{report.policy.decision === "PASS" ? "No configured policy thresholds were exceeded." : "Review policy reasons before release."}</p><small>Policy v{report.policy.policy_version} · Not a substitute for an audit.</small><ul>{report.policy.reasons.map((r, i) => <li key={i}>{r}</li>)}</ul><button onClick={() => setTab("Policy")}>Review decision</button></> : <Empty>{active ? "Decision pending until the scan completes." : "Submit an archive to generate a release decision."}</Empty>}
            </div>
          </section>
          <section className="panel"><div className="section-title"><h2>Scan history</h2><small>{project.name}</small></div>
            {scans.length ? <div className="table-wrap"><table><thead><tr><th>Started</th><th>Status</th><th>Source hash</th><th></th></tr></thead><tbody>{scans.map(s => <tr key={s.id}><td>{formatDate(s.created_at)}</td><td><Tag value={s.status}/></td><td className="mono">{s.source_sha256.slice(0, 12)}…</td><td><button disabled={s.id === scanId} onClick={() => chooseScan(s.id)}>{s.id === scanId ? "Selected" : "View"}</button></td></tr>)}</tbody></table></div> : <Empty>No scans submitted.</Empty>}
          </section>
        </>}
        {active && <section className="panel scan-status"><div className="section-title"><h2>Scan progress</h2><Tag value={audit?.status ?? active.status}/></div>
          <div className="progress-track">{stages.slice(1).map((stage, i) => <span key={stage} className={stages.indexOf(audit?.status ?? active.status) >= i + 1 ? "done" : ""} title={stage}/>)}</div>
          <small>{audit?.status === "COMPLETED" ? "Analysis pipeline finished. Review engine coverage below." : terminal(audit?.status ?? active.status) ? "Scan stopped. Submit a new scan after resolving the error." : "Automatically updates every 2.5 seconds while active."}</small>
          {(audit?.error || active.error) && <p className="error">{audit?.error || active.error}</p>}
        </section>}
        {loading && <p role="status" className="muted">Loading scan report…</p>}
        {project && tab === "Findings" && <section className="panel">
          <div className="section-title"><h2>Evidence review</h2><small>{findings.length} of {summary?.total ?? 0} findings</small></div>
          <div className="filters"><label>Severity<select value={severity} onChange={e => setSeverity(e.target.value)}><option value="all">All severities</option>{severities.map(s => <option key={s} value={s}>{s}</option>)}</select></label><label>Search<input value={query} onChange={e => setQuery(e.target.value)} placeholder="Rule, title or file"/></label></div>
          {!report ? <Empty>Select a scan to inspect findings.</Empty> : findings.length ? [...findings].sort((a,b) => severities.indexOf(a.severity) - severities.indexOf(b.severity)).map((f, index) => {
            const priority = report.priority.find(p => p.fingerprint === f.fingerprint);
            const investigation = report.investigations.find(i => i.finding_fingerprint === f.fingerprint);
            return <details className="finding" key={f.fingerprint + index}><summary><span><strong>{f.title}</strong><small className="mono">{f.file_path || "No location"}{f.line ? `:${f.line}` : ""}</small></span><Tag value={f.severity}/><Tag value={f.evidence_level}/></summary>
              <div className="finding-body"><p><b>Rule</b> {f.rule_id} · {f.tool} · Confidence: {f.confidence}</p><p><b>Remediation</b> {f.remediation || "Manual review required."}</p>{f.extra.verification && <p><b>Verification:</b> {f.extra.verification.status} · {f.extra.verification.detail || f.extra.verification.reason || f.extra.verification.method}</p>}
              {priority && <p><b>ML priority:</b> {(priority.priority_score * 100).toFixed(1)} / 100 (ranking signal, not exploit probability). Factors: {priority.top_factors.map(t => t.feature).join(", ")}.</p>}
              {investigation && <div className="inset"><b>Investigation · {investigation.provider}</b><p>{investigation.root_cause}</p><p><b>Impact:</b> {investigation.impact}</p><p><b>Remediation:</b> {investigation.remediation}</p><small>{investigation.model}</small></div>}
              </div></details>;
          }) : <Empty>No matching findings. A lack of findings is not proof of security.</Empty>}
        </section>}
        {project && tab === "Policy" && <section className="panel"><h2>Release policy decision</h2>{report?.policy ? <><Tag value={report.policy.decision}/><p>Evaluated with policy version {report.policy.policy_version}. PASS does not guarantee security.</p>{report.policy.reasons.length ? <ul>{report.policy.reasons.map((r,i) => <li key={i}>{r}</li>)}</ul> : <p>No configured thresholds exceeded.</p>}</> : <Empty>No completed policy evaluation for this scan.</Empty>}</section>}
        {project && tab === "Reports" && <section className="panel"><h2>Scan artifacts</h2>{report ? <><p>Source SHA-256</p><code className="hash">{report.scan.source_sha256}</code><div className="actions"><button disabled={report.scan.status !== "COMPLETED"} onClick={() => download(`defisentinel-${scanId}.json`, report)}>Download JSON</button><button className="primary" disabled={report.scan.status !== "COMPLETED"} onClick={exportSarif}>Download SARIF</button></div><small>Exports become available when the scan completes.</small></> : <Empty>Select a scan to export its evidence.</Empty>}</section>}
        {report && (tab === "Overview" || tab === "Reports" || tab === "Policy") && <>
          <section className="split">
            <div className="panel"><h2>Severity distribution</h2>{severities.map(s => <div className="bar-row" key={s}><span>{s}</span><div className="bar"><div className={s} style={{width: `${summary?.total ? (summary.by_severity[s] ?? 0)/summary.total*100 : 0}%`}}/></div><b>{summary?.by_severity[s] ?? 0}</b></div>)}<button className="link" onClick={() => setTab("Findings")}>Review findings →</button></div>
            <div className="panel"><h2>Analyzer coverage</h2>{Object.entries(summary?.engines ?? {}).length ? Object.entries(summary!.engines).map(([k,v]) => <div className="engine" key={k}><span><strong>{k}</strong><small>{v.detail || (v.findings !== undefined ? `${v.findings} findings` : "")}</small></span><Tag value={v.status}/></div>) : <Empty>No engine results yet.</Empty>}
              {summary?.verification && <div className="engine"><span><strong>Dynamic verification</strong><small>{summary.verification.detail || `${summary.verification.verified ?? 0} verified / ${summary.verification.attempted ?? 0} attempted`}</small></span><Tag value={summary.verification.status}/></div>}
            </div>
          </section>
          <section className="split">
            <div className="panel"><h2>Correlated attack paths</h2><small>Path labels indicate evidence levels, not independently proven full attack chains.</small>{report.attack_paths.length ? report.attack_paths.map(p => <article key={p.id} className="record"><Tag value={p.label}/><h3>{p.component}{p.function && `.${p.function}`}</h3><p>{p.impact}</p></article>) : <Empty>No paths recorded.</Empty>}</div>
            <div className="panel"><h2>Security gaps</h2>{report.security_gaps.length ? report.security_gaps.map(g => <article className="record" key={g.id}><Tag value={g.severity}/><h3>{g.title}</h3><p>{g.recommendation}</p><small>{g.detail}</small></article>) : <Empty>No gaps recorded.</Empty>}</div>
          </section>
        </>}
      </>}
    </div>
  </main>;
}
