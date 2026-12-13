# Workflow

1. **Create**: user submits query, mode, citation style. Backend creates a project and rule-based plan.
2. **Review plan**: user can edit subquestions/queries via API/UI before execution.
3. **Upload documents** (optional): PDFs/DOCX/TXT/MD are extracted, chunked, indexed for retrieval, and included as document evidence sources.
4. **Run**: backend executes stages and logs real events.
   - planning
   - document loading
   - provider searches (adaptive per uncovered subquestion)
   - dedupe + credibility assessment
   - claim extraction (source-bound passages)
   - cross-source verification
   - contradiction analysis
   - optional LLM synthesis (labelled, non-evidence)
5. **Inspect**: UI shows sources, claims/passages, contradictions, and logs.
6. **Export**: DOCX/PDF/PPTX/MD/JSON generated from stored project data.
7. **Continue**: re-run/continue to gather more evidence within budgets.
