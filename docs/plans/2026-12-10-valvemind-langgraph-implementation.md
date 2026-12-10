# ValveMind LangGraph Agent 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把已批准的 LangGraph 架构落地：chat-first Agent 通过对话发起 intake/CFD/工艺确认/自定义图，长任务可检查点恢复，报告对齐现有 UI。

**Architecture:** FastAPI 只入队/查询/SSE；单并发 worker 跑 LangGraph。ConversationGraph 负责路由；IntakeGraph 做 convert/extract/checks/process；CfdGraph 做 geometry/mesh/case/solve/post/plot/report；ReviewGraph 用 interrupt/resume 做工艺确认；PlotGraph 用 LLM 生成脚本并在沙箱执行自定义图；v1.1 增加 CaseMemory（结构化案例卡 + 混合检索）；v1.2 增加 KnowledgeIndex/RAG（授权文档入库、混合检索、引用 grounding），只做参考/解释。所有工具在 `app/engine/` 保持纯函数、强类型、可单独测试。

**Tech Stack:** Python 3.10+、FastAPI、uvicorn、Pydantic v2、SQLite、LangGraph、langgraph-checkpoint-sqlite、langchain-core、langchain-openai、PyYAML、numpy、matplotlib、meshio、gmsh、OpenFOAM（固定镜像）、Docker/WSL2、现有原生 JS 前端。

**Spec:** `docs/specs/2026-12-10-valvemind-cfd-process-design.md`

**Execution note:** 旧计划 `docs/plans/2026-12-10-valvemind-cfd-process.md` 的 Task 1–2 已完成（提交 `637d9cf`、`2d82de7`）。本计划取代旧计划 Task 9–12，并重排 Task 3–8；旧计划中的纯工具测试可以直接复用，本文只列接口与新增测试。

**v1 scope（2026-12-10）：** 先执行 Task 1–13 + 16（核心切片）；Task 14（自定义图）与 Task 15（VL 适配）顺延到 v1.1，不阻塞 v1 验收。

## Global Constraints

- v1 不接 GPU/VLM 自动抽取；`extract` 节点保留 VL 适配接口，默认 `MockExtractor`。
- 外发演示只用合成 GB/T PN 样例；厂商 ASME/API PDF 仅内部测试，不录制、不截图、不外发、不训练。
- CFD 只做闸阀（gate）2D 平面中截面；每次真实调用 OpenFOAM，不允许查表冒充结果。
- 只做水，20–80°C，单相不可压；API 压力字段固定为 `outlet_pressure_kpa_abs`。
- `opening_pct` = 闸板线性提升高度 / 阀座通径 × 100%；0% 不运行；部分开度只作趋势。
- 用户开度 < 100% 时，同一 CfdGraph 跑用户 case + 100% 参考 case；开度 = 100% 只跑一次；参考 case 失败不阻断用户 verdict。
- ΔP 取阀体进出口监测面；Kv 标“2D 等效”，特征深度 `d_char = d_seat`（缺失时 0.9D）；标题 Kv 用 100% 开度。
- σ 仅作诊断/参考，不进入 `hydraulic_feasible`；verdict 只用 ΔP、vmax、pmin。
- 编排用 LangGraph；对话图与长任务图分离；v1 单 worker + SQLite 检查点；单并发只限 OpenFOAM/沙箱重任务。
- Agent 自主度 = L1 引导式：LLM 只做意图路由、参数提取/校验、追问、解释和引用；不自主多步规划、不自动扫参/跑多组 CFD、不改几何/求解器/官方 verdict。
- 工艺规则人工审核；规则文件带 `review_status`/`reviewed_by`；ReviewGraph 独立 thread，不阻塞 CFD。
- 标准报告图由确定性 `plot_standard` 生成；自定义图由 LLM 生成脚本 + 沙箱执行；无 LLM/key 时自定义图不可用。
- LLM 只接收结构化结果卡与工艺/检查摘要，不接收 PDF/图像；生成文本做数字 grounding；无 LLM 回退模板。
- 报告形状对齐 chat-first UI；引擎模型与 UI 形状之间用 `app/ui_schema.py` 适配；verdict 三态。
- 所有任务产物写 `outputs/jobs/<job_id>/`，gitignored；记录 OpenFOAM 版本、网格、残差、输入 hash。
- 数值输入服务端校验；subprocess 用参数列表；上传文件名白名单；路径隔离。
- 案例记忆只索引结构化案例卡；不索引原始 PDF/图像/厂商/客户信息；内部案例默认不进入公开检索。
- 检索到的案例只是建议，不能改写当前 `cfd`/`verdict`；当前数值只来自当前 run。
- 知识库只入库授权/公开文档；标准全文不提交/不外发；规范性回答必须带文档/条款/版本引用。
- RAG 只做解释和引用，不生成工艺路线、不改 CFD verdict。

## Review Focus

- 求解未收敛：报告必须是 `inconclusive`，不能显示“可行”；Task 8 的 `test_non_converged_verdict_is_inconclusive` 钉住。
- `opening_pct` 为 0 或越界：请求必须 422，不能生成退化网格；Task 1/3 的 `test_rejects_opening_zero`、`test_rejects_opening_over_100` 钉住。
- 参考 case 失败：用户 case 的 verdict 仍有效，100% Kv 标 unavailable/partial；Task 9 的 `test_reference_failure_does_not_block_user_verdict` 钉住。
- LLM 编造数字：grounding 失败必须回退模板；Task 11 的 `test_hallucinated_number_falls_back_to_template` 钉住。
- LLM 越权：单条消息自动触发多组 CFD/扫参，或自定义图写回官方 verdict；Task 11 的 `test_conversation_graph_enqueues_at_most_once` 钉住路由侧，Task 14 的 `test_plot_graph_generates_image` 钉住 PlotGraph 只产出图像。
- 外发演示/案例/知识库泄露厂商或内部数据：demo 目录只允许合成样例；公开检索只返回 synthetic/public；Task 16/17/18 的 `test_demo_dir_contains_only_synthetic_sample`、`test_internal_case_not_in_public_search`、`test_public_only_filters_internal_docs` 钉住。
- 知识库无命中编造条款：无命中必须说“未收录”；Task 19 的 `test_no_hit_does_not_invent_clause` 钉住。

---

## File Structure

```text
pyproject.toml
app/
  __init__.py
  params.py                 Pydantic 输入/输出模型
  ui_schema.py              引擎 Report → UI report 适配
  checks.py                 图纸完整性检查（已存在）
  engine/
    __init__.py
    extract.py              PDF→PNG + Extractor(mock/VL)
    process/
      __init__.py
      normalize.py          ASTM/ASME → 规范族
      engine.py             规则引擎
      rules.gate.yaml       闸阀规则（draft）
    cfd/
      __init__.py
      geometry.py           标准表 + 2D 多边形
      mesh.py               gmsh
      case.py               OpenFOAM case 写入
      solver.py             simpleFoam 子进程 + 日志
      post.py               ΔP/Kv/σ/数据导出
      plot_standard.py      确定性标准图
      result_card.py         给 LLM 的结果卡
  agent/
    __init__.py
    state.py                Conversation/Run/Plot State
    events.py               事件模型与辅助函数
    checkpointer.py         SQLite/内存检查点
    service.py              RunService：队列、worker、事件
    conversation/
      __init__.py
      graph.py              ConversationGraph
      router.py             规则 + LLM 意图路由
      state.py              ConversationState
    runs/
      __init__.py
      intake_graph.py       convert → extract → checks → process
      cfd_graph.py          geometry → mesh → case/solve → post → plot → report
      review_graph.py       interrupt → resume → apply_review
      plot_graph.py         plan → generate_script → sandbox → validate
      state.py              RunState / PlotState
    memory/                 v1.1 案例检索
      __init__.py
      case_card.py          结构化案例卡 + 白名单
      index.py              CaseIndex / NumpyCaseIndex
      retrieve.py           retrieve_cases / write_case
    knowledge_rag.py        RAG context + citation validation
    llm/
      __init__.py
      client.py             OpenAI-compatible 客户端
      narrate.py            grounding + 模板回退
  jobs/
    __init__.py
    store.py                jobs/runs/events/reviews/artifacts
    queue.py                enqueue/claim/cancel
  knowledge/                v1.2 知识库 RAG
    __init__.py
    chunk.py                按条款/标题切分
    ingest.py               文档入库 + 元数据校验
    index.py                KnowledgeIndex / NumpyKnowledgeIndex + FTS5
    retrieve.py             search_knowledge / citation
  server.py                 FastAPI + SSE
  web/                      现有 chat-first 前端
sandbox/
  Dockerfile                无网络、只读输入、资源限制
  runner.py                 构建/执行沙箱命令
data/standards/gate_valve_dimensions.csv
docker/
  Dockerfile
  openfoam_env.sh
docker-compose.yml
scripts/
  export_sample_pdf.py
  run_demo_job.py
tests/
  test_params.py
  test_ui_schema.py
  test_agent_state.py
  test_events.py
  test_checkpointer.py
  test_jobs_store.py
  test_api_jobs.py
  test_process_normalize.py
  test_process_engine.py
  test_extract.py
  test_intake_graph.py
  test_geometry.py
  test_mesh.py
  test_case.py
  test_solver.py
  test_post.py
  test_result_card.py
  test_plot_standard.py
  test_cfd_graph.py
  test_review_graph.py
  test_router.py
  test_conversation_graph.py
  test_narrate.py
  test_service.py
  test_api_events.py
  test_plot_graph.py
  test_sandbox_runner.py
  test_vl_extractor.py
  test_demo_sample.py
  test_case_memory.py
  test_knowledge_chunk.py
  test_knowledge_index.py
  test_knowledge_rag.py
  web/api.test.mjs
outputs/jobs/                gitignored
```

