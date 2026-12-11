# ValveMind 缺口修复实施计划（2026-12-11）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans or superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把“知识库 + 对话”从演示壳补成可真实使用的链路：服务端真正跑任务、对话回答带可校验引用、案例记忆可检索，并补齐上传读图与基础权限。

**Architecture:** 保持现有分层不动：`app/engine/` 纯工具，`app/agent/` 编排，`app/jobs/` 持久化，`app/server.py` 只做 HTTP。新增一个 `PipelineGraph` 把 intake 与 cfd 串成一次可执行任务，直接作为 `RunService.graphs` 的 `full` 项，复用现有两张图而不是重写。知识库继续用 SQLite FTS5；RAG 只增加“检索 → 组上下文 → 生成 → 引用校验”一层。案例记忆独立成 `app/agent/memory/`，只存结构化案例卡。

**Tech Stack:** FastAPI, LangGraph, SQLite/FTS5, PyMuPDF, 现有 OpenFOAM Docker 路径。

**Spec:** `docs/plans/2026-12-10-valvemind-langgraph-implementation.md`（Task 17/18/19）与本次缺口盘点。

## Global Constraints

- 厂商 ASME/API 图纸仅限内部：不入公开检索、不外发、不进案例卡、不进 LLM 上下文。
- 公开检索与公开案例检索只返回 `sensitivity=public`；内部内容必须带管理令牌。
- 知识库只入授权/公开文档；仓库不提交标准全文，只提交条款级片段与引用。
- 规范性回答必须带 `标准号 + 条款 + 版本 + 生效日期`；无命中必须回答“知识库未收录”，不得补写条款号。
- RAG 与案例只做解释/参考，不得改写当前 `process`、`cfd`、`verdict`。
- LLM 只接收结构化结果卡与检索片段，不接收 PDF/图片。
- 未接线或运行失败的任务必须进入 `failed` 并有终态事件，不能停留在 `queued`。
- 测试先写、先看失败；每个任务结束跑全量 `python -m pytest tests -q`。

## Review Focus

- **上传非样例 PDF**：不得把样例图纸的抽取结果当成上传文件的结果展示；必须标注数据来源（客户端提供/样例），否则演示结论失真。
- **缺失图/异常**：`graphs` 缺项或图抛错时任务必须 `failed` + 终态事件；不能无限轮询。
- **无命中**：知识库没有相关条款时必须说“未收录”，任何回答里的标准号/条款号都要能在命中元数据中找到。
- **内部数据**：公开检索、公开案例、UI 统计不得出现 `internal` 条目；未授权 ingest/删除必须 401/403。
- **越权改写**：知识库回答、案例提示不得改变当前 CFD 数值或工艺结论。

---

## 阶段 A（P0）：服务端真正跑任务

### Task A1: 共享 PDF 渲染与生产工具装配

**Files:**
- Create: `app/engine/pdf.py`
- Create: `app/agent/runs/factory.py`
- Modify: `scripts/run_demo_job.py:51-57`（改用共享渲染）
- Test: `tests/test_runs_factory.py`

**Interfaces:**
- Produces: `render_first_page(pdf_path: str | Path, out_dir: Path, dpi: int = 110) -> Path`
- Produces: `build_intake_tools(request: AnalyzeRequest) -> IntakeTools`
- Produces: `build_cfd_tools(fake: bool = False, supports_reference: bool = True) -> CfdTools`
- Consumes: `IntakeTools`、`CfdTools`、`MockExtractor`、`build_geometry`、`generate_mesh`、`write_case`、`run_solver`、`postprocess`、`plot_standard`。

- [x] **Step 1: 写失败测试**

```python
# tests/test_runs_factory.py
from pathlib import Path

from app.agent.runs.factory import build_intake_tools
from app.params import AnalyzeRequest


def test_intake_tools_use_request_drawing_data():
    request = AnalyzeRequest.model_validate_json(
        Path("app/demo/sample_params.json").read_text(encoding="utf-8")
    )
    tools = build_intake_tools(request)
    result = tools.extract(Path("app/demo/sample.pdf"))
    assert result.drawing_data.valve.dn == request.drawing_data.valve.dn
    assert tools.convert("app/demo/sample.pdf").exists()
```

