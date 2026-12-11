from __future__ import annotations

import json
import os
import shutil
import threading
from dataclasses import asdict
from pathlib import Path

from fastapi import Body, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from langgraph.types import Command
from pydantic import ValidationError

from app.agent.knowledge_rag import answer_question
from app.agent.runs.pipeline import build_full_pipeline
from app.agent.runs.review_graph import build_review_graph
from app.agent.service import RunService
from app.jobs.store import JobStore
from app.knowledge import KnowledgeError, KnowledgeService, KnowledgeStore
from app.knowledge.seed import seed_demo
from app.llm.client import build_client_from_env
from app.params import AnalyzeRequest, Report
from app.ui_schema import to_ui_report

MAX_PDF_BYTES = 20 * 1024 * 1024
MAX_KNOWLEDGE_BYTES = 20 * 1024 * 1024
DB_PATH = Path(os.getenv("VALVEMIND_DB", "outputs/jobs.db"))
OUTPUT_DIR = Path(os.getenv("VALVEMIND_OUTPUT_DIR", "outputs/jobs"))
KNOWLEDGE_DB = Path(os.getenv("VALVEMIND_KNOWLEDGE_DB", "outputs/knowledge.db"))
KNOWLEDGE_DIR = Path(os.getenv("VALVEMIND_KNOWLEDGE_DIR", "outputs/knowledge"))
ADMIN_TOKEN = os.getenv("VALVEMIND_ADMIN_TOKEN", "").strip()

store = JobStore(DB_PATH)
runs = RunService(
    store,
    checkpointer=None,
    graphs={"full": build_full_pipeline(store, OUTPUT_DIR)},
    output_dir=OUTPUT_DIR,
)
knowledge_store = KnowledgeStore(KNOWLEDGE_DB)
knowledge = KnowledgeService(knowledge_store, KNOWLEDGE_DIR)
if os.getenv("VALVEMIND_SEED_KNOWLEDGE", "1").strip().lower() not in {"0", "false", "no"}:
    seed_demo(knowledge_store)
review_graph = build_review_graph(checkpointer=None, knowledge=knowledge)
app = FastAPI(title="ValveMind")


def _admin_authorized(token: str | None) -> bool:
    return not ADMIN_TOKEN or token == ADMIN_TOKEN


def _require_admin(token: str | None) -> None:
    if not _admin_authorized(token):
        raise HTTPException(status_code=401, detail="admin token required")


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
    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw.get("cfd"), dict) and "results" in raw["cfd"]:
        return to_ui_report(Report.model_validate(raw), job={"id": job.id})
    return raw


@app.post("/api/jobs/{job_id}/runs")
def start_run(job_id: str, payload: dict = Body(...)) -> dict:
    job = store.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job not found")
    run_id = runs.enqueue(
        job_id, payload.get("kind", "cfd"), payload.get("params", {})
    )

    def _run() -> None:
        try:
            runs.run_once(run_id)
        except Exception:
            pass

    threading.Thread(target=_run, daemon=True).start()
    return {"run_id": run_id}


@app.post("/api/jobs/{job_id}/plots")
def request_plot(job_id: str, payload: dict = Body(...)) -> dict:
    job = store.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job not found")
    return {"status": "accepted", "request": payload.get("request", "")}


@app.get("/api/jobs/{job_id}/events")
def get_events(job_id: str, after: int = 0, stream: bool = False):
    events = store.list_events_for_job(job_id, after)
    if events is None:
        raise HTTPException(status_code=404, detail="job not found")
    if stream:
        def generate():
            for item in events:
                yield f"data: {json.dumps(item, ensure_ascii=False)}\n\n"

        return StreamingResponse(generate(), media_type="text/event-stream")
    return events