---

### Task 1: 报告契约、模型扩展与 UI 适配层

**Files:**
- Modify: `app/params.py`
- Create: `app/ui_schema.py`
- Test: `tests/test_params.py`、`tests/test_ui_schema.py`

**Interfaces:**
- Produces: `CfdResults.q_2d_m2_s: float`、`CfdResults.d_char_m: float`、`CfdResults.kv_100pct_available: bool = True`；`ProcessResult.reviewed_at: str | None`、`ProcessResult.review_note: str | None`、`ProcessResult.review_filled: dict[str, str]`；`Report.extraction: dict`、`Report.custom_plots: list[dict]`。
- Produces: `to_ui_report(report: Report, job: dict | None = None, trace: list[dict] | None = None, log: list[str] | None = None) -> dict`。
- Consumes: `Report`、`CheckItem`、`ProcessResult`、`CfdResult`。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_ui_schema.py
from app.params import (
    CheckItem, CfdGeometryInfo, CfdMeshInfo, CfdResult, CfdResults,
    CfdSolverInfo, CfdVerdict, Narration, ProcessResult, ProcessStep, Report,
)
from app.ui_schema import to_ui_report


def sample_report(level="warn", feasible=True):
    return Report(
        job_id="job-1",
        status="succeeded",
        extraction={"meta": {"drawingNo": "GV-1"}, "valve": {"dn": "DN150"}},
        checks=[CheckItem(level=level, title="填料规格未注明", detail="...", source="bom[4]")],
        process=ProcessResult(
            route=[ProcessStep(stage="阀体", operation=["铸造", "机加工"], source=["BOM[0]"])],
            missing_info=["热处理制度"],
        ),
        cfd=CfdResult(
            geometry=CfdGeometryInfo(params={"dn": 150}),
            mesh=CfdMeshInfo(cells=1000),
            solver=CfdSolverInfo(iterations=10, converged=True),
            results=CfdResults(
                dp_kpa=4.2, kv_100pct=878, kv_user_opening=700,
                q_2d_m2_s=0.05, d_char_m=0.135,
                max_velocity_m_s=3.1, min_pressure_kpa_abs=298.9,
                cavitation_index=61.8,
            ),
            verdict=CfdVerdict(hydraulic_feasible=feasible, reasons=["ΔP 4.2 ≤ 50"]),
            images={"velocity": "velocity.png"},
        ),
        narration=Narration(text="..."),
    )


def test_ui_report_maps_checks_and_process():
    ui = to_ui_report(sample_report())
    assert ui["checks"][0]["severity"] == "warn"
    assert ui["process"]["rows"][0]["status"] == "have"
    assert ui["process"]["rows"][1]["status"] == "missing"
    assert ui["process"]["rows"][1]["missingKey"] == "heat"


def test_ui_report_maps_cfd_metrics_and_units():
    ui = to_ui_report(sample_report())
    assert ui["cfd"]["metrics"]["deltaP"] == 4.2
    assert ui["cfd"]["metrics"]["kv"] == 878
    assert ui["cfd"]["metrics"]["kv_user"] == 700
    assert ui["cfd"]["metrics"]["q_2d"] == 0.05
    assert ui["cfd"]["limits"]["sigma_is_criterion"] is False


def test_ui_report_inconclusive_when_none():
    ui = to_ui_report(sample_report(feasible=None))
    assert ui["cfd"]["verdict"]["state"] == "inconclusive"
    assert ui["cfd"]["verdict"]["feasible"] is None


def test_ui_report_passes_job_and_custom_plots():
    ui = to_ui_report(
        sample_report(),
        job={"id": "job-1", "title": "闸阀", "current_run_id": "run-1"},
        custom_plots=[{"id": "p1", "image": "p1.png"}],
    )
    assert ui["job"]["id"] == "job-1"
    assert ui["custom_plots"][0]["image"] == "p1.png"
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_ui_schema.py -v`
Expected: FAIL，`ModuleNotFoundError: app.ui_schema`，或 `CfdResults` 缺字段。

- [ ] **Step 3: 扩展模型并实现 `to_ui_report`**

`app/params.py` 增加上述字段，保持 `extra="forbid"`。`app/ui_schema.py`：

```python
def to_ui_report(report, job=None, trace=None, log=None) -> dict:
    ...
```

映射规则：
- `checks[].level` → `severity`；`info` → `warn`（UI 三态只支持 pass/warn/error；info 作为提示显示在 detail）。
- `process.route` → `rows`：`step = (i+1)*10`，`name = stage`，`param = " → ".join(operation)`，`source = {"type": "rule", "label": ", ".join(source)}`。
- `process.missing_info` 追加为 `status="missing"` 行；v1 key 映射：包含“热处理”→`heat`，包含“NDT”→`ndt`，包含“粗糙度”→`ra`，其余 `missing-{i}`。
- `process.review_status` `draft/reviewed` → `pending/confirmed`；`reviewed_by`、`reviewed_at`、`review_note`、`review_filled` 透传。
- `cfd.results` → `cfd.metrics`：`dp_kpa→deltaP`、`kv_100pct→kv`/`kv_100pct`、`kv_user_opening→kv_user`、`q_2d_m2_s→q_2d`、`d_char_m→d_char`、`max_velocity_m_s→vmax`、`min_pressure_kpa_abs→pmin`、`cavitation_index→sigma`。
- `cfd.verdict.hydraulic_feasible`：`True→"feasible"`、`False→"infeasible"`、`None→"inconclusive"`。
- `limits`：`sigma_reference=1.5`、`sigma_is_criterion=False`；`criteria=["dp","vmax","pmin"]`。
- `job`、`trace`、`log`、`custom_plots` 原样放入。

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_ui_schema.py tests/test_params.py -v`
Expected: 全部通过；`test_params.py` 原有 6 个仍通过。

- [ ] **Step 5: 提交**

```bash
git add app/params.py app/ui_schema.py tests/test_ui_schema.py tests/test_params.py
git commit -m "feat(valvemind): add UI report contract adapter"
```

---

### Task 2: LangGraph 状态、事件与检查点骨架

**Files:**
- Modify: `pyproject.toml`
- Create: `app/agent/__init__.py`、`app/agent/state.py`、`app/agent/events.py`、`app/agent/checkpointer.py`
- Test: `tests/test_agent_state.py`、`tests/test_events.py`、`tests/test_checkpointer.py`

**Interfaces:**
- Produces: `ConversationState`、`RunState`、`PlotState`（TypedDict）。
- Produces: `Event`（Pydantic）：`seq: int`、`at: str`、`run_id: str`、`stage: str`、`type: Literal["stage","tool","observation","decision","log","progress","interrupt","artifact","done","failed","cancelled"]`、`title: str`、`body: str = ""`、`raw: list[str] = []`。
- Produces: `make_checkpointer(path: Path)` → `SqliteSaver`。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_events.py
import pytest
from pydantic import ValidationError
from app.agent.events import Event


def test_event_requires_stage_and_type():
    event = Event(seq=1, at="2026-12-10T00:00:00Z", run_id="r1",
                  stage="solve", type="log", title="Time = 1")
    assert event.type == "log"
    with pytest.raises(ValidationError):
        Event(seq=2, at="...", run_id="r1", stage="solve", type="bogus", title="x")
```

```python
# tests/test_checkpointer.py
from pathlib import Path
from langgraph.graph import StateGraph, END
from app.agent.checkpointer import make_checkpointer


def test_checkpointer_round_trip(tmp_path: Path):
    checkpointer = make_checkpointer(tmp_path / "cp.sqlite")
    graph = StateGraph(dict)
    graph.add_node("inc", lambda s: {"value": s.get("value", 0) + 1})
    graph.set_entry_point("inc")
    graph.add_edge("inc", END)
    app = graph.compile(checkpointer=checkpointer)
    config = {"configurable": {"thread_id": "t1"}}
    app.invoke({"value": 0}, config)
    assert app.get_state(config).values["value"] == 1
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_events.py tests/test_checkpointer.py -v`
Expected: FAIL，模块/依赖不存在。

- [ ] **Step 3: 实现状态、事件与检查点**

`pyproject.toml` 增加：`langgraph`、`langgraph-checkpoint-sqlite`、`langchain-core`、`langchain-openai`。
`app/agent/state.py` 定义三个 TypedDict；`events.py` 定义 `Event` 和 `event()` 辅助函数；`checkpointer.py` 返回 `SqliteSaver.from_conn_string(str(path))` 或等价 API（按当前 LangGraph 版本）。

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_agent_state.py tests/test_events.py tests/test_checkpointer.py -v`
Expected: 全部通过。

- [ ] **Step 5: 提交**

```bash
git add pyproject.toml app/agent tests/test_agent_state.py tests/test_events.py tests/test_checkpointer.py
git commit -m "feat(valvemind): add LangGraph state and checkpointer skeleton"
```

---

### Task 3: Job 存储与 FastAPI 骨架

**Files:**
- Create: `app/jobs/__init__.py`、`app/jobs/store.py`、`app/jobs/queue.py`、`app/server.py`
- Test: `tests/test_jobs_store.py`、`tests/test_api_jobs.py`

