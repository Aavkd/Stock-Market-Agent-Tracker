from fastapi import APIRouter, HTTPException, Depends, Request
from sse_starlette.sse import EventSourceResponse
from typing import List
from pydantic import BaseModel
import uuid
import threading
import time
import json
from database import get_db
from models import AIReport, AnalysisRequest
from agents.orchestrator import OrchestratorAgent
from agents.backtester import BacktesterAgent

router = APIRouter()

JOBS: dict[str, dict] = {}
# structure: { job_id: { "status": str, "stage": int, "progress": int, "label": str, "report_id": int|None } }

class BacktestRequest(BaseModel):
    ticker: str
    baseline_date: str

def progress_callback(job_id: str):
    def callback(stage: int, label: str, progress: int, status: str, report_id: int = None):
        JOBS[job_id]["stage"] = stage
        JOBS[job_id]["label"] = label
        JOBS[job_id]["progress"] = progress
        JOBS[job_id]["status"] = status
        if report_id is not None:
            JOBS[job_id]["report_id"] = report_id
    return callback

def run_orchestrator(ticker: str, job_id: str, conn):
    agent = OrchestratorAgent()
    try:
        agent.run(ticker, job_id, progress_callback(job_id), conn)
    except Exception as e:
        JOBS[job_id]["status"] = "error"
        JOBS[job_id]["label"] = f"Error: {str(e)}"
    finally:
        conn.close()

@router.post("/run")
def run_analysis(req: AnalysisRequest, db=Depends(get_db)):
    job_id = str(uuid.uuid4())
    JOBS[job_id] = {
        "status": "starting",
        "stage": 0,
        "progress": 0,
        "label": "Initializing...",
        "report_id": None
    }
    
    # We must pass a separate connection to the thread
    # because the sqlite3 connection from get_db() might be closed after this request
    import sqlite3
    import os
    DATABASE_PATH = os.environ.get("DATABASE_PATH", "database.db")
    thread_conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
    thread_conn.row_factory = sqlite3.Row
    
    t = threading.Thread(target=run_orchestrator, args=(req.ticker, job_id, thread_conn), daemon=True)
    t.start()
    return {"job_id": job_id}

@router.get("/stream/{job_id}")
async def stream_analysis(job_id: str, request: Request):
    if job_id not in JOBS:
        raise HTTPException(status_code=404, detail="Job not found")

    async def event_generator():
        while True:
            if await request.is_disconnected():
                break
                
            job_state = JOBS[job_id]
            
            payload = {
                "job_id": job_id,
                "stage": job_state["stage"],
                "label": job_state["label"],
                "progress": job_state["progress"],
                "status": job_state["status"]
            }
            if job_state.get("report_id"):
                payload["report_id"] = job_state["report_id"]
                
            yield json.dumps(payload)
            
            if job_state["status"] in ("complete", "error"):
                break
                
            time.sleep(0.5)

    return EventSourceResponse(event_generator())

@router.get("/{ticker}/latest", response_model=AIReport)
def get_latest_report(ticker: str, db=Depends(get_db)):
    cursor = db.cursor()
    cursor.execute("SELECT * FROM ai_reports WHERE ticker=? ORDER BY created_at DESC LIMIT 1", (ticker,))
    row = cursor.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Report not found")
    return dict(row)

@router.get("/{ticker}/history", response_model=List[AIReport])
def get_report_history(ticker: str, db=Depends(get_db)):
    cursor = db.cursor()
    cursor.execute("SELECT * FROM ai_reports WHERE ticker=? ORDER BY created_at DESC", (ticker,))
    rows = cursor.fetchall()
    return [dict(row) for row in rows]

@router.post("/backtest")
def run_backtest(req: BacktestRequest, db=Depends(get_db)):
    agent = BacktesterAgent()
    result = agent.run(req.ticker, req.baseline_date, db)
    return result
