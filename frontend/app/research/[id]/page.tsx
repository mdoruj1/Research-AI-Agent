"use client";
import { useEffect, useMemo, useState } from "react";
import { useParams } from "next/navigation";
import { AppShell, Badge, StatCard, statusTone } from "@/components/ui";
import { api, Source, Claim, Contradiction, Log, streamProgress } from "@/lib/api";
import { RefreshCw, Download, Play, Trash2, ExternalLink, FileText, AlertTriangle } from "lucide-react";

const TABS = ["Overview", "Findings", "Sources", "Contradictions", "Report", "Documents"] as const;
type Tab = typeof TABS[number];

export default function ProjectPage() {
  const params = useParams();
  const id = Number((params as any).id);
  const [tab, setTab] = useState<Tab>("Overview");
  const [project, setProject] = useState<any>(null);
  const [logs, setLogs] = useState<Log[]>([]);
  const [sources, setSources] = useState<Source[]>([]);
  const [claims, setClaims] = useState<Claim[]>([]);
  const [contras, setContras] = useState<Contradiction[]>([]);
  const [report, setReport] = useState("");
  const [err, setErr] = useState("");

  async function loadAll() {
    try {
      setErr("");
      const [p, l, s, c, x] = await Promise.all([
        api.project(id), api.progress(id), api.sources(id), api.evidence(id), api.contradictions(id)
      ]);
      setProject(p); setLogs(l); setSources(s); setClaims(c); setContras(x);
      if (String(p.status || "").startsWith("completed")) {
        api.report(id).then(setReport).catch(() => {});
      }
    } catch (e: any) {
      setErr(e.message);
    }
  }

  useEffect(() => { if (id) loadAll(); }, [id]);

  useEffect(() => {
    if (!project || !["running", "queued"].includes(project.status)) return;
    const close = streamProgress(id, (ev) => {
      if (ev.stage === "end") { loadAll(); return; }
      setLogs((prev) => [...prev, ev]);
    }, () => loadAll());
    const poll = setInterval(async () => {
      try {
        const st = await api.status(id);
        if (!["running", "queued"].includes(st.status)) { clearInterval(poll); loadAll(); }
      } catch {}
    }, 2500);
    return () => { close(); clearInterval(poll); };
  }, [project?.status, id]);

  async function act(fn: () => Promise<any>) {
    setErr("");
    try { await fn(); await loadAll(); } catch (e: any) { setErr(e.message); }
  }

  const byId = useMemo(() => Object.fromEntries(sources.map((s) => [s.id, s])), [sources]);
  const verified = claims.filter((c) => c.status === "Verified").length;
  const contradicted = claims.filter((c) => c.status === "Contradicted").length;
  const unverified = claims.filter((c) => ["Unverified", "Outdated"].includes(c.status)).length;
  const title = project ? ("Research #" + project.id) : "Research";

  return (
    <AppShell
      title={title}
      action={
        <div className="flex items-center gap-2">
          <button onClick={() => act(loadAll)} className="inline-flex items-center gap-2 rounded-lg border border-ink-200 px-3 py-2 text-sm hover:bg-ink-50">
            <RefreshCw size={15} /> Refresh
          </button>
          <button onClick={() => act(() => api.continueRun(id))} className="inline-flex items-center gap-2 rounded-lg border border-ink-200 px-3 py-2 text-sm hover:bg-ink-50">
            <Play size={15} /> Continue
          </button>
          <button
            onClick={() => { if (confirm("Delete this research project? This cannot be undone.")) act(async () => { await api.deleteProject(id); window.location.href = "/history"; }); }}
            className="inline-flex items-center gap-2 rounded-lg border border-rose-200 px-3 py-2 text-sm text-rose-700 hover:bg-rose-50"
          >
            <Trash2 size={15} /> Delete
          </button>
        </div>
      }
    >
      {err && <div className="mb-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">{err}</div>}
      {project && (
        <>
          <div className="rounded-2xl border border-ink-200 bg-white p-5 shadow-panel">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="min-w-0">
                <div className="flex items-center gap-3">
                  <Badge tone={statusTone(project.status)}>{project.status}</Badge>
                  <span className="text-xs text-ink-500">{project.mode} mode</span>
                  <span className="text-xs text-ink-500">{String(project.citation || "apa").toUpperCase()}</span>
                </div>
                <h2 className="mt-2 text-lg font-semibold text-ink-900">{project.query}</h2>
                <p className="mt-1 text-sm text-ink-500">Evidence is limited to retrieved sources and uploaded documents. Claims marked Unverified need corroboration.</p>
              </div>
              <div className="flex flex-wrap gap-2">
                {["md", "docx", "pdf", "pptx", "json"].map((fmt) => (
                  <a key={fmt} href={api.exportUrl(id, fmt)} className="inline-flex items-center gap-1.5 rounded-lg border border-ink-200 px-3 py-2 text-xs font-medium hover:bg-ink-50">
                    <Download size={14} /> {fmt.toUpperCase()}
                  </a>
                ))}
              </div>
            </div>
          </div>

          <div className="mt-5 grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
            <StatCard label="Sources" value={sources.length} />
            <StatCard label="Claims" value={claims.length} />
            <StatCard label="Verified" value={verified} />
            <StatCard label="Contradicted" value={contradicted} />
            <StatCard label="Unverified/Outdated" value={unverified} />
          </div>

          <div className="mt-6 border-b border-ink-200 flex gap-1 overflow-x-auto">
            {TABS.map((t) => (
              <button
                key={t}
                onClick={() => { setTab(t); if (t === "Report" && !report) api.report(id).then(setReport).catch(() => {}); }}
                className={"px-4 py-2.5 text-sm border-b-2 -mb-px whitespace-nowrap " + (tab === t ? "border-brand-700 text-brand-700 font-medium" : "border-transparent text-ink-500 hover:text-ink-800")}
              >
                {t}
              </button>
            ))}
          </div>

          <div className="mt-6">
            {tab === "Overview" && (
              <div className="grid gap-6 xl:grid-cols-2">
                <div className="rounded-2xl border border-ink-200 bg-white p-5 shadow-panel">
                  <h3 className="font-semibold text-ink-900">Research plan</h3>
                  <pre className="mt-3 overflow-auto rounded-xl bg-ink-50 p-4 text-xs leading-5 text-ink-700 max-h-[420px]">{JSON.stringify(project.plan, null, 2)}</pre>
                </div>
                <div className="rounded-2xl border border-ink-200 bg-white p-5 shadow-panel">
                  <h3 className="font-semibold text-ink-900">Live activity log</h3>
                  <p className="text-sm text-ink-500">Real backend events (not simulated).</p>
                  <div className="mt-3 space-y-2 max-h-[420px] overflow-auto pr-1">
                    {logs.length === 0 && <div className="text-sm text-ink-500">No logs yet.</div>}
                    {logs.map((l, i) => (
                      <div key={i} className="flex gap-3 rounded-lg border border-ink-100 px-3 py-2">
                        <div className="w-28 shrink-0 text-xs text-ink-400">{new Date(l.ts * 1000).toLocaleTimeString()}</div>
                        <div className="w-24 shrink-0"><span className="rounded bg-ink-100 px-2 py-0.5 text-[11px] font-medium text-ink-700">{l.stage}</span></div>
                        <div className="text-sm text-ink-700 break-words">{l.msg}</div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}

            {tab === "Findings" && (
              <div className="space-y-3">
                {claims.length === 0 && <Empty text="No claims extracted yet. Run the research or upload documents with quantitative/statistical statements related to the topic." />}
                {claims.map((c) => {
                  const s = byId[c.source_id];
                  const tone = c.status === "Verified" ? "green" : c.status === "Contradicted" ? "red" : c.status === "Partially Verified" ? "amber" : "gray";
                  return (
                    <div key={c.id} className="rounded-2xl border border-ink-200 bg-white p-5 shadow-panel">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge tone={tone as any}>{c.status}</Badge>
                        <span className="text-xs text-ink-500">Claim #{c.id}</span>
                        <span className="text-xs text-ink-500">Source #{c.source_id}</span>
                        <span className="text-xs text-ink-500">{c.location || "abstract"}</span>
                      </div>
                      <p className="mt-3 text-sm leading-6 text-ink-900">{c.claim}</p>
                      <div className="mt-3 rounded-xl bg-ink-50 p-3">
                        <div className="text-xs font-medium text-ink-500">Supporting passage</div>
                        <p className="mt-1 text-sm text-ink-700 leading-6">{c.passage}</p>
                      </div>
                      <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-500">
                        <span>Supporting: {c.supporting?.length ? c.supporting.join(", ") : "none"}</span>
                        <span>Conflicting: {c.conflicting?.length ? c.conflicting.join(", ") : "none"}</span>
                        {s?.url && <a href={s.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-brand-700 hover:underline">Source link <ExternalLink size={12} /></a>}
                      </div>
                      {s && <div className="mt-2 text-xs text-ink-500">Source: {s.title} {s.date ? "(" + s.date + ")" : ""}</div>}
                    </div>
                  );
                })}
              </div>
            )}

            {tab === "Sources" && (
              <div className="space-y-3">
                {sources.length === 0 && <Empty text="No sources collected yet." />}
                {sources.map((s) => (
                  <div key={s.id} className="rounded-2xl border border-ink-200 bg-white p-5 shadow-panel">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-xs font-medium text-ink-400">#{s.id}</span>
                          <Badge tone="blue">{s.provider || "source"}</Badge>
                          {s.peer_reviewed ? <Badge tone="green">peer-reviewed</Badge> : <Badge tone="gray">{s.kind || "unverified type"}</Badge>}
                          {s.credibility && <Badge tone={s.credibility.level === "higher" ? "green" : s.credibility.level === "low" ? "amber" : "gray"}>credibility: {s.credibility.level}</Badge>}
                        </div>
                        <h3 className="mt-2 font-semibold text-ink-900">{s.title || "Untitled source"}</h3>
                        <div className="mt-1 text-sm text-ink-500">{(s.authors || []).slice(0, 6).join(", ") || "Authors not available"}{s.date ? " - " + s.date : ""}</div>
                      </div>
                      {s.url && <a href={s.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 rounded-lg border border-ink-200 px-3 py-2 text-xs hover:bg-ink-50">Open <ExternalLink size={13} /></a>}
                    </div>
                    {s.abstract && <p className="mt-3 text-sm leading-6 text-ink-700">{s.abstract.slice(0, 500)}{s.abstract.length > 500 ? "..." : ""}</p>}
                    {s.credibility?.criteria && (
                      <div className="mt-3 flex flex-wrap gap-2">
                        {s.credibility.criteria.map((c: any, i: number) => <span key={i} className="rounded-md bg-ink-50 px-2 py-1 text-[11px] text-ink-600">{c}</span>)}
                      </div>
                    )}
                    {s.doi && <div className="mt-2 text-xs text-ink-500">DOI: {s.doi}</div>}
                  </div>
                ))}
              </div>
            )}

            {tab === "Contradictions" && (
              <div className="space-y-4">
                {contras.length === 0 && <Empty text="No contradictions detected among extracted claims." />}
                {contras.map((x, i) => (
                  <div key={i} className="rounded-2xl border border-amber-200 bg-white p-5 shadow-panel">
                    <div className="flex items-center gap-2 text-amber-700"><AlertTriangle size={16} /><span className="font-medium">Contradiction #{i + 1}</span></div>
                    <div className="mt-4 grid gap-4 md:grid-cols-2">
                      <div className="rounded-xl border border-ink-200 p-4">
                        <div className="text-xs font-medium text-ink-500">Claim A (source {x.source_a})</div>
                        <p className="mt-2 text-sm text-ink-800 leading-6">{x.claim_a}</p>
                      </div>
                      <div className="rounded-xl border border-ink-200 p-4">
                        <div className="text-xs font-medium text-ink-500">Claim B (source {x.source_b})</div>
                        <p className="mt-2 text-sm text-ink-800 leading-6">{x.claim_b}</p>
                      </div>
                    </div>
                    <div className="mt-4 space-y-2 text-sm">
                      <div><span className="font-medium text-ink-800">Disagreement:</span> <span className="text-ink-700">{x.disagreement}</span></div>
                      <div><span className="font-medium text-ink-800">Possible explanation:</span> <span className="text-ink-700">{x.possible_explanation}</span></div>
                      <div><span className="font-medium text-ink-800">Assessment:</span> <span className="text-ink-700">{x.assessment}</span></div>
                    </div>
                  </div>
                ))}
              </div>
            )}

            {tab === "Report" && (
              <div className="rounded-2xl border border-ink-200 bg-white p-6 shadow-panel">
                <div className="flex items-center justify-between gap-4">
                  <div>
                    <h3 className="font-semibold text-ink-900">Report preview</h3>
                    <p className="text-sm text-ink-500">Generated from stored sources/claims. Use export buttons for DOCX/PDF/PPTX.</p>
                  </div>
                  <button onClick={() => api.report(id).then(setReport)} className="rounded-lg border border-ink-200 px-3 py-2 text-sm hover:bg-ink-50">Reload</button>
                </div>
                <pre className="mt-4 whitespace-pre-wrap rounded-xl bg-ink-50 p-5 text-sm leading-7 text-ink-800 overflow-auto max-h-[70vh]">{report || "No report yet. Run research first."}</pre>
              </div>
            )}

            {tab === "Documents" && (
              <div className="space-y-4">
                <div className="rounded-2xl border border-ink-200 bg-white p-5 shadow-panel">
                  <h3 className="font-semibold text-ink-900">Uploaded documents</h3>
                  <p className="mt-1 text-sm text-ink-500">Documents used as evidence sources for this project.</p>
                  <div className="mt-4 space-y-2">
                    {(project.documents || []).length === 0 && <div className="text-sm text-ink-500">No documents uploaded.</div>}
                    {(project.documents || []).map((d: any) => (
                      <div key={d.id} className="flex items-center justify-between rounded-lg border border-ink-200 px-4 py-3">
                        <div className="flex items-center gap-3">
                          <FileText size={16} className="text-ink-400" />
                          <div>
                            <div className="text-sm font-medium text-ink-800">{d.name}</div>
                            <div className="text-xs text-ink-500">{d.kind} - {d.meta?.pages || "?"} pages - {d.meta?.chars || "?"} chars</div>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
                <div className="rounded-2xl border border-ink-200 bg-white p-5 shadow-panel">
                  <h3 className="font-semibold text-ink-900">RAG query (document evidence)</h3>
                  <RagBox projectId={id} />
                </div>
              </div>
            )}
          </div>
        </>
      )}
    </AppShell>
  );
}

function Empty({ text }: { text: string }) {
  return <div className="rounded-2xl border border-dashed border-ink-300 bg-white px-6 py-10 text-center text-sm text-ink-500">{text}</div>;
}

function RagBox({ projectId }: { projectId: number }) {
  const [q, setQ] = useState("");
  const [res, setRes] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);

  async function run() {
    if (!q.trim()) return;
    setLoading(true);
    try {
      const r = await api.ragQuery(projectId, q);
      setRes(r.results || []);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <div className="mt-3 flex gap-2">
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Ask a question across uploaded document chunks..."
          className="flex-1 rounded-lg border border-ink-200 px-3 py-2 text-sm outline-none focus:border-brand-500"
        />
        <button onClick={run} disabled={loading} className="rounded-lg bg-brand-700 px-4 py-2 text-sm font-medium text-white disabled:opacity-50">
          {loading ? "Searching..." : "Search"}
        </button>
      </div>
      <div className="mt-4 space-y-3">
        {res.map((r, i) => (
          <div key={i} className="rounded-xl bg-ink-50 p-4">
            <div className="text-xs text-ink-500">
              {r.document_name || "document"} - {r.meta?.location || ""} - score {typeof r.score === "number" ? r.score.toFixed(3) : r.score}
            </div>
            <p className="mt-2 text-sm text-ink-700 leading-6">{(r.text || "").slice(0, 500)}{(r.text || "").length > 500 ? "..." : ""}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