**Interfaces:**
- Produces: `JobStore(db_path)`：`create(request_json: str, file_path: str | None) -> str`、`get(job_id) -> Job`、`update(job_id, **fields)`、`list() -> list[Job]`。
- Produces: `Job`：`id`、`status`、`stage`、`progress`、`request_json`、`file_path`、`result_path`、`error`、`current_run_id`、`latest_success_run_id`、`created_at`、`updated_at`。
- Produces: `RunManager(store, runner)`：`submit(job_id, kind, params) -> run_id`、`cancel(run_id)`。
- Produces: FastAPI `app`；`POST /api/jobs`、`GET /api/jobs/{id}`、`GET /api/jobs/{id}/result`、`GET /api/health`。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_jobs_store.py
from app.jobs.store import JobStore


def test_job_lifecycle(tmp_path):
    store = JobStore(tmp_path / "jobs.db")
    job_id = store.create("{}", None)
    assert store.get(job_id).status == "queued"
    store.update(job_id, status="running", stage="mesh", progress=40)
    job = store.get(job_id)
    assert job.stage == "mesh" and job.progress == 40
```

```python
# tests/test_api_jobs.py
from fastapi.testclient import TestClient
from app.server import app


def test_health():
    r = TestClient(app).get("/api/health")
    assert r.status_code == 200
    assert "openfoam" in r.json()


def test_rejects_non_pdf():
    r = TestClient(app).post("/api/jobs", files={"file": ("a.txt", b"x", "text/plain")}, data={"params": "{}"})
    assert r.status_code == 400


def test_rejects_bad_params():
    r = TestClient(app).post("/api/jobs", files={"file": ("a.pdf", b"%PDF-1.4", "application/pdf")}, data={"params": "{}"})
    assert r.status_code == 422
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_jobs_store.py tests/test_api_jobs.py -v`
Expected: FAIL，模块不存在。

- [ ] **Step 3: 实现 SQLite 存储与 API 骨架**

`jobs/store.py` 建表 `jobs`、`runs`、`events`、`reviews`、`artifacts`；`jobs/queue.py` 先提供内存队列占位；`server.py` 校验 PDF 扩展名/大小、`AnalyzeRequest.model_validate_json`、创建 job，返回 `{job_id}`。Task 12 再接真实 worker。

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_jobs_store.py tests/test_api_jobs.py -v`
Expected: 全部通过。

- [ ] **Step 5: 提交**

```bash
git add app/jobs app/server.py tests/test_jobs_store.py tests/test_api_jobs.py
git commit -m "feat(valvemind): add job store and API skeleton"
```

---

### Task 4: 工艺归一化与规则引擎

**Files:**
- Create: `app/engine/__init__.py`、`app/engine/process/__init__.py`、`app/engine/process/normalize.py`、`app/engine/process/engine.py`、`app/engine/process/rules.gate.yaml`
- Test: `tests/test_process_normalize.py`、`tests/test_process_engine.py`

**Interfaces:**
- Produces: `normalize_material(raw: str | None) -> str | None`、`normalize_standard(raw: str | None) -> str | None`、`analyze_process(drawing: DrawingData, options: ProcessOptions, rules_path: Path = Path("app/engine/process/rules.gate.yaml")) -> ProcessResult`。
- Consumes: `DrawingData`、`ProcessOptions`（Task 1）。

- [ ] **Step 1: 复用旧计划 Task 3 的测试**

从旧计划 `docs/plans/2026-12-10-valvemind-cfd-process.md` Task 3 复制 `tests/test_process_normalize.py` 与 `tests/test_process_engine.py`，只把规则路径改为 `app/engine/process/rules.gate.yaml`。
额外加：

```python
def test_process_result_has_review_metadata_defaults(tmp_path):
    result = analyze_process(sample(), ProcessOptions(), RULES)
    assert result.review_status == "draft"
    assert result.reviewed_at is None
    assert result.review_note is None
    assert result.review_filled == {}
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_process_normalize.py tests/test_process_engine.py -v`
Expected: FAIL，模块不存在。

- [ ] **Step 3: 实现归一化、规则引擎与规则文件**

按旧计划 Task 3 实现；`rules.gate.yaml` 顶部 `review_status: draft`、`reviewed_by: null`。`ProcessResult` 的 review 字段由 Task 1 提供默认值，引擎不填。

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_process_normalize.py tests/test_process_engine.py -v`
Expected: 旧计划 6 个 + 新增 1 个通过。

- [ ] **Step 5: 提交**

```bash
git add app/engine/__init__.py app/engine/process tests/test_process_normalize.py tests/test_process_engine.py
git commit -m "feat(valvemind): add process rule engine under engine package"
```

---

### Task 5: Mock 抽取、IntakeGraph 与事件

**Files:**
- Create: `app/engine/extract.py`、`app/agent/runs/__init__.py`、`app/agent/runs/intake_graph.py`
- Test: `tests/test_extract.py`、`tests/test_intake_graph.py`

**Interfaces:**
- Produces: `ExtractionResult`：`drawing_data: DrawingData`、`confidence: dict[str, float]`、`evidence: dict[str, dict]`、`warnings: list[str]`。
- Produces: `Extractor` Protocol：`extract(page_png: Path) -> ExtractionResult`。
- Produces: `MockExtractor(sample: DrawingData | None = None)`。
- Produces: `IntakeTools`（`convert`、`extract`、`check`、`process` 四个可调用对象）。
- Produces: `build_intake_graph(tools: IntakeTools, checkpointer)` → compiled graph。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_extract.py
from pathlib import Path
from app.engine.extract import MockExtractor
from app.params import DrawingData


def sample_drawing():
    return DrawingData.model_validate({
        "drawing_no": "GV-1", "title": "闸阀装配图",
        "valve": {"type": "gate", "dn": 150, "pn": 16, "face_to_face_mm": 280,
                  "opening_pct": 100, "body_material": "WCB"},
    })


def test_mock_extractor_returns_drawing_data(tmp_path: Path):
    result = MockExtractor(sample_drawing()).extract(tmp_path / "page.png")
    assert result.drawing_data.drawing_no == "GV-1"
    assert result.confidence["valve.dn"] >= 0.9
    assert result.warnings == []
```

```python
# tests/test_intake_graph.py
from app.agent.runs.intake_graph import IntakeTools, build_intake_graph
from app.engine.extract import ExtractionResult
from app.params import DrawingData, ProcessResult


def test_intake_graph_runs_in_order(tmp_path):
    drawing = DrawingData.model_validate({
        "drawing_no": "GV-1", "title": "闸阀装配图",
        "valve": {"type": "gate", "dn": 150, "pn": 16, "face_to_face_mm": 280,
                  "opening_pct": 100, "body_material": "WCB"},
    })
    calls = []
    tools = IntakeTools(
        convert=lambda pdf: calls.append("convert") or tmp_path / "page.png",
        extract=lambda png: calls.append("extract") or ExtractionResult(
            drawing_data=drawing, confidence={"valve.dn": 0.95}),
        check=lambda d: calls.append("checks") or [],
        process=lambda d: calls.append("process") or ProcessResult(),
    )
    graph = build_intake_graph(tools, checkpointer=None)
    state = graph.invoke({"job_id": "j1", "run_id": "r1", "pdf_path": "x.pdf",
                          "events": []})
    assert calls == ["convert", "extract", "checks", "process"]
    assert state["extraction"]["drawing_no"] == "GV-1"
    assert [e["stage"] for e in state["events"]][:4] == ["convert", "extract", "checks", "process"]
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_extract.py tests/test_intake_graph.py -v`
Expected: FAIL，模块不存在。

- [ ] **Step 3: 实现 MockExtractor 与 IntakeGraph**

`MockExtractor` 返回传入的示例/手工 `DrawingData`，置信度固定 0.95+；`IntakeGraph` 四个节点线性连接，每个节点写入 `events` 和 `stage`，调用工具纯函数。`checkpointer=None` 时允许无检查点运行（测试用）。

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_extract.py tests/test_intake_graph.py -v`
Expected: 2 个测试通过。

- [ ] **Step 5: 提交**

```bash
git add app/engine/extract.py app/agent/runs tests/test_extract.py tests/test_intake_graph.py
git commit -m "feat(valvemind): add mock extractor and intake graph"
```

---

### Task 6: 标准尺寸表与 2D 几何

**Files:**
- Create: `data/standards/gate_valve_dimensions.csv`、`app/engine/cfd/__init__.py`、`app/engine/cfd/geometry.py`
- Test: `tests/test_geometry.py`

**Interfaces:**
- Produces: `StandardDims`、`load_dimensions(path)`、`GeometrySpec`、`build_geometry(valve, conditions, table_path=...)`。
- 复用旧计划 Task 4 的接口与测试；只把路径改为 `app/engine/cfd/`。

- [ ] **Step 1: 复用旧计划 Task 4 的测试**

复制 `tests/test_geometry.py`，导入改为 `from app.engine.cfd.geometry import build_geometry`；断言保持不变。

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_geometry.py -v`
Expected: FAIL，模块/表不存在。

- [ ] **Step 3: 实现标准表与几何**

按旧计划 Task 4 实现；CSV 注明“demo 值，非标准表”；缺失 `seat_bore_mm`/`gate_thickness_mm` 用 `0.9D`/`0.08D` 并写 assumptions。

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_geometry.py -v`
Expected: 4 passed。

- [ ] **Step 5: 提交**

```bash
git add data/standards/gate_valve_dimensions.csv app/engine/cfd tests/test_geometry.py
git commit -m "feat(valvemind): add 2D gate valve geometry under engine package"
```

---

### Task 7: gmsh 网格、OpenFOAM case 与求解器

**Files:**
- Create: `app/engine/cfd/mesh.py`、`app/engine/cfd/case.py`、`app/engine/cfd/solver.py`、`docker/Dockerfile`、`docker/openfoam_env.sh`、`docker-compose.yml`
- Test: `tests/test_mesh.py`、`tests/test_case.py`、`tests/test_solver.py`

**Interfaces:**
- Produces: `generate_mesh(geom, level, out_dir) -> MeshInfo`；`write_case(geom, mesh, conditions, out_dir) -> CasePaths`；`run_solver(case_dir, timeout_s=900) -> SolverInfo`；`parse_solver_log(path) -> SolverInfo`。
- 复用旧计划 Task 5–6 的接口与测试；导入路径改为 `app.engine.cfd.*`。

- [ ] **Step 1: 复用旧计划 Task 5–6 的测试**

复制 `tests/test_mesh.py`、`tests/test_case.py`、`tests/test_solver.py`，只改导入路径。

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_mesh.py tests/test_case.py tests/test_solver.py -v`
Expected: FAIL，模块不存在（gmsh 未装则 SKIP）。

