# API

Base URL: `http://localhost:8000`

## Health / settings
- `GET /api/health`
- `GET /api/settings` - non-secret config status.

## Research projects
- `POST /api/research/create` `{query, mode, citation, options?}` -> creates project and returns plan.
- `POST /api/research/{id}/plan` `{plan}` -> update plan before start.
- `POST /api/research/{id}/start` -> queue background run.
- `POST /api/research/{id}/continue` -> resume/re-run with existing state.
- `GET /api/research/history`
- `GET /api/research/{id}`
- `GET /api/research/{id}/status`
- `GET /api/research/{id}/progress`
- `GET /api/research/{id}/progress/stream` (SSE)
- `GET /api/research/{id}/sources`
- `GET /api/research/{id}/evidence` (claims)
- `GET /api/research/{id}/findings` (alias)
- `GET /api/research/{id}/contradictions`
- `GET /api/research/{id}/report?fmt=md|json`
- `DELETE /api/research/{id}`

## Documents / RAG
- `POST /api/documents/upload` multipart form: `project_id`, `file` (PDF/DOCX/TXT/MD)
- `GET /api/research/{id}/documents`
- `GET /api/documents/{doc_id}`
- `GET /api/documents/{doc_id}/chunks`
- `POST /api/research/{id}/rag/query` `{query, top_k?}`

## Exports
- `POST /api/reports/{id}/export?fmt=docx|pptx|pdf|md|json`
- `POST /api/presentations/{id}/generate`
