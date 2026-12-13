import pytest
from fastapi.testclient import TestClient
from app.core import config
from app.providers.search import StaticProvider
from app import analysis, main

DOCS = [
 {"title": "AI adoption in firms", "doi": "10.1/a", "authors": ["A"], "date": "2023-01-01", "peer_reviewed": True, "kind": "article",
  "abstract": "Our survey found that 42 percent of firms reported AI adoption in 2022. Methods were varied."},
 {"title": "State of AI adoption", "doi": "10.1/b", "authors": ["B"], "date": "2023-05-01", "peer_reviewed": False, "kind": "preprint",
  "abstract": "Across firms surveyed, 42 percent reported AI adoption last year. Sample sizes differ."},
 {"title": "Enterprise AI report", "doi": None, "authors": [], "date": "2021-03-01", "peer_reviewed": False, "kind": "report",
  "abstract": "Only 18 percent of firms reported AI adoption in the period studied."},
 {"title": "AI adoption in firms", "doi": "10.1/a", "authors": ["A"], "date": "2023-01-01", "abstract": "dup"},
]

@pytest.fixture(autouse=True)
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "t.db")); monkeypatch.setattr(config, "STORAGE", tmp_path)

@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(main, "PROVIDERS", lambda: [StaticProvider(DOCS)]); return TestClient(main.app)

def run(client, q="AI adoption in firms"):
    pid = client.post("/api/research/create", json={"query": q, "mode": "quick"}).json()["id"]
    client.post(f"/api/research/{pid}/start"); return pid  # BackgroundTasks run synchronously in TestClient

def test_dedupe(): assert len(analysis.dedupe_sources(DOCS)) == 3

def test_full_flow_and_traceability(client):
    pid = run(client)
    assert client.get(f"/api/research/{pid}/status").json()["status"] == "completed"
    S = {s["id"]: s for s in client.get(f"/api/research/{pid}/sources").json()}
    C = client.get(f"/api/research/{pid}/evidence").json()
    assert C and all(c["source_id"] in S and c["passage"] in S[c["source_id"]]["abstract"] for c in C)  # every claim traces to a passage

def test_conflicting_stats_preserved(client):
    pid = run(client)
    X = client.get(f"/api/research/{pid}/contradictions").json()
    assert X and "42" in X[0]["disagreement"] and "18" in X[0]["disagreement"]
    assert "Contradiction" in client.get(f"/api/research/{pid}/report").text

def test_single_source_not_verified():
    s = [{"id": 1, "title": "x", "abstract": "AI adoption reached 7 percent of firms nationally."}]
    c, _ = analysis.verify(analysis.extract_claims(1, s[0]["abstract"], "AI adoption firms"), s)
    assert c[0]["status"] == "Unverified"

def test_syndicated_copy_not_independent():
    t = "AI adoption reached 7 percent of firms nationally."
    s = [{"id": 1, "title": "a", "abstract": t}, {"id": 2, "title": "b", "abstract": t}]
    cl = analysis.extract_claims(1, t, "AI adoption firms") + analysis.extract_claims(2, t, "AI adoption firms")
    c, _ = analysis.verify(cl, s); assert all(x["status"] == "Unverified" for x in c)

def test_provider_failure_graceful(monkeypatch):
    monkeypatch.setattr(main, "PROVIDERS", lambda: [StaticProvider([], fail=True), StaticProvider(DOCS)])
    cl = TestClient(main.app); pid = run(cl)
    assert cl.get(f"/api/research/{pid}/status").json()["status"] == "completed"
    assert any("FAILED" in l["msg"] for l in cl.get(f"/api/research/{pid}/progress").json())

def test_all_providers_fail_reports_no_sources(monkeypatch):
    monkeypatch.setattr(main, "PROVIDERS", lambda: [StaticProvider([], fail=True)])
    cl = TestClient(main.app); pid = run(cl)
    assert cl.get(f"/api/research/{pid}/status").json()["status"] == "completed_no_sources"
    assert "No quantitative claims" in cl.get(f"/api/research/{pid}/report").text  # no fabricated content

@pytest.mark.parametrize("fmt,magic", [("docx", b"PK"), ("pptx", b"PK"), ("pdf", b"%PDF")])
def test_exports(client, fmt, magic):
    pid = run(client); r = client.post(f"/api/reports/{pid}/export?fmt={fmt}")
    assert r.status_code == 200 and r.content.startswith(magic)

def test_references_only_from_sources(client):
    pid = run(client); rep = client.get(f"/api/research/{pid}/report").text
    assert "https://doi.org/10.1/a" in rep and "10.9999" not in rep

def test_history_resume_delete(client):
    pid = run(client); assert any(h["id"] == pid for h in client.get("/api/research/history").json())
    assert client.post(f"/api/research/{pid}/continue").status_code == 200
    client.delete(f"/api/research/{pid}"); assert client.get(f"/api/research/{pid}/status").status_code == 404

def test_validation(client): assert client.post("/api/research/create", json={"query": "hi"}).status_code == 422