- [ ] **Step 3: 实现网格、case、solver 与容器**

按旧计划 Task 5–6 实现；`case.py` 的出口压力用 `outlet_pressure_kpa_abs` 转 Pa；`solver.py` 用 subprocess 列表参数，超时 kill。

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_mesh.py tests/test_case.py tests/test_solver.py -v`
Expected: 通过或 gmsh SKIP；case/solver 必须通过。

- [ ] **Step 5: 提交**

```bash
git add app/engine/cfd docker docker-compose.yml tests/test_mesh.py tests/test_case.py tests/test_solver.py
git commit -m "feat(valvemind): add gmsh mesh and OpenFOAM runner"
```

---

### Task 8: 后处理、结果卡与标准图

**Files:**
- Create: `app/engine/cfd/post.py`、`app/engine/cfd/plot_standard.py`、`app/engine/cfd/result_card.py`
- Test: `tests/test_post.py`、`tests/test_result_card.py`、`tests/test_plot_standard.py`

**Interfaces:**
- Produces: `kv_from_flow(q_m3h, dp_bar, rho_rel=1.0) -> float`；`q_equiv_m3h(q_2d_m2_s, d_char_m) -> float`；`cavitation_index(p_min_kpa, p_vapor_kpa, rho, v_ref) -> float`。
- Produces: `postprocess(case_dir, geom, conditions, solver, out_dir) -> CfdResults`，填 `q_2d_m2_s`、`d_char_m`、`kv_100pct`、`kv_user_opening`、`kv_100pct_available`。
- Produces: `plot_standard(case_dir, out_dir) -> dict[str, str]`，写 `velocity.png`、`pressure.png`、`residuals.png`。
- Produces: `build_result_card(...) -> dict`；`verdict` 只用 ΔP/vmax/pmin。
- Consumes: Task 1 的模型。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_post.py
import pytest
from app.engine.cfd.post import cavitation_index, kv_from_flow, q_equiv_m3h


def test_kv_formula_units():
    assert kv_from_flow(q_m3h=10.0, dp_bar=0.1, rho_rel=1.0) == pytest.approx(31.622, rel=1e-3)


def test_2d_flow_uses_seat_depth():
    assert q_equiv_m3h(q_2d_m2_s=0.05, d_char_m=0.135) == pytest.approx(24.3, rel=1e-3)


def test_cavitation_index_positive():
    assert cavitation_index(50.0, 2.3, 998.0, 2.0) > 1.0
```

```python
# tests/test_result_card.py
from app.engine.cfd.result_card import build_result_card


def test_non_converged_verdict_is_inconclusive():
    card = build_result_card(
        inputs={"dn": 150}, geometry={"params": {"d_char_m": 0.135}},
        mesh={"cells": 1000}, solver={"converged": False, "iterations": 1000},
        results={"dp_kpa": 1.0, "kv_100pct": 2.0, "kv_user_opening": 2.0,
                 "q_2d_m2_s": 0.01, "d_char_m": 0.135,
                 "max_velocity_m_s": 1.0, "min_pressure_kpa_abs": 50.0,
                 "cavitation_index": 5.0},
        conditions={"allowable_dp_kpa": 10, "max_velocity_m_s": 5,
                    "min_pressure_margin_kpa": 20, "outlet_pressure_kpa_abs": 101.325},
    )
    assert card["verdict"]["hydraulic_feasible"] is None


def test_sigma_is_not_a_verdict_criterion():
    card = build_result_card(
        inputs={}, geometry={}, mesh={}, solver={"converged": True, "iterations": 10},
        results={"dp_kpa": 1.0, "kv_100pct": 2.0, "kv_user_opening": 2.0,
                 "q_2d_m2_s": 0.01, "d_char_m": 0.135,
                 "max_velocity_m_s": 1.0, "min_pressure_kpa_abs": 50.0,
                 "cavitation_index": 0.1},
        conditions={"allowable_dp_kpa": 10, "max_velocity_m_s": 5,
                    "min_pressure_margin_kpa": 20, "outlet_pressure_kpa_abs": 101.325},
    )
    assert card["verdict"]["hydraulic_feasible"] is True
    assert all("σ" not in r for r in card["verdict"]["reasons"])
```

```python
# tests/test_plot_standard.py
from pathlib import Path
from app.engine.cfd.plot_standard import plot_standard


def test_standard_plots_written(tmp_path: Path):
    # 用最小 CSV 伪造速度/压力/残差数据
    (tmp_path / "fields.csv").write_text("x,y,u,p\n0,0,1,2\n1,0,2,1\n")
    (tmp_path / "residuals.csv").write_text("iter,Ux,p\n1,1e-1,1e-1\n2,1e-3,1e-3\n")
    images = plot_standard(tmp_path, tmp_path / "out")
    for name in ("velocity.png", "pressure.png", "residuals.png"):
        assert (tmp_path / "out" / name).exists()
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_post.py tests/test_result_card.py tests/test_plot_standard.py -v`
Expected: FAIL，模块不存在。

- [ ] **Step 3: 实现后处理、结果卡与标准图**

`post.py` 从 monitor/CSV 取 ΔP；`q_equiv_m3h = q_2d * d_char * 3600`；`kv_from_flow` 用 `Q/sqrt(ΔP_bar/ρ_rel)`；σ 用 `v_ref = q_2d/d_char`；`plot_standard` 用 matplotlib 生成三张图，统一色标、标注入出口；`result_card` 输出结构化卡片，未收敛 `hydraulic_feasible=None`，σ 不进 reasons。

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_post.py tests/test_result_card.py tests/test_plot_standard.py -v`
Expected: 全部通过。

- [ ] **Step 5: 提交**

```bash
git add app/engine/cfd/post.py app/engine/cfd/plot_standard.py app/engine/cfd/result_card.py tests/test_post.py tests/test_result_card.py tests/test_plot_standard.py
git commit -m "feat(valvemind): add CFD post-processing and standard plots"
```

---

### Task 9: CfdGraph（用户 case + 100% 参考 case）

**Files:**
- Create: `app/agent/runs/cfd_graph.py`
- Test: `tests/test_cfd_graph.py`

**Interfaces:**
- Produces: `CfdTools`：`build_geometry`、`build_mesh`、`write_case`、`run_solver`、`postprocess`、`plot_standard`、`assemble_report` 可调用对象。
- Produces: `build_cfd_graph(tools: CfdTools, checkpointer)` → compiled graph。
- Consumes: `RunState`（Task 2）、`CfdResults`（Task 1）、`CfdTools`。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_cfd_graph.py
from app.agent.runs.cfd_graph import CfdTools, build_cfd_graph


def tools_recording(calls, reference_fails=False):
    def solve(case_dir, **kw):
        calls.append(case_dir)
        if reference_fails and "reference" in str(case_dir):
            raise RuntimeError("reference failed")
        return {"converged": True, "iterations": 10}
    return CfdTools(
        build_geometry=lambda p: {"params": {"d_char_m": 0.135}},
        build_mesh=lambda g, level: {"cells": 1000},
        write_case=lambda *a, **k: {"case_dir": k.get("out_dir")},
        run_solver=solve,
        postprocess=lambda *a, **k: {"dp_kpa": 4.2, "kv_100pct": 878,
                                     "kv_user_opening": 700, "q_2d_m2_s": 0.05,
                                     "d_char_m": 0.135, "max_velocity_m_s": 3.1,
                                     "min_pressure_kpa_abs": 298.9,
                                     "cavitation_index": 61.8},
        plot_standard=lambda *a, **k: {"velocity": "v.png"},
        assemble_report=lambda *a, **k: {"ok": True},
    )


def test_opening_100_runs_one_solve():
    calls = []
    graph = build_cfd_graph(tools_recording(calls), checkpointer=None)
    graph.invoke({"job_id": "j", "run_id": "r", "params": {"opening_pct": 100}, "events": []})
    assert len(calls) == 1


def test_opening_50_runs_reference_too():
    calls = []
    graph = build_cfd_graph(tools_recording(calls), checkpointer=None)
    graph.invoke({"job_id": "j", "run_id": "r", "params": {"opening_pct": 50}, "events": []})
    assert len(calls) == 2
    assert any("reference" in str(c) for c in calls)


def test_reference_failure_does_not_block_user_verdict():
    calls = []
    graph = build_cfd_graph(tools_recording(calls, reference_fails=True), checkpointer=None)
    state = graph.invoke({"job_id": "j", "run_id": "r", "params": {"opening_pct": 50}, "events": []})
    assert state["cfd"]["verdict"]["hydraulic_feasible"] is not None
    assert state["cfd"]["results"]["kv_100pct_available"] is False
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_cfd_graph.py -v`
Expected: FAIL，模块不存在。

- [ ] **Step 3: 实现 CfdGraph**

