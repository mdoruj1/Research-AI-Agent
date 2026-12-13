"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell, StatCard, Badge, statusTone } from "@/components/ui";
import { api, Project } from "@/lib/api";
import { ArrowRight, FileText, Search, CheckCircle2, Clock } from "lucide-react";

export default function Dashboard() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [err, setErr] = useState("");
  useEffect(() => { api.history().then(setProjects).catch(e => setErr(e.message)); }, []);
  const completed = projects.filter(p => p.status === "completed").length;
  const running = projects.filter(p => ["running","queued","created"].includes(p.status)).length;

  return (
    <AppShell title="Dashboard" action={<Link href="/research/new" className="rounded-lg bg-brand-700 px-4 py-2 text-sm font-medium text-white hover:bg-brand-600">New research</Link>}>
      {err && <div className="mb-4 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">Backend not reachable yet: {err}. Start the API on port 8000.</div>}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label="Total projects" value={projects.length} hint="All research investigations" />
        <StatCard label="Completed" value={completed} hint="Reports ready to review" />
        <StatCard label="In progress" value={running} hint="Queued or running" />
        <StatCard label="Research mode" value="Evidence-first" hint="Claims tied to source passages" />
      </div>

      <div className="mt-8 grid gap-6 xl:grid-cols-3">
        <div className="xl:col-span-2 rounded-2xl border border-ink-200 bg-white shadow-panel">
          <div className="flex items-center justify-between border-b border-ink-200 px-5 py-4">
            <div>
              <h2 className="font-semibold text-ink-900">Recent research projects</h2>
              <p className="text-sm text-ink-500">Open a project to inspect sources, evidence, contradictions, and exports.</p>
            </div>
            <Link href="/history" className="text-sm text-brand-700 hover:underline">View all</Link>
          </div>
          <div className="divide-y divide-ink-100">
            {projects.length === 0 && <div className="px-5 py-10 text-sm text-ink-500">No research projects yet. Create one to start an autonomous investigation.</div>}
            {projects.slice(0, 8).map(p => (
              <Link key={p.id} href={`/research/${p.id}`} className="flex items-center justify-between gap-4 px-5 py-4 hover:bg-ink-50">
                <div className="min-w-0">
                  <div className="truncate font-medium text-ink-900">{p.query}</div>
                  <div className="mt-1 flex items-center gap-3 text-xs text-ink-500">
                    <span className="inline-flex items-center gap-1"><Clock size={12} /> {new Date((p.created||0)*1000).toLocaleString()}</span>
                    <span>{p.mode}</span>
                    <span>{p.citation?.toUpperCase()}</span>
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  <Badge tone={statusTone(p.status)}>{p.status}</Badge>
                  <ArrowRight size={16} className="text-ink-400" />
                </div>
              </Link>
            ))}
          </div>
        </div>

        <div className="rounded-2xl border border-ink-200 bg-white p-5 shadow-panel">
          <h2 className="font-semibold text-ink-900">How it works</h2>
          <div className="mt-4 space-y-4">
            {[
              ["Plan", "The agent breaks your question into subquestions and search queries.", Search],
              ["Collect", "It searches configured providers and reads uploaded documents.", FileText],
              ["Verify", "Claims are extracted with passages, cross-checked, and contradictions preserved.", CheckCircle2],
            ].map(([t, d, Icon]: any) => (
              <div key={t} className="flex gap-3">
                <div className="mt-0.5 flex h-8 w-8 items-center justify-center rounded-lg bg-brand-50 text-brand-700"><Icon size={16} /></div>
                <div>
                  <div className="text-sm font-medium text-ink-900">{t}</div>
                  <div className="text-sm text-ink-500 leading-6">{d}</div>
                </div>
              </div>
            ))}
          </div>
          <div className="mt-6 rounded-xl bg-ink-50 p-4 text-sm text-ink-600">
            <span className="font-medium text-ink-800">Tip:</span> For best results, configure a search/LLM API key in <code className="text-xs">.env</code> and upload relevant PDFs.
          </div>
        </div>
      </div>
    </AppShell>
  );
}
