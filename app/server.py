from __future__ import annotations

import json
import os
import shutil
import threading
from dataclasses import asdict
from pathlib import Path

from fastapi import Body, FastAPI, File, Form, Header, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from langgraph.types import Command
from pydantic import ValidationError

from app.agent.conversation.router import route
from app.agent.knowledge_rag import answer_question
from app.agent.memory import CaseStore, similar_cases
from app.auth import AuthError, AuthStore, SESSION_COOKIE
from app.agent.runs.pipeline import build_full_pipeline
from app.agent.runs.review_graph import build_review_graph
from app.agent.service import RunService
from app.audit import AuditStore
from app.conversations import ConversationStore
from app.engine.pdf import render_first_page
from app.ratelimit import RateLimiter
from app.jobs.store import JobStore
from app.knowledge import KnowledgeError, KnowledgeService, KnowledgeStore
from app.knowledge.embed import build_embedder_from_env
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
AUTH_DB = Path(os.getenv("VALVEMIND_AUTH_DB", "outputs/auth.db"))
CASE_DB = Path(os.getenv("VALVEMIND_CASE_DB", "outputs/cases.db"))
AUDIT_DB = Path(os.getenv("VALVEMIND_AUDIT_DB", "outputs/audit.db"))
CONVERSATION_DB = Path(os.getenv("VALVEMIND_CONVERSATION_DB", "outputs/conversations.db"))
ADMIN_TOKEN = os.getenv("VALVEMIND_ADMIN_TOKEN", "").strip()
SESSION_HOURS = int(os.getenv("VALVEMIND_SESSION_HOURS", "12"))
COOKIE_SECURE = os.getenv("VALVEMIND_SECURE_COOKIES", "0").strip().lower() in {"1", "true", "yes"}
ADMIN_USER = os.getenv("VALVEMIND_ADMIN_USER", "admin")
ADMIN_PASSWORD = os.getenv("VALVEMIND_ADMIN_PASSWORD", "valvemind")

store = JobStore(DB_PATH)
case_store = CaseStore(CASE_DB)
conversations = ConversationStore(CONVERSATION_DB)
runs = RunService(
    store,
    checkpointer=None,
    graphs={
        "full": build_full_pipeline(
            store, OUTPUT_DIR, cancel_check=lambda run_id: runs.is_cancelled(run_id)
        )
    },
    output_dir=OUTPUT_DIR,
    cases=case_store,
)
knowledge_store = KnowledgeStore(KNOWLEDGE_DB)
knowledge = KnowledgeService(
    knowledge_store, KNOWLEDGE_DIR, embedder=build_embedder_from_env()
)
if os.getenv("VALVEMIND_SEED_KNOWLEDGE", "1").strip().lower() not in {"0", "false", "no"}:
    seed_demo(knowledge_store)
if knowledge.embedder is not None:
    knowledge.rebuild_vectors()
auth = AuthStore(AUTH_DB)
auth.ensure_admin(ADMIN_USER, ADMIN_PASSWORD)
audit = AuditStore(AUDIT_DB)
login_limiter = RateLimiter(
    int(os.getenv("VALVEMIND_LOGIN_LIMIT", "30")), 60
)
review_graph = build_review_graph(checkpointer=None, knowledge=knowledge)
app = FastAPI(title="ValveMind")


def _admin_token_ok(token: str | None) -> bool:
    return bool(ADMIN_TOKEN) and token == ADMIN_TOKEN


def _current_user(request: Request) -> dict | None:
    return auth.get_session(request.cookies.get(SESSION_COOKIE))


def _require_user(request: Request) -> dict:
    user = _current_user(request)
    if user is None:
        raise HTTPException(status_code=401, detail="login required")
    return user


def _require_reader(request: Request, token: str | None) -> dict | None:
    if _admin_token_ok(token):
        return None
    return _require_user(request)


def _require_admin_access(request: Request, token: str | None) -> dict | None:
    if _admin_token_ok(token):
        return None
    user = _require_user(request)
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="admin role required")
    return user


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "openfoam": shutil.which("simpleFoam") is not None}


@app.post("/api/auth/login")
def login(request: Request, response: Response, payload: dict = Body(...)) -> dict:
    username = str(payload.get("username", ""))
    ip = request.client.host if request.client else "unknown"
    if not login_limiter.allow(f"{ip}:{username}"):
        raise HTTPException(status_code=429, detail="登录尝试过于频繁，请稍后再试")
    user = auth.authenticate(username, str(payload.get("password", "")))
    if user is None:
        audit.log(username or ip, "login_failed", "session", {"ip": ip})
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    audit.log(user["username"], "login", "session", {"ip": ip})
    token, expires_at = auth.create_session(user["id"], hours=SESSION_HOURS)
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=SESSION_HOURS * 3600,
        httponly=True,
        samesite="lax",
        secure=COOKIE_SECURE,
        path="/",
    )
    return {"user": user, "expires_at": expires_at}


