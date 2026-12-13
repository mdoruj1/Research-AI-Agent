# Deep Research Autonomous AI Agent

Evidence-first, modular research platform (local-first). It plans research, searches multiple academic/web providers, ingests uploaded documents, extracts source-bound claims, cross-verifies evidence, records contradictions, and exports citation-backed reports/presentations.

## What is implemented

### Backend (FastAPI)
- Real research pipeline with persisted state and live logs (SSE + polling endpoint).
- Rule-based planning by default; optional LLM planning/synthesis adapters for OpenAI/Gemini (env-configured, never used as evidence).
- Search adapters: OpenAlex, arXiv, Crossref, Semantic Scholar, PubMed; Tavily/Brave enabled when keys are configured.
- Document upload + extraction: PDF/DOCX/TXT/MD, page-aware chunking, optional OCR hook (pytesseract/Tesseract), RAG query endpoint (keyword overlap; ChromaDB used when installed).
- Evidence model: claims are extracted from retrieved source text/passages and stored with source IDs, passages, locations, and verification status.
- Verification: supports/contradicts across non-duplicate sources; syndicated identical text is not treated as independent corroboration.
- Contradiction analysis: preserves both sides and records a hedged explanation.
- Exports: Markdown, JSON, DOCX, PDF, PPTX (includes status chart).
- Project APIs: create/plan update/start/continue/status/progress/history/delete.
- Basic safeguards: env-only secrets, upload size/type checks, filename sanitization, simple in-memory rate limit, CORS config.

### Frontend (Next.js + TypeScript + Tailwind)
- Dashboard, New Research workspace (plan review/edit + upload), Live project workspace (Overview/logs, Findings, Sources, Contradictions, Report preview, Documents + RAG query), History, Settings.
- Real backend integration (no hardcoded fake research results). Progress view renders backend log events.
- Export buttons for MD/DOCX/PDF/PPTX/JSON.

## Quick start

### 1) Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
API docs: http://localhost:8000/docs

### 2) Frontend
```bash
cd frontend
npm install
cp .env.example .env.local   # Windows: copy .env.example .env.local
npm run dev
```
UI: http://localhost:3000

## Environment variables
Copy `.env.example` to `.env` and fill values locally (or set env vars). `.env` is gitignored; never commit real keys.

- `OPENAI_API_KEY` / `GEMINI_API_KEY` - optional LLM planning/synthesis.
- `TAVILY_API_KEY` / `BRAVE_API_KEY` / `SERPER_API_KEY` - optional web search providers.
- `DRA_LLM_PROVIDER=auto|openai|gemini|none`
- `DRA_ALLOW_ORIGINS` - frontend origins for CORS.

If API keys were ever exposed in chat/logs, rotate them before use.

## Tests
```bash
cd backend
python -m pytest -q
```
Tests use mock/static providers and no paid APIs.

## Docker (basic)
```bash
docker compose up --build
```

## Known limitations / honest status
- Claims are extracted from retrieved abstracts/snippets and uploaded document text. Full-text PDF fetching from paywalled sources is not implemented (and should not bypass paywalls).
- Verification is heuristic (numeric + textual overlap), not a substitute for human scholarly review.
- RAG is local keyword-overlap by default; ChromaDB/embeddings are optional.
- No multi-user auth/SSO; simple rate limit only (single-node). For multi-user deployment add proper auth, DB migrations, and a job queue (Celery/Redis).
- SQLAlchemy/PostgreSQL not wired; SQLite is used for local persistence.
- Live web search quality depends on provider availability/rate limits.

## Project structure
See `docs/architecture.md` and `docs/api.md`.
