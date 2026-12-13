import sqlite3, json, time, os
from .core import config

def conn():
    os.makedirs(os.path.dirname(config.DB_PATH) or ".", exist_ok=True)
    c = sqlite3.connect(config.DB_PATH)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    c.executescript("""
    CREATE TABLE IF NOT EXISTS projects(id INTEGER PRIMARY KEY, query TEXT, mode TEXT, citation TEXT, status TEXT, plan TEXT, created REAL, updated REAL, options TEXT);
    CREATE TABLE IF NOT EXISTS sources(id INTEGER PRIMARY KEY, project_id INT, data TEXT);
    CREATE TABLE IF NOT EXISTS claims(id INTEGER PRIMARY KEY, project_id INT, data TEXT);
    CREATE TABLE IF NOT EXISTS contradictions(id INTEGER PRIMARY KEY, project_id INT, data TEXT);
    CREATE TABLE IF NOT EXISTS logs(id INTEGER PRIMARY KEY, project_id INT, ts REAL, stage TEXT, msg TEXT);
    CREATE TABLE IF NOT EXISTS documents(id INTEGER PRIMARY KEY, project_id INT, name TEXT, path TEXT, kind TEXT, meta TEXT, created REAL);
    CREATE TABLE IF NOT EXISTS chunks(id INTEGER PRIMARY KEY, project_id INT, document_id INT, idx INT, text TEXT, meta TEXT);
    """)
    # lightweight migration for existing DBs
    cols = {r[1] for r in c.execute("PRAGMA table_info(projects)")}
    if "updated" not in cols: c.execute("ALTER TABLE projects ADD COLUMN updated REAL")
    if "options" not in cols: c.execute("ALTER TABLE projects ADD COLUMN options TEXT")
    return c

def _touch(c, pid): c.execute("UPDATE projects SET updated=? WHERE id=?", (time.time(), pid))

def create_project(q, mode, citation, options=None):
    with conn() as c:
        return c.execute("INSERT INTO projects(query,mode,citation,status,created,updated,options) VALUES(?,?,?,?,?,?,?)",
                         (q, mode, citation, "created", time.time(), time.time(), json.dumps(options or {}))).lastrowid

def set_status(pid, s):
    with conn() as c: c.execute("UPDATE projects SET status=?, updated=? WHERE id=?", (s, time.time(), pid))

def set_plan(pid, plan):
    with conn() as c: c.execute("UPDATE projects SET plan=?, updated=? WHERE id=?", (json.dumps(plan), time.time(), pid))

def update_project(pid, **fields):
    allowed = {"query", "mode", "citation", "options"}
    with conn() as c:
        for k, v in fields.items():
            if k not in allowed: continue
            if k == "options": v = json.dumps(v)
            c.execute(f"UPDATE projects SET {k}=?, updated=? WHERE id=?", (v, time.time(), pid))

def log(pid, stage, msg):
    with conn() as c:
        c.execute("INSERT INTO logs(project_id,ts,stage,msg) VALUES(?,?,?,?)", (pid, time.time(), stage, str(msg)))
        _touch(c, pid)

def save_all(pid, table, items):
    assert table in {"sources", "claims", "contradictions"}
    with conn() as c:
        c.execute(f"DELETE FROM {table} WHERE project_id=?", (pid,))
        c.executemany(f"INSERT INTO {table}(project_id,data) VALUES(?,?)", [(pid, json.dumps(i)) for i in items])
        _touch(c, pid)

def load_all(pid, table):
    assert table in {"sources", "claims", "contradictions"}
    with conn() as c: return [json.loads(r["data"]) for r in c.execute(f"SELECT data FROM {table} WHERE project_id=? ORDER BY id", (pid,))]

def project(pid):
    with conn() as c:
        r = c.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
    if not r: return None
    d = dict(r)
    d["plan"] = json.loads(d["plan"]) if d.get("plan") else None
    d["options"] = json.loads(d["options"]) if d.get("options") else {}
    return d

def history():
    with conn() as c: return [dict(r) for r in c.execute("SELECT id,query,mode,status,created,updated FROM projects ORDER BY id DESC")]

def logs(pid):
    with conn() as c: return [dict(r) for r in c.execute("SELECT ts,stage,msg FROM logs WHERE project_id=? ORDER BY id", (pid,))]

def add_document(pid, name, path, kind, meta=None):
    with conn() as c:
        return c.execute("INSERT INTO documents(project_id,name,path,kind,meta,created) VALUES(?,?,?,?,?,?)",
                         (pid, name, str(path), kind, json.dumps(meta or {}), time.time())).lastrowid

def list_documents(pid):
    with conn() as c:
        rows = [dict(r) for r in c.execute("SELECT id,name,path,kind,meta,created FROM documents WHERE project_id=? ORDER BY id DESC", (pid,))]
    for r in rows: r["meta"] = json.loads(r["meta"]) if r.get("meta") else {}
    return rows

def get_document(doc_id):
    with conn() as c:
        r = c.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
    if not r: return None
    d = dict(r); d["meta"] = json.loads(d["meta"]) if d.get("meta") else {}; return d

def save_chunks(pid, doc_id, chunks):
    with conn() as c:
        c.execute("DELETE FROM chunks WHERE document_id=?", (doc_id,))
        c.executemany("INSERT INTO chunks(project_id,document_id,idx,text,meta) VALUES(?,?,?,?,?)",
                      [(pid, doc_id, i, ch["text"], json.dumps(ch.get("meta", {}))) for i, ch in enumerate(chunks)])

def load_chunks(pid, document_id=None):
    q = "SELECT c.id,c.document_id,c.idx,c.text,c.meta,d.name as document_name FROM chunks c JOIN documents d ON d.id=c.document_id WHERE c.project_id=?"
    args = [pid]
    if document_id is not None: q += " AND c.document_id=?"; args.append(document_id)
    q += " ORDER BY c.document_id, c.idx"
    with conn() as c: rows = [dict(r) for r in c.execute(q, args)]
    for r in rows: r["meta"] = json.loads(r["meta"]) if r.get("meta") else {}
    return rows

def delete(pid):
    with conn() as c:
        for t in ("sources", "claims", "contradictions", "logs", "chunks", "documents"):
            c.execute(f"DELETE FROM {t} WHERE project_id=?", (pid,))
        c.execute("DELETE FROM projects WHERE id=?", (pid,))
