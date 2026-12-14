import { useCallback, useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";

type Project = { id: number; name: string; description: string; created_at: string };
type Repository = { id: number; project_id: number; name: string; path: string; project_name?: string };
type Analysis = {
  id: number;
  repository_id: number;
  status: string;
  created_at: string;
  result: {
    inventory: {
      root_path: string;
      files_scanned: number;
      scan_errors?: number;
      language_counts: Record<string, number>;
      frameworks: string[];
      dependencies: Array<{ name: string; constraint: string; source: string }>;
      truncated: boolean;
    };
    static_analysis: {
      tool: string;
      status: string;
      message?: string;
      scope?: {
        python_files_selected: number;
        python_files_observed: number;
        scan_errors?: number;
        inventory_truncated: boolean;
        file_list_truncated: boolean;
        complete: boolean;
      };
      findings: Array<{ code: string; message: string; path: string; row: number }>;
    };
  };
};

type Agent = { name: string; responsibility: string; max_input_chars: number };

const API = import.meta.env.VITE_API_BASE_URL ?? "";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 20_000);
  try {
    const response = await fetch(`${API}${path}`, {
      ...init,
      signal: init?.signal ?? controller.signal,
      headers: { "Content-Type": "application/json", ...init?.headers },
    });
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      throw new Error(body.detail || `Request failed (${response.status})`);
    }
    return response.json() as Promise<T>;
  } catch (cause) {
    if (controller.signal.aborted) throw new Error("Request timed out after 20 seconds");
    throw cause;
  } finally {
    clearTimeout(timeout);
  }
}

