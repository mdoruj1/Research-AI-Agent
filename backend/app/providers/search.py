"""Search adapters. Each returns dicts: title, url, doi, authors, date, abstract, kind, peer_reviewed, provider."""
import httpx, os
from abc import ABC, abstractmethod
from xml.etree import ElementTree as ET

UA = {"User-Agent": "DeepResearchAgent/1.0 (mailto:research@example.com)"}

class SearchProvider(ABC):
    name = "base"
    @abstractmethod
    def search(self, query: str, limit: int) -> list[dict]: ...

class OpenAlex(SearchProvider):
    name = "openalex"
    def search(self, query, limit):
        r = httpx.get("https://api.openalex.org/works", params={"search": query, "per-page": limit}, headers=UA, timeout=20)
        r.raise_for_status()
        out = []
        for w in r.json().get("results", []):
            inv = w.get("abstract_inverted_index") or {}
            words = sorted(((p, k) for k, ps in inv.items() for p in ps))
            out.append({"title": w.get("title") or "", "url": w.get("doi") or w.get("id"),
                "doi": (w.get("doi") or "").replace("https://doi.org/", "") or None,
                "authors": [a["author"]["display_name"] for a in w.get("authorships", [])[:6]],
                "date": w.get("publication_date"), "abstract": " ".join(x for _, x in words),
                "kind": w.get("type", "article"), "peer_reviewed": w.get("type") == "article",
                "provider": self.name})
        return out

class Arxiv(SearchProvider):
    name = "arxiv"
    def search(self, query, limit):
        r = httpx.get("http://export.arxiv.org/api/query", params={"search_query": f"all:{query}", "max_results": limit}, headers=UA, timeout=20)
        r.raise_for_status()
        ns = {"a": "http://www.w3.org/2005/Atom"}
        out = []
        for e in ET.fromstring(r.text).findall("a:entry", ns):
            g = lambda t: (e.findtext(f"a:{t}", "", ns) or "").strip()
            out.append({"title": " ".join(g("title").split()), "url": g("id"), "doi": None,
                "authors": [a.findtext("a:name", "", ns) for a in e.findall("a:author", ns)][:6],
                "date": g("published")[:10], "abstract": " ".join(g("summary").split()),
                "kind": "preprint", "peer_reviewed": False, "provider": self.name})
        return out

class Crossref(SearchProvider):
    name = "crossref"
    def search(self, query, limit):
        r = httpx.get("https://api.crossref.org/works", params={"query": query, "rows": limit}, headers=UA, timeout=20)
        r.raise_for_status()
        out = []
        for it in r.json().get("message", {}).get("items", []):
            title = (it.get("title") or [""])[0]
            authors = [f"{a.get('given','')} {a.get('family','')}".strip() for a in it.get("author", [])][:6]
            date_parts = (it.get("issued", {}).get("date-parts") or [[None]])[0]
            date = "-".join(str(p).zfill(2) for p in date_parts if p) if date_parts and date_parts[0] else None
            abstract = (it.get("abstract") or "").replace("<jats:p>", "").replace("</jats:p>", "")
            abstract = re_sub_tags(abstract)
            doi = it.get("DOI")
            out.append({"title": title, "url": f"https://doi.org/{doi}" if doi else it.get("URL"),
                "doi": doi, "authors": authors, "date": date, "abstract": abstract,
                "kind": it.get("type", "article"), "peer_reviewed": it.get("type") in {"journal-article", "proceedings-article"},
                "provider": self.name})
        return out

class SemanticScholar(SearchProvider):
    name = "semantic_scholar"
    def search(self, query, limit):
        r = httpx.get("https://api.semanticscholar.org/graph/v1/paper/search",
            params={"query": query, "limit": min(limit, 20), "fields": "title,url,abstract,authors,year,externalIds,publicationDate,publicationTypes"}, headers=UA, timeout=20)
        r.raise_for_status()
        out = []
        for it in r.json().get("data", []) or []:
            doi = (it.get("externalIds") or {}).get("DOI")
            authors = [a.get("name", "") for a in (it.get("authors") or [])][:6]
            ptypes = it.get("publicationTypes") or []
            out.append({"title": it.get("title") or "", "url": it.get("url") or (f"https://doi.org/{doi}" if doi else None),
                "doi": doi, "authors": authors, "date": it.get("publicationDate") or (str(it.get("year")) if it.get("year") else None),
                "abstract": it.get("abstract") or "", "kind": (ptypes[0] if ptypes else "article"),
                "peer_reviewed": "JournalArticle" in ptypes, "provider": self.name})
        return out