@app.post("/api/jobs/{job_id}/process/confirm")
def confirm_process(job_id: str, payload: dict = Body(...)) -> dict:
    job = store.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job not found")
    if not payload.get("ack"):
        raise HTTPException(status_code=422, detail="ack is required")

    config = {"configurable": {"thread_id": f"{job_id}:review"}}
    snapshot = review_graph.get_state(config)
    result_path = Path(job.result_path) if job.result_path else None
    report = None
    if result_path and result_path.exists():
        report = json.loads(result_path.read_text(encoding="utf-8"))

    if not snapshot.interrupts:
        process = (report or {}).get("process", {})
        missing = process.get("missing") or [
            {"key": f"missing-{i}", "label": text}
            for i, text in enumerate(process.get("missing_info", []))
        ]
        review_graph.invoke(
            {
                "job_id": job_id,
                "run_id": job.current_run_id or "",
                "missing": missing,
                "route": process.get("rows", []),
                "review": {},
            },
            config,
        )

    result = review_graph.invoke(Command(resume=payload), config)
    review = result.get("review", {})
    store.save_review(job_id, review)

    if report is not None and result_path is not None:
        process = report.get("process", {})
        process["review_status"] = (
            "reviewed" if review.get("status") == "confirmed" else "draft"
        )
        process["reviewed_by"] = review.get("reviewer")
        process["reviewed_at"] = review.get("confirmedAt")
        process["review_note"] = review.get("note")
        process["review_filled"] = review.get("filled", {})
        process["review"] = review
        result_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    return {"review": review}


@app.get("/api/knowledge/admin/status")
def knowledge_admin_status(
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    return {"required": bool(ADMIN_TOKEN), "authenticated": _admin_authorized(x_admin_token)}


@app.get("/api/knowledge/docs")
def list_knowledge_docs(
    include_internal: bool = False,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> list[dict]:
    if include_internal:
        _require_admin(x_admin_token)
    return knowledge.list_docs(include_internal=include_internal)


@app.get("/api/knowledge/docs/{doc_id}")
def get_knowledge_doc(
    doc_id: str,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    doc = knowledge.get_doc(doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="document not found")
    if doc["sensitivity"] == "internal":
        _require_admin(x_admin_token)
    return doc


@app.delete("/api/knowledge/docs/{doc_id}")
def delete_knowledge_doc(
    doc_id: str,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    _require_admin(x_admin_token)
    if not knowledge.delete_doc(doc_id):
        raise HTTPException(status_code=404, detail="document not found")
    return {"deleted": doc_id}


@app.post("/api/knowledge/search")
def search_knowledge(
    payload: dict = Body(...),
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    query = str(payload.get("query", "")).strip()
    if not query:
        raise HTTPException(status_code=422, detail="query is required")
    try:
        k = int(payload.get("k", 6))
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail="k must be an integer") from exc
    public_only = bool(payload.get("public_only", True))
    if not public_only:
        _require_admin(x_admin_token)
    filters = payload.get("filters") or {}
    if not isinstance(filters, dict):
        raise HTTPException(status_code=422, detail="filters must be an object")
    return {"query": query, "hits": knowledge.search(query, filters=filters, k=k, public_only=public_only)}


@app.post("/api/knowledge/answer")
def answer_knowledge(
    payload: dict = Body(...),
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    query = str(payload.get("query", "")).strip()
    if not query:
        raise HTTPException(status_code=422, detail="query is required")
    try:
        k = int(payload.get("k", 6))
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail="k must be an integer") from exc
    public_only = bool(payload.get("public_only", True))
    if not public_only:
        _require_admin(x_admin_token)
    filters = payload.get("filters") or {}
    if not isinstance(filters, dict):
        raise HTTPException(status_code=422, detail="filters must be an object")
    return answer_question(
        knowledge.search,
        query,
        k=k,
        filters=filters,
        public_only=public_only,
        client=build_client_from_env(),
    )


@app.post("/api/knowledge/ingest", status_code=201)
async def ingest_knowledge(
    file: UploadFile = File(...),
    meta: str = Form(...),
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    _require_admin(x_admin_token)
    filename = file.filename or ""
    suffix = Path(filename).suffix.lower()
    if suffix not in {".pdf", ".txt", ".md", ".markdown"}:
        raise HTTPException(status_code=415, detail="only PDF, TXT, and Markdown files are accepted")
    try:
        meta_data = json.loads(meta)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=422, detail="meta must be valid JSON") from exc
    if not isinstance(meta_data, dict):
        raise HTTPException(status_code=422, detail="meta must be an object")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=422, detail="file is empty")
    if len(data) > MAX_KNOWLEDGE_BYTES:
        raise HTTPException(status_code=413, detail="file exceeds 20 MB")
    try:
        doc = knowledge.ingest(filename, data, meta_data)
    except KnowledgeError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    summary = {key: value for key, value in doc.items() if key != "chunks"}
    return {"doc": summary}


app.mount(
    "/",
    StaticFiles(directory=Path(__file__).parent / "web", html=True),
    name="web",
)
