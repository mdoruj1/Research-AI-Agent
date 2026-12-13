"""LLM adapters (optional). Used only for planning/synthesis assistance; never as evidence."""
import json, httpx
from ..core import config

class LLM:
    name = "none"
    def available(self) -> bool: return False
    def complete(self, system: str, user: str, max_tokens: int = 800) -> str: raise RuntimeError("No LLM configured")

class OpenAIAdapter(LLM):
    name = "openai"
    def __init__(self, key=None, model=None):
        self.key = key or config.OPENAI_API_KEY
        self.model = model or config.LLM_MODEL or "gpt-4o-mini"
    def available(self): return bool(self.key)
    def complete(self, system, user, max_tokens=800):
        r = httpx.post("https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
            json={"model": self.model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                  "temperature": 0.2, "max_tokens": max_tokens}, timeout=60)
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]

class GeminiAdapter(LLM):
    name = "gemini"
    def __init__(self, key=None, model=None):
        self.key = key or config.GEMINI_API_KEY
        self.model = model or config.LLM_MODEL or "gemini-1.5-flash"
    def available(self): return bool(self.key)
    def complete(self, system, user, max_tokens=800):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.key}"
        r = httpx.post(url, json={"contents": [{"parts": [{"text": system + "\n\n" + user}]}],
                                  "generationConfig": {"temperature": 0.2, "maxOutputTokens": max_tokens}}, timeout=60)
        r.raise_for_status()
        return r.json()["candidates"][0]["content"]["parts"][0]["text"]

def get_llm() -> LLM:
    pref = (config.LLM_PROVIDER or "auto").lower()
    if pref == "none": return LLM()
    if pref == "openai":
        a = OpenAIAdapter(); return a if a.available() else LLM()
    if pref == "gemini":
        a = GeminiAdapter(); return a if a.available() else LLM()
    # auto
    for a in (OpenAIAdapter(), GeminiAdapter()):
        if a.available(): return a
    return LLM()

def plan_with_llm(query: str, mode: str) -> dict | None:
    """Ask LLM for a structured plan. Returns None on failure/unavailable."""
    llm = get_llm()
    if not llm.available(): return None
    sys = ("You are a research planning assistant. Return ONLY valid JSON with keys: "
           "topic (string), subquestions (array of strings), queries (array of strings), "
           "source_categories (array of strings), completion (string). No markdown.")
    user = f"Research query: {query}\nMode: {mode}\nCreate a practical research plan."
    try:
        txt = llm.complete(sys, user, max_tokens=700)
        txt = txt.strip().strip("")
        if txt.lower().startswith("json"): txt = txt[4:].strip()
        data = json.loads(txt)
        # minimal validation
        if isinstance(data.get("queries"), list) and isinstance(data.get("subquestions"), list):
            data.setdefault("topic", query)
            data.setdefault("source_categories", ["academic", "web"])
            data.setdefault("completion", "all subquestions covered or iteration budget reached")
            data["mode"] = mode
            return data
    except Exception:
        return None
    return None

def synthesize_summary(query: str, findings: list[str], contradictions: list[str]) -> str | None:
    llm = get_llm()
    if not llm.available(): return None
    sys = ("You summarize research findings. Use ONLY the provided findings. Do not add facts, citations, or numbers not present. "
           "If evidence is insufficient, say so. Return plain text.")
    user = "Query: " + query + "\nFindings:\n- " + "\n- ".join(findings[:20]) + "\nContradictions:\n- " + "\n- ".join(contradictions[:10])
    try:
        return llm.complete(sys, user, max_tokens=500).strip()
    except Exception:
        return None
