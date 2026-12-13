"""Lightweight retrieval layer. Uses ChromaDB when available, otherwise a deterministic keyword-overlap
retriever so the system works offline with no extra services."""
import re, math
from collections import Counter
from . import db

STOP = set("the a an of in on and or to for is are was were by with as at from that this it its be has have had than into not but their they them also can may such using use used".split())

def _tokens(t): return [w for w in re.findall(r"[a-z0-9]+", (t or "").lower()) if w not in STOP and len(w) > 2]

def _score(query, text):
    qt = Counter(_tokens(query)); dt = Counter(_tokens(text))
    if not qt or not dt: return 0.0
    # cosine-like overlap
    dot = sum(qt[k] * dt[k] for k in qt)
    denom = math.sqrt(sum(v*v for v in qt.values())) * math.sqrt(sum(v*v for v in dt.values()))
    return dot / denom if denom else 0.0

def index_document(pid, doc_id, chunks):
    """Persist chunks and (best-effort) add to ChromaDB."""
    db.save_chunks(pid, doc_id, chunks)
    try:
        _chroma_add(pid, doc_id, chunks)
    except Exception:
        pass  # fallback retriever uses DB chunks

def retrieve(pid, query, top_k=6, document_id=None):
    chunks = db.load_chunks(pid, document_id=document_id)
    if not chunks: return []
    # Try chroma first
    try:
        res = _chroma_query(pid, query, top_k=top_k, document_id=document_id)
        if res: return res
    except Exception:
        pass
    scored = []
    for ch in chunks:
        s = _score(query, ch["text"])
        if s > 0:
            scored.append({**ch, "score": round(s, 4)})
    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:top_k]

def _chroma_client():
    import chromadb
    from .core import config
    path = config.STORAGE / "chroma"
    path.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(path))

def _collection_name(pid): return f"project_{pid}"

def _chroma_add(pid, doc_id, chunks):
    client = _chroma_client()
    col = client.get_or_create_collection(_collection_name(pid))
    ids, docs, metas = [], [], []
    for i, ch in enumerate(chunks):
        ids.append(f"doc{doc_id}_chk{i}")
        docs.append(ch["text"])
        metas.append({"project_id": pid, "document_id": doc_id, "idx": i, "location": ch.get("meta", {}).get("location", "")})
    # upsert in batches
    for i in range(0, len(ids), 200):
        col.upsert(ids=ids[i:i+200], documents=docs[i:i+200], metadatas=metas[i:i+200])

def _chroma_query(pid, query, top_k=6, document_id=None):
    client = _chroma_client()
    try:
        col = client.get_collection(_collection_name(pid))
    except Exception:
        return []
    where = {"document_id": document_id} if document_id is not None else None
    res = col.query(query_texts=[query], n_results=top_k, where=where)
    out = []
    ids = (res.get("ids") or [[]])[0]
    docs = (res.get("documents") or [[]])[0]
    metas = (res.get("metadatas") or [[]])[0]
    dists = (res.get("distances") or [[]])[0] if res.get("distances") else [None] * len(ids)
    for i, cid in enumerate(ids):
        meta = metas[i] or {}
        # find matching chunk text from DB for full metadata
        out.append({"id": cid, "document_id": meta.get("document_id"), "idx": meta.get("idx"), "text": docs[i], "meta": meta, "score": dists[i]})
    return out
