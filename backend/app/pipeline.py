"""Orchestrated research loop: plan -> search -> extract -> verify -> contradictions -> gap check -> (repeat).
Every stage logs real state to the DB."""
import re
from . import db, analysis, rag
from .core.config import MODES
from .providers.llm import plan_with_llm, synthesize_summary

def make_plan(query, mode):
    """Rule-based planner (works with no LLM key). LLM adapter can replace/augment this."""
    b = MODES[mode]
    topic = " ".join(w for w in re.findall(r"[A-Za-z0-9\-]+", query)) or query.strip()
    angles = ["", "statistics", "evidence study", "systematic review", "limitations criticism", "trends", "survey results", "meta-analysis"]
    qs = [f"{topic} {a}".strip() for a in angles[:b["queries"]]]
    subs = [f"What does the evidence say about {topic}?",
            f"What quantitative findings exist for {topic}?",
            f"Where do studies on {topic} disagree or show limitations?"]
    return {"topic": topic, "mode": mode, "subquestions": subs, "queries": qs,
            "source_categories": ["academic", "preprint", "web", "uploaded_documents"],
            "completion": "all subquestions covered or iteration budget reached"}

def _plan(query, mode):
    p = plan_with_llm(query, mode)
    if p:
        # enforce budgets/shape
        b = MODES[mode]
        p["queries"] = list(p.get("queries") or [])[:b["queries"]] or make_plan(query, mode)["queries"]
        p["subquestions"] = list(p.get("subquestions") or [])[:6] or make_plan(query, mode)["subquestions"]
        p["mode"] = mode
        p["planner"] = "llm"
        return p
    p = make_plan(query, mode); p["planner"] = "rule_based"; return p

def _document_sources(pid):
    """Turn uploaded document chunks into source-like records so they flow through evidence pipeline."""
    docs = db.list_documents(pid)
    out = []
    for d in docs:
        chunks = db.load_chunks(pid, document_id=d["id"])
        text = "\n".join(c["text"] for c in chunks)[:12000]
        if not text.strip(): continue
        out.append({
            "title": d["name"], "url": f"local://document/{d['id']}", "doi": None,
            "authors": [d.get("meta", {}).get("author", "Uploaded document")] if d.get("meta", {}).get("author") else ["Uploaded document"],
            "date": d.get("meta", {}).get("date"), "abstract": text, "kind": "uploaded_document",
            "peer_reviewed": False, "provider": "upload", "document_id": d["id"],
        })
    return out

def run(pid, providers):
    p = db.project(pid); mode = p["mode"]; b = MODES[mode]
    try:
        db.set_status(pid, "running")
        plan = p.get("plan") or _plan(p["query"], mode)
        db.set_plan(pid, plan)
        db.log(pid, "planning", f"planner={plan.get('planner','rule_based')}; {len(plan.get('queries',[]))} queries, {len(plan.get('subquestions',[]))} subquestions")

        sources, claims, used = [], [], set()
        # include uploaded documents as sources first
        doc_sources = _document_sources(pid)
        if doc_sources:
            sources.extend(doc_sources)
            db.log(pid, "documents", f"loaded {len(doc_sources)} uploaded document(s) as evidence sources")

        queries = list(plan.get("queries", []))
        for it in range(b["iterations"]):
            for q in queries:
                if q in used: continue
                used.add(q)
                for prov in providers:
                    try:
                        res = prov.search(q, b["max_results"])
                        db.log(pid, "search", f"{prov.name}: '{q}' -> {len(res)} results")
                        sources = analysis.dedupe_sources(sources + res)
                    except Exception as e:  # graceful fallback
                        db.log(pid, "search", f"{prov.name} FAILED for '{q}': {e}")
            # assign ids and credibility
            for i, s in enumerate(sources, 1):
                s["id"] = i; s["credibility"] = analysis.credibility(s)
            # extract claims from abstracts/text
            claims = []
            for s in sources:
                loc = f"document:{s.get('document_id')}" if s.get("document_id") else "abstract"
                claims.extend(analysis.extract_claims(s["id"], s.get("abstract", ""), plan.get("topic", p["query"]), loc=loc))
            db.log(pid, "evidence", f"iteration {it+1}: {len(sources)} unique sources, {len(claims)} claims")
            claims, contras = analysis.verify(claims, sources)
            gaps = analysis.coverage_gaps(plan.get("subquestions", []), claims, sources)
            db.log(pid, "verification", f"{len(contras)} contradictions, {len(gaps)} uncovered subquestions")
            if not gaps: break
            queries = [f"{g.rstrip('?')} data evidence" for g in gaps]  # adaptive

        # final scoring pass
        for i, s in enumerate(sources, 1): s["id"] = i; s["credibility"] = analysis.credibility(s)
        claims = []
        for s in sources:
            loc = f"document:{s.get('document_id')}" if s.get("document_id") else "abstract"
            claims.extend(analysis.extract_claims(s["id"], s.get("abstract", ""), plan.get("topic", p["query"]), loc=loc))
        claims, contras = analysis.verify(claims, sources)
        for n, c in enumerate(claims, 1): c["id"] = n

        # optional LLM synthesis (never evidence, only narrative)
        summary = synthesize_summary(p["query"], [c["claim"] for c in claims[:20]], [x["disagreement"] for x in contras[:10]])
        if summary:
            plan["llm_summary"] = summary
            db.set_plan(pid, plan)
            db.log(pid, "synthesis", "LLM summary generated from extracted findings (not used as evidence)")

        db.save_all(pid, "sources", sources); db.save_all(pid, "claims", claims); db.save_all(pid, "contradictions", contras)
        db.set_status(pid, "completed" if sources else "completed_no_sources")
        db.log(pid, "done", "research finished")
    except Exception as e:
        db.set_status(pid, "failed"); db.log(pid, "error", repr(e)); raise
