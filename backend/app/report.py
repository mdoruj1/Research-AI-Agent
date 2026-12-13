"""Report/presentation generation. References are built ONLY from stored sources."""
from pathlib import Path
from . import db

def _ref(s, style, n=None):
    au = ", ".join(s.get("authors") or []) or "Author not available"
    yr = (s.get("date") or "n.d.")[:4]
    doi = s.get("doi")
    link = f"https://doi.org/{doi}" if doi else s.get("url") or "URL not available"
    title = s.get("title") or "Title not available"
    pub = s.get("provider") or "source"
    if style == "ieee":
        num = n or s.get("id", "?")
        return f"[{num}] {au}, \"{title},\" {yr}. Available: {link}"
    if style == "harvard":
        return f"{au} ({yr}) '{title}'. Available at: {link} (Accessed: retrieval date not recorded)."
    # APA-ish default
    return f"{au} ({yr}). {title}. {pub}. {link}"

def build(pid):
    p = db.project(pid); S = db.load_all(pid, "sources"); C = db.load_all(pid, "claims"); X = db.load_all(pid, "contradictions")
    style = (p.get("citation") or "apa").lower()
    verified = sum(1 for c in C if c.get("status") == "Verified")
    partial = sum(1 for c in C if c.get("status") == "Partially Verified")
    contradicted = sum(1 for c in C if c.get("status") == "Contradicted")
    unverified = sum(1 for c in C if c.get("status") in ("Unverified", "Outdated"))
    plan = p.get("plan") or {}
    llm_summary = plan.get("llm_summary")
    exec_sum = (f"Research on \"{p['query']}\" ({p['mode']} mode) retrieved {len(S)} unique sources and extracted {len(C)} source-bound claims; "
                f"{verified} verified, {partial} partially verified, {contradicted} contradicted, {unverified} unverified/outdated, {len(X)} contradictions recorded. "
                "Coverage is limited to configured providers and is not exhaustive.")
    if llm_summary:
        exec_sum += "\n\nAI-assisted synthesis (from extracted findings only; not evidence):\n" + llm_summary
    sec = {
        "Executive Summary": exec_sum,
        "Research Objectives": "\n".join(f"- {q}" for q in plan.get("subquestions", [])) or "- Not specified",
        "Methodology": "Planning: " + plan.get("planner", "rule_based") + ".\nQueries: " + "; ".join(plan.get("queries", []))
            + ".\nSources were searched via configured providers, deduplicated, and assessed with transparent metadata criteria. "
            + "Claims are extracted from retrieved abstracts/document text only. Verification compares claims across non-duplicate sources; repetition is not treated as proof. "
            + "The agent re-searches uncovered subquestions within the mode budget.",
        "Detailed Findings": "\n".join(
            f"- [{c['status']}] (source {c['source_id']}, {c.get('location','abstract')}) {c['claim']}"
            for c in C) or "No quantitative claims could be extracted from retrieved sources.",
        "Evidence Verification": "\n".join(
            f"- Claim {c['id']}: {c['status']} | supporting sources: {c.get('supporting') or 'none'} | conflicting: {c.get('conflicting') or 'none'} | passage: \"{(c.get('passage') or '')[:220]}\""
            for c in C) or "No claims to verify.",
        "Contradiction Analysis": "\n\n".join(
            f"Dispute {i+1}\n- Claim A [source {x['source_a']}]: {x['claim_a']}\n- Claim B [source {x['source_b']}]: {x['claim_b']}\n- Disagreement: {x['disagreement']}\n- Possible explanation: {x['possible_explanation']}\n- Assessment: {x['assessment']}"
            for i, x in enumerate(X)) or "No contradictions detected among retrieved claims.",
        "Research Gaps / Limitations": (
            "Abstract-level evidence only unless full-text documents were uploaded. "
            "Credibility is assessed by transparent metadata criteria, not an opaque score. "
            "LLM output (if any) is used only for planning/synthesis wording and never as evidence. "
            "Coverage depends on configured providers, access limits, and research budget."
        ),
        "Conclusion": (
            f"The investigation produced {len(C)} source-bound claims from {len(S)} sources. "
            f"Confirmed/partially supported findings should be read alongside the {len(X)} recorded contradiction(s) and {unverified} unverified item(s). "
            "Claims marked Unverified require independent corroboration before being treated as established facts."
        ),
        "References": "\n".join(_ref(s, style, i + 1) for i, s in enumerate(S)) or "No sources retrieved.",
    }
    return p, S, C, sec

