from fastapi import FastAPI, BackgroundTasks, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse, PlainTextResponse
from pydantic import BaseModel, Field
from typing import Optional, List, Any
import asyncio, json, shutil, os
from pathlib import Path
from . import db, pipeline, report, rag
from .core import config
from .core.security import safe_filename
from .providers.search import default_providers, configured_provider_names
from .providers.llm import get_llm
from .document_processing import extract_text, chunk_pages

from collections import defaultdict
import time as _time

app = FastAPI(title="Deep Research Autonomous AI Agent", version="0.2.0")
app.add_middleware(CORSMiddleware, allow_origins=config.ALLOW_ORIGINS or ["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
PROVIDERS = default_providers  # override in tests

# Simple in-memory rate limit (per IP). Good enough for local/single-node use.
_RATE = defaultdict(list)
_RATE_LIMIT = int(os.getenv("DRA_RATE_LIMIT", "120"))  # requests
_RATE_WINDOW = 60  # seconds

@app.middleware("http")
async def rate_limit(request, call_next):
    ip = request.client.host if request.client else "unknown"
    now = _time.time()
    bucket = _RATE[ip]
    _RATE[ip] = [t for t in bucket if now - t < _RATE_WINDOW]
    if len(_RATE[ip]) >= _RATE_LIMIT:
        from fastapi.responses import JSONResponse
        return JSONResponse({"detail": "Rate limit exceeded. Try again shortly."}, status_code=429)
    _RATE[ip].append(now)
    return await call_next(request)


class CreateReq(BaseModel):
    query: str = Field(min_length=5, max_length=2000)
    mode: str = Field("standard", pattern="^(quick|standard|deep)$")
    citation: str = Field("apa", pattern="^(apa|ieee|harvard)$")
    options: dict = Field(default_factory=dict)

class PlanUpdate(BaseModel):
    plan: dict

def _get(pid):
    p = db.project(pid)
    if not p: raise HTTPException(404, "project not found")
    return p

@app.get("/api/health")
def health(): return {"ok": True}

@app.get("/api/settings")
def settings():
    llm = get_llm()
    return {
        "llm_provider": llm.name,
        "llm_available": llm.available(),
        "search_providers": configured_provider_names(),
        "modes": config.MODES,
        "default_citation": "apa",
        "max_upload_mb": config.MAX_UPLOAD_MB,
        "storage": str(config.STORAGE),
        "features": {
            "pdf_upload": True, "docx_upload": True, "ocr": _ocr_available(), "chromadb": _chroma_available(),
            "background_jobs": True, "sse_progress": True, "exports": ["docx", "pptx", "pdf", "md"],
        },
        "keys_configured": {
            "openai": bool(config.OPENAI_API_KEY), "gemini": bool(config.GEMINI_API_KEY),
            "tavily": bool(config.TAVILY_API_KEY), "brave": bool(config.BRAVE_API_KEY), "serper": bool(config.SERPER_API_KEY),
        }
    }

def _ocr_available():
    try:
        import pytesseract; return True
    except Exception: return False

def _chroma_available():
    try:
        import chromadb; return True
    except Exception: return False

@app.post("/api/research/create")
def create(r: CreateReq):
    pid = db.create_project(r.query, r.mode, r.citation, options=r.options)
    db.set_plan(pid, pipeline.make_plan(r.query, r.mode))
    db.log(pid, "planning", "initial plan created (review before start)")
    return {"id": pid, "plan": db.project(pid)["plan"], "project": db.project(pid)}

@app.post("/api/research/{pid}/plan")
def update_plan(pid: int, body: PlanUpdate):
    _get(pid)
    plan = body.plan or {}
    # basic shape validation
    plan.setdefault("topic", _get(pid)["query"])
    plan.setdefault("queries", []); plan.setdefault("subquestions", [])
    plan.setdefault("source_categories", []); plan.setdefault("completion", "manual plan")
    db.set_plan(pid, plan); db.log(pid, "planning", "plan updated by user")
    return {"id": pid, "plan": db.project(pid)["plan"]}

@app.post("/api/research/{pid}/start")
def start(pid: int, bg: BackgroundTasks):
    p = _get(pid)
    if p["status"] == "running": return {"id": pid, "status": "running"}
    db.set_status(pid, "queued"); db.log(pid, "status", "queued for execution")
    bg.add_task(pipeline.run, pid, PROVIDERS()); return {"id": pid, "status": "queued"}

@app.get("/api/research/history")
def history(): return db.history()

@app.get("/api/research/{pid}")
def get_project(pid: int):
    p = _get(pid)
    return {**p, "sources_count": len(db.load_all(pid, "sources")), "claims_count": len(db.load_all(pid, "claims")),
            "contradictions_count": len(db.load_all(pid, "contradictions")), "documents": db.list_documents(pid)}

@app.get("/api/research/{pid}/status")
def status(pid: int): p = _get(pid); return {"id": pid, "status": p["status"]}

@app.get("/api/research/{pid}/progress")
def progress(pid: int): _get(pid); return db.logs(pid)

@app.get("/api/research/{pid}/logs")
def logs(pid: int): return progress(pid)

@app.get("/api/research/{pid}/progress/stream")
async def stream(pid: int):
    _get(pid)
    async def gen():
        sent = 0
        while True:
            L = db.logs(pid)
            for l in L[sent:]: yield f"data: {json.dumps(l)}\n\n"
            sent = len(L)
            if db.project(pid)["status"] in ("completed", "completed_no_sources", "failed"): break
            await asyncio.sleep(1)
        yield f"data: {json.dumps({'stage':'end','status': db.project(pid)['status']})}\n\n"
    return StreamingResponse(gen(), media_type="text/event-stream")

for name, table in (("sources", "sources"), ("evidence", "claims"), ("findings", "claims"), ("contradictions", "contradictions")):
    def _make(t):
        def handler(pid: int): _get(pid); return db.load_all(pid, t)
        return handler
    app.get(f"/api/research/{{pid}}/{name}")(_make(table))

@app.get("/api/research/{pid}/documents")
def list_docs(pid: int): _get(pid); return db.list_documents(pid)

@app.post("/api/documents/upload")
async def upload_document(project_id: int = Form(...), file: UploadFile = File(...)):
    _get(project_id)
    name = safe_filename(file.filename or "upload")
    ext = Path(name).suffix.lower()
    if ext not in {".pdf", ".docx", ".txt", ".md"}:
        raise HTTPException(400, "Supported formats: PDF, DOCX, TXT, MD")
    content = await file.read()
    max_bytes = config.MAX_UPLOAD_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(400, f"File too large (max {config.MAX_UPLOAD_MB} MB)")
    dest_dir = config.STORAGE / "uploads" / str(project_id)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / name
    # avoid overwrite
    i = 1
    while dest.exists():
        dest = dest_dir / f"{dest.stem}_{i}{dest.suffix}"; i += 1
    dest.write_bytes(content)
    try:
        extracted = extract_text(dest)
    except Exception as e:
        dest.unlink(missing_ok=True)
        raise HTTPException(400, f"Could not extract document: {e}")
    meta = extracted.get("meta", {}); meta["pages"] = len(extracted.get("pages", [])); meta["chars"] = len(extracted.get("text", ""))
    doc_id = db.add_document(project_id, name, dest, ext.lstrip('.'), meta)
    chunks = chunk_pages(extracted.get("pages", []))
    rag.index_document(project_id, doc_id, chunks)
    db.log(project_id, "document", f"uploaded {name} ({meta['pages']} pages, {len(chunks)} chunks)")
    return {"id": doc_id, "project_id": project_id, "name": name, "meta": meta, "chunks": len(chunks)}

@app.get("/api/documents/{doc_id}")
def get_document(doc_id: int):
    d = db.get_document(doc_id)
    if not d: raise HTTPException(404, "document not found")
    # don't expose absolute server path beyond filename
    return {k: v for k, v in d.items() if k != "path"}

@app.get("/api/documents/{doc_id}/chunks")
def get_document_chunks(doc_id: int):
    d = db.get_document(doc_id)
    if not d: raise HTTPException(404, "document not found")
    return db.load_chunks(d["project_id"], document_id=doc_id)

@app.post("/api/research/{pid}/rag/query")
def rag_query(pid: int, body: dict):
    _get(pid)
    q = (body or {}).get("query", "")
    if not q: raise HTTPException(400, "query required")
    top_k = int((body or {}).get("top_k", 6))
    return {"query": q, "results": rag.retrieve(pid, q, top_k=top_k)}

@app.get("/api/research/{pid}/report")
def get_report(pid: int, fmt: str = "md"):
    _get(pid)
    if fmt == "json":
        p, S, C, sec = report.build(pid)
        return {"project": p, "sources": S, "claims": C, "contradictions": db.load_all(pid, "contradictions"), "sections": sec}
    return PlainTextResponse(report.to_markdown(pid))

@app.post("/api/reports/{pid}/export")
def export(pid: int, fmt: str = "docx"):
    _get(pid); d = config.STORAGE / "reports" / str(pid); d.mkdir(parents=True, exist_ok=True)
    fn = {"docx": report.to_docx, "pptx": report.to_pptx, "pdf": report.to_pdf}.get(fmt)
    if fmt == "md":
        path = d / "report.md"; path.write_text(report.to_markdown(pid), encoding="utf-8"); return FileResponse(path, filename=path.name)
    if fmt == "json":
        path = d / "report.json"; p, S, C, sec = report.build(pid)
        path.write_text(json.dumps({"project": p, "sources": S, "claims": C, "contradictions": db.load_all(pid, "contradictions"), "sections": sec}, indent=2), encoding="utf-8")
        return FileResponse(path, filename=path.name)
    if not fn: raise HTTPException(400, "fmt must be docx|pptx|pdf|md|json")
    path = d / f"report.{fmt}"; fn(pid, path); return FileResponse(path, filename=path.name)

@app.post("/api/presentations/{pid}/generate")
def generate_presentation(pid: int):
    return export(pid, fmt="pptx")

@app.post("/api/research/{pid}/continue")
def cont(pid: int, bg: BackgroundTasks):
    _get(pid); db.set_status(pid, "queued"); db.log(pid, "status", "resumed/continued")
    bg.add_task(pipeline.run, pid, PROVIDERS()); return {"id": pid, "status": "resumed"}

@app.delete("/api/research/{pid}")
def delete(pid: int): _get(pid); db.delete(pid); return {"deleted": pid}