- [x] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_runs_factory.py -v`
Expected: FAIL，`app.agent.runs.factory` 不存在。

- [x] **Step 3: 实现**

`app/engine/pdf.py`：把 demo 里的 PyMuPDF 渲染抽出来，输出 `out_dir/page.png`。

`app/agent/runs/factory.py`：返回 `IntakeTools(convert=..., extract=lambda page: MockExtractor(request.drawing_data).extract(page), check=run_checks, process=lambda drawing: analyze_process(drawing, request.process))`；`build_cfd_tools` 与 `scripts/run_demo_job.py` 的真实工具一致，fake=True 时复用 demo 的合成 metrics。

- [x] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_runs_factory.py -v`
Expected: 1 passed。

- [x] **Step 5: 提交**

```bash
git add app/engine/pdf.py app/agent/runs/factory.py scripts/run_demo_job.py tests/test_runs_factory.py
git commit -m "refactor(valvemind): share pdf rendering and production tools"
```

---

### Task A2: PipelineGraph 把 intake 与 cfd 串成一次任务

**Files:**
- Create: `app/agent/runs/pipeline.py`
- Modify: `app/agent/runs/cfd_graph.py:12-32`（`CfdState` 增加 `intake`、`request`）
- Test: `tests/test_pipeline_graph.py`

**Interfaces:**
- Produces: `class PipelineGraph: def invoke(self, state: dict, config: dict | None = None) -> dict`
- Produces: `build_full_pipeline(store, output_dir: Path) -> PipelineGraph`
- `state` 输入：`{"job_id", "run_id", "pdf_path", "request", "events"}`；输出：`{"report": dict, "events": list[dict], "stage": "done"}`。
- `PipelineGraph` 内部顺序：intake graph → cfd graph → `build_result_card` → 写 `output_dir/{job_id}/{run_id}/report.json`。

- [x] **Step 1: 写失败测试（用 fake 工具，不启动 OpenFOAM）**

```python
# tests/test_pipeline_graph.py
from pathlib import Path

from app.agent.runs.pipeline import build_full_pipeline
from app.params import AnalyzeRequest
from app.jobs.store import JobStore


def test_pipeline_runs_intake_then_cfd_and_writes_report(tmp_path, monkeypatch):
    monkeypatch.setenv("VALVEMIND_FAKE_PIPELINE", "1")
    store = JobStore(tmp_path / "jobs.db")
    request = AnalyzeRequest.model_validate_json(
        Path("app/demo/sample_params.json").read_text(encoding="utf-8")
    )
    job_id = store.create(request.model_dump_json(), None)
    graph = build_full_pipeline(store, tmp_path / "jobs")
    out = graph.invoke(
        {
            "job_id": job_id,
            "run_id": "r1",
            "pdf_path": "app/demo/sample.pdf",
            "request": request.model_dump(mode="json"),
            "events": [],
        }
    )
    assert out["stage"] == "done"
    assert out["report"]["cfd"]["solver"]["converged"] is True
    assert (tmp_path / "jobs" / job_id / "r1" / "report.json").exists()
```

- [x] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_pipeline_graph.py -v`
Expected: FAIL，`app.agent.runs.pipeline` 不存在。

- [x] **Step 3: 实现**

复用 `build_intake_graph` 与 `build_cfd_graph`：先 `intake_graph.invoke`，把 intake 结果放进 cfd state 的 `intake` 字段，再 `cfd_graph.invoke`；`assemble_report` 从 `state["intake"]` 取检查/工艺，不再依赖闭包。

- [x] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_pipeline_graph.py -v`
Expected: 1 passed。

- [x] **Step 5: 提交**

```bash
git add app/agent/runs/pipeline.py app/agent/runs/cfd_graph.py tests/test_pipeline_graph.py
git commit -m "feat(valvemind): add full intake+cfd pipeline graph"
```

---

### Task A3: RunService 终态事件与结果落盘

**Files:**
- Modify: `app/agent/service.py:34-89`
- Test: `tests/test_service.py`

**Interfaces:**
- `run_once` 成功后，如果图没有发 `done` 事件，则补一条 `{"type": "done", "stage": run["kind"], "title": "完成"}`。
- `graph is None` 时不抛异常：写 `failed` 事件、`status=failed`、`error`。
- 图返回 `report` 时，`run_once` 把 `result_path` 写到 `outputs/jobs/{job_id}/runs/{run_id}/report.json` 并更新 job。

- [x] **Step 1: 写失败测试**

