import sqlite3, os, json
from pathlib import Path
DB=Path(os.environ.get("OPS_DB","ops.sqlite3"))
def connect():
    db=sqlite3.connect(DB,timeout=10);db.row_factory=sqlite3.Row
    db.executescript("""
    CREATE TABLE IF NOT EXISTS incidents(id TEXT PRIMARY KEY,service TEXT,severity TEXT,status TEXT,summary TEXT);
    CREATE TABLE IF NOT EXISTS proposals(id INTEGER PRIMARY KEY,status TEXT NOT NULL,incident TEXT,action TEXT,reason TEXT);
    CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,proposal INTEGER,event TEXT,detail TEXT);
    """)
    return db
def seed():
    with connect() as db:
        db.executemany("INSERT OR IGNORE INTO incidents VALUES(?,?,?,?,?)",[
            ("INC-101","payments","P1","open","Elevated transaction error rate after deployment."),
            ("INC-102","search","P2","open","Indexing queue lag exceeded threshold."),
            ("INC-103","notifications","P3","open","Email delivery rate dropped.")])
def lookup(incident):
    with connect() as db:return dict(row) if (row:=db.execute("SELECT * FROM incidents WHERE id=?",(incident,)).fetchone()) else None
def proposal(incident,action,reason):
    with connect() as db:
        id=db.execute("INSERT INTO proposals(status,incident,action,reason) VALUES('pending',?,?,?)",(incident,action,reason)).lastrowid
        db.execute("INSERT INTO audit(proposal,event,detail) VALUES(?,?,?)",(id,"proposed",reason))
    return {"proposal_id":id,"status":"pending","incident":incident,"action":action,"reason":reason}
def decide(id,decision):
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row=db.execute("SELECT * FROM proposals WHERE id=?",(id,)).fetchone()
        if not row:raise KeyError("Proposal not found")
        if row["status"]!="pending":return {"proposal_id":id,"status":row["status"],"changed":False}
        if decision=="approve":
            cur=db.execute("UPDATE incidents SET status=? WHERE id=?",("escalated" if row["action"]=="escalate" else "investigating",row["incident"]))
            if cur.rowcount!=1:raise KeyError("Incident not found")
        status="approved" if decision=="approve" else "rejected"
        db.execute("UPDATE proposals SET status=? WHERE id=?",(status,id))
        db.execute("INSERT INTO audit(proposal,event,detail) VALUES(?,?,?)",(id,status,row["action"]))
        return {"proposal_id":id,"status":status,"changed":True,"incident":row["incident"]}
def snapshot():
    with connect() as db:return {t:[dict(x) for x in db.execute("SELECT * FROM "+t+" ORDER BY id DESC")] for t in ("incidents","proposals","audit")}