function App() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [repositories, setRepositories] = useState<Repository[]>([]);
  const [analyses, setAnalyses] = useState<Analysis[]>([]);
  const [agents, setAgents] = useState<Agent[]>([]);
  const [health, setHealth] = useState<"loading" | "online" | "degraded" | "offline">("loading");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [projectName, setProjectName] = useState("");
  const [projectDescription, setProjectDescription] = useState("");
  const [selectedProject, setSelectedProject] = useState<number | "">("");
  const [repoPath, setRepoPath] = useState("");
  const [activeAnalysis, setActiveAnalysis] = useState<Analysis | null>(null);

  const refresh = useCallback(async () => {
    const results = await Promise.allSettled([
      request<Project[]>("/api/v1/projects"),
      request<Repository[]>("/api/v1/repositories"),
      request<Analysis[]>("/api/v1/analyses?limit=200"),
      request<Agent[]>("/api/v1/agents"),
    ]);
    const failures: string[] = [];
    const [projectResult, repositoryResult, analysisResult, agentResult] = results;
    if (projectResult.status === "fulfilled") {
      setProjects(projectResult.value);
      setSelectedProject((current) => current || projectResult.value[0]?.id || "");
    } else failures.push("projects");
    if (repositoryResult.status === "fulfilled") setRepositories(repositoryResult.value);
    else failures.push("repositories");
    if (analysisResult.status === "fulfilled") setAnalyses(analysisResult.value);
    else failures.push("analyses");
    if (agentResult.status === "fulfilled") setAgents(agentResult.value);
    else failures.push("agents");
    setHealth(failures.length === results.length ? "offline" : failures.length ? "degraded" : "online");
    setError(failures.length ? `Some workspace data could not be refreshed: ${failures.join(", ")}.` : "");
  }, []);

  useEffect(() => { void refresh(); }, [refresh]);

  const latestAnalyses = useMemo(() => {
    const latest = new Map<number, Analysis>();
    analyses.forEach((analysis) => {
      if (!latest.has(analysis.repository_id)) latest.set(analysis.repository_id, analysis);
    });
    return [...latest.values()];
  }, [analyses]);
  const findings = useMemo(() => latestAnalyses.reduce((sum, item) => sum + item.result.static_analysis.findings.length, 0), [latestAnalyses]);
  const languages = useMemo(() => {
    const values = new Map<string, number>();
    latestAnalyses.forEach((item) => Object.entries(item.result.inventory.language_counts).forEach(([name, count]) => values.set(name, (values.get(name) || 0) + count)));
    return [...values.entries()].sort((a, b) => b[1] - a[1]).slice(0, 5);
  }, [latestAnalyses]);

  async function createProject(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(""); setNotice("");
    try {
      const project = await request<Project>("/api/v1/projects", { method: "POST", body: JSON.stringify({ name: projectName, description: projectDescription }) });
      setProjectName(""); setProjectDescription(""); setSelectedProject(project.id);
      setNotice(`Project “${project.name}” created.`); await refresh();
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Could not create project"); }
    finally { setBusy(false); }
  }

  async function registerRepository(event: FormEvent) {
    event.preventDefault(); if (!selectedProject) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const repo = await request<Repository>("/api/v1/repositories", { method: "POST", body: JSON.stringify({ project_id: selectedProject, path: repoPath }) });
      setRepoPath(""); setNotice(`Repository “${repo.name}” connected.`); await refresh();
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Could not connect repository"); }
    finally { setBusy(false); }
  }

  async function analyze(repositoryId: number) {
    setBusy(true); setError(""); setNotice("");
    try {
      const result = await request<Analysis>("/api/v1/analyses", { method: "POST", body: JSON.stringify({ repository_id: repositoryId }) });
      setActiveAnalysis(result); setNotice("Analysis completed and saved."); await refresh();
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Analysis failed"); }
    finally { setBusy(false); }
  }

  const selectedRepos = repositories.filter((repo) => !selectedProject || repo.project_id === selectedProject);

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand"><span className="brand-mark">D</span><div><strong>DevPilot</strong><small>ENGINEERING INTELLIGENCE</small></div></div>
        <div className="workspace-label">WORKSPACE</div>
        <nav aria-label="Main navigation">
          <a className="nav-item active" href="#overview"><span>◫</span> Overview</a>
          <a className="nav-item" href="#projects"><span>⌘</span> Projects</a>
          <a className="nav-item" href="#repositories"><span>▤</span> Repositories</a>
          <a className="nav-item" href="#analysis"><span>⌕</span> Analysis</a>
          <a className="nav-item" href="#agents"><span>✳</span> Agents</a>
        </nav>
        <div className="sidebar-bottom"><div className={`connection ${health}`}><i /> API {health === "online" ? "connected" : health === "loading" ? "connecting" : health === "degraded" ? "partially available" : "offline"}</div><small>Local-first · v0.1.0</small></div>
      </aside>

      <main className="main-content">
        <header className="topbar"><div><span className="crumb">Workspace</span><span className="slash">/</span><strong>Overview</strong></div><div className="topbar-right"><span className="local-badge"><i /> Local workspace</span><div className="avatar">DP</div></div></header>
        <section className="page" id="overview">
          <div className="page-heading"><div><p className="eyebrow">DEVELOPMENT HEALTH</p><h1>Engineering overview</h1><p className="subheading">Evidence from your repositories, in one place.</p></div><button className="button primary" disabled={!selectedRepos.length || busy} onClick={() => selectedRepos[0] && analyze(selectedRepos[0].id)}><span>✦</span> Analyze repository</button></div>
          {error && <div className="alert error" role="alert">{error}</div>}{notice && <div className="alert success" role="status">{notice}</div>}
          {health === "offline" && <div className="alert warning">The API is not reachable. Start it with <code>uv run uvicorn devpilot.api.main:app --reload --app-dir packages/core</code>.</div>}
          {activeAnalysis?.result.static_analysis.scope?.complete === false && <div className="alert warning" role="status">Coverage is incomplete: indexed paths include {activeAnalysis.result.static_analysis.scope.python_files_selected} of {activeAnalysis.result.static_analysis.scope.python_files_observed} Python files seen by the scanner. {activeAnalysis.result.static_analysis.scope.file_list_truncated ? "The returned file list hit its 2,000-path cap." : activeAnalysis.result.static_analysis.scope.inventory_truncated ? "The scan reached its configured file limit." : activeAnalysis.result.static_analysis.scope.scan_errors ? `The scanner reported ${activeAnalysis.result.static_analysis.scope.scan_errors} filesystem access errors.` : "Some inventory paths were unavailable."} Treat results as partial.</div>}
          <div className="metric-grid">
            <Metric label="Projects" value={projects.length} glyph="◫" hint="Created in this workspace" />
            <Metric label="Repositories" value={repositories.length} glyph="▤" hint="Locally registered" />
            <Metric label="Analyses saved" value={analyses.length} glyph="⌕" hint="Completed inspections" />
            <Metric label="Static findings" value={findings} glyph="◇" hint="Reported by Ruff" accent />
          </div>

          <div className="content-grid">
            <section className="panel" id="projects"><div className="panel-head"><div><h2>Projects</h2><p>Group local repositories and their results.</p></div><span className="count-pill">{projects.length}</span></div>
              {projects.length ? <div className="project-list">{projects.slice(0, 5).map((project) => <button key={project.id} className={`project-row ${selectedProject === project.id ? "selected" : ""}`} onClick={() => setSelectedProject(project.id)}><span className="project-icon">{project.name.slice(0, 1).toUpperCase()}</span><span className="project-meta"><strong>{project.name}</strong><small>{repositories.filter((repo) => repo.project_id === project.id).length} repositories</small></span><span className="row-arrow">›</span></button>)}</div> : <div className="empty-state"><div className="empty-icon">◫</div><strong>No projects yet</strong><p>Create a project to start organizing repository analysis.</p></div>}
            </section>
          <section className="panel" id="analysis"><div className="panel-head"><div><h2>Language footprint</h2><p>Latest saved scan per repository.</p></div><span className="live-tag"><i /> REAL DATA</span></div>
              {languages.length ? <div className="language-list">{languages.map(([name, count]) => <div className="language-row" key={name}><div className="language-label"><span>{name}</span><span>{count} files</span></div><div className="bar-track"><span style={{ width: `${Math.max(7, (count / languages[0][1]) * 100)}%` }} /></div></div>)}</div> : <div className="empty-state compact"><div className="empty-icon">⌁</div><strong>Waiting for repository data</strong><p>Run an analysis to see detected languages.</p></div>}
            </section>
          </div>

          <div className="content-grid forms-grid">
            <section className="panel" id="projects-form"><div className="panel-head"><div><h2>New project</h2><p>Start with a name; descriptions are optional.</p></div></div>
              <form className="stack-form" onSubmit={createProject}><label>Project name<input required minLength={1} maxLength={120} value={projectName} onChange={(e) => setProjectName(e.target.value)} placeholder="e.g. API platform" /></label><label>Description <span className="muted">(optional)</span><input maxLength={1000} value={projectDescription} onChange={(e) => setProjectDescription(e.target.value)} placeholder="What are you building?" /></label><button className="button secondary" disabled={busy || !projectName.trim()}>Create project</button></form>
            </section>
            <section className="panel" id="repositories"><div className="panel-head"><div><h2>Connect a repository</h2><p>Register a directory the API can read.</p></div></div>
              <form className="stack-form" onSubmit={registerRepository}><label>Project<select required value={selectedProject} onChange={(e) => setSelectedProject(Number(e.target.value) || "")}><option value="">Choose a project</option>{projects.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}</select></label><label>Local directory path<input required value={repoPath} onChange={(e) => setRepoPath(e.target.value)} placeholder="/absolute/path/to/repository" /></label><button className="button secondary" disabled={busy || !selectedProject || !repoPath.trim()}>Register repository</button></form>
            </section>
          </div>

          <section className="panel repo-panel"><div className="panel-head"><div><h2>Repositories</h2><p>Choose a registered repository to run deterministic analysis.</p></div><span className="count-pill">{selectedRepos.length}</span></div>
            {selectedRepos.length ? <div className="table-wrap"><table><thead><tr><th>Repository</th><th>Project</th><th>Path</th><th>Action</th></tr></thead><tbody>{selectedRepos.map((repo) => <tr key={repo.id}><td><strong>{repo.name}</strong></td><td>{projects.find((p) => p.id === repo.project_id)?.name || repo.project_name || "—"}</td><td className="path-cell">{repo.path}</td><td><button className="button mini" disabled={busy} onClick={() => analyze(repo.id)}>Analyze</button></td></tr>)}</tbody></table></div> : <div className="empty-state compact"><div className="empty-icon">▤</div><strong>No repository connected</strong><p>Register a local folder above. Ignored directories and likely secret files are excluded.</p></div>}
          </section>

          {activeAnalysis && <section className="panel result-panel"><div className="panel-head"><div><h2>Latest analysis · {activeAnalysis.result.inventory.root_path ?? `repository #${activeAnalysis.repository_id}`}</h2><p>Saved {new Date(activeAnalysis.created_at).toLocaleString()} · report #{activeAnalysis.id}</p></div><button className="icon-button" onClick={() => setActiveAnalysis(null)} aria-label="Close analysis">×</button></div><div className="analysis-summary"><div><strong>{activeAnalysis.result.inventory.files_scanned}</strong><span>Files scanned</span></div><div><strong>{activeAnalysis.result.inventory.dependencies.length}</strong><span>Dependencies found</span></div><div><strong>{activeAnalysis.result.static_analysis.findings.length}</strong><span>Ruff findings</span></div><div><strong>{activeAnalysis.result.static_analysis.status}</strong><span>Static analyzer</span></div></div>{activeAnalysis.result.inventory.truncated && <p className="warning-text">The scan reached its file limit. Increase the configured maximum for broader coverage.</p>}<div className="findings-list">{activeAnalysis.result.static_analysis.findings.slice(0, 12).map((finding, index) => <div className="finding" key={`${finding.path}-${finding.row}-${index}`}><code>{finding.code || "Ruff"}</code><span>{finding.message}</span><small>{finding.path}:{finding.row}</small></div>)}{activeAnalysis.result.static_analysis.status !== "completed" && <p className="muted">Ruff status: {activeAnalysis.result.static_analysis.status}. {activeAnalysis.result.static_analysis.message || ""}</p>}{activeAnalysis.result.static_analysis.status === "completed" && activeAnalysis.result.static_analysis.findings.length === 0 && <p className="muted">Ruff reported no findings in the analyzed Python files.</p>}</div></section>}

          <section className="panel history-panel"><div className="panel-head"><div><h2>Recent analysis</h2><p>Persisted findings with tool status.</p></div><span className="count-pill">{analyses.length}</span></div>{analyses.length ? <div className="history-list">{analyses.slice(0, 6).map((analysis) => <button key={analysis.id} className="history-row" onClick={() => setActiveAnalysis(analysis)}><span className="history-icon">⌕</span><span className="history-meta"><strong>{repositories.find((r) => r.id === analysis.repository_id)?.name || `Repository #${analysis.repository_id}`}</strong><small>{new Date(analysis.created_at).toLocaleString()}</small></span><span className={`status-pill ${analysis.result.static_analysis.status}`}>{analysis.result.static_analysis.status}</span><span className="row-arrow">›</span></button>)}</div> : <div className="empty-state compact"><strong>No analysis runs yet</strong><p>Analysis results appear here after a scan.</p></div>}</section>

          <section className="panel agents-panel" id="agents"><div className="panel-head"><div><h2>Agent system</h2><p>{agents.length} bounded roles; AI is optional. Current issue triage uses deterministic lexical evidence.</p></div><span className="live-tag">MODEL-AGNOSTIC</span></div><div className="agent-chips">{agents.map((agent) => <span key={agent.name} title={agent.responsibility}>{agent.name.replaceAll("_", " ")}</span>)}</div></section>
          <footer><span>DevPilot v0.1.0</span><span>Local-first · Evidence over guesses</span></footer>
        </section>
      </main>
    </div>
  );
}

function Metric({ label, value, glyph, hint, accent = false }: { label: string; value: number; glyph: string; hint: string; accent?: boolean }) {
  return <div className={`metric-card ${accent ? "accent" : ""}`}><div className="metric-top"><span>{label}</span><span className="metric-glyph">{glyph}</span></div><strong>{value}</strong><small>{hint}</small></div>;
}

export default App;
