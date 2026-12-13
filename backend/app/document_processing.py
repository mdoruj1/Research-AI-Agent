from pathlib import Path
import re

def _clean(text: str) -> str:
    text = (text or "").replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()

def extract_text(path: Path) -> dict:
    """Return {text, pages:[{page,text}], meta}."""
    path = Path(path)
    suf = path.suffix.lower()
    if suf == ".pdf":
        return _pdf(path)
    if suf == ".docx":
        return _docx(path)
    if suf in {".txt", ".md"}:
        t = _clean(path.read_text(encoding="utf-8", errors="ignore"))
        return {"text": t, "pages": [{"page": 1, "text": t}], "meta": {"type": "text"}}
    raise ValueError(f"Unsupported file type: {suf}")

def _pdf(path: Path) -> dict:
    # Prefer PyMuPDF for speed/quality; fallback to pdfplumber.
    try:
        import fitz  # PyMuPDF
        doc = fitz.open(path)
        pages = []
        for i, page in enumerate(doc, 1):
            t = page.get_text("text") or ""
            if len(t.strip()) < 30:
                t = t + "\n" + _ocr_page_pix(page)
            pages.append({"page": i, "text": _clean(t)})
        meta = dict(doc.metadata or {})
        doc.close()
        return {"text": _clean("\n\n".join(p["text"] for p in pages)), "pages": pages, "meta": {"type": "pdf", **{k: v for k, v in meta.items() if v}}}
    except Exception:
        pass
    try:
        import pdfplumber
        pages = []
        with pdfplumber.open(path) as pdf:
            for i, page in enumerate(pdf.pages, 1):
                pages.append({"page": i, "text": _clean(page.extract_text() or "")})
        return {"text": _clean("\n\n".join(p["text"] for p in pages)), "pages": pages, "meta": {"type": "pdf"}}
    except Exception as e:
        raise ValueError(f"Could not read PDF: {e}")

def _ocr_page_pix(page) -> str:
    # Best-effort OCR; returns "" if OCR stack unavailable.
    try:
        import pytesseract
        from PIL import Image
        import io
        pix = page.get_pixmap(dpi=150)
        img = Image.open(io.BytesIO(pix.tobytes("png")))
        return pytesseract.image_to_string(img)
    except Exception:
        return ""

def _docx(path: Path) -> dict:
    from docx import Document
    d = Document(str(path))
    parts = []
    for p in d.paragraphs:
        if p.text and p.text.strip(): parts.append(p.text.strip())
    # include tables as simple text
    for t in d.tables:
        for row in t.rows:
            parts.append(" | ".join(cell.text.strip() for cell in row.cells))
    text = _clean("\n".join(parts))
    return {"text": text, "pages": [{"page": 1, "text": text}], "meta": {"type": "docx"}}

def chunk_pages(pages, chunk_size=1200, overlap=200):
    """Split pages into overlapping chunks preserving page references."""
    chunks = []
    buf, buf_pages, buf_len = [], [], 0
    def flush():
        nonlocal buf, buf_pages, buf_len
        if not buf: return
        text = _clean(" ".join(buf))
        if text:
            chunks.append({"text": text, "meta": {"pages": sorted(set(buf_pages)), "location": f"p.{buf_pages[0]}-p.{buf_pages[-1]}" if buf_pages else "unknown"}})
        # keep overlap
        tail = text[-overlap:] if overlap and len(text) > overlap else ""
        buf, buf_pages, buf_len = ([tail] if tail else []), (buf_pages[-1:] if tail and buf_pages else []), len(tail)
    for p in pages:
        t = (p.get("text") or "").strip()
        if not t: continue
        # split long page text into sentences-ish blocks
        parts = re.split(r"(?<=[.!?])\s+", t)
        for part in parts:
            if not part: continue
            buf.append(part); buf_pages.append(p.get("page")); buf_len += len(part) + 1
            if buf_len >= chunk_size:
                flush()
    flush()
    # remove empty overlap-only chunks
    return [c for c in chunks if len(c["text"].strip()) > 30]