```python
def test_missing_graph_marks_failed_and_returns(tmp_path):
    store = JobStore(tmp_path / "jobs.db")
    job_id = store.create("{}", None)
    service = RunService(store, checkpointer=None, graphs={})
    run_id = service.enqueue(job_id, "cfd", {})
    service.run_once(run_id)  # 不抛异常
    assert store.get_run(run_id)["status"] == "failed"
    assert service.events(run_id)[-1]["type"] == "failed"


def test_graph_without_done_event_gets_terminal_event(tmp_path):
    store = JobStore(tmp_path / "jobs.db")
    job_id = store.create("{}", None)
    service = RunService(store, checkpointer=None, graphs={
        "intake": FakeGraph([{"seq": 1, "type": "stage", "stage": "convert"}])
    })
    run_id = service.enqueue(job_id, "intake", {})
    service.run_once(run_id)
    assert service.events(run_id)[-1]["type"] == "done"
```

- [x] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_service.py -v`
Expected: 两个新测试 FAIL。

- [x] **Step 3: 实现并保留现有事件语义**

只在图未自带终态事件时补 `done`；`FakeGraph` 已有 `done` 时不重复追加。

- [x] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_service.py -v`
Expected: 4 passed。

- [x] **Step 5: 提交**

```bash
git add app/agent/service.py tests/test_service.py
git commit -m "fix(valvemind): emit terminal run events and persist results"
```

---

### Task A4: 服务端接线与 UI 真实 intake

**Files:**
- Modify: `app/server.py:35-50,107-123`
- Modify: `app/web/app.js:1204-1219`
- Test: `tests/test_api_runs.py`、`tests/web/api.test.mjs`

**Interfaces:**
- `runs = RunService(store, checkpointer=None, graphs={"full": build_full_pipeline(store, OUTPUT_DIR)})`
- `POST /api/jobs/{id}/runs` 接受 `kind="full"`；返回 `run_id`。
- UI：`startDrawingFlow` 在 `createJob` 成功后调用 `startApiRun(job, p, "full", "full", ...)`；只有 `!API()` 或 demo 样例才走本地 `startIntake`。

- [x] **Step 1: 写失败测试**

```python
def test_post_run_accepts_full_kind(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from app.server import app

    job = TestClient(app).post(
        "/api/jobs",
        files={"file": ("sample.pdf", b"%PDF-1.4", "application/pdf")},
        data={"params": "{}"},
    )
    assert job.status_code == 201
    run = TestClient(app).post(
        f"/api/jobs/{job.json()['job_id']}/runs", json={"kind": "full", "params": {}}
    )
    assert run.status_code == 200 and "run_id" in run.json()
```

- [x] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_api_runs.py -v`
Expected: FAIL，`kind=full` 返回的 run 无法完成或启动时报错。

- [x] **Step 3: 实现**

`create_job` 保持只存文件；`start_run` 对 `full` 使用 pipeline；UI 在 `createJob` 后立即 `startApiRun`，并把 `/result` 映射成现有报告结构；报告顶部标注 `pipeline=server` 或 `pipeline=demo`。

- [x] **Step 4: 运行测试与手动验证**

Run: `python -m pytest tests/test_api_runs.py tests/test_service.py -v`
Expected: 全过。
Run: `VALVEMIND_FAKE_PIPELINE=1 python -m uvicorn app.server:app --port 8000`，上传一张非样例 PDF，确认不再显示样例数据且任务能结束。

- [x] **Step 5: 提交**

```bash
git add app/server.py app/web/app.js tests/test_api_runs.py
git commit -m "feat(valvemind): wire full pipeline into the run API"
```

---

## 阶段 B（P1）：RAG 回答与引用

### Task B1: 知识上下文与引用校验

**Files:**
- Create: `app/agent/knowledge_rag.py`
- Test: `tests/test_knowledge_rag.py`

**Interfaces:**
- Produces: `build_knowledge_context(hits: list[dict]) -> str`（每条带 `[standard §clause · version]`）
- Produces: `validate_citations(answer: str, hits: list[dict]) -> bool`
- 规则：回答里出现的每个 `GB/T xxx`、`§n.n`、`第 n 条` 必须能在命中元数据（standard/clause/version）中找到；否则返回 `False`。

- [x] **Step 1: 写失败测试**

```python
from app.agent.knowledge_rag import build_knowledge_context, validate_citations


def hit(clause="5.3", standard="GB/T 12234-2019"):
    return {"standard": standard, "clause": clause, "version": "2019",
            "effective_date": "2020-07-01", "title": "钢制闸阀",
            "excerpt": "WCB 阀体应进行正火或回火处理。"}


