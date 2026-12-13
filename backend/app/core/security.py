import re
from pathlib import Path
from urllib.parse import urlparse

SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")

def safe_filename(name: str) -> str:
    name = Path(name or "upload").name
    name = SAFE_NAME.sub("_", name).strip("._") or "upload"
    return name[:120]

def is_public_http_url(url: str) -> bool:
    """Basic SSRF guard: only http/https to non-local, non-private-looking hosts."""
    try:
        p = urlparse(url)
    except Exception:
        return False
    if p.scheme not in ("http", "https"):
        return False
    host = (p.hostname or "").lower()
    if not host:
        return False
    blocked = ("localhost", "127.0.0.1", "0.0.0.0", "::1")
    if host in blocked or host.endswith(".local") or host.endswith(".internal"):
        return False
    # block obvious private/link-local literals
    if re.match(r"^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[0-1])\.|169\.254\.|fc|fd|fe80:)", host):
        return False
    return True

def clamp_text(s: str, limit: int = 20000) -> str:
    s = s or ""
    return s if len(s) <= limit else s[:limit] + "\n...[truncated]"
