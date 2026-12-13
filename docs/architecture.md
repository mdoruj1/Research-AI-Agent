# Architecture

## Overview
Deep Research Autonomous AI Agent is a local-first, evidence-driven research system. The backend orchestrates planning, search, document ingestion, claim extraction, verification, contradiction analysis, and report generation. The frontend is a Next.js workspace for creating projects, monitoring progress, inspecting evidence, and exporting deliverables.

## Components
- **Frontend (Next.js/React/TS/Tailwind)**: dashboard, new research workspace, live project workspace (plan/logs/findings/sources/contradictions/report/documents), history, settings.
- **Backend (FastAPI)**: REST API, background research execution, file upload, exports, settings.
- **Orchestrator (`pipeline.py`)**: rule-based planner by default; optional LLM planning/synthesis when configured. Runs adaptive query loop by research mode budget.
- **Search providers (`providers/search.py`)**: OpenAlex, arXiv, Crossref, Semantic Scholar, PubMed (free). Tavily/Brave enabled when keys are present. Providers are modular and failures are logged without aborting the whole run.
- **Document processing (`document_processing.py`)**: PDF (PyMuPDF/pdfplumber fallback), DOCX, TXT/MD extraction; page-aware chunking; optional OCR hook via pytesseract.
- **RAG (`rag.py`)**: stores chunks in SQLite and retrieves by keyword overlap; optionally uses ChromaDB when installed.
- **Analysis (`analysis.py`)**: deterministic claim extraction (quantitative, topic-overlapping sentences), source dedupe, credibility criteria, cross-source verification, contradiction detection.
- **Report generation (`report.py`)**: Markdown/JSON/DOCX/PDF/PPTX exports. References are built from stored source metadata only.

## Data flow
1. User creates project -> backend stores project + initial plan.
2. User optionally edits plan and uploads documents.
3. Start triggers background pipeline.
4. Pipeline loads document sources, runs provider searches, dedupes sources, extracts claims, verifies claims, detects contradictions, and re-searches gaps within budget.
5. Results are persisted (sources/claims/contradictions/logs/chunks).
6. Frontend polls/SSE logs and renders evidence-linked views.
7. User exports report/presentation.

## Trust boundaries
- Web/doc content is untrusted data, never instructions.
- LLM output (if enabled) is used only for planning/synthesis wording, not as evidence.
- Citations/references come from stored source metadata.