@app.post("/api/auth/logout")
def logout(request: Request, response: Response) -> dict:
    auth.delete_session(request.cookies.get(SESSION_COOKIE))
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"ok": True}


@app.get("/api/auth/me")
def me(request: Request) -> dict:
    return {"user": _require_user(request)}


@app.get("/api/users")
def list_users(
    request: Request,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    _require_admin_access(request, x_admin_token)
    return {"users": auth.list_users()}


@app.post("/api/users", status_code=201)
def create_user(
    request: Request,
    payload: dict = Body(...),
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    actor = _require_admin_access(request, x_admin_token)
    try:
        user = auth.create_user(
            str(payload.get("username", "")),
            str(payload.get("password", "")),
            role=str(payload.get("role", "viewer")),
        )
    except AuthError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    audit.log(
        (actor or {}).get("username") or "admin-token",
        "user_create",
        str(user["id"]),
        {"role": user["role"]},
    )
    return {"user": user}


@app.patch("/api/users/{user_id}")
def update_user(
    user_id: int,
    request: Request,
    payload: dict = Body(...),
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    actor = _require_admin_access(request, x_admin_token)
    if "active" in payload and not isinstance(payload["active"], bool):
        raise HTTPException(status_code=422, detail="active must be a boolean")
    try:
        user = auth.update_user(
            user_id,
            actor_id=(actor or {}).get("id"),
            role=payload.get("role"),
            active=payload.get("active"),
            password=payload.get("password"),
        )
    except AuthError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    audit.log(
        (actor or {}).get("username") or "admin-token",
        "user_update",
        str(user_id),
        {
            key: payload[key]
            for key in ("role", "active")
            if key in payload
        },
    )
    return {"user": user}


@app.get("/api/audit")
def list_audit(
    request: Request,
    offset: int = 0,
    limit: int = 50,
    actor: str | None = None,
    action: str | None = None,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    _require_admin_access(request, x_admin_token)
    return {
        "entries": audit.list(
            offset=offset, limit=limit, actor=actor, action=action
        ),
        "total": audit.count(),
    }


def _require_job_access(request: Request, job, token: str | None = None):
    if _admin_token_ok(token):
        return None
    user = _current_user(request)
    if user is None:
        raise HTTPException(status_code=401, detail="login required")
    if user["role"] == "admin":
        return user
    if job.owner_id is not None and job.owner_id != user["id"]:
        raise HTTPException(status_code=404, detail="job not found")
    return user


@app.post("/api/jobs", status_code=201)
async def create_job(
    request: Request,
    file: UploadFile = File(...),
    params: str = Form(...),
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    user = _require_reader(request, x_admin_token)
    filename = file.filename or ""
    if Path(filename).suffix.lower() != ".pdf":
        raise HTTPException(status_code=400, detail="only PDF files are accepted")
    try:
        AnalyzeRequest.model_validate_json(params)
    except ValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=exc.errors(include_url=False, include_context=False),
        ) from exc

    data = await file.read()
    if len(data) > MAX_PDF_BYTES:
        raise HTTPException(status_code=413, detail="PDF exceeds 20 MB")

    owner_id = user["id"] if user else None
    job_id = store.create(params, None, owner_id=owner_id)
    job_dir = OUTPUT_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    target = job_dir / "drawing.pdf"
    target.write_bytes(data)
    store.update(job_id, file_path=str(target))
    audit.log(user["username"] if user else "admin-token", "job_create", job_id)
    return {"job_id": job_id}


@app.get("/api/jobs/{job_id}/page.png")
def get_page_png(
    job_id: str,
    request: Request,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
):
    job = store.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job not found")
    _require_job_access(request, job, x_admin_token)
    if not job.file_path or not Path(job.file_path).exists():
        raise HTTPException(status_code=404, detail="drawing not found")
    target = OUTPUT_DIR / job_id / "drawing" / "page.png"
    if not target.exists():
        try:
            target = render_first_page(job.file_path, target.parent, dpi=150)
        except Exception as exc:
            raise HTTPException(
                status_code=422, detail="unable to render drawing page"
            ) from exc
    return FileResponse(target, media_type="image/png")


@app.get("/api/jobs")
def list_jobs(
    request: Request,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> list[dict]:
    user = _require_reader(request, x_admin_token)
    owner = None if user is None or user["role"] == "admin" else user["id"]
    return [asdict(job) for job in store.list(owner_id=owner)]


@app.get("/api/jobs/{job_id}")
def get_job(
    job_id: str,
    request: Request,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    job = store.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job not found")
    _require_job_access(request, job, x_admin_token)
    return asdict(job)


@app.get("/api/jobs/{job_id}/result")
def get_result(
    job_id: str,
    request: Request,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
):
    job = store.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job not found")
    _require_job_access(request, job, x_admin_token)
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
def start_run(
    job_id: str,
    request: Request,
    payload: dict = Body(...),
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    job = store.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job not found")
    user = _require_job_access(request, job, x_admin_token)
    kind = payload.get("kind", "cfd")
    run_id = runs.enqueue(job_id, kind, payload.get("params", {}))
    audit.log(
        user["username"] if user else "admin-token",
        "run_start",
        job_id,
        {"kind": kind, "run_id": run_id},
    )

    def _run() -> None:
        try:
            runs.run_once(run_id)
        except Exception:
            pass

    threading.Thread(target=_run, daemon=True).start()
    return {"run_id": run_id}


@app.post("/api/jobs/{job_id}/plots")
def request_plot(
    job_id: str,
    request: Request,
    payload: dict = Body(...),
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    job = store.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job not found")
    _require_job_access(request, job, x_admin_token)
    raise HTTPException(status_code=501, detail="custom plots are not implemented")


@app.get("/api/jobs/{job_id}/events")
def get_events(
    job_id: str,
    request: Request,
    after: int = 0,
    stream: bool = False,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
):
    job = store.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job not found")
    _require_job_access(request, job, x_admin_token)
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
def confirm_process(
    job_id: str,
    request: Request,
    payload: dict = Body(...),
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    job = store.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job not found")
    _require_job_access(request, job, x_admin_token)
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
    request: Request,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    user = _current_user(request)
    return {
        "required": True,
        "authenticated": bool(user or _admin_token_ok(x_admin_token)),
        "role": user["role"] if user else None,
    }


@app.get("/api/knowledge/docs")
def list_knowledge_docs(
    request: Request,
    include_internal: bool = False,
    offset: int = 0,
    limit: int | None = None,
    q: str = "",
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> list[dict]:
    if include_internal:
        _require_reader(request, x_admin_token)
    return knowledge.list_docs(
        include_internal=include_internal,
        offset=offset,
        limit=limit,
        query=q or None,
    )


@app.get("/api/knowledge/docs/{doc_id}")
def get_knowledge_doc(
    doc_id: str,
    request: Request,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    doc = knowledge.get_doc(doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="document not found")
    if doc["sensitivity"] == "internal":
        _require_reader(request, x_admin_token)
    return doc


@app.delete("/api/knowledge/docs/{doc_id}")
def delete_knowledge_doc(
    doc_id: str,
    request: Request,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    actor = _require_admin_access(request, x_admin_token)
    if not knowledge.delete_doc(doc_id):
        raise HTTPException(status_code=404, detail="document not found")
    audit.log((actor or {}).get("username") or "admin-token", "knowledge_delete", doc_id)
    return {"deleted": doc_id}


@app.post("/api/knowledge/rebuild")
def rebuild_knowledge(
    request: Request,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    actor = _require_admin_access(request, x_admin_token)
    docs = knowledge_store.rebuild_index()
    vectors = knowledge.rebuild_vectors()
    audit.log(
        (actor or {}).get("username") or "admin-token",
        "knowledge_rebuild",
        "index",
        {"docs": docs, "vectors": vectors},
    )
    return {"docs": docs, "vectors": vectors}


@app.post("/api/knowledge/search")
def search_knowledge(
    request: Request,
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
        _require_reader(request, x_admin_token)
    filters = payload.get("filters") or {}
    if not isinstance(filters, dict):
        raise HTTPException(status_code=422, detail="filters must be an object")
    return {"query": query, "hits": knowledge.search(query, filters=filters, k=k, public_only=public_only)}


@app.post("/api/knowledge/answer")
def answer_knowledge(
    request: Request,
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
        _require_reader(request, x_admin_token)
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
    request: Request,
    file: UploadFile = File(...),
    meta: str = Form(...),
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    actor = _require_admin_access(request, x_admin_token)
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
    audit.log(
        (actor or {}).get("username") or "admin-token",
        "knowledge_ingest",
        doc["doc_id"],
        {"version": doc["version"], "sensitivity": doc["sensitivity"]},
    )
    summary = {key: value for key, value in doc.items() if key != "chunks"}
    return {"doc": summary}


def _is_admin(request: Request, token: str | None) -> bool:
    if _admin_token_ok(token):
        return True
    user = _current_user(request)
    return bool(user and user.get("role") == "admin")


@app.get("/api/cases")
def list_cases(
    request: Request,
    public_only: bool = True,
    k: int = 50,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    if not public_only and not _is_admin(request, x_admin_token):
        raise HTTPException(status_code=401, detail="admin required")
    return {"cases": case_store.list(public_only=public_only, k=k)}


@app.get("/api/cases/{case_id}")
def get_case(
    case_id: str,
    request: Request,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    card = case_store.get(case_id)
    if card is None or (card["sensitivity"] != "public" and not _is_admin(request, x_admin_token)):
        raise HTTPException(status_code=404, detail="case not found")
    return {"case": card}


@app.post("/api/cases/search")
def search_cases(payload: dict = Body(...),) -> dict:
    k = max(1, min(int(payload.get("k", 10) or 10), 50))
    current = payload.get("case")
    if isinstance(current, dict):
        return {"cases": similar_cases(current, case_store.list(public_only=True, k=50), k=k)}
    query = str(payload.get("query", "")).strip()
    filters = payload.get("filters") or {}
    if not isinstance(filters, dict):
        raise HTTPException(status_code=422, detail="filters must be an object")
    return {"cases": case_store.search(query, filters=filters, k=k, public_only=True)}


@app.post("/api/route")
def route_message(request: Request, payload: dict = Body(...)) -> dict:
    _require_user(request)
    text = str(payload.get("message", "")).strip()
    if not text:
        raise HTTPException(status_code=422, detail="message is required")
    report = payload.get("report")
    if report is not None and not isinstance(report, dict):
        raise HTTPException(status_code=422, detail="report must be an object")
    intent = route(text, report, client=build_client_from_env())
    return {"kind": intent.kind, "params": intent.params, "text": intent.text}


def _conversation_owner(user: dict) -> int | None:
    return None if user["role"] == "admin" else user["id"]


@app.get("/api/conversations")
def list_conversations(request: Request) -> dict:
    user = _require_user(request)
    return {
        "conversations": conversations.list(owner_id=_conversation_owner(user))
    }


@app.post("/api/conversations", status_code=201)
def create_conversation(request: Request, payload: dict = Body(...)) -> dict:
    user = _require_user(request)
    title = str(payload.get("title") or "新对话").strip()[:120] or "新对话"
    return conversations.create(owner_id=user["id"], title=title)


@app.get("/api/conversations/{conversation_id}")
def get_conversation(conversation_id: str, request: Request) -> dict:
    user = _require_user(request)
    conversation = conversations.get(
        conversation_id, owner_id=_conversation_owner(user)
    )
    if conversation is None:
        raise HTTPException(status_code=404, detail="conversation not found")
    return conversation


@app.post("/api/conversations/{conversation_id}/messages")
def append_conversation_message(
    conversation_id: str, request: Request, payload: dict = Body(...)
) -> dict:
    user = _require_user(request)
    existing = conversations.get(
        conversation_id, owner_id=_conversation_owner(user)
    )
    if existing is None:
        raise HTTPException(status_code=404, detail="conversation not found")
    role = str(payload.get("role", "")).strip()
    text = str(payload.get("text", ""))
    if role not in ("user", "assistant"):
        raise HTTPException(status_code=422, detail="role must be user or assistant")
    if not text:
        raise HTTPException(status_code=422, detail="text is required")
    meta = payload.get("meta")
    if meta is not None and not isinstance(meta, dict):
        raise HTTPException(status_code=422, detail="meta must be an object")
    return conversations.append_message(conversation_id, role, text, meta=meta)


@app.delete("/api/conversations/{conversation_id}")
def delete_conversation(conversation_id: str, request: Request) -> dict:
    user = _require_user(request)
    existing = conversations.get(
        conversation_id, owner_id=_conversation_owner(user)
    )
    if existing is None:
        raise HTTPException(status_code=404, detail="conversation not found")
    conversations.delete(conversation_id)
    return {"ok": True}


app.mount(
    "/",
    StaticFiles(directory=Path(__file__).parent / "web", html=True),
    name="web",
)
