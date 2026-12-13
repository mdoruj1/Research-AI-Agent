"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { AppShell } from "@/components/ui";
import { api } from "@/lib/api";
import { Play, FileUp, Loader2 } from "lucide-react";

export default function NewResearch() {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [mode, setMode] = useState("standard");
  const [citation, setCitation] = useState("apa");
  const [creating, setCreating] = useState(false);
  const [projectId, setProjectId] = useState<number | null>(null);
  const [plan, setPlan] = useState<any>(null);
  const [planText, setPlanText] = useState("");
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const [uploading, setUploading] = useState(false);
  const [docs, setDocs] = useState<any[]>([]);

  async function create() {
    setErr(""); setMsg(""); setCreating(true);
    try {
      const r = await api.createResearch({ query, mode, citation });
      setProjectId(r.id); setPlan(r.plan); setPlanText(JSON.stringify(r.plan, null, 2));
      setMsg("Research plan created. Review it, optionally upload documents, then start.");
    } catch (e: any) { setErr(e.message); } finally { setCreating(false); }
  }
  async function savePlan() {
    if (!projectId) return;
    setErr(""); setMsg("");
    try {
      const p = JSON.parse(planText);
      const r = await api.updatePlan(projectId, p);
      setPlan(r.plan); setPlanText(JSON.stringify(r.plan, null, 2)); setMsg("Plan updated.");
    } catch (e: any) { setErr("Invalid plan JSON or API error: " + e.message); }
  }
  async function onUpload(file?: File | null) {
    if (!file || !projectId) return;
    setUploading(true); setErr("");
    try {
      const d = await api.uploadDocument(projectId, file);
      setDocs(prev => [d, ...prev]); setMsg(`Uploaded ${d.name} (${d.chunks} chunks).`);
    } catch (e: any) { setErr(e.message); } finally { setUploading(false); }
  }
  async function start() {
    if (!projectId) return;
    setErr("");
    try { await api.start(projectId); router.push(`/research/${projectId}`); } catch (e: any) { setErr(e.message); }
  }

  return (
    <AppShell title="New Research">
      <div className="grid gap-6 xl:grid-cols-5">
        <div className="xl:col-span-3 space-y-6">
          <div className="rounded-2xl border border-ink-200 bg-white p-6 shadow-panel">
            <h2 className="text-lg font-semibold text-ink-900">Research request</h2>
            <p className="mt-1 text-sm text-ink-500">Describe the topic or objective. The agent will plan, search, verify evidence, and generate reports.</p>
            <label className="mt-5 block text-sm font-medium text-ink-800">Research question / objective</label>
            <textarea value={query} onChange={e => setQuery(e.target.value)} rows={5} placeholder="Example: Compare evidence on the impact of large language models on software developer productivity, including benefits, limitations, and contradictory findings." className="mt-2 w-full rounded-xl border border-ink-200 px-4 py-3 text-sm outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-100" />
            <div className="mt-4 grid gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-sm font-medium text-ink-800">Research depth</label>
                <select value={mode} onChange={e => setMode(e.target.value)} className="mt-2 w-full rounded-xl border border-ink-200 px-3 py-2.5 text-sm">
                  <option value="quick">Quick - focused search</option>
                  <option value="standard">Standard - multi-source verification</option>
                  <option value="deep">Deep - broader adaptive research</option>
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium text-ink-800">Citation style</label>
                <select value={citation} onChange={e => setCitation(e.target.value)} className="mt-2 w-full rounded-xl border border-ink-200 px-3 py-2.5 text-sm">
                  <option value="apa">APA</option><option value="ieee">IEEE</option><option value="harvard">Harvard</option>
                </select>
              </div>
            </div>
            <div className="mt-5 flex items-center gap-3">
              <button onClick={create} disabled={creating || query.trim().length < 5} className="inline-flex items-center gap-2 rounded-lg bg-brand-700 px-4 py-2.5 text-sm font-medium text-white hover:bg-brand-600 disabled:opacity-50">
                {creating ? <Loader2 size={16} className="animate-spin" /> : <Play size={16} />} Create research plan
              </button>
              <span className="text-xs text-ink-500">The plan is stored by the backend and can be edited before execution.</span>
            </div>
          </div>

          {plan && (
            <div className="rounded-2xl border border-ink-200 bg-white p-6 shadow-panel">
              <div className="flex items-center justify-between gap-4">
                <div>
                  <h2 className="text-lg font-semibold text-ink-900">Research plan</h2>
                  <p className="text-sm text-ink-500">Edit JSON to adjust subquestions, queries, or scope before starting.</p>
                </div>
                <button onClick={savePlan} className="rounded-lg border border-ink-200 px-3 py-2 text-sm hover:bg-ink-50">Save plan</button>
              </div>
              <textarea value={planText} onChange={e => setPlanText(e.target.value)} rows={16} className="mt-4 w-full rounded-xl border border-ink-200 bg-ink-50 px-4 py-3 font-mono text-xs leading-5 outline-none focus:border-brand-500" />
            </div>
          )}
        </div>

        <div className="space-y-6">
          <div className="rounded-2xl border border-ink-200 bg-white p-6 shadow-panel">
            <h3 className="font-semibold text-ink-900">Documents</h3>
            <p className="mt-1 text-sm text-ink-500">Upload PDF/DOCX/TXT/MD. Extracted text is chunked and used as evidence.</p>
            <label className={`mt-4 flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed px-4 py-8 text-center ${projectId ? "border-ink-300 hover:bg-ink-50" : "border-ink-200 opacity-60"}`}>
              <FileUp className="text-ink-400" />
              <span className="mt-2 text-sm font-medium text-ink-700">{uploading ? "Uploading..." : "Upload document"}</span>
              <span className="mt-1 text-xs text-ink-500">{projectId ? "PDF, DOCX, TXT, MD" : "Create the project first"}</span>
              <input type="file" className="hidden" accept=".pdf,.docx,.txt,.md" disabled={!projectId || uploading} onChange={e => onUpload(e.target.files?.[0])} />
            </label>
            <div className="mt-4 space-y-2">
              {docs.map(d => <div key={d.id} className="rounded-lg border border-ink-200 px-3 py-2 text-sm"><div className="font-medium text-ink-800 truncate">{d.name}</div><div className="text-xs text-ink-500">{d.chunks} chunks</div></div>)}
            </div>
          </div>
          <div className="rounded-2xl border border-ink-200 bg-white p-6 shadow-panel">
            <h3 className="font-semibold text-ink-900">Run</h3>
            <p className="mt-1 text-sm text-ink-500">Starts the real backend pipeline. Progress is logged live.</p>
            <button onClick={start} disabled={!projectId} className="mt-4 inline-flex w-full items-center justify-center gap-2 rounded-lg bg-ink-900 px-4 py-2.5 text-sm font-medium text-white hover:bg-ink-800 disabled:opacity-50"><Play size={16} /> Start research</button>
            {projectId && <p className="mt-3 text-xs text-ink-500">Project ID: {projectId}</p>}
          </div>
          {msg && <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{msg}</div>}
          {err && <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">{err}</div>}
        </div>
      </div>
    </AppShell>
  );
}
