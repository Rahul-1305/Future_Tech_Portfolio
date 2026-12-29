"""StreamPulse: durable event ingestion, replay and event-time projections."""
import os, sqlite3, json, asyncio, random, time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse, HTMLResponse
from pydantic import BaseModel, Field, AwareDatetime
from ui import dashboard
DB=Path(os.environ.get("STREAM_DB","events.sqlite3"))
app=FastAPI(title="StreamPulse",description="Append-only event stream with transactional analytics projections.")
def connect():
    db=sqlite3.connect(DB,timeout=10);db.row_factory=sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY AUTOINCREMENT,event_id TEXT UNIQUE NOT NULL,service TEXT,event_time TEXT,status INTEGER,latency REAL);
    CREATE TABLE IF NOT EXISTS projection(bucket TEXT,service TEXT,count INTEGER,errors INTEGER,total_latency REAL,PRIMARY KEY(bucket,service));
    CREATE TABLE IF NOT EXISTS checkpoint(id INTEGER PRIMARY KEY CHECK(id=1),seq INTEGER);
    INSERT OR IGNORE INTO checkpoint VALUES(1,0);
    """)
    return db
class Event(BaseModel):
    event_id:str=Field(min_length=1,max_length=100)
    service:str=Field(pattern=r"^[a-zA-Z0-9_-]{1,40}$")
    event_time:AwareDatetime
    status:int=Field(ge=100,le=599)
    latency_ms:float=Field(ge=0,le=120000,allow_inf_nan=False)
class Batch(BaseModel):
    events:list[Event]=Field(min_length=1,max_length=500)
class Seed(BaseModel):
    seed:int=Field(default=42,ge=0,le=100000)
    count:int=Field(default=100,ge=1,le=500)
class Process(BaseModel):
    limit:int=Field(default=500,ge=1,le=5000)
def ingest(events):
    inserted=duplicate=0
    with connect() as db:
        for e in events:
            t=e.event_time.astimezone(timezone.utc).isoformat()
            params=(e.event_id,e.service,t,e.status,e.latency_ms)
            cur=db.execute("INSERT OR IGNORE INTO events(event_id,service,event_time,status,latency) VALUES(?,?,?,?,?)",params)
            if cur.rowcount:inserted+=1
            else:
                old=db.execute("SELECT event_id,service,event_time,status,latency FROM events WHERE event_id=?",(e.event_id,)).fetchone()
                if tuple(old)!=params:raise ValueError(f"Conflicting duplicate event_id: {e.event_id}")
                duplicate+=1
    return {"inserted":inserted,"duplicates":duplicate}
def project(limit=500,rebuild=False):
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        if rebuild:
            db.execute("DELETE FROM projection");db.execute("UPDATE checkpoint SET seq=0 WHERE id=1")
        checkpoint=db.execute("SELECT seq FROM checkpoint WHERE id=1").fetchone()[0]
        rows=db.execute("SELECT * FROM events WHERE seq>? ORDER BY seq LIMIT ?",(checkpoint,limit)).fetchall()
        for e in rows:
            t=datetime.fromisoformat(e["event_time"]).replace(second=0,microsecond=0).isoformat()
            db.execute("""INSERT INTO projection VALUES(?,?,1,?,?)
              ON CONFLICT(bucket,service) DO UPDATE SET count=count+1,errors=errors+excluded.errors,total_latency=total_latency+excluded.total_latency""",
              (t,e["service"],int(e["status"]>=500),e["latency"]))
        if rows:checkpoint=rows[-1]["seq"]
        db.execute("UPDATE checkpoint SET seq=? WHERE id=1",(checkpoint,))
        pending=db.execute("SELECT COUNT(*) FROM events WHERE seq>?",(checkpoint,)).fetchone()[0]
    return {"processed":len(rows),"checkpoint":checkpoint,"pending":pending}
def metrics():
    with connect() as db:
        summary=[{"service":r["service"],"events":r["n"],"errors":r["e"],"error_rate":round(r["e"]/r["n"],4),"avg_latency_ms":round(r["lat"]/r["n"],2)} for r in db.execute("SELECT service,SUM(count) n,SUM(errors) e,SUM(total_latency) lat FROM projection GROUP BY service ORDER BY n DESC")]
        windows=[{**dict(r),"avg_latency_ms":round(r["total_latency"]/r["count"],2)} for r in db.execute("SELECT * FROM projection ORDER BY bucket DESC,service LIMIT 30")]
        count=db.execute("SELECT COUNT(*) FROM events").fetchone()[0]
        checkpoint=db.execute("SELECT seq FROM checkpoint WHERE id=1").fetchone()[0]
        pending=db.execute("SELECT COUNT(*) FROM events WHERE seq>?",(checkpoint,)).fetchone()[0]
    return {"total_events":count,"checkpoint":checkpoint,"pending":pending,"services":summary,"recent_windows":windows}
@app.get("/")
def home():
    return dashboard("StreamPulse","Ingest request telemetry, process a durable event stream and inspect per-service event-time analytics.","Real-time data engineering",[
        {"label":"Generate synthetic events","path":"/api/demo","method":"POST","fields":[{"name":"seed","type":"number","default":42},{"name":"count","type":"number","default":100}],"hint":"Repeat the same seed and count to demonstrate duplicate suppression."},
        {"label":"Process pending events","path":"/api/process","method":"POST","fields":[{"name":"limit","type":"number","default":500}],"hint":"Each batch updates the projection and checkpoint atomically."},
        {"label":"Analytics dashboard","path":"/api/metrics","hint":"Open /live for an automatically refreshing view."},
        {"label":"Ingest event batch","path":"/api/events","method":"POST","fields":[{"name":"events","type":"json","default":[{"event_id":"custom-1","service":"checkout","event_time":"2026-01-01T10:00:00Z","status":503,"latency_ms":138.2}]}]},
        {"label":"Reset and replay projection","path":"/api/replay","method":"POST","fields":[{"name":"limit","type":"number","default":5000}],"hint":"Rebuild aggregate data from the durable event log; use Process to drain remaining events."}
    ],accent="#75c6f5")
@app.post("/api/events")
def add(body:Batch):
    try:return ingest(body.events)
    except ValueError as e:raise HTTPException(409,str(e))
@app.post("/api/demo")
def demo(body:Seed):
    rng=random.Random(body.seed);base=datetime(2026,1,1,12,tzinfo=timezone.utc)
    events=[Event(event_id=f"demo-{body.seed}-{i}",service=rng.choice(["checkout","search","accounts"]),event_time=base+timedelta(seconds=rng.randrange(0,600)),status=503 if rng.random()<.12 else 200,latency_ms=round(rng.uniform(20,400),2)) for i in range(body.count)]
    return ingest(events)
@app.post("/api/process")
def process(body:Process):return project(body.limit)
@app.post("/api/replay")
def replay(body:Process):return project(body.limit,True)
@app.get("/api/metrics")
def report():return metrics()
@app.get("/api/live")
async def live(request:Request):
    async def stream():
        for _ in range(60):
            if await request.is_disconnected():break
            yield "data: "+json.dumps(await asyncio.to_thread(metrics))+"\n\n"
            await asyncio.sleep(2)
    return StreamingResponse(stream(),media_type="text/event-stream",headers={"Cache-Control":"no-cache","X-Accel-Buffering":"no"})
@app.get("/live",response_class=HTMLResponse)
def live_page():return Path(__file__).with_name("live.html").read_text()