节点：`geometry`、`mesh`、`case_user`、`solve_user`、`case_ref`、`solve_ref`、`post`、`plot_standard`、`report`。
- `opening_pct == 100` 时跳过 `case_ref`/`solve_ref`。
- `solve_ref` 捕获异常，写 `reference_error`，继续 `post`；`kv_100pct_available=False`。
- 每个节点写 `events` 和 `stage`；`solve` 节点接收 `writer`，逐行发 `log`。
- `checkpointer=None` 时允许无检查点运行（测试用）。

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_cfd_graph.py -v`
Expected: 3 passed。

- [ ] **Step 5: 提交**

```bash
git add app/agent/runs/cfd_graph.py tests/test_cfd_graph.py
git commit -m "feat(valvemind): add CFD graph with reference case"
```

---

### Task 10: ReviewGraph 与工艺确认

**Files:**
- Create: `app/agent/runs/review_graph.py`
- Modify: `app/jobs/store.py`、`app/server.py`
- Test: `tests/test_review_graph.py`

**Interfaces:**
- Produces: `build_review_graph(checkpointer)` → compiled graph。
- Produces: `ReviewState`：`job_id`、`run_id`、`missing: list[dict]`、`route: list[dict]`、`review: dict`。
- Produces: `POST /api/jobs/{id}/process/confirm` → 恢复图，返回 `{review: {...}}`。
- Consumes: `ProcessResult`（Task 1）、`JobStore`（Task 3）。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_review_graph.py
from langgraph.types import Command
from app.agent.runs.review_graph import build_review_graph


def test_review_interrupts_with_missing():
    graph = build_review_graph(checkpointer=None)
    config = {"configurable": {"thread_id": "review-1"}}
    graph.invoke({"job_id": "j", "run_id": "r",
                  "missing": [{"key": "heat", "label": "热处理制度"}],
                  "route": [], "review": {}}, config)
    state = graph.get_state(config)
    assert state.interrupts
    assert state.interrupts[0].value["missing"][0]["key"] == "heat"


def test_review_resume_confirms():
    graph = build_review_graph(checkpointer=None)
    config = {"configurable": {"thread_id": "review-2"}}
    graph.invoke({"job_id": "j", "run_id": "r",
                  "missing": [{"key": "heat", "label": "热处理制度"}],
                  "route": [], "review": {}}, config)
    state = graph.invoke(
        Command(resume={"reviewer": "张工", "values": {"heat": "正火+回火"},
                        "note": "ok", "ack": True}),
        config,
    )
    assert state["review"]["status"] == "confirmed"
    assert state["review"]["reviewer"] == "张工"
    assert state["review"]["filled"]["heat"] == "正火+回火"
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_review_graph.py -v`
Expected: FAIL，模块不存在。

- [ ] **Step 3: 实现 ReviewGraph**

`review` 节点调用 `interrupt({...})`；`apply_review` 校验 `ack`、写 `review.status/reviewer/confirmedAt/note/filled`，并更新 `route` 中对应 `missingKey` 的行。`interrupt` 前不要写副作用；恢复时会重跑节点。

`server.py` 增加 `POST /api/jobs/{id}/process/confirm`：读取 job 的 review thread_id，`graph.invoke(Command(resume=payload), config)`，写回 `ProcessResult` 的 `review_status/reviewed_by/reviewed_at/review_note/review_filled`。

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_review_graph.py -v`
Expected: 2 passed。

- [ ] **Step 5: 提交**

```bash
git add app/agent/runs/review_graph.py app/jobs/store.py app/server.py tests/test_review_graph.py
git commit -m "feat(valvemind): add process review graph"
```

---

### Task 11: ConversationGraph、路由与叙述

**Files:**
- Create: `app/agent/conversation/__init__.py`、`app/agent/conversation/state.py`、`app/agent/conversation/router.py`、`app/agent/conversation/graph.py`、`app/agent/llm/__init__.py`、`app/agent/llm/client.py`、`app/agent/llm/narrate.py`
- Test: `tests/test_router.py`、`tests/test_conversation_graph.py`、`tests/test_narrate.py`

**Interfaces:**
- Produces: `Intent`：`kind: Literal["answer","clarify","start_cfd","rerun","confirm_process","custom_plot","export"]`、`params: dict`、`text: str | None`。
- Produces: `route(text: str, report: dict | None = None, client=None) -> Intent`。
- Produces: `build_conversation_graph(checkpointer, run_service)`。
- Produces: `narrate(result_card, process, checks, client=None) -> Narration`；`template_narration(...)`。
- Consumes: `RunService`（Task 12 之前可用 fake）、`Narration`（Task 1）。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_router.py
from app.agent.conversation.router import route


def test_router_detects_start_cfd():
    intent = route("算一下水力性能，水 180 方，出口 0.3 MPa")
    assert intent.kind == "start_cfd"
    assert intent.params["flow"] == 180


def test_router_clarifies_missing_opening():
    intent = route("算一下这个阀")
    assert intent.kind == "clarify"
```

```python
# tests/test_conversation_graph.py
from app.agent.conversation.graph import build_conversation_graph


class FakeRunService:
    def __init__(self):
        self.calls = []

    def enqueue(self, job_id, kind, params):
        self.calls.append((job_id, kind, params))
        return "run-1"


def test_conversation_graph_enqueues_at_most_once():
    service = FakeRunService()
    graph = build_conversation_graph(checkpointer=None, run_service=service)
    state = graph.invoke({"job_id": "j", "messages": [("user", "算一下水力")], "events": []})
    assert len(service.calls) == 1
    assert state["last_action"] == "start_cfd"
```

```python
# tests/test_narrate.py：复用旧计划 Task 8 的 5 个测试
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_router.py tests/test_conversation_graph.py tests/test_narrate.py -v`
Expected: FAIL，模块不存在。

- [ ] **Step 3: 实现路由、对话图与叙述**

`router.py` 规则优先：识别“算/分析/CFD”→`start_cfd`；识别“重算/改开度”→`rerun`；识别“确认工艺”→`confirm_process`；识别“画/图”→`custom_plot`；缺参数→`clarify`；否则 `answer`。LLM 兜底用结构化输出，校验失败回退规则。
`graph.py` 节点：`router`、`answer`、`clarify`、`start_run`、`review`、`export`；`start_run` 只调用 `run_service.enqueue`，不等待。L1 边界：每条消息只选一个 intent、最多 enqueue 一次；不得自动循环/扫参；缺参必须 `clarify`，不得猜默认值。
`narrate.py` 复用旧计划 Task 8 的实现：只发结果卡/工艺/检查摘要，数字 grounding，失败回退模板。

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_router.py tests/test_conversation_graph.py tests/test_narrate.py -v`
Expected: 全部通过。

- [ ] **Step 5: 提交**

```bash
git add app/agent/conversation app/agent/llm tests/test_router.py tests/test_conversation_graph.py tests/test_narrate.py
git commit -m "feat(valvemind): add conversation graph and grounded narration"
```

---

### Task 12: RunService、Worker、事件流与取消

**Files:**
- Create: `app/agent/service.py`
- Modify: `app/jobs/queue.py`、`app/server.py`
- Test: `tests/test_service.py`、`tests/test_api_events.py`

**Interfaces:**
- Produces: `RunService(store, checkpointer, graphs)`：`enqueue(job_id, kind, params) -> run_id`、`cancel(run_id)`、`events(run_id, after=0) -> list[Event]`、`run_once(run_id)`。
- Produces: `GET /api/jobs/{id}/events?after=N`（SSE 优先，轮询兜底）。
- 重任务信号量：`asyncio.Semaphore(1)`，只包 CFD/Plot；Intake/Conversation/Review 不占。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_service.py
import pytest
from app.agent.service import RunService
from app.jobs.store import JobStore


class FakeGraph:
    def __init__(self, events):
        self.events = events

    def invoke(self, state, config=None):
        return {**state, "events": self.events}


def test_service_runs_and_records_events(tmp_path):
    store = JobStore(tmp_path / "jobs.db")
    job_id = store.create("{}", None)
    service = RunService(store, checkpointer=None, graphs={"intake": FakeGraph([
        {"seq": 1, "type": "stage", "stage": "convert"},
        {"seq": 2, "type": "done", "stage": "process"},
    ])})
    run_id = service.enqueue(job_id, "intake", {})
    service.run_once(run_id)
    assert [e["seq"] for e in service.events(run_id)] == [1, 2]
    assert store.get(job_id).status == "intake_ready"


def test_events_after_seq(tmp_path):
    store = JobStore(tmp_path / "jobs.db")
    job_id = store.create("{}", None)
    service = RunService(store, checkpointer=None, graphs={"intake": FakeGraph([
        {"seq": 1, "type": "stage", "stage": "a"},
        {"seq": 2, "type": "stage", "stage": "b"},
    ])})
    run_id = service.enqueue(job_id, "intake", {})
    service.run_once(run_id)
    assert [e["seq"] for e in service.events(run_id, after=1)] == [2]
```

```python
# tests/test_api_events.py
from fastapi.testclient import TestClient
from app.server import app


def test_events_endpoint_returns_list(monkeypatch):
    # 用 fake service 或内存事件表；至少验证 200 和 JSON 形状
    r = TestClient(app).get("/api/jobs/none/events")
    assert r.status_code in (200, 404)
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_service.py tests/test_api_events.py -v`
Expected: FAIL，模块不存在。

- [ ] **Step 3: 实现 RunService 与事件 API**

