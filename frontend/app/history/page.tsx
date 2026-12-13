"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell, Badge, statusTone } from "@/components/ui";
import { api, Project } from "@/lib/api";
import { ArrowRight, Trash2 } from "lucide-react";

export default function HistoryPage() {
  const [items, setItems] = useState<Project[]>([]);
  const [err, setErr] = useState("");
  const load = () => api.history().then(setItems).catch(e=>setErr(e.message));
  useEffect(() => { load(); }, []);
  return (
    <AppShell title="Research History">
      {err && <div className="mb-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">{err}</div>}
      <div className="rounded-2xl border border-ink-200 bg-white shadow-panel overflow-hidden">
        <div className="border-b border-ink-200 px-5 py-4">
          <h2 className="font-semibold text-ink-900">Saved research projects</h2>
          <p className="text-sm text-ink-500">Reopen, continue, or delete previous investigations.</p>
        </div>
        <div className="divide-y divide-ink-100">
          {items.length === 0 && <div className="px-5 py-10 text-sm text-ink-500">No projects yet.</div>}
          {items.map(p => (
            <div key={p.id} className="flex items-center justify-between gap-4 px-5 py-4 hover:bg-ink-50">
              <Link href={`/research/${p.id}`} className="min-w-0 flex-1">
                <div className="truncate font-medium text-ink-900">{p.query}</div>
                <div className="mt-1 text-xs text-ink-500">#{p.id} • {p.mode} • {String(p.citation||'').toUpperCase()} • {new Date((p.created||0)*1000).toLocaleString()}</div>
              </Link>
              <div className="flex items-center gap-3">
                <Badge tone={statusTone(p.status)}>{p.status}</Badge>
                <button onClick={async()=>{ if(confirm('Delete this project?')){ await api.deleteProject(p.id); load(); } }} className="rounded-md p-2 text-ink-400 hover:bg-rose-50 hover:text-rose-600"><Trash2 size={15} /></button>
                <Link href={`/research/${p.id}`} className="text-ink-400 hover:text-ink-700"><ArrowRight size={16} /></Link>
              </div>
            </div>
          ))}
        </div>
      </div>
    </AppShell>
  );
}
