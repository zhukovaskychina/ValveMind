from __future__ import annotations

import json
import os
import shutil
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from pydantic import ValidationError

from app.jobs.queue import RunManager
from app.jobs.store import JobStore
from app.params import AnalyzeRequest

MAX_PDF_BYTES = 20 * 1024 * 1024
DB_PATH = Path(os.getenv("VALVEMIND_DB", "outputs/jobs.db"))
OUTPUT_DIR = Path(os.getenv("VALVEMIND_OUTPUT_DIR", "outputs/jobs"))

store = JobStore(DB_PATH)
runs = RunManager(store, runner=None)
app = FastAPI(title="ValveMind")


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "openfoam": shutil.which("simpleFoam") is not None}


@app.post("/api/jobs", status_code=201)
async def create_job(
    file: UploadFile = File(...),
    params: str = Form(...),
) -> dict:
    filename = file.filename or ""
    if Path(filename).suffix.lower() != ".pdf":
        raise HTTPException(status_code=400, detail="only PDF files are accepted")
    try:
        AnalyzeRequest.model_validate_json(params)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors()) from exc

    data = await file.read()
    if len(data) > MAX_PDF_BYTES:
        raise HTTPException(status_code=413, detail="PDF exceeds 20 MB")

    job_id = store.create(params, None)
    job_dir = OUTPUT_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    target = job_dir / "drawing.pdf"
    target.write_bytes(data)
    store.update(job_id, file_path=str(target))
    return {"job_id": job_id}


@app.get("/api/jobs")
def list_jobs() -> list[dict]:
    return [asdict(job) for job in store.list()]


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str) -> dict:
    job = store.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job not found")
    return asdict(job)


@app.get("/api/jobs/{job_id}/result")
def get_result(job_id: str):
    job = store.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job not found")
    if not job.result_path:
        raise HTTPException(status_code=409, detail="result not ready")
    path = Path(job.result_path)
    if not path.exists():
        raise HTTPException(status_code=409, detail="result not ready")
    return json.loads(path.read_text(encoding="utf-8"))