`RunService` 从 `runs` 表取 run，按 `kind` 选图，`graph.invoke` 或 `graph.ainvoke`；事件写 `events` 表；完成后更新 job 状态（intake→`intake_ready`；cfd 成功→`done` 且 `latest_success_run_id`）。`cancel` 写 `cancel_requested`，CFD 节点检查后 kill 进程组。SSE 用 `StreamingResponse`，轮询返回 JSON 数组。

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_service.py tests/test_api_events.py -v`
Expected: 通过。

- [ ] **Step 5: 提交**

```bash
git add app/agent/service.py app/jobs/queue.py app/server.py tests/test_service.py tests/test_api_events.py
git commit -m "feat(valvemind): add run service and event stream"
```

---

### Task 13: chat-first UI 接线

**Files:**
- Modify: `app/web/app.js`、`app/web/index.html`
- Create: `app/web/api.js`
- Test: `tests/web/api.test.mjs`

**Interfaces:**
- Produces: `window.VM_API`：`createJob`、`getJob`、`getResult`、`getEvents`、`startRun`、`confirmProcess`、`requestPlot`、`health`。
- UI 改造：删除 `computeCfd`；`startAnalysis`/`startRerun` 调 `VM_API.startRun`；运行卡轮询 `/events`；`submitApproval` 调 `VM_API.confirmProcess`；`panelCfdHTML` 用后端 metrics/verdict 三态；介质只留水；自定义图按钮调 `VM_API.requestPlot`。

- [ ] **Step 1: 写失败测试**

```javascript
// tests/web/api.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createApi } from '../../app/web/api.js';

