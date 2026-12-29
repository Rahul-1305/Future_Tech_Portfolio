"""SQLite persistence, FTS5, collection isolation, and source lifecycle."""
from __future__ import annotations
from contextlib import contextmanager
from pathlib import Path
import sqlite3, json, hashlib, uuid, datetime

SCHEMA="""
CREATE TABLE IF NOT EXISTS collections(
    id TEXT PRIMARY KEY, name TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
INSERT OR IGNORE INTO collections(id,name) VALUES('default','Knowledge base');
CREATE TABLE IF NOT EXISTS documents(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    collection_id TEXT NOT NULL REFERENCES collections(id) ON DELETE CASCADE,
    title TEXT NOT NULL, filename TEXT NOT NULL, kind TEXT NOT NULL,
    digest TEXT NOT NULL, sections_json TEXT NOT NULL, char_count INTEGER NOT NULL,
    version INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, UNIQUE(collection_id,digest)
);
CREATE TABLE IF NOT EXISTS chunks(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    title TEXT NOT NULL, heading TEXT NOT NULL, page INTEGER, ord INTEGER NOT NULL, body TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS chunks_doc ON chunks(doc_id);
CREATE VIRTUAL TABLE IF NOT EXISTS chunk_fts USING fts5(title, heading, body, content='chunks', content_rowid='id', tokenize='porter unicode61');
CREATE TRIGGER IF NOT EXISTS chunks_insert AFTER INSERT ON chunks BEGIN
 INSERT INTO chunk_fts(rowid,title,heading,body) VALUES(new.id,new.title,new.heading,new.body);
END;
CREATE TRIGGER IF NOT EXISTS chunks_delete AFTER DELETE ON chunks BEGIN
 INSERT INTO chunk_fts(chunk_fts,rowid,title,heading,body) VALUES('delete',old.id,old.title,old.heading,old.body);
END;
CREATE TABLE IF NOT EXISTS embeddings(
    chunk_id INTEGER REFERENCES chunks(id) ON DELETE CASCADE,
    model_key TEXT NOT NULL, vector TEXT NOT NULL, PRIMARY KEY(chunk_id, model_key)
);
CREATE TABLE IF NOT EXISTS history(
    id INTEGER PRIMARY KEY AUTOINCREMENT, collection_id TEXT NOT NULL REFERENCES collections(id) ON DELETE CASCADE,
    question TEXT NOT NULL, response_json TEXT NOT NULL, feedback INTEGER CHECK(feedback IN(-1,1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS history_docs(
    history_id INTEGER NOT NULL REFERENCES history(id) ON DELETE CASCADE,
    doc_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE, PRIMARY KEY(history_id,doc_id)
);
CREATE INDEX IF NOT EXISTS history_docs_doc ON history_docs(doc_id);
CREATE INDEX IF NOT EXISTS documents_collection ON documents(collection_id);
CREATE INDEX IF NOT EXISTS history_collection ON history(collection_id,id);
"""
class StoreError(Exception):
    def __init__(self,message,status=400):super().__init__(message);self.status=status