def to_markdown(pid):
    p, S, C, sec = build(pid)
    return f"# {p['query']}\n\n" + "\n\n".join(f"## {k}\n\n{v}" for k, v in sec.items())

def to_docx(pid, path):
    from docx import Document
    from docx.shared import Pt
    p, S, C, sec = build(pid); d = Document()
    d.add_heading(p["query"], 0)
    d.add_paragraph(f"Mode: {p['mode']} | Citation: {p.get('citation','apa')} | Sources: {len(S)} | Claims: {len(C)}")
    for k, v in sec.items():
        d.add_heading(k, 1)
        for line in v.split("\n"):
            line = line.rstrip()
            if not line.strip(): continue
            para = d.add_paragraph(line.lstrip("- "))
            para.style.font.size = Pt(10.5)
    d.save(path); return path

def to_pptx(pid, path):
    from pptx import Presentation
    from pptx.util import Inches, Pt
    p, S, C, sec = build(pid); pr = Presentation()
    # Title slide
    s = pr.slides.add_slide(pr.slide_layouts[0])
    s.shapes.title.text = p["query"][:120]
    s.placeholders[1].text = f"Deep Research Autonomous AI Agent\n{len(S)} sources | {len(C)} claims | {p['mode']} mode"

    def add_slide(title, body_lines):
        sl = pr.slides.add_slide(pr.slide_layouts[1])
        sl.shapes.title.text = title[:100]
        tf = sl.placeholders[1].text_frame
        tf.clear()
        for i, l in enumerate(body_lines[:8]):
            para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            para.text = str(l)[:220]
            para.font.size = Pt(14)

    add_slide("Executive Summary", [l for l in sec["Executive Summary"].split("\n") if l.strip()][:5])
    add_slide("Objectives", [l.lstrip('- ') for l in sec["Research Objectives"].split("\n") if l.strip()][:6])
    add_slide("Methodology", [l for l in sec["Methodology"].split("\n") if l.strip()][:6])
    add_slide("Key Findings", [l.lstrip('- ') for l in sec["Detailed Findings"].split("\n") if l.strip()][:7] or ["No quantitative claims extracted."])
    add_slide("Contradiction Analysis", [l.lstrip('- ') for l in sec["Contradiction Analysis"].split("\n") if l.strip()][:7] or ["No contradictions detected."])

    # Chart slide (claim status distribution)
    try:
        from pptx.chart.data import CategoryChartData
        from pptx.enum.chart import XL_CHART_TYPE
        statuses = ["Verified", "Partially Verified", "Contradicted", "Unverified"]
        counts = [sum(1 for c in C if c.get("status") == st) + sum(1 for c in C if st == "Unverified" and c.get("status") == "Outdated") for st in statuses]
        if sum(counts) > 0:
            sl = pr.slides.add_slide(pr.slide_layouts[5])
            sl.shapes.title.text = "Evidence Status"
            chart_data = CategoryChartData()
            chart_data.categories = statuses
            chart_data.add_series("Claims", tuple(counts))
            sl.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(1), Inches(1.8), Inches(8), Inches(4.5), chart_data)
    except Exception:
        pass

    add_slide("Conclusion", [l for l in sec["Conclusion"].split("\n") if l.strip()][:6])
    add_slide("References", [l.lstrip('- ') for l in sec["References"].split("\n") if l.strip()][:8])
    pr.save(path); return path

def to_pdf(pid, path):
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, ListFlowable, ListItem
    from xml.sax.saxutils import escape
    p, S, C, sec = build(pid); st = getSampleStyleSheet(); f = [Paragraph(escape(p["query"]), st["Title"]), Spacer(1, 12)]
    for k, v in sec.items():
        f.append(Paragraph(escape(k), st["Heading2"]))
        for l in v.split("\n"):
            l = l.strip()
            if not l: continue
            f.append(Paragraph(escape(l.lstrip("- ")), st["BodyText"]))
            f.append(Spacer(1, 4))
        f.append(Spacer(1, 6))
    SimpleDocTemplate(str(path), pagesize=A4, leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36).build(f)
    return path
