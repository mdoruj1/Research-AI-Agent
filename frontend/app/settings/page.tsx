"use client";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/ui";
import { api } from "@/lib/api";

export default function SettingsPage() {
  const [s, setS] = useState<any>(null);
  const [err, setErr] = useState("");
  useEffect(() => { api.settings().then(setS).catch(e=>setErr(e.message)); }, []);
  return (
    <AppShell title="Settings">
      {err && <div className="mb-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">{err}</div>}
      <div className="grid gap-6 xl:grid-cols-2">
        <div className="rounded-2xl border border-ink-200 bg-white p-6 shadow-panel">
          <h2 className="font-semibold text-ink-900">Configuration status</h2>
          <p className="mt-1 text-sm text-ink-500">Secrets are read from environment variables and never exposed by the API.</p>
          <div className="mt-4 space-y-3 text-sm">
            {s && <>
              <Row label="LLM provider" value={`${s.llm_provider} (${s.llm_available ? 'available' : 'not configured'})`} />
              <Row label="Search providers" value={(s.search_providers||[]).join(', ')} />
              <Row label="Max upload size" value={`${s.max_upload_mb} MB`} />
              <Row label="OCR available" value={s.features?.ocr ? 'Yes' : 'No (install pytesseract + Tesseract)'} />
              <Row label="ChromaDB available" value={s.features?.chromadb ? 'Yes' : 'No (keyword fallback active)'} />
              <Row label="Exports" value={(s.features?.exports||[]).join(', ')} />
            </>}
          </div>
        </div>
        <div className="rounded-2xl border border-ink-200 bg-white p-6 shadow-panel">
          <h2 className="font-semibold text-ink-900">API keys (set in .env)</h2>
          <p className="mt-1 text-sm text-ink-500">Configure keys in <code>backend/.env</code> or environment variables. Restart backend after changes.</p>
          <div className="mt-4 space-y-3 text-sm">
            {s && Object.entries(s.keys_configured || {}).map(([k,v]: any) => (
              <Row key={k} label={k} value={v ? 'Configured' : 'Not set'} />
            ))}
          </div>
          <div className="mt-6 rounded-xl bg-ink-50 p-4 text-xs text-ink-600 leading-6">
            <div className="font-medium text-ink-800 mb-1">Environment variables</div>
            OPENAI_API_KEY, GEMINI_API_KEY, TAVILY_API_KEY, BRAVE_API_KEY, DRA_LLM_PROVIDER, DRA_LLM_MODEL, DRA_DB, DRA_STORAGE, DRA_MAX_UPLOAD_MB, DRA_RATE_LIMIT, DRA_ALLOW_ORIGINS
          </div>
        </div>
        <div className="rounded-2xl border border-ink-200 bg-white p-6 shadow-panel xl:col-span-2">
          <h2 className="font-semibold text-ink-900">Research modes</h2>
          <div className="mt-4 grid gap-4 md:grid-cols-3">
            {s && Object.entries(s.modes || {}).map(([name, cfg]: any) => (
              <div key={name} className="rounded-xl border border-ink-200 p-4">
                <div className="font-medium capitalize text-ink-900">{name}</div>
                <div className="mt-2 text-sm text-ink-600">Queries: {cfg.queries}</div>
                <div className="text-sm text-ink-600">Results/query: {cfg.max_results}</div>
                <div className="text-sm text-ink-600">Iterations: {cfg.iterations}</div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </AppShell>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return <div className="flex items-center justify-between gap-4 border-b border-ink-100 pb-2"><span className="text-ink-500">{label}</span><span className="font-medium text-ink-800 text-right">{value}</span></div>;
}