def test_no_hit_does_not_invent_clause():
    assert validate_citations("按 GB/T 12234 §9.9 执行", []) is False


def test_citation_numbers_exist_in_hits():
    assert validate_citations("按 GB/T 12234 §5.3 执行", [hit()]) is True
    assert validate_citations("按 GB/T 12234 §5.4 执行", [hit()]) is False


def test_context_contains_citation_metadata():
    text = build_knowledge_context([hit()])
    assert "GB/T 12234-2019" in text and "§5.3" in text and "2019" in text
```

- [x] **Step 2–4:** 失败 → 实现 → 通过（`python -m pytest tests/test_knowledge_rag.py -v`）。

- [x] **Step 5: 提交** `feat(valvemind): add grounded knowledge context and citation checks`

---

### Task B2: 知识库回答 API 与前端答案层

**Files:**
- Modify: `app/server.py:242-260`
- Modify: `app/web/api.js`、`app/web/app.js:1946-1992`
- Create: `tests/test_knowledge_answer.py`

**Interfaces:**
- `POST /api/knowledge/answer` body `{"query": str, "k": 6, "filters": {}}` → `{"answer": str, "hits": [...], "grounded": bool}`。
- 无命中：`answer="知识库未收录与…直接匹配的条款。"`、`grounded=true`（因为没有引用可校验）。
- 有命中且 LLM 不可用：返回模板答案（列条款），`grounded` 按 `validate_citations` 结果。
- UI：聊天里先调 `/answer`，成功渲染答案 + 引用 chips；失败回退到现有 `/search` 列表。

- [x] **Step 1: 写失败测试**

```python
def test_answer_without_hits_says_not_found(client, monkeypatch):
    monkeypatch.setattr("app.server.knowledge.search", lambda *a, **k: [])
    r = client.post("/api/knowledge/answer", json={"query": "不存在的条款 9.9"})
    assert r.status_code == 200
    assert "未收录" in r.json()["answer"]
    assert r.json()["hits"] == []
```

- [x] **Step 2–4:** 失败 → 实现 → 通过；手动验证“GB/T 12234 对 WCB 热处理怎么说？”返回带 `§` 的答案，点击 chip 能看到来源。

- [x] **Step 5: 提交** `feat(valvemind): add grounded knowledge answer endpoint`

---

### Task B3: ConversationGraph 增加知识意图

**Files:**
- Modify: `app/agent/conversation/router.py`、`app/agent/conversation/graph.py`
- Modify: `app/agent/conversation/state.py`
- Test: `tests/test_conversation_graph.py`

**Interfaces:**
- `IntentKind` 增加 `"ask_knowledge"`。
- 规则路由：`标准|条款|规范|GB/T|JB/T|API|ASME|热处理依据|无损依据` → `ask_knowledge`。
- `build_conversation_graph(checkpointer, run_service, knowledge=None)`，新增 `retrieve_knowledge` 节点；`knowledge is None` 时回答“知识库未接入”。
- 回答节点不得修改 `last_report`、`process`、`cfd`。

- [x] **Step 1: 写失败测试**

```python
def test_knowledge_question_routes_to_retrieval():
    graph = build_conversation_graph(None, FakeRuns(), knowledge=FakeKnowledge())
    state = graph.invoke({"job_id": "j", "messages": [("user", "GB/T 12234 对热处理怎么说？")], "events": []})
    assert state["intent"] == "ask_knowledge"
    assert "GB/T 12234" in state["knowledge_answer"]


def test_knowledge_answer_does_not_change_report():
    graph = build_conversation_graph(None, FakeRuns(), knowledge=FakeKnowledge())
    before = {"dp_kpa": 4.2}
    state = graph.invoke({"job_id": "j", "messages": [("user", "规范依据？")], "last_report": before, "events": []})
    assert state["last_report"] == before
