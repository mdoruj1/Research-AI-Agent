export const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
    cache: 'no-store',
  });
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try { const j = await res.json(); msg = j.detail || j.message || msg; } catch {}
    throw new Error(msg);
  }
  const ct = res.headers.get('content-type') || '';
  if (ct.includes('application/json')) return res.json();
  return (await res.text()) as unknown as T;
}

export type Project = { id: number; query: string; mode: string; citation: string; status: string; created: number; updated?: number; plan?: any; options?: any; };
export type Source = { id: number; title: string; url?: string; doi?: string; authors?: string[]; date?: string; abstract?: string; kind?: string; peer_reviewed?: boolean; provider?: string; credibility?: { level: string; criteria: string[] } };
export type Claim = { id: number; source_id: number; claim: string; passage: string; location?: string; status: string; supporting?: number[]; conflicting?: number[]; numbers?: string[] };
export type Contradiction = { claim_a: string; source_a: number; claim_b: string; source_b: number; disagreement: string; possible_explanation: string; assessment: string; passage_a?: string; passage_b?: string };
export type Log = { ts: number; stage: string; msg: string };
export type Doc = { id: number; name: string; kind: string; meta: any; created: number };

export const api = {
  health: () => req<any>('/api/health'),
  settings: () => req<any>('/api/settings'),
  createResearch: (body: { query: string; mode: string; citation: string; options?: any }) => req<{id:number;plan:any;project:Project}>('/api/research/create', { method: 'POST', body: JSON.stringify(body) }),
  updatePlan: (id: number, plan: any) => req<any>(`/api/research/${id}/plan`, { method: 'POST', body: JSON.stringify({ plan }) }),
  start: (id: number) => req<any>(`/api/research/${id}/start`, { method: 'POST' }),
  continueRun: (id: number) => req<any>(`/api/research/${id}/continue`, { method: 'POST' }),
  project: (id: number) => req<Project & {sources_count:number;claims_count:number;contradictions_count:number;documents:Doc[]}>(`/api/research/${id}`),
  status: (id: number) => req<{id:number;status:string}>(`/api/research/${id}/status`),
  progress: (id: number) => req<Log[]>(`/api/research/${id}/progress`),
  sources: (id: number) => req<Source[]>(`/api/research/${id}/sources`),
  evidence: (id: number) => req<Claim[]>(`/api/research/${id}/evidence`),
  contradictions: (id: number) => req<Contradiction[]>(`/api/research/${id}/contradictions`),
  report: (id: number) => req<string>(`/api/research/${id}/report`),
  history: () => req<Project[]>('/api/research/history'),
  deleteProject: (id: number) => req<any>(`/api/research/${id}`, { method: 'DELETE' }),
  documents: (id: number) => req<Doc[]>(`/api/research/${id}/documents`),
  uploadDocument: async (projectId: number, file: File) => {
    const fd = new FormData();
    fd.append('project_id', String(projectId));
    fd.append('file', file);
    const res = await fetch(`${API_BASE}/api/documents/upload`, { method: 'POST', body: fd });
    if (!res.ok) { let msg='Upload failed'; try { const j=await res.json(); msg=j.detail||msg; } catch {} throw new Error(msg); }
    return res.json();
  },
  exportUrl: (id: number, fmt: string) => `${API_BASE}/api/reports/${id}/export?fmt=${fmt}`,
  ragQuery: (id: number, query: string) => req<any>(`/api/research/${id}/rag/query`, { method: 'POST', body: JSON.stringify({ query, top_k: 6 }) }),
};

export function streamProgress(id: number, onEvent: (e: any) => void, onDone?: () => void) {
  const es = new EventSource(`${API_BASE}/api/research/${id}/progress/stream`);
  es.onmessage = (ev) => {
    try { const data = JSON.parse(ev.data); onEvent(data); if (data.stage === 'end') { es.close(); onDone?.(); } } catch {}
  };
  es.onerror = () => { /* keep simple; caller can poll */ };
  return () => es.close();
}