class Tavily(SearchProvider):
    name = "tavily"
    def __init__(self, key=None): self.key = key or os.getenv("TAVILY_API_KEY", "")
    def available(self): return bool(self.key)
    def search(self, query, limit):
        if not self.key: return []
        r = httpx.post("https://api.tavily.com/search", json={"api_key": self.key, "query": query, "max_results": limit, "include_answer": False, "include_raw_content": False}, timeout=25)
        r.raise_for_status()
        out = []
        for it in r.json().get("results", []):
            out.append({"title": it.get("title") or "", "url": it.get("url"), "doi": None, "authors": [],
                "date": it.get("published_date"), "abstract": it.get("content") or "", "kind": "web", "peer_reviewed": False, "provider": self.name})
        return out

class Brave(SearchProvider):
    name = "brave"
    def __init__(self, key=None): self.key = key or os.getenv("BRAVE_API_KEY", "")
    def available(self): return bool(self.key)
    def search(self, query, limit):
        if not self.key: return []
        r = httpx.get("https://api.search.brave.com/res/v1/web/search", params={"q": query, "count": limit},
                      headers={"X-Subscription-Token": self.key, **UA}, timeout=25)
        r.raise_for_status()
        out = []
        for it in (r.json().get("web", {}) or {}).get("results", []):
            out.append({"title": it.get("title") or "", "url": it.get("url"), "doi": None, "authors": [],
                "date": it.get("page_age"), "abstract": it.get("description") or "", "kind": "web", "peer_reviewed": False, "provider": self.name})
        return out

class Serper(SearchProvider):
    name = "serper"
    def __init__(self, key=None): self.key = key or os.getenv("SERPER_API_KEY", "")
    def available(self): return bool(self.key)
    def search(self, query, limit):
        if not self.key: return []
        r = httpx.post("https://google.serper.dev/search",
            headers={"X-API-KEY": self.key, "Content-Type": "application/json"},
            json={"q": query, "num": min(limit, 10)}, timeout=25)
        r.raise_for_status()
        out = []
        for it in r.json().get("organic", []):
            out.append({"title": it.get("title") or "", "url": it.get("link"), "doi": None, "authors": [],
                "date": it.get("date"), "abstract": it.get("snippet") or "", "kind": "web", "peer_reviewed": False, "provider": self.name})
        return out

class StaticProvider(SearchProvider):
    """Deterministic provider for tests / offline use."""
    name = "static"
    def __init__(self, docs, fail=False): self.docs, self.fail = docs, fail
    def search(self, query, limit):
        if self.fail: raise RuntimeError("provider down")
        return [dict(d, provider=self.name) for d in self.docs][:limit]

def re_sub_tags(s):
    import re
    return re.sub(r"<[^>]+>", " ", s or "").strip()

class PubMed(SearchProvider):
    name = "pubmed"
    def search(self, query, limit):
        # ESearch
        r = httpx.get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi",
            params={"db":"pubmed","term":query,"retmax":limit,"retmode":"json"}, headers=UA, timeout=20)
        r.raise_for_status()
        ids = (r.json().get("esearchresult", {}) or {}).get("idlist", [])
        if not ids: return []
        # ESummary
        r2 = httpx.get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi",
            params={"db":"pubmed","id":",".join(ids),"retmode":"json"}, headers=UA, timeout=20)
        r2.raise_for_status()
        data = r2.json().get("result", {})
        out = []
        for pid in ids:
            it = data.get(pid)
            if not it: continue
            authors = [a.get("name","") for a in it.get("authors", [])][:6]
            date = (it.get("pubdate") or "")[:10]
            doi = None
            for idobj in it.get("articleids", []):
                if idobj.get("idtype") == "doi": doi = idobj.get("value")
            out.append({"title": it.get("title",""), "url": f"https://pubmed.ncbi.nlm.nih.gov/{pid}/",
                "doi": doi, "authors": authors, "date": date, "abstract": "", "kind": "article",
                "peer_reviewed": True, "provider": self.name})
        return out

def default_providers():
    provs = [OpenAlex(), Arxiv(), Crossref(), SemanticScholar(), PubMed()]
    t = Tavily(); b = Brave(); s = Serper()
    if t.available(): provs.append(t)
    if b.available(): provs.append(b)
    if s.available(): provs.append(s)
    return provs

def configured_provider_names():
    names = ["openalex", "arxiv", "crossref", "semantic_scholar", "pubmed"]
    if Tavily().available(): names.append("tavily")
    if Brave().available(): names.append("brave")
    if Serper().available(): names.append("serper")
    return names
