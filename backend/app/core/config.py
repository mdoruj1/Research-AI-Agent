import os
from pathlib import Path

# Load .env if present (local dev). Secrets must never be committed.
try:
    from dotenv import load_dotenv
    _here = Path(__file__).resolve()
    for parent in [_here.parents[2], _here.parents[3] if len(_here.parents) > 3 else _here.parents[2]]:
        load_dotenv(parent / ".env")
        load_dotenv(parent / "backend" / ".env")
except Exception:
    pass

# Secrets come from environment only; never returned by the API.
DB_PATH = os.getenv("DRA_DB", "storage/research.db")
STORAGE = Path(os.getenv("DRA_STORAGE", "storage"))
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")
BRAVE_API_KEY = os.getenv("BRAVE_API_KEY", "")
SERPER_API_KEY = os.getenv("SERPER_API_KEY", "")
LLM_PROVIDER = os.getenv("DRA_LLM_PROVIDER", "auto")  # auto|openai|gemini|none
LLM_MODEL = os.getenv("DRA_LLM_MODEL", "")  # provider default if empty
MAX_UPLOAD_MB = int(os.getenv("DRA_MAX_UPLOAD_MB", "20"))
ALLOW_ORIGINS = [o.strip() for o in os.getenv("DRA_ALLOW_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",") if o.strip()]
MODES = {  # research depth -> budgets
    "quick": {"queries": 2, "max_results": 4, "iterations": 1},
    "standard": {"queries": 4, "max_results": 6, "iterations": 2},
    "deep": {"queries": 8, "max_results": 10, "iterations": 3},
}