test('startRun posts to /runs', async () => {
  const calls = [];
  const api = createApi(async (url, opts) => {
    calls.push([url, opts.method, opts.body]);
    return { ok: true, json: async () => ({ run_id: 'r1' }) };
  });
  const out = await api.startRun('j1', 'cfd', { opening: 100 });
  assert.equal(out.run_id, 'r1');
  assert.equal(calls[0][0], '/api/jobs/j1/runs');
  assert.equal(calls[0][1], 'POST');
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `node --test tests/web/api.test.mjs`
Expected: FAIL，`api.js` 不存在或导出缺失。

- [ ] **Step 3: 实现 API 客户端并改造 UI**

`api.js` 用 `fetch` 封装；`app.js` 保留 mock demo，但真实流程走 API；事件轮询用 `after=seq`；运行卡消费 `stage/tool/observation/decision/log/progress/done/failed`；`computeCfd` 删除；verdict 三态渲染；σ 标“参考，不计入判定”；自定义图卡片。

- [ ] **Step 4: 运行测试与浏览器验证**

Run: `node --test tests/web/api.test.mjs`
Expected: PASS。
Run: `VALVEMIND_FAKE_PIPELINE=1 python -m uvicorn app.server:app --port 8000`
浏览器打开 `http://127.0.0.1:8000/`，上传合成样例，确认 intake 运行卡、报告、确认工艺、重算、自定义图入口均正常；控制台无错误。

- [ ] **Step 5: 提交**

```bash
git add app/web/api.js app/web/app.js app/web/index.html tests/web/api.test.mjs
git commit -m "feat(valvemind): wire chat-first UI to job API"
```

---

### Task 14 (v1.1): 自定义图 PlotGraph 与沙箱

**Files:**
- Create: `app/agent/runs/plot_graph.py`、`sandbox/Dockerfile`、`sandbox/runner.py`
- Test: `tests/test_plot_graph.py`、`tests/test_sandbox_runner.py`

**Interfaces:**
- Produces: `PlotState`（Task 2）。
- Produces: `build_plot_graph(checkpointer, llm_client, sandbox_runner)`。
- Produces: `sandbox_runner(script: str, input_dir: Path, output_dir: Path, timeout_s=60) -> SandboxResult`。
- Produces: `data_manifest` 读取：`centerline.csv`、`fields.npz`、`metrics.json`。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_plot_graph.py
from app.agent.runs.plot_graph import build_plot_graph


class FakeLLM:
    def chat(self, messages):
        return "import matplotlib.pyplot as plt\nplt.plot([1,2],[1,2])\nplt.savefig('out.png')\n"


def fake_runner(script, input_dir, output_dir, timeout_s=60):
    (output_dir / "out.png").write_bytes(b"png")
    return {"ok": True, "stdout": "", "stderr": ""}


def test_plot_graph_generates_image(tmp_path):
    graph = build_plot_graph(checkpointer=None, llm_client=FakeLLM(), sandbox_runner=fake_runner)
    state = graph.invoke({"job_id": "j", "request": "画一条线",
                          "data_manifest": {"files": {}}, "events": []})
    assert state["image_path"].endswith("out.png")


def test_plot_graph_retries_on_failure(tmp_path):
    calls = {"n": 0}

    def flaky(script, input_dir, output_dir, timeout_s=60):
        calls["n"] += 1
        if calls["n"] == 1:
            return {"ok": False, "stdout": "", "stderr": "boom"}
        (output_dir / "out.png").write_bytes(b"png")
        return {"ok": True, "stdout": "", "stderr": ""}

    graph = build_plot_graph(checkpointer=None, llm_client=FakeLLM(), sandbox_runner=flaky)
    state = graph.invoke({"job_id": "j", "request": "画一条线",
                          "data_manifest": {"files": {}}, "events": []})
    assert calls["n"] == 2
    assert state["image_path"]


def test_plot_graph_unavailable_without_llm():
    graph = build_plot_graph(checkpointer=None, llm_client=None, sandbox_runner=None)
    state = graph.invoke({"job_id": "j", "request": "画一条线",
                          "data_manifest": {"files": {}}, "events": []})
    assert state["error"] == "llm_unavailable"
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_plot_graph.py tests/test_sandbox_runner.py -v`
Expected: FAIL，模块不存在。

- [ ] **Step 3: 实现 PlotGraph 与沙箱 runner**

`PlotGraph`：`plan`→`generate_script`→`sandbox_exec`→`validate`→`describe`；失败最多 3 次；无 LLM 直接 `error="llm_unavailable"`。L1 边界：只在用户显式请求时触发；一次请求只生成/执行一个脚本；不自动多轮探索；输出只写 `custom_plots`，不写回 `Report.cfd`/`verdict`。
`sandbox/runner.py` 构建 Docker 命令：`--network none`、`--read-only`、`-v input:/sandbox/input:ro`、`-v output:/sandbox/output`、`--memory 1g`、`--cpus 2`、`--pids-limit 128`、非 root。
`sandbox/Dockerfile` 安装 `numpy pandas matplotlib scipy meshio`，入口 `python /runner/run.py`。

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_plot_graph.py tests/test_sandbox_runner.py -v`
Expected: 通过；沙箱命令断言包含 `--network none`。

- [ ] **Step 5: 提交**

```bash
git add app/agent/runs/plot_graph.py sandbox tests/test_plot_graph.py tests/test_sandbox_runner.py
git commit -m "feat(valvemind): add custom plot graph and sandbox"
```

---

### Task 15 (v1.1): VL 抽取适配

**Files:**
- Modify: `app/engine/extract.py`
- Test: `tests/test_vl_extractor.py`

**Interfaces:**
- Produces: `VLExtractor(client, model, adapter=None)`；`client.chat(messages) -> str`。
- Produces: `build_extractor_from_env()`：`VALVEMIND_EXTRACTOR=mock|vl`；默认 mock。
- Consumes: `ExtractionResult`、`DrawingData`。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_vl_extractor.py
from app.engine.extract import VLExtractor, build_extractor_from_env


class FakeClient:
    def chat(self, messages):
        return '{"drawing_data": {"drawing_no": "GV-1", "title": "闸阀", "valve": {"type": "gate", "dn": 150, "pn": 16, "face_to_face_mm": 280, "opening_pct": 100, "body_material": "WCB"}}, "confidence": {"valve.dn": 0.97}, "warnings": []}'


def test_vl_extractor_parses_json(tmp_path):
    result = VLExtractor(FakeClient(), model="qwen3-vl").extract(tmp_path / "page.png")
    assert result.drawing_data.drawing_no == "GV-1"
    assert result.confidence["valve.dn"] == 0.97


def test_default_extractor_is_mock(monkeypatch):
    monkeypatch.delenv("VALVEMIND_EXTRACTOR", raising=False)
    assert build_extractor_from_env().__class__.__name__ == "MockExtractor"
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_vl_extractor.py -v`
Expected: FAIL，`VLExtractor` 不存在。

- [ ] **Step 3: 实现 VLExtractor**

`VLExtractor` 构造 prompt：只发图纸图像 + 字段 schema，不发厂商名称；解析 JSON，`DrawingData.model_validate`；置信度 < 0.7 的字段加 warning；`build_extractor_from_env` 读环境变量，缺配置回退 mock。

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_vl_extractor.py -v`
Expected: 2 passed。

- [ ] **Step 5: 提交**

```bash
git add app/engine/extract.py tests/test_vl_extractor.py
git commit -m "feat(valvemind): add optional VL extractor adapter"
```

---

### Task 16: 合成样例、端到端与验收

**Files:**
- Create: `scripts/export_sample_pdf.py`、`app/demo/sample.pdf`、`app/demo/sample_params.json`、`scripts/run_demo_job.py`、`tests/test_demo_sample.py`、`docs/interview-notes-cfd.md`、`docs/logs/2026-12-10-valvemind-cfd-acceptance.md`、`README.md`
- Modify: `.gitignore`

**Interfaces:**
- Consumes: 全链路。
- Produces: 可外发的合成样例 + 端到端验收脚本。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_demo_sample.py
from pathlib import Path


def test_demo_dir_contains_only_synthetic_sample():
    files = {p.name for p in Path("app/demo").glob("*")}
    assert "sample.pdf" in files
    assert "sample_params.json" in files
    assert not any("fevisa" in f.lower() or "yinke" in f.lower() for f in files)
```

- [ ] **Step 2: 生成样例 PDF 与参数**

`scripts/export_sample_pdf.py` 从 `app/web/sample-drawing.svg` 导出 PDF；`sample_params.json` 用 DN150/PN16/WCB/13Cr/RF，水 20°C，入口 2 m/s，出口 `outlet_pressure_kpa_abs=101.325`，允许压降 10 kPa，开度 100%，coarse。

Run: `python -m scripts.export_sample_pdf`
Expected: `app/demo/sample.pdf` 存在且 > 10 KB。

- [ ] **Step 3: 端到端跑 fake 与真 CFD**

Run: `VALVEMIND_FAKE_PIPELINE=1 python -m scripts.run_demo_job`
Expected: `outputs/jobs/demo/report.json` 有 intake/process/cfd；UI report 可打开。
Run（容器内）：`docker compose run --rm valvemind python -m scripts.run_demo_job`
Expected: 真 CFD 收敛；标准图存在；开度 < 100% 时两个 case；总耗时 < 5 分钟。

- [ ] **Step 4: 写演示与验收文档**

`docs/interview-notes-cfd.md`：30 秒版本、3 分钟脚本、Q&A（2D、模板几何、Kv 2D 等效、VL mock、LangGraph 长任务、自定义图沙箱）。
`docs/logs/2026-12-10-valvemind-cfd-acceptance.md`：样例 SHA、OpenFOAM 版本/镜像 digest、网格、残差、ΔP/Kv、耗时、已知限制。
`README.md`：安装、Docker、fake 模式、真 CFD、LLM/自定义图、外发合规。
`.gitignore` 追加 `outputs/jobs/`、`app/demo/*.pdf.tmp`、`data/external/`。

- [ ] **Step 5: 运行全量测试与验收**

Run: `python -m pytest tests -v`
Expected: 单元测试全过；OpenFOAM 集成测试按 marker 跳过或在容器内通过。

- [ ] **Step 6: 提交**

```bash
git add scripts/export_sample_pdf.py app/demo scripts/run_demo_job.py tests/test_demo_sample.py docs/interview-notes-cfd.md docs/logs/2026-12-10-valvemind-cfd-acceptance.md README.md .gitignore
git commit -m "feat(valvemind): add synthetic demo and LangGraph acceptance"
```

---

### Task 17: 案例记忆与相似案例检索（v1.1）

**Files:**
- Create: `app/agent/memory/__init__.py`、`app/agent/memory/case_card.py`、`app/agent/memory/index.py`、`app/agent/memory/retrieve.py`
- Modify: `app/jobs/store.py`、`app/agent/conversation/graph.py`、`app/server.py`、`app/web/app.js`
- Test: `tests/test_case_memory.py`、`tests/web/api.test.mjs`

**Interfaces:**
- Produces: `CaseCard`（Pydantic）：`case_id`、`job_id`、`created_at`、`source`、`sensitivity`、`drawing`、`conditions`、`cfd`、`process`、`checks_summary`、`tags`、`summary`。
- Produces: `build_case_card(report: Report, job: dict, source: str, sensitivity: str) -> CaseCard`。
- Produces: `CaseIndex` Protocol：`upsert(card)`、`search(query, filters, k)`、`delete(case_id)`。
- Produces: `NumpyCaseIndex(db_path, embedder=None)`；`retrieve_cases(index, query, filters, k=3, public_only=False)`；`write_case(index, report, job, source, sensitivity)`。
- Produces: `POST /api/cases/search`、`GET /api/cases/{case_id}`。
- Consumes: `Report`（Task 1）、`JobStore`（Task 3）、ConversationGraph（Task 11）。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_case_memory.py
from app.agent.memory.case_card import build_case_card
from app.agent.memory.index import NumpyCaseIndex
from app.agent.memory.retrieve import retrieve_cases


def test_case_card_excludes_pdf_and_vendor_fields():
    report = sample_report()  # 复用 Task 1 的 helper，drawing 里故意放 vendor="Fevisa"
    card = build_case_card(report, job={"id": "j1"},
                           source="synthetic", sensitivity="public")
    text = str(card.model_dump())
    assert "Fevisa" not in text
    assert "pdf" not in text.lower()
    assert card.drawing["dn"] == 150


def test_case_index_upsert_and_search(tmp_path):
    index = NumpyCaseIndex(tmp_path / "cases.db", embedder=None)
    a = build_case_card(sample_report(dn=150), {"id": "j1"}, "synthetic", "public")
    b = build_case_card(sample_report(dn=200), {"id": "j2"}, "synthetic", "public")
    index.upsert(a); index.upsert(b)
    hits = retrieve_cases(index, "DN150 WCB 水", {"dn": 150}, k=3)
    assert hits[0].drawing["dn"] == 150


def test_internal_case_not_in_public_search(tmp_path):
    index = NumpyCaseIndex(tmp_path / "cases.db", embedder=None)
    public = build_case_card(sample_report(), {"id": "j1"}, "synthetic", "public")
    internal = build_case_card(sample_report(), {"id": "j2"}, "internal", "internal")
    index.upsert(public); index.upsert(internal)
    hits = retrieve_cases(index, "DN150", {"dn": 150}, public_only=True)
    assert hits and all(h.source == "synthetic" for h in hits)


def test_no_embedding_falls_back_to_metadata(tmp_path):
    index = NumpyCaseIndex(tmp_path / "cases.db", embedder=None)
    index.upsert(build_case_card(sample_report(), {"id": "j1"}, "synthetic", "public"))
    hits = retrieve_cases(index, "不相关文本", {"body_material": "WCB"})
    assert len(hits) == 1


def test_retrieved_case_does_not_change_current_verdict():
    # 用 FakeIndex 返回一条历史 case；ConversationGraph 回答后断言 state["cfd"] 不变
    ...
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_case_memory.py -v`
Expected: FAIL，`app.agent.memory` 不存在。

- [ ] **Step 3: 实现案例卡、索引与检索**

- `case_card.py`：白名单构造 `CaseCard`；`summary` 用固定模板；禁止 `pdf`/`vendor`/`customer`/`price` 字段。
- `index.py`：SQLite `case_memory` 表；`NumpyCaseIndex` 用 numpy 余弦；`embedder=None` 时用 `summary` 关键词 + 过滤条件。
- `retrieve.py`：结构化过滤（DN/PN/材料/阀型/source/sensitivity）+ 相似度排序；`public_only=True` 只返回 `source=synthetic,sensitivity=public`。
- `app/jobs/store.py` 增加 `case_memory` 表；`write_case` 在 job `done` 或 review confirmed 后调用。
- ConversationGraph 的 `answer` 节点在“上次/类似/历史”意图时调用 `retrieve_cases`；回答带 `case_id` 和“历史参考，不是当前结论”。
- `server.py` 增加 `POST /api/cases/search`、`GET /api/cases/{case_id}`。
- UI 增加“相似案例”卡片；只显示结构化摘要，不显示原始 PDF；外部演示只查 public/synthetic。

- [ ] **Step 4: 运行测试与手动验证**

Run: `python -m pytest tests/test_case_memory.py -v`
Expected: 5 passed（含 `test_retrieved_case_does_not_change_current_verdict`）。
Run: `VALVEMIND_FAKE_PIPELINE=1 python -m uvicorn app.server:app --port 8000`
浏览器打开，完成一次合成样例 job，再问“上次类似阀门怎么做的”；确认出现相似案例卡片，当前报告数值未变；内部案例不出现在公开检索。

- [ ] **Step 5: 提交**

```bash
git add app/agent/memory app/jobs/store.py app/agent/conversation/graph.py app/server.py app/web/app.js tests/test_case_memory.py tests/web/api.test.mjs
git commit -m "feat(valvemind): add structured case memory search"
```

---

### Task 18: 知识库入库、切分与混合检索（v1.2）

**Files:**
- Create: `app/knowledge/__init__.py`、`app/knowledge/chunk.py`、`app/knowledge/ingest.py`、`app/knowledge/index.py`、`app/knowledge/retrieve.py`
- Modify: `app/jobs/store.py`、`app/server.py`
- Test: `tests/test_knowledge_chunk.py`、`tests/test_knowledge_index.py`

**Interfaces:**
- Produces: `KnowledgeDoc`：`doc_id`、`title`、`standard`、`version`、`effective_date`、`source`、`sensitivity`、`language`、`tags`。
- Produces: `KnowledgeChunk`：`chunk_id`、`doc_id`、`clause`、`section`、`page`、`text`、`metadata`。
- Produces: `KnowledgeHit`（`retrieve.py`）：`chunk_id`、`doc_id`、`title`、`standard`、`clause`、`page`、`text`、`score`、`version`、`effective_date`、`source`、`sensitivity`。
- Produces: `chunk_document(text: str, metadata: dict) -> list[KnowledgeChunk]`；`ingest_document(path: Path, metadata: dict, index: KnowledgeIndex) -> int`。
- Produces: `KnowledgeIndex` Protocol：`upsert_doc(doc)`、`search(query, filters, k)`、`delete_doc(doc_id)`。
- Produces: `NumpyKnowledgeIndex(db_path, embedder=None)`；`search_knowledge(index, query, filters, k=6, public_only=False)`。
- Produces: `POST /api/knowledge/search`、`GET /api/knowledge/docs`、`GET /api/knowledge/docs/{doc_id}`、`POST /api/knowledge/ingest`。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_knowledge_chunk.py
from app.knowledge.chunk import chunk_document


def test_chunk_preserves_clause_number():
    text = "5.3 阀体材料\nWCB 阀体应进行正火或回火处理。\n5.4 密封面\n密封面粗糙度 Ra 0.8 μm。"
    chunks = chunk_document(text, {"doc_id": "d1", "sensitivity": "public"})
    assert any(c.clause == "5.3" for c in chunks)
    assert any(c.clause == "5.4" for c in chunks)


def test_chunk_requires_sensitivity():
    import pytest
    with pytest.raises(ValueError):
        chunk_document("5.1 x", {"doc_id": "d1"})
```

```python
# tests/test_knowledge_index.py
from pathlib import Path
from app.knowledge.chunk import KnowledgeChunk
from app.knowledge.index import NumpyKnowledgeIndex
from app.knowledge.retrieve import search_knowledge


def test_search_returns_citation(tmp_path: Path):
    index = NumpyKnowledgeIndex(tmp_path / "kb.db", embedder=None)
    index.upsert_doc({
        "doc_id": "GB-T-12234", "title": "GB/T 12234", "standard": "GB/T 12234",
        "version": "2018", "effective_date": "2018-01-01",
        "source": "public", "sensitivity": "public", "language": "zh", "tags": ["gate"],
    })
    index.upsert_chunk(KnowledgeChunk(
        chunk_id="c1", doc_id="GB-T-12234", clause="5.3", section="阀体材料",
        page=12, text="WCB 阀体应进行正火或回火处理。",
        metadata={"sensitivity": "public", "standard": "GB/T 12234"},
    ))
    hits = search_knowledge(index, "WCB 热处理", {"standard": "GB/T 12234"})
    assert hits[0].clause == "5.3"
    assert hits[0].version == "2018"


def test_public_only_filters_internal_docs(tmp_path: Path):
    index = NumpyKnowledgeIndex(tmp_path / "kb.db", embedder=None)
    index.upsert_doc({"doc_id": "internal", "title": "内部规范", "standard": "内部",
                      "version": "1", "effective_date": "2026-01-01", "source": "internal",
                      "sensitivity": "internal", "language": "zh", "tags": []})
    index.upsert_chunk(KnowledgeChunk(chunk_id="c2", doc_id="internal", clause="4.2",
                                      section="热处理", page=3, text="内部热处理规范",
                                      metadata={"sensitivity": "internal"}))
    hits = search_knowledge(index, "热处理", {}, public_only=True)
    assert hits == []


def test_fts_fallback_without_embedding(tmp_path: Path):
    index = NumpyKnowledgeIndex(tmp_path / "kb.db", embedder=None)
    index.upsert_doc({"doc_id": "d1", "title": "D1", "standard": "GB/T 12234",
                      "version": "1", "effective_date": "2026-01-01", "source": "public",
                      "sensitivity": "public", "language": "zh", "tags": []})
    index.upsert_chunk(KnowledgeChunk(chunk_id="c1", doc_id="d1", clause="5.3",
                                      section="材料", page=1, text="WCB 正火回火",
                                      metadata={"sensitivity": "public"}))
    assert search_knowledge(index, "WCB", {})
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_knowledge_chunk.py tests/test_knowledge_index.py -v`
Expected: FAIL，`app.knowledge` 不存在。

- [ ] **Step 3: 实现切分、入库、索引与检索 API**

- `chunk.py`：按条款号/标题切分；保留 `clause/section/page`；表格不拆；chunk 800–1200 tokens，overlap 100；`sensitivity` 缺失抛错。
- `ingest.py`：PDF/DOCX/MD/TXT 提取；元数据校验；版本 upsert；旧版本标 `superseded`。
- `index.py`：SQLite `knowledge_docs`/`knowledge_chunks`；FTS5 关键词 + numpy 向量；RRF 融合。
- `retrieve.py`：结构化过滤 + `public_only`；无 embedding 用 FTS5。
- `server.py` 增加知识库 API；`POST /api/knowledge/ingest` 仅管理端。

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_knowledge_chunk.py tests/test_knowledge_index.py -v`
Expected: 5 passed。

- [ ] **Step 5: 提交**

```bash
git add app/knowledge app/jobs/store.py app/server.py tests/test_knowledge_chunk.py tests/test_knowledge_index.py
git commit -m "feat(valvemind): add knowledge base ingestion and hybrid index"
```

---

### Task 19: RAG 回答、引用 grounding 与 ReviewGraph 引用（v1.2）

**Files:**
- Create: `app/agent/knowledge_rag.py`
- Modify: `app/agent/conversation/router.py`、`app/agent/conversation/graph.py`、`app/agent/runs/review_graph.py`、`app/server.py`、`app/web/app.js`
- Test: `tests/test_knowledge_rag.py`、`tests/web/api.test.mjs`

**Interfaces:**
- Produces: `build_knowledge_context(hits: list[KnowledgeHit]) -> str`。
- Produces: `validate_citations(answer: str, hits: list[KnowledgeHit]) -> bool`。
- Produces: ConversationGraph `retrieve_knowledge` 节点；`MemoryRouter` 选择 case/knowledge/both。
- Produces: ReviewGraph 的 `knowledge_refs`（缺失项对应条款）。
- Consumes: Task 18 的 `search_knowledge`、Task 11 的 ConversationGraph。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_knowledge_rag.py
from app.agent.knowledge_rag import build_knowledge_context, validate_citations
from app.knowledge.retrieve import KnowledgeHit


def hit(clause="5.3", text="WCB 阀体应进行正火或回火处理。"):
    return KnowledgeHit(chunk_id="c1", doc_id="d1", title="GB/T 12234",
                        standard="GB/T 12234", clause=clause, page=12, text=text,
                        score=1.0, version="2018", effective_date="2018-01-01",
                        source="public", sensitivity="public")


def test_no_hit_does_not_invent_clause():
    assert validate_citations("按 GB/T 12234 §9.9 执行", []) is False


def test_citation_numbers_exist_in_hits():
    assert validate_citations("按 GB/T 12234 §5.3 执行", [hit()]) is True
    assert validate_citations("按 GB/T 12234 §5.4 执行", [hit()]) is False


def test_rag_does_not_override_process_rule_or_verdict():
    # ConversationGraph 回答引用知识库后，state["cfd"] 与 process 不变
    ...
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_knowledge_rag.py -v`
Expected: FAIL，`app.agent.knowledge_rag` 不存在。

- [ ] **Step 3: 实现 RAG 回答与引用校验**

- `build_knowledge_context` 把命中片段格式化为带 `doc/standard/clause/version` 的上下文。
- `validate_citations` 提取回答中的标准号/条款号，必须在命中 metadata 中存在；否则回退“知识库未收录/请查原文”。
- ConversationGraph `router` 增加 `ask_knowledge` 意图；`retrieve_knowledge` 节点调用 `search_knowledge`；`answer` 带引用。
- `MemoryRouter` 按意图选择 case/knowledge/both；回答分别标注“历史案例”/“规范引用”。
- ReviewGraph 的 missing 项附 `knowledge_refs`（热处理/NDT/粗糙度对应条款），只作参考。
- UI 增加引用 chip/来源卡片；无命中不显示伪引用。

- [ ] **Step 4: 运行测试与手动验证**

Run: `python -m pytest tests/test_knowledge_rag.py -v`
Expected: 3 passed。
Run: `VALVEMIND_FAKE_PIPELINE=1 python -m uvicorn app.server:app --port 8000`
问“GB/T 12234 对 WCB 热处理怎么说？”；确认回答带 `[GB/T 12234 §5.3]`，点击能看到来源；问一个知识库没收录的条款，确认回答“未收录”，不编造。

- [ ] **Step 5: 提交**

```bash
git add app/agent/conversation app/agent/runs/review_graph.py app/agent/knowledge_rag.py app/server.py app/web/app.js tests/test_knowledge_rag.py tests/web/api.test.mjs
git commit -m "feat(valvemind): add grounded knowledge RAG answers"
```

---

## Self-Review

**Spec coverage:**
- LangGraph 编排、对话/长任务分离 → Task 2/5/9/11/12。
- VL 位置 → Task 5/15。
- 自定义图沙箱 → Task 14。
- 报告契约与 UI 适配 → Task 1/13。
- 2D Kv、两次求解、σ 诊断 → Task 8/9。
- 工艺规则与人工审核 → Task 4/10。
- API/事件/检查点/取消 → Task 3/12。
- 外发样例与合规 → Task 16。
- 旧计划纯工具（几何/网格/case/post/LLM）→ Task 6/7/8/11。
- 案例记忆与相似案例检索（v1.1）→ Task 17。
- 知识库入库、混合检索与 RAG 引用（v1.2）→ Task 18/19。
- L1 自主度边界（不自动多步/扫参/改官方 verdict）→ Task 11/14。

**Type consistency:** `CfdResults.q_2d_m2_s/d_char_m/kv_100pct_available` 在 Task 1/8/9 一致；`RunState.events` 在 Task 2/5/9/12 一致；`ProcessResult.review_*` 在 Task 1/10 一致；`to_ui_report` 字段与 Task 13 UI 一致；`CaseCard`/`CaseHit` 字段与 Task 17 一致；`KnowledgeDoc`/`KnowledgeChunk`/`KnowledgeHit` 字段与 Task 18/19 一致。

**Review Focus tests:** 未收敛 → Task 8；开度 0/越界 → Task 1/3；参考 case 失败 → Task 9；LLM 编造数字 → Task 11；厂商/内部数据泄露 → Task 16/17/18；知识库无命中编造条款 → Task 19。

**Proportion:** 计划只给签名、测试断言、命令和关键值；纯工具复用旧计划，不重复代码体。