```

- [x] **Step 2–5:** 失败 → 实现 → 通过 → 提交 `feat(valvemind): route knowledge questions through rag`

---

### Task B4: ReviewGraph 附带规范引用

**Files:**
- Modify: `app/agent/runs/review_graph.py`
- Test: `tests/test_review_graph.py`

**Interfaces:**
- 复核项增加 `knowledge_refs: list[dict]`（`standard/clause/version/title/excerpt`）。
- 只映射热处理、NDT、粗糙度三类缺失项；无命中时 `knowledge_refs=[]`，不得编造。

- [x] **Step 1–5:** 测试断言三类映射与无命中为空 → 实现 → 通过 → 提交 `feat(valvemind): attach knowledge references to review items`

---

## 阶段 C（P1）：案例记忆

### Task C1: 案例卡、索引与相似检索

**Files:**
- Create: `app/agent/memory/__init__.py`、`case_card.py`、`store.py`、`retrieve.py`
- Test: `tests/test_case_memory.py`

**Interfaces:**
- `build_case_card(job_id: str, report: dict) -> dict`：只取结构化字段（dn/pn/材料/工况/ΔP/Kv/vmax/pmin/verdict/日期/复核状态），不含 PDF、图像、厂商名。
- `CaseStore(db_path)`：`upsert(card)`、`list(public_only=True)`、`get(case_id)`、`search(query, filters, k)`。
- `similar_cases(card, k=5)`：按 dn/pn/材料完全匹配 + 开度/压降距离打分。
- `sensitivity` 默认 `public`；`internal` 案例公开检索不返回。

- [x] **Step 1: 写失败测试**

```python
def test_case_card_excludes_raw_drawing(tmp_path):
    card = build_case_card("job1", report_fixture())
    assert "drawing.pdf" not in str(card)
    assert card["dn"] == 150 and card["verdict"]["state"] == "feasible"


def test_internal_case_not_in_public_search(tmp_path):
    store = CaseStore(tmp_path / "cases.db")
    store.upsert({**card_fixture(), "sensitivity": "internal"})
    assert store.search("DN150") == []
    assert store.search("DN150", public_only=False)
```

- [x] **Step 2–5:** 失败 → 实现 → 通过 → 提交 `feat(valvemind): add structured case memory`

---

### Task C2: 案例 API、自动入库与 UI

**Files:**
- Modify: `app/server.py`、`app/agent/service.py`、`app/web/api.js`、`app/web/app.js:2861-2890`
- Test: `tests/test_api_cases.py`、`tests/web/api.test.mjs`

**Interfaces:**
- `GET /api/cases`、`GET /api/cases/{id}`、`POST /api/cases/search`。
- 成功完成 `full` 且 `verdict.state in {feasible, infeasible}` 时自动 `upsert` 案例卡；内部任务需显式 `sensitivity=internal`。
- UI 案例 tab 改为 API 数据；无 API 时保留现有 `D.CASES` 演示并标注“本地演示”。

- [x] **Step 1–5:** 失败 → 实现 → 通过 → 提交 `feat(valvemind): expose case memory and surface it in the ui`

---

## 阶段 D（P2，建议另开计划）

以下项不阻塞 A–C，单独排期（全部已完成，2026-12-11）：

- [x] **混合检索**：`app/knowledge/embed.py` + `knowledge_vectors` 表 + RRF 融合；无 embedder 时回退 FTS/LIKE。
- [x] **检索评估**：`tests/test_knowledge_retrieval_eval.py`，固定 golden query → 期望条款，防止切分/排序回归。
- [x] **OCR**：`extract_pages` 对无文本 PDF 走 OCR（可选依赖），失败时明确报错。
- [x] **入库增强**：内容 hash 去重、分页/服务端检索、重建索引接口。异步入库队列未实现——本地 SQLite 规模下同步入库已足够，后续有大批量导入需求再加。
- [x] **权限与审计**：Job API 鉴权、按用户 ACL、检索/入库审计日志、限流、保留策略、SQLite 备份。
- [x] **对话持久化**：服务端存 conversation/messages，支持刷新恢复与会话列表。
- [x] **取消与 plots**：求解器轮询 cancel；`/api/jobs/{id}/plots` 在 Task 14 完成前返回 501 而不是假 accepted。

---

## Self-Review

**Spec coverage:** 缺口盘点中的 P0（worker/intake/UI）→ A1–A4；RAG 与引用 → B1–B4；案例记忆 → C1–C2；OCR/混合检索/权限/运维 → D。Task 14/15 仍按原计划独立。

**Type consistency:** `PipelineGraph.invoke(state, config)` 与 `RunService.graphs[kind].invoke` 一致；`knowledge_rag` 使用 store 的 hit dict 字段（standard/clause/version/excerpt）；案例卡字段与 UI 现有 `D.CASES` 对齐。

**Review Focus:** 上传来源标注 → A4；终态事件 → A3；无命中/引用校验 → B1/B2；internal 排除 → C1；越权改写 → B3 测试。

**Proportion:** 每个任务只给签名、测试断言与关键行为；实现细节留给执行者。