class Store:
    def __init__(self,path):
        self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.connection() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript(SCHEMA)

    @contextmanager
    def connection(self):
        db=sqlite3.connect(self.path,timeout=15)
        db.row_factory=sqlite3.Row;db.execute("PRAGMA foreign_keys=ON");db.execute("PRAGMA busy_timeout=15000")
        try:
            with db:yield db
        finally:db.close()

    @staticmethod
    def _collection(db,cid):
        if not db.execute("SELECT 1 FROM collections WHERE id=?",(cid,)).fetchone():raise StoreError("Collection not found",404)

    def collections(self):
        with self.connection() as db:
            return [dict(r) for r in db.execute("""SELECT c.id,c.name,c.created_at,
                (SELECT COUNT(*) FROM documents WHERE collection_id=c.id) document_count
                FROM collections c ORDER BY c.created_at,c.id""")]

    def create_collection(self,name):
        cid=uuid.uuid4().hex
        with self.connection() as db:db.execute("INSERT INTO collections(id,name) VALUES(?,?)",(cid,name))
        return {"id":cid,"name":name,"document_count":0}

    def delete_collection(self,cid):
        if cid=="default":raise StoreError("The default collection cannot be deleted.")
        with self.connection() as db:
            self._collection(db,cid);db.execute("DELETE FROM collections WHERE id=?",(cid,))
        return {"deleted":True}

    def documents(self,cid):
        with self.connection() as db:
            self._collection(db,cid)
            return [dict(r) for r in db.execute("""SELECT d.id,d.title,d.filename,d.kind,d.version,d.char_count,d.created_at,d.updated_at,
             COUNT(ch.id) chunk_count FROM documents d LEFT JOIN chunks ch ON d.id=ch.doc_id WHERE d.collection_id=?
             GROUP BY d.id ORDER BY d.updated_at DESC,d.id DESC""",(cid,))]

    def document(self,cid,docid):
        with self.connection() as db:
            r=db.execute("SELECT * FROM documents WHERE id=? AND collection_id=?",(docid,cid)).fetchone()
            if not r:raise StoreError("Document not found",404)
            result=dict(r);result["sections"]=json.loads(result.pop("sections_json"))
            result.pop("digest")
            result["chunks"]=[dict(x) for x in db.execute("SELECT id,heading,page,ord,body FROM chunks WHERE doc_id=? ORDER BY ord",(docid,))]
            return result

    def index(self,cid,title,filename,kind,sections,parts,replace_id=None):
        canonical=json.dumps(sections,ensure_ascii=False,sort_keys=True)
        digest=hashlib.sha256(canonical.encode()).hexdigest()
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            self._collection(db,cid)
            old=None
            if replace_id is not None:
                old=db.execute("SELECT id,version FROM documents WHERE id=? AND collection_id=?",(replace_id,cid)).fetchone()
                if not old:raise StoreError("Document not found",404)
            duplicate=db.execute("SELECT id,title,version FROM documents WHERE digest=? AND collection_id=?",(digest,cid)).fetchone()
            if duplicate and duplicate["id"]!=replace_id:
                if replace_id is not None:raise StoreError("Another document already has this content",409)
                return {"status":"duplicate","id":duplicate["id"],"title":duplicate["title"],"version":duplicate["version"]}
            nch=db.execute("SELECT COUNT(*) FROM chunks JOIN documents ON doc_id=documents.id WHERE collection_id=?"+(" AND documents.id!=?" if old else ""), (cid,replace_id) if old else (cid,)).fetchone()[0]
            if nch+len(parts)>3000:raise StoreError("Collection limit: 3,000 chunks. Create another collection.",413)
            chars=sum(len(s["text"]) for s in sections)
            if old:
                db.execute("DELETE FROM history WHERE id IN (SELECT history_id FROM history_docs WHERE doc_id=?)",(replace_id,))
                db.execute("DELETE FROM chunks WHERE doc_id=?",(replace_id,))
                db.execute("""UPDATE documents SET title=?,filename=?,kind=?,digest=?,sections_json=?,char_count=?,
                    version=version+1,updated_at=CURRENT_TIMESTAMP WHERE id=?""",(title,filename,kind,digest,canonical,chars,replace_id))
                docid=replace_id;version=old["version"]+1
            else:
                docid=db.execute("""INSERT INTO documents(collection_id,title,filename,kind,digest,sections_json,char_count)
                   VALUES(?,?,?,?,?,?,?)""",(cid,title,filename,kind,digest,canonical,chars)).lastrowid;version=1
            db.executemany("INSERT INTO chunks(doc_id,title,heading,page,ord,body) VALUES(?,?,?,?,?,?)",
                [(docid,title,p["heading"],p["page"],i,p["body"]) for i,p in enumerate(parts)])
        return {"status":"replaced" if old else "indexed","id":docid,"title":title,"version":version,"chunks":len(parts),"characters":chars}

    def delete_document(self,cid,docid):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            if not db.execute("SELECT 1 FROM documents WHERE id=? AND collection_id=?",(docid,cid)).fetchone():raise StoreError("Document not found",404)
            # Historical source snapshots contain text; purge related answers as well.
            db.execute("DELETE FROM history WHERE id IN (SELECT history_id FROM history_docs WHERE doc_id=?)",(docid,))
            db.execute("DELETE FROM documents WHERE id=?",(docid,))
        return {"deleted":True,"id":docid}

    def corpus(self,cid):
        with self.connection() as db:
            self._collection(db,cid)
            return [dict(r) for r in db.execute("""SELECT ch.id,ch.doc_id,ch.title,ch.heading,ch.page,ch.ord,ch.body,
              d.filename,d.kind,d.version FROM chunks ch JOIN documents d ON d.id=ch.doc_id WHERE d.collection_id=? ORDER BY ch.id""",(cid,))]

    def lexical(self,cid,expression,limit=100):
        if not expression:return {}
        with self.connection() as db:
            self._collection(db,cid)
            rows=db.execute("""SELECT ch.id,bm25(chunk_fts,2.0,1.5,1.0) score FROM chunk_fts
                JOIN chunks ch ON ch.id=chunk_fts.rowid JOIN documents d ON d.id=ch.doc_id
                WHERE chunk_fts MATCH ? AND d.collection_id=? ORDER BY score,ch.id LIMIT ?""",(expression,cid,limit))
            return {r["id"]:float(-r["score"]) for r in rows}

    def cached_embeddings(self,cid,model_key):
        with self.connection() as db:
            return {r["chunk_id"]:json.loads(r["vector"]) for r in db.execute("""SELECT e.chunk_id,e.vector FROM embeddings e
                JOIN chunks ch ON ch.id=e.chunk_id JOIN documents d ON d.id=ch.doc_id
                WHERE d.collection_id=? AND model_key=?""",(cid,model_key))}
    def clear_embeddings(self,cid):
        with self.connection() as db:
            self._collection(db,cid)
            cur=db.execute("DELETE FROM embeddings WHERE chunk_id IN (SELECT ch.id FROM chunks ch JOIN documents d ON d.id=ch.doc_id WHERE d.collection_id=?)",(cid,))
            return {"cleared_vectors":cur.rowcount}
    def put_embeddings(self,vectors,model_key):
        with self.connection() as db:
            db.executemany("""INSERT OR REPLACE INTO embeddings(chunk_id,model_key,vector)
                SELECT ?,?,? WHERE EXISTS(SELECT 1 FROM chunks WHERE id=?)""",[(id,model_key,json.dumps(v),id) for id,v in vectors.items()])

    def save_history(self,cid,question,response):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            self._collection(db,cid)
            ids={s["doc_id"] for s in response["sources"]}
            live={r[0] for r in db.execute("SELECT id FROM documents WHERE collection_id=?",(cid,))}
            # Avoid persisting a response if a concurrent deletion invalidated its sources.
            if not ids<=live:return None
            for source in response["sources"]:
                version=db.execute("SELECT version FROM documents WHERE id=?",(source["doc_id"],)).fetchone()
                if not version or version[0]!=source["version"]:return None
            hid=db.execute("INSERT INTO history(collection_id,question,response_json) VALUES(?,?,?)",(cid,question,json.dumps(response,ensure_ascii=False))).lastrowid
            db.executemany("INSERT INTO history_docs(history_id,doc_id) VALUES(?,?)",[(hid,i) for i in ids])
            db.execute("DELETE FROM history WHERE collection_id=? AND id NOT IN (SELECT id FROM history WHERE collection_id=? ORDER BY id DESC LIMIT 150)",(cid,cid))
            return hid

    def history(self,cid):
        with self.connection() as db:
            self._collection(db,cid)
            return [{"id":r["id"],"question":r["question"],"response":json.loads(r["response_json"]),"feedback":r["feedback"],"created_at":r["created_at"]} for r in db.execute("SELECT * FROM history WHERE collection_id=? ORDER BY id DESC LIMIT 50",(cid,))]
    def clear_history(self,cid):
        with self.connection() as db:self._collection(db,cid);db.execute("DELETE FROM history WHERE collection_id=?",(cid,))
        return {"cleared":True}
    def feedback(self,cid,hid,value):
        with self.connection() as db:
            cur=db.execute("UPDATE history SET feedback=? WHERE id=? AND collection_id=?",(value,hid,cid))
            if cur.rowcount!=1:raise StoreError("History entry not found",404)
        return {"id":hid,"feedback":value}
    def stats(self,cid):
        with self.connection() as db:
            self._collection(db,cid)
            documents=db.execute("SELECT COUNT(*),COALESCE(SUM(char_count),0) FROM documents WHERE collection_id=?",(cid,)).fetchone()
            chunks=db.execute("SELECT COUNT(*) FROM chunks JOIN documents ON documents.id=doc_id WHERE collection_id=?",(cid,)).fetchone()[0]
            history=db.execute("SELECT COUNT(*),COALESCE(SUM(feedback=1),0),COALESCE(SUM(feedback=-1),0) FROM history WHERE collection_id=?",(cid,)).fetchone()
            return {"documents":documents[0],"characters":documents[1],"chunks":chunks,"saved_questions":history[0],"helpful":history[1],"unhelpful":history[2]}
