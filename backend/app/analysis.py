"""Evidence extraction, verification, contradiction analysis. Deterministic and source-bound:
no claim exists without a source passage, and LLM text is never treated as evidence."""
import re, hashlib

STOP = set("the a an of in on and or to for is are was were by with as at from that this it its be has have had than".split())
NUM = re.compile(r"\d+(?:[.,]\d+)?")

def norm_title(t): return re.sub(r"\W+", " ", (t or "").lower()).strip()

def dedupe_sources(srcs):
    seen, out = set(), []
    for s in srcs:
        key = (s.get("doi") or "").lower() or norm_title(s.get("title")) or s.get("url")
        if key and key not in seen:
            seen.add(key); out.append(s)
    return out

def credibility(s):
    """Transparent, criteria-based assessment (no opaque numeric score)."""
    kind = (s.get("kind") or "").lower()
    crit = []
    if s.get("provider") == "upload":
        crit.append("user-uploaded document (treat as unverified source material)")
    elif s.get("peer_reviewed"):
        crit.append("peer-reviewed publication")
    elif kind == "preprint":
        crit.append("preprint / not peer reviewed")
    elif kind == "web":
        crit.append("web source / not peer reviewed")
    else:
        crit.append("publication type unverified")
    crit.append("DOI present" if s.get("doi") else "no DOI")
    crit.append("authors listed" if s.get("authors") else "authors missing")
    crit.append("publication date known" if s.get("date") else "publication date missing")
    if s.get("url"): crit.append("URL available")
    if s.get("provider") == "upload":
        level = "user-provided"
    elif s.get("peer_reviewed") and s.get("doi"):
        level = "higher"
    elif s.get("authors") or s.get("doi"):
        level = "moderate"
    else:
        level = "low"
    return {"level": level, "criteria": crit}

def tokens(t): return {w for w in re.findall(r"[a-z]+", (t or "").lower()) if w not in STOP and len(w) > 2}

def extract_claims(source_id, text, topic, loc="abstract"):
    """Sentences with quantitative content and topical overlap, kept with their verbatim passage."""
    tt, claims = tokens(topic), []
    for sent in re.split(r"(?<=[.!?])\s+", text or ""):
        sent = sent.strip()
        if NUM.search(sent) and len(tokens(sent) & tt) >= 1 and len(sent) > 25:
            claims.append({"source_id": source_id, "claim": sent, "passage": sent,
                           "location": loc, "evidence_type": "direct_quote_from_source",
                           "numbers": [n.replace(",", "") for n in NUM.findall(sent)]})
    return claims

def _independent(a, b, srcs):
    sa, sb = srcs.get(a["source_id"], {}), srcs.get(b["source_id"], {})
    if a["source_id"] == b["source_id"]: return False
    ha = hashlib.md5(norm_title(sa.get("abstract", "")).encode()).hexdigest()
    hb = hashlib.md5(norm_title(sb.get("abstract", "")).encode()).hexdigest()
    return ha != hb  # identical text = syndicated copy, not independent

def verify(claims, sources):
    """Compare each claim to claims from other sources on the same topic (token overlap)."""
    srcs = {s["id"]: s for s in sources}
    contradictions = []
    for c in claims:
        c["supporting"], c["conflicting"] = [], []
        for o in claims:
            if o is c or not _independent(c, o, srcs): continue
            ta, tb = tokens(re.sub(NUM, "", c["claim"])), tokens(re.sub(NUM, "", o["claim"]))
            if not ta or len(ta & tb) / len(ta | tb) < 0.35: continue
            (c["supporting"] if set(c["numbers"]) & set(o["numbers"]) else c["conflicting"]).append(o["source_id"])
        c["supporting"], c["conflicting"] = sorted(set(c["supporting"])), sorted(set(c["conflicting"]))
        if c["conflicting"] and c["supporting"]:
            c["status"] = "Partially Verified"
        elif c["conflicting"]:
            c["status"] = "Contradicted"
        elif len(c["supporting"]) >= 1:
            c["status"] = "Verified"
        else:
            c["status"] = "Unverified"  # single source: stated, not corroborated
        yr = (srcs.get(c["source_id"], {}).get("date") or "")[:4]
        if c["status"] == "Verified" and yr.isdigit() and int(yr) < 2015:
            c["status"] = "Outdated"
    for i, a in enumerate(claims):
        for b in claims[i + 1:]:
            if b["source_id"] in a["conflicting"] and a["source_id"] in b["conflicting"]:
                sa, sb = srcs.get(a["source_id"], {}), srcs.get(b["source_id"], {})
                reasons = []
                if (sa.get("date") or "")[:4] != (sb.get("date") or "")[:4]: reasons.append("different publication years/research periods")
                if sa.get("peer_reviewed") != sb.get("peer_reviewed"): reasons.append("different publication type (peer-reviewed vs preprint)")
                if sa.get("provider") != sb.get("provider"): reasons.append("different source providers")
                contradictions.append({
                    "claim_a": a["claim"], "source_a": a["source_id"], "passage_a": a.get("passage", ""),
                    "claim_b": b["claim"], "source_b": b["source_id"], "passage_b": b.get("passage", ""),
                    "disagreement": f"Numbers differ: {a['numbers']} vs {b['numbers']}",
                    "possible_explanation": ("; ".join(reasons) or "No methodological metadata available; cannot explain from abstracts alone") + ". Full-text review needed to confirm.",
                    "assessment": "Unresolved - both sides preserved"})
    # dedupe contradictions (same pair)
    seen = set(); uniq = []
    for x in contradictions:
        k = tuple(sorted([x["source_a"], x["source_b"]])) + (x["disagreement"],)
        if k in seen: continue
        seen.add(k); uniq.append(x)
    return claims, uniq

def coverage_gaps(plan_questions, claims, sources):
    """Which sub-questions have no claim whose text overlaps them -> drives adaptive re-search."""
    return [q for q in plan_questions if not any(len(tokens(q) & tokens(c["claim"])) >= 2 for c in claims)]
