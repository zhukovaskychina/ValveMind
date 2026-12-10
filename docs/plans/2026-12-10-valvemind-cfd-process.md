# ValveMind CFD + 制造工艺实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在 ValveMind 现有 Web 原型上，做出“参数检查 → 人工审核的工艺路线 → 真实 2D OpenFOAM CFD → 结果卡 → LLM 解读”的可演示闭环，外发演示只用合成 GB/T PN 样例。

**Architecture:** 一个 FastAPI 服务接收 PDF + 手工/JSON 参数，建异步任务；pipeline 依次跑参数检查、工艺规则引擎、gmsh 参数化 2D 网格、OpenFOAM simpleFoam、后处理结果卡、LLM/模板解读；前端新增分析页轮询进度并展示三块报告。OpenFOAM 与 gmsh 跑在本地 Docker/WSL Linux 容器，CPU 单并发。

**Tech Stack:** Python 3.10+、FastAPI、uvicorn、Pydantic v2、SQLite、PyYAML、numpy、matplotlib、meshio、gmsh、OpenFOAM（固定镜像版本）、Docker/WSL2、现有原生 JS 前端。

**Spec:** `docs/specs/2026-12-10-valvemind-cfd-process-design.md`

**Spec clarification:** 为让检查/工艺拿到 BOM、尺寸和技术要求，`AnalyzeRequest` 把 spec §6 的 `valve` 与 `bom`/`dimensions`/`notes` 一起收进 `drawing_data`；CFD 只用 `drawing_data.valve`。结果卡把 spec 的 `kv` 拆成 `kv_100pct`（标题指标）和 `kv_user_opening`（用户开度）；`process.review_status/reviewed_by` 是新增的报告字段。这是对契约的澄清，不扩大范围。

## Global Constraints

- v1 不接 GPU/VLM；参数由表单或示例 JSON 载入，PDF 只做预览/留档。
- 外发演示只用合成 GB/T PN 样例；厂商 ASME/API PDF 仅内部测试，不录制、不截图、不外发、不训练。
- CFD 只做闸阀（gate）2D 平面中截面；每次真实调用 OpenFOAM，不允许查表冒充结果。
- 允许 30 秒–5 分钟等待；异步任务 + 进度 + 日志；单并发；超时 15 分钟。
- 只做水，20–80°C，单相不可压；出口压力按绝对压力；空化只给指数，不做两相模型。
- `opening_pct` = 闸板线性提升高度 / 阀座通径 × 100%；0% 不运行；部分开度只作趋势。
- ΔP 取阀体进出口监测面；Kv 标为“2D 等效”；标题指标用 100% 开度；未收敛时 `hydraulic_feasible=null`。
- 工艺规则人工审核；规则文件带 `review_status`/`reviewed_by`；未复核报告显示“待复核”。
- LLM 只接收结构化结果卡与工艺/检查摘要，不接收 PDF/图像；生成文本做数字 grounding；无 LLM 回退模板。
- 所有任务产物写 `outputs/jobs/<job_id>/`，gitignored；记录 OpenFOAM 版本、网格、残差、输入 hash。
- 数值输入服务端校验；subprocess 用参数列表；上传文件名白名单；路径隔离。

## Review Focus

- 求解未收敛：报告必须是 `inconclusive`，不能显示“可行”；Task 7 的 `test_non_converged_verdict_is_inconclusive` 钉住。
- `opening_pct` 为 0 或越界：请求必须 422，不能生成退化网格；Task 1 的 `test_rejects_opening_zero` / `test_rejects_opening_over_100` 钉住。
- 缺 `seat_bore_mm`/`gate_thickness_mm`：用标准表默认值并写入 assumptions，不能崩；Task 4 的 `test_missing_geometry_uses_defaults_with_assumptions` 钉住。
- LLM 编造数字：grounding 失败必须回退模板；Task 8 的 `test_hallucinated_number_falls_back_to_template` 钉住。
- 外发演示泄露厂商 PDF：demo 目录只允许合成样例；Task 12 的 `test_demo_dir_contains_only_synthetic_sample` 钉住。

---

## File Structure

```text
pyproject.toml
app/
  __init__.py
  params.py              Pydantic 输入/输出模型
  checks.py              参数/图纸完整性检查
  process/
    __init__.py
    normalize.py         ASTM/ASME → 规范族
    engine.py            规则引擎
    rules.gate.yaml      闸阀规则（draft）
  cfd/
    __init__.py
    geometry.py          标准表 + 2D 多边形
    mesh.py              gmsh
    case.py              OpenFOAM case 写入
    solver.py            simpleFoam 子进程 + 日志
    post.py              ΔP/Kv/云图/残差
    result_card.py       给 LLM 的结果卡
  llm/
    __init__.py
    narrate.py           LLM 适配 + grounding + 模板
  jobs.py                SQLite + 单并发 worker
  pipeline.py            编排
  server.py              FastAPI
  web/                   现有静态前端 + analysis.html/js/css
app/demo/
  sample.pdf             合成样例 PDF（外发演示用）
  sample_params.json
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
  test_checks.py
  test_process_normalize.py
  test_process_engine.py
  test_geometry.py
  test_mesh.py
  test_case.py
  test_solver.py
  test_post.py
  test_result_card.py
  test_narrate.py
  test_jobs.py
  test_pipeline.py
  test_api.py
  test_demo_sample.py
outputs/jobs/            gitignored
```

---

### Task 1: 骨架、依赖与输入模型

**Files:**
- Create: `pyproject.toml`
- Create: `app/__init__.py`
- Create: `app/params.py`
- Test: `tests/test_params.py`

**Interfaces:**
- Produces: `ValveParams`, `Conditions`, `BomLine`, `Dimension`, `DrawingData`, `ProcessOptions`, `AnalyzeRequest`（Pydantic v2，`extra="forbid"`）；`Report` 与其子模型（`CheckItem`、`ProcessStep`、`ProcessResult`、`CfdGeometryInfo`、`CfdMeshInfo`、`CfdSolverInfo`、`CfdResults`、`CfdVerdict`、`CfdResult`、`Narration`）。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_params.py
import pytest
from pydantic import ValidationError
from app.params import AnalyzeRequest, DrawingData, ValveParams, Conditions


def valid_payload():
    return {
        "drawing_data": {
            "drawing_no": "GV-2026-0182",
            "title": "闸阀装配图",
            "valve": {
                "type": "gate", "dn": 150, "pn": 16, "standard_system": "GB/T",
                "face_to_face_mm": 280, "opening_pct": 100,
                "body_material": "WCB", "trim_material": "13Cr",
                "end_connection": "RF", "operator": "handwheel",
            },
            "bom": [
                {"item": 1, "part_no": "GV-001", "description": "阀体", "material": "WCB", "qty": 1}
            ],
            "dimensions": [{"name": "L", "nominal_mm": 280, "tolerance": "±2"}],
            "notes": ["装配后按 GB/T 13927 进行壳体压力试验。"],
        },
        "conditions": {
            "fluid": "water", "temperature_c": 20,
            "inlet_type": "velocity", "inlet_velocity_m_s": 2.0,
            "outlet_pressure_kpa_abs": 101.325,
            "allowable_dp_kpa": 10.0, "max_velocity_m_s": 5.0,
            "min_pressure_margin_kpa": 20.0,
            "upstream_length_d": 5, "downstream_length_d": 10,
            "mesh_level": "coarse",
        },
    }


def test_valid_request():
    req = AnalyzeRequest.model_validate(valid_payload())
    assert req.drawing_data.valve.dn == 150
    assert req.conditions.fluid == "water"


def test_rejects_opening_zero():
    data = valid_payload(); data["drawing_data"]["valve"]["opening_pct"] = 0
    with pytest.raises(ValidationError): AnalyzeRequest.model_validate(data)


def test_rejects_opening_over_100():
    data = valid_payload(); data["drawing_data"]["valve"]["opening_pct"] = 101
    with pytest.raises(ValidationError): AnalyzeRequest.model_validate(data)


def test_rejects_air():
    data = valid_payload(); data["conditions"]["fluid"] = "air"
    with pytest.raises(ValidationError): AnalyzeRequest.model_validate(data)


def test_rejects_temperature_outside_water_range():
    data = valid_payload(); data["conditions"]["temperature_c"] = 95
    with pytest.raises(ValidationError): AnalyzeRequest.model_validate(data)


def test_requires_one_inlet_mode():
    data = valid_payload()
    data["conditions"]["inlet_type"] = "velocity"
    data["conditions"]["inlet_velocity_m_s"] = None
    with pytest.raises(ValidationError): AnalyzeRequest.model_validate(data)
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_params.py -v`
Expected: FAIL，`ModuleNotFoundError: No module named 'app'` 或 `app.params`。

- [ ] **Step 3: 实现模型与项目配置**

`pyproject.toml` 至少包含：`fastapi`、`uvicorn[standard]`、`pydantic>=2.6`、`python-multipart`、`pyyaml`、`numpy`、`matplotlib`、`meshio`、`gmsh`、`httpx`、`pymupdf`、`pytest`；`[tool.pytest.ini_options] pythonpath = ["."]`、`testpaths = ["tests"]`、`markers = ["openfoam: needs OpenFOAM in PATH"]`。

`app/params.py` 定义 `ValveParams`（`type: Literal["gate"]`、`dn: int ge=50 le=600`、`pn: int|None ge=10 le=100`、`standard_system: Literal["GB/T","ASME"]="GB/T"`、`face_to_face_mm>0`、`seat_bore_mm/gate_thickness_mm: float|None>0`、`opening_pct: float gt=0 le=100`、材料/连接/操作方式字符串）、`Conditions`（`fluid: Literal["water"]="water"`、`temperature_c: float ge=20 le=80`、`inlet_type: Literal["velocity","mass_flow"]`、两个入口值可空但 `model_validator` 要求与 `inlet_type` 对应的那个非空、`outlet_pressure_kpa_abs>0`、`allowable_dp_kpa>0`、`max_velocity_m_s>0`、`min_pressure_margin_kpa>=0`、`upstream_length_d` 默认 5、`downstream_length_d` 默认 10、`mesh_level: Literal["coarse","medium","fine"]="coarse"`）、`BomLine`、`Dimension`、`DrawingData`、`ProcessOptions`、`AnalyzeRequest`，以及 `Report` 子模型。

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_params.py -v`
Expected: 6 passed。

- [ ] **Step 5: 提交**

```bash
git add pyproject.toml app/__init__.py app/params.py tests/test_params.py
git commit -m "feat(valvemind): add analysis request models and project skeleton"
```

---

### Task 2: 参数/图纸完整性检查

**Files:**
- Create: `app/checks.py`
- Test: `tests/test_checks.py`

**Interfaces:**
- Consumes: `DrawingData`, `BomLine`, `Dimension`（Task 1）。
- Produces: `run_checks(drawing: DrawingData) -> list[CheckItem]`；`CheckItem(level, title, detail, source)`。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_checks.py
from app.checks import run_checks
from app.params import DrawingData


def drawing(**overrides):
    base = {
        "drawing_no": "GV-2026-0182", "title": "闸阀装配图",
        "valve": {"type": "gate", "dn": 150, "pn": 16, "face_to_face_mm": 280,
                  "opening_pct": 100, "body_material": "WCB"},
        "bom": [{"item": 1, "part_no": "GV-001", "description": "阀体", "material": "WCB", "qty": 1}],
        "dimensions": [{"name": "L", "nominal_mm": 280}],
        "notes": ["装配后按 GB/T 13927 进行壳体压力试验。"],
    }
    base.update(overrides)
    return DrawingData.model_validate(base)


def test_missing_process_fields_are_warned():
    items = run_checks(drawing())
    titles = " ".join(i.title for i in items)
    assert "热处理" in titles and "无损检测" in titles


def test_missing_drawing_no_is_warned():
    items = run_checks(drawing(drawing_no=None))
    assert any(i.level == "warn" and "图号" in i.title for i in items)


def test_duplicate_part_no_is_error():
    d = drawing()
    d.bom.append(d.bom[0].model_copy(update={"item": 2}))
    items = run_checks(d)
    assert any(i.level == "error" and "零件号" in i.title for i in items)


def test_empty_bom_is_warned():
    items = run_checks(drawing(bom=[]))
    assert any(i.level == "warn" and "BOM" in i.title for i in items)


def test_missing_cfd_dimensions_are_info():
    items = run_checks(drawing())
    assert any(i.level == "info" and "阀座" in i.title for i in items)
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_checks.py -v`
Expected: FAIL，`ModuleNotFoundError: app.checks`。

- [ ] **Step 3: 实现 `run_checks`**

规则按 spec §8：必填字段、BOM 空/重号、尺寸非正、`heat_treatment`/`ndt_requirement`/`test_pressure_mpa`/`surface_roughness` 缺失 → warn；`seat_bore_mm`/`gate_thickness_mm` 缺失 → info；每条都带 `source`（如 `bom[0]`、`drawing.notes[0]`、`valve.seat_bore_mm`）。

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_checks.py -v`
Expected: 4 passed。

- [ ] **Step 5: 提交**

```bash
git add app/checks.py tests/test_checks.py
git commit -m "feat(valvemind): add drawing completeness checks"
```

---

### Task 3: 工艺归一化、规则引擎与闸阀规则

**Files:**
- Create: `app/process/__init__.py`
- Create: `app/process/normalize.py`
- Create: `app/process/engine.py`
- Create: `app/process/rules.gate.yaml`
- Test: `tests/test_process_normalize.py`
- Test: `tests/test_process_engine.py`

**Interfaces:**
- Consumes: `DrawingData`, `ProcessOptions`（Task 1）。
- Produces: `normalize_material(raw: str | None) -> str | None`；`normalize_standard(raw: str | None) -> str | None`；`analyze_process(drawing: DrawingData, options: ProcessOptions, rules_path: Path = Path("app/process/rules.gate.yaml")) -> ProcessResult`。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_process_normalize.py
from app.process.normalize import normalize_material, normalize_standard


def test_material_aliases():
    assert normalize_material("ASTM A216 WCB") == "WCB"
    assert normalize_material("A182 F91") == "F91"
    assert normalize_material("A276 410") == "410/13Cr"
    assert normalize_material("13Cr") == "410/13Cr"


def test_standard_aliases():
    assert normalize_standard("API 598") == "GB/T 13927"
    assert normalize_standard("GB/T 13927") == "GB/T 13927"
    assert normalize_standard("unknown") == "unknown"
```

```python
# tests/test_process_engine.py
from pathlib import Path
from app.params import DrawingData, ProcessOptions
from app.process.engine import analyze_process

RULES = Path("app/process/rules.gate.yaml")


def sample():
    return DrawingData.model_validate({
        "valve": {"type": "gate", "dn": 150, "pn": 16, "face_to_face_mm": 280,
                  "opening_pct": 100, "body_material": "WCB", "trim_material": "13Cr"},
        "bom": [
            {"item": 1, "part_no": "1", "description": "BODY", "material": "ASTM A216 WCB", "qty": 1},
            {"item": 2, "part_no": "2", "description": "GATE", "material": "13Cr", "qty": 1},
        ],
        "notes": ["装配后按 GB/T 13927 进行壳体压力试验。"],
    })


def test_wcb_body_gets_casting_route_with_sources():
    result = analyze_process(sample(), ProcessOptions(), RULES)
    body = next(s for s in result.route if "阀体" in s.stage)
    assert any("铸造" in op for op in body.operation)
    assert body.source


def test_assembly_includes_pressure_test():
    result = analyze_process(sample(), ProcessOptions(), RULES)
    text = " ".join(op for s in result.route for op in s.operation)
    assert "13927" in text


def test_unknown_material_is_info_not_invented():
    data = sample()
    data.bom[0].material = "UNOBTAINIUM"
    result = analyze_process(data, ProcessOptions(), RULES)
    assert any("未匹配" in x or "未识别" in x for x in result.missing_info)


def test_rules_are_marked_draft_for_human_review():
    result = analyze_process(sample(), ProcessOptions(), RULES)
    assert result.review_status == "draft"
    assert result.reviewed_by is None
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_process_normalize.py tests/test_process_engine.py -v`
Expected: FAIL，模块不存在。

- [ ] **Step 3: 实现归一化、引擎与规则**

`normalize.py` 用别名表做大小写/空格归一；未知返回原字符串。`rules.gate.yaml` 按 spec §9 写闸阀阶段（body/bonnet、gate、stem、seat、assembly），顶部 `review_status: draft`、`reviewed_by: null`。`engine.py` 读 YAML、按 BOM 的 `description`/归一化材料匹配、输出 `ProcessStep` 并附 `source`；未命中写 `missing_info`，不编造；从 notes 里识别 `GB/T 13927`/`API 598` 并加到装配步骤。

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_process_normalize.py tests/test_process_engine.py -v`
Expected: 6 passed。

- [ ] **Step 5: 提交**

```bash
git add app/process tests/test_process_normalize.py tests/test_process_engine.py
git commit -m "feat(valvemind): add normalized process rule engine"
```

---

### Task 4: 标准尺寸表与 2D 几何

**Files:**
- Create: `data/standards/gate_valve_dimensions.csv`
- Create: `app/cfd/__init__.py`
- Create: `app/cfd/geometry.py`
- Test: `tests/test_geometry.py`

**Interfaces:**
- Consumes: `ValveParams`, `Conditions`（Task 1）。
- Produces: `StandardDims(dn, pn, face_to_face_mm, seat_bore_mm, gate_thickness_mm)`；`load_dimensions(path: Path) -> dict[tuple[int, int], StandardDims]`；`GeometrySpec(polygon: list[tuple[float, float]], boundaries: dict[str, list[tuple[int, int]]], params: dict[str, float], assumptions: list[str])`；`build_geometry(valve: ValveParams, conditions: Conditions, table_path: Path = Path("data/standards/gate_valve_dimensions.csv")) -> GeometrySpec`。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_geometry.py
from pathlib import Path
import pytest
from app.params import ValveParams, Conditions
from app.cfd.geometry import build_geometry

TABLE = Path("data/standards/gate_valve_dimensions.csv")


def valve(**overrides):
    base = {"type": "gate", "dn": 150, "pn": 16, "face_to_face_mm": 280,
            "opening_pct": 50, "body_material": "WCB"}
    base.update(overrides)
    return ValveParams.model_validate(base)


def conditions():
    return Conditions.model_validate({
        "fluid": "water", "temperature_c": 20, "inlet_type": "velocity",
        "inlet_velocity_m_s": 2.0, "outlet_pressure_kpa_abs": 101.325,
        "allowable_dp_kpa": 10, "max_velocity_m_s": 5,
        "min_pressure_margin_kpa": 20,
    })


def test_polygon_is_closed_and_has_named_boundaries():
    geom = build_geometry(valve(), conditions(), TABLE)
    assert geom.polygon[0] == geom.polygon[-1]
    assert set(geom.boundaries) >= {"inlet", "outlet", "wall", "gate"}


def test_missing_geometry_uses_defaults_with_assumptions():
    geom = build_geometry(valve(seat_bore_mm=None, gate_thickness_mm=None), conditions(), TABLE)
    assert "seat_bore_mm" in " ".join(geom.assumptions)
    assert geom.params["seat_bore_mm"] > 0


def test_opening_changes_gate_gap():
    half = build_geometry(valve(opening_pct=50), conditions(), TABLE)
    full = build_geometry(valve(opening_pct=100), conditions(), TABLE)
    assert half.params["gap_mm"] < full.params["gap_mm"]


def test_unknown_dn_raises():
    with pytest.raises(KeyError):
        build_geometry(valve(dn=999), conditions(), TABLE)
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_geometry.py -v`
Expected: FAIL，模块/表不存在。

- [ ] **Step 3: 实现标准表与几何**

`gate_valve_dimensions.csv` 列：`dn,pn,face_to_face_mm,seat_bore_mm,gate_thickness_mm`；先放 DN50/80/100/150/200/250/300 × PN10/16/25 的 demo 值，并在文件头或 spec 里注明“demo 值，非标准表”。`geometry.py` 读表；`seat_bore_mm`/`gate_thickness_mm` 为空时用 `0.9*dn`/`0.08*dn` 并写 assumptions；构造上游 5D、下游 10D、阀腔高度 1.2D 的 2D 中截面多边形，闸板缺口由 `gap_mm = opening_pct/100 * seat_bore_mm` 决定；边界用顶点索引对标注 `inlet`/`outlet`/`wall`/`gate`。

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_geometry.py -v`
Expected: 4 passed。

- [ ] **Step 5: 提交**

```bash
git add data/standards/gate_valve_dimensions.csv app/cfd/__init__.py app/cfd/geometry.py tests/test_geometry.py
git commit -m "feat(valvemind): add 2D gate valve geometry template"
```

---

### Task 5: gmsh 2D 网格

**Files:**
- Create: `app/cfd/mesh.py`
- Test: `tests/test_mesh.py`

**Interfaces:**
- Consumes: `GeometrySpec`（Task 4）。
- Produces: `MeshInfo(level, cells, check_mesh, groups)`；`generate_mesh(geom: GeometrySpec, level: str, out_dir: Path) -> MeshInfo`；写出 `out_dir/mesh.msh`。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_mesh.py
from pathlib import Path
import pytest
from app.params import ValveParams, Conditions
from app.cfd.geometry import build_geometry
from app.cfd.mesh import generate_mesh

gmsh = pytest.importorskip("gmsh")


def geom():
    valve = ValveParams.model_validate({"type": "gate", "dn": 150, "pn": 16,
        "face_to_face_mm": 280, "opening_pct": 100, "body_material": "WCB"})
    cond = Conditions.model_validate({"fluid": "water", "temperature_c": 20,
        "inlet_type": "velocity", "inlet_velocity_m_s": 2.0,
        "outlet_pressure_kpa_abs": 101.325, "allowable_dp_kpa": 10,
        "max_velocity_m_s": 5, "min_pressure_margin_kpa": 20})
    return build_geometry(valve, cond, Path("data/standards/gate_valve_dimensions.csv"))


def test_generate_mesh_writes_2d_mesh(tmp_path):
    info = generate_mesh(geom(), "coarse", tmp_path)
    assert (tmp_path / "mesh.msh").exists()
    assert info.cells > 100
    assert set(info.groups) >= {"inlet", "outlet", "wall", "gate"}
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_mesh.py -v`
Expected: FAIL，`app.cfd.mesh` 不存在（若 gmsh 未装则 SKIP；先 `pip install gmsh`）。

- [ ] **Step 3: 实现 `generate_mesh`**

用 gmsh Python API：`gmsh.initialize()`、按 `GeometrySpec.boundaries` 建点/线/curve loop/plane surface、为每组建 physical group、在闸板/阀座附近加 `MeshSize` 字段、`generate(2)`、`write("mesh.msh")`；返回单元数与组名。`check_mesh` 先返回 `"pending"`，Task 7 的集成测试再补 `checkMesh`。

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_mesh.py -v`
Expected: 1 passed。

- [ ] **Step 5: 提交**

```bash
git add app/cfd/mesh.py tests/test_mesh.py
git commit -m "feat(valvemind): generate 2D gmsh mesh from geometry template"
```

---

### Task 6: OpenFOAM case、求解器与容器

**Files:**
- Create: `docker/Dockerfile`
- Create: `docker/openfoam_env.sh`
- Create: `docker-compose.yml`
- Create: `app/cfd/case.py`
- Create: `app/cfd/solver.py`
- Test: `tests/test_case.py`
- Test: `tests/test_solver.py`

**Interfaces:**
- Consumes: `GeometrySpec`、`MeshInfo`、`Conditions`（Tasks 4–5）。
- Produces: `CasePaths(case_dir, log_path)`；`write_case(geom, mesh: MeshInfo | None, conditions, out_dir: Path) -> CasePaths`；`SolverInfo(iterations, converged, log_path)`；`run_solver(case_dir: Path, timeout_s: int = 900) -> SolverInfo`。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_case.py
from pathlib import Path
from app.params import ValveParams, Conditions
from app.cfd.geometry import build_geometry
from app.cfd.case import write_case


def test_case_has_expected_boundary_conditions(tmp_path):
    valve = ValveParams.model_validate({"type": "gate", "dn": 150, "pn": 16,
        "face_to_face_mm": 280, "opening_pct": 100, "body_material": "WCB"})
    cond = Conditions.model_validate({"fluid": "water", "temperature_c": 20,
        "inlet_type": "velocity", "inlet_velocity_m_s": 2.0,
        "outlet_pressure_kpa_abs": 101.325, "allowable_dp_kpa": 10,
        "max_velocity_m_s": 5, "min_pressure_margin_kpa": 20})
    geom = build_geometry(valve, cond, Path("data/standards/gate_valve_dimensions.csv"))
    paths = write_case(geom, None, cond, tmp_path)
    u = (tmp_path / "0" / "U").read_text()
    assert "inlet" in u and "outlet" in u and "noSlip" in u
    assert (tmp_path / "system" / "controlDict").exists()
```

```python
# tests/test_solver.py
from app.cfd.solver import parse_solver_log


def test_parse_converged_log(tmp_path):
    log = tmp_path / "log"
    log.write_text("Time = 1\nTime = 2\nSIMPLE solution converged in 2 iterations\n", encoding="utf-8")
    info = parse_solver_log(log)
    assert info.converged is True
    assert info.iterations >= 2


def test_parse_max_iterations(tmp_path):
    log = tmp_path / "log"
    log.write_text("\n".join(f"Time = {i}" for i in range(1, 11)), encoding="utf-8")
    info = parse_solver_log(log)
    assert info.converged is False
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_case.py tests/test_solver.py -v`
Expected: FAIL，模块不存在。

- [ ] **Step 3: 实现 case/solver 与容器**

`docker/Dockerfile` 以固定 OpenFOAM 镜像（示例 `opencfd/openfoam-default:2312`，实现时 pin digest）为基，装 Python、pip 依赖、gmsh；`docker/openfoam_env.sh` source `/opt/openfoam*/etc/bashrc` 后 exec 命令。`docker-compose.yml` 暴露 8000，挂载 `outputs/jobs` 和 `data`。

`case.py` 写 `0/U`（inlet 固定速度或 `flowRateInletVelocity`、outlet `zeroGradient` 或固定压力、wall `noSlip`、frontAndBack `empty`）、`0/p`（inlet `zeroGradient`、outlet 固定压力、wall `zeroGradient`）、`0/k`/`0/omega`/`0/nut`、`constant/physicalProperties`（水，按温度取 nu/rho）、`system/controlDict`（`application simpleFoam`、`endTime 1000`、`writeInterval 100`、monitor 函数）、`fvSchemes`、`fvSolution`；用 `gmshToFoam` 转网格并把 physical group 映射成 patch。

`solver.py` 的 `run_solver` 用 `subprocess.run` 调 `bash -lc 'source /opt/openfoam*/etc/bashrc && simpleFoam -case <case>'`，超时 kill；`parse_solver_log` 解析 `Time =` 与 `SIMPLE solution converged`；无收敛标记时 `converged=False`。

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_case.py tests/test_solver.py -v`
Expected: 3 passed（case 测试不需要 OpenFOAM；solver 只测日志解析）。

- [ ] **Step 5: 在容器里跑通 tutorial**

Run: `docker compose build && docker compose run --rm valvemind bash -lc 'source /opt/openfoam*/etc/bashrc && cp -r $FOAM_TUTORIALS/incompressible/simpleFoam/pitzDaily /tmp/pitzDaily && cd /tmp/pitzDaily && simpleFoam > log 2>&1 && tail -n 3 log'`
Expected: 日志出现 `SIMPLE solution converged` 或正常时间步。

- [ ] **Step 6: 提交**

```bash
git add docker docker-compose.yml app/cfd/case.py app/cfd/solver.py tests/test_case.py tests/test_solver.py
git commit -m "feat(valvemind): add OpenFOAM case writing and solver runner"
```

---

### Task 7: 后处理、结果卡与 2D 结论

**Files:**
- Create: `app/cfd/post.py`
- Create: `app/cfd/result_card.py`
- Test: `tests/test_post.py`
- Test: `tests/test_result_card.py`

**Interfaces:**
- Consumes: `CasePaths`、`SolverInfo`、`GeometrySpec`、`Conditions`（Tasks 4–6）。
- Produces: `postprocess(case_dir: Path, geom: GeometrySpec, conditions: Conditions, solver: SolverInfo, out_dir: Path) -> CfdResults`；`build_result_card(...) -> dict`；`CfdResults`/`CfdVerdict`（Task 1）。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_post.py
import pytest
from app.cfd.post import kv_from_flow, cavitation_index


def test_kv_formula_units():
    # 10 m3/h, 0.1 bar, relative density 1.0 -> 31.62
    assert kv_from_flow(q_m3h=10.0, dp_bar=0.1, rho_rel=1.0) == pytest.approx(31.622, rel=1e-3)


def test_cavitation_index_positive_when_above_vapor_pressure():
    sigma = cavitation_index(p_min_kpa=50.0, p_vapor_kpa=2.3, rho=998.0, v_ref=2.0)
    assert sigma > 1.0
```

```python
# tests/test_result_card.py
from app.cfd.result_card import build_result_card


def test_non_converged_verdict_is_inconclusive():
    card = build_result_card(
        inputs={"dn": 150}, geometry={"params": {}}, mesh={"cells": 1000},
        solver={"converged": False, "iterations": 1000},
        results={"dp_kpa": 1.0, "kv_100pct": 2.0, "kv_user_opening": 2.0,
                 "max_velocity_m_s": 1.0, "min_pressure_kpa_abs": 50.0,
                 "cavitation_index": 5.0},
        conditions={"allowable_dp_kpa": 10, "max_velocity_m_s": 5,
                    "min_pressure_margin_kpa": 20, "outlet_pressure_kpa_abs": 101.325},
    )
    assert card["verdict"]["hydraulic_feasible"] is None
    assert card["labels"]["dimension"] == "2D"


def test_card_marks_2d_equivalent_kv():
    card = build_result_card(
        inputs={"dn": 150}, geometry={"params": {}}, mesh={"cells": 1000},
        solver={"converged": True, "iterations": 10},
        results={"dp_kpa": 1.0, "kv_100pct": 2.0, "kv_user_opening": 1.0,
                 "max_velocity_m_s": 1.0, "min_pressure_kpa_abs": 50.0,
                 "cavitation_index": 5.0},
        conditions={"allowable_dp_kpa": 10, "max_velocity_m_s": 5,
                    "min_pressure_margin_kpa": 20, "outlet_pressure_kpa_abs": 101.325},
    )
    assert "2D" in card["labels"]["kv"]
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_post.py tests/test_result_card.py -v`
Expected: FAIL，模块不存在。

- [ ] **Step 3: 实现后处理与结果卡**

`post.py` 用 `postProcess -func 'patchAverage(p,inlet)'`、`patchAverage(p,outlet)`、`flowRatePatch(name=outlet)`、`fieldMinMax` 取数；ΔP 用进出口监测面；`kv_from_flow` 按 `Kv = Q[m³/h] / sqrt(ΔP[bar]/ρ_rel)`；`cavitation_index = (p_min - p_vapor)/(0.5*rho*v_ref^2)`；用 `foamToVTK` + meshio + matplotlib 画速度幅值/压力云图和残差图，写 PNG。2D 的 Q 标注“每米深度等效”，Kv 标注“2D 等效”。

`result_card.py` 输出 spec §7 的字段：`inputs`、`geometry`、`mesh`、`solver`、`results`、`verdict`、`images`、`assumptions`、`labels`（`dimension: "2D"`、`kv: "2D 等效"`）；未收敛 → `hydraulic_feasible=None`。

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_post.py tests/test_result_card.py -v`
Expected: 4 passed。

- [ ] **Step 5: 提交**

```bash
git add app/cfd/post.py app/cfd/result_card.py tests/test_post.py tests/test_result_card.py
git commit -m "feat(valvemind): add CFD post-processing and result card"
```

---

### Task 8: LLM 解读、grounding 与模板回退

**Files:**
- Create: `app/llm/__init__.py`
- Create: `app/llm/narrate.py`
- Create: `app/llm/client.py`
- Test: `tests/test_narrate.py`

**Interfaces:**
- Consumes: `CfdResult`/结果卡 dict、`ProcessResult`、`list[CheckItem]`（Tasks 1–7）。
- Produces: `Narration(text, mode, grounding_ok)`；`narrate(result_card: dict, process: ProcessResult, checks: list[CheckItem], client=None) -> Narration`；`client` 需实现 `chat(messages: list[dict]) -> str`；`OpenAICompatibleClient(base_url, api_key, model, http_client=None)`；`build_client_from_env() -> OpenAICompatibleClient | None`。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_narrate.py
from app.llm.narrate import narrate, template_narration
from app.params import ProcessResult, CheckItem


CARD = {
    "results": {"dp_kpa": 3.2, "kv_100pct": 120.5, "max_velocity_m_s": 3.1,
                "min_pressure_kpa_abs": 45.0, "cavitation_index": 2.1},
    "verdict": {"hydraulic_feasible": True, "reasons": ["ΔP 3.2 ≤ 10.0 kPa"]},
    "labels": {"dimension": "2D", "kv": "2D 等效"},
    "solver": {"converged": True},
}


class FakeClient:
    def __init__(self, text): self.text = text
    def chat(self, messages): return self.text


def test_template_contains_key_numbers():
    text = template_narration(CARD, ProcessResult(route=[], missing_info=[], risks=[], assumptions=[], review_status="draft", reviewed_by=None), [])
    assert "3.2" in text and "45.0" in text


def test_hallucinated_number_falls_back_to_template():
    n = narrate(CARD, ProcessResult(route=[], missing_info=[], risks=[], assumptions=[], review_status="draft", reviewed_by=None), [], FakeClient("ΔP 是 9.9 kPa，完全没问题。"))
    assert n.mode == "template"
    assert n.grounding_ok is False


def test_client_using_card_numbers_is_kept():
    n = narrate(CARD, ProcessResult(route=[], missing_info=[], risks=[], assumptions=[], review_status="draft", reviewed_by=None), [], FakeClient("ΔP 3.2 kPa，最低压力 45.0 kPa，结论可行。"))
    assert n.mode == "llm"
    assert n.grounding_ok is True


class RecordingClient:
    def __init__(self): self.messages = []
    def chat(self, messages): self.messages = messages; return "ΔP 3.2 kPa。"


def test_prompt_does_not_include_pdf_or_image_paths():
    client = RecordingClient()
    narrate(CARD, ProcessResult(route=[], missing_info=[], risks=[], assumptions=[], review_status="draft", reviewed_by=None), [], client)
    assert "sample.pdf" not in str(client.messages)
    assert "image_url" not in str(client.messages)


def test_client_is_none_without_env(monkeypatch):
    from app.llm.client import build_client_from_env
    monkeypatch.delenv("VALVEMIND_LLM_API_KEY", raising=False)
    assert build_client_from_env() is None
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_narrate.py -v`
Expected: FAIL，模块不存在。

- [ ] **Step 3: 实现 `narrate`**

`template_narration` 用结果卡拼“结论/依据/风险/下一步”，并固定加“2D 趋势、未做实验验证”。`narrate` 构造只含结果卡 + 工艺摘要 + 检查摘要的 messages（不传 PDF/图像）；调用 `client.chat`；用正则抽数字，逐个在结果卡数字集合里找（允许 3.2/3.20 等格式化）；缺失则 `mode="template"`、`grounding_ok=False`。无 client 直接模板。`client.py` 的 `OpenAICompatibleClient` 用 `httpx` POST `{base_url}/chat/completions`，只发 messages；`build_client_from_env` 读 `VALVEMIND_LLM_BASE_URL`/`VALVEMIND_LLM_API_KEY`/`VALVEMIND_LLM_MODEL`，缺 key 返回 None。

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_narrate.py -v`
Expected: 3 passed。

- [ ] **Step 5: 提交**

```bash
git add app/llm tests/test_narrate.py
git commit -m "feat(valvemind): add grounded LLM narration with template fallback"
```

---

### Task 9: 任务存储与 pipeline 编排

**Files:**
- Create: `app/jobs.py`
- Create: `app/pipeline.py`
- Test: `tests/test_jobs.py`
- Test: `tests/test_pipeline.py`

**Interfaces:**
- Consumes: 前述所有模块。
- Produces: `JobStore(db_path)`: `create(request_json, file_path) -> str`、`get(job_id) -> Job | None`、`update(job_id, **fields)`、`list() -> list[Job]`；`JobManager(store, pipeline_fn)`：`submit(request, file_path) -> job_id`、`run_once(job_id)`；`run_pipeline(job_id: str, request: AnalyzeRequest, pdf_path: Path | None, out_dir: Path, progress: Callable[[str, int], None], fake: bool = False) -> Report`。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_jobs.py
from app.jobs import JobStore


def test_job_lifecycle(tmp_path):
    store = JobStore(tmp_path / "jobs.db")
    job_id = store.create("{}", None)
    assert store.get(job_id).status == "queued"
    store.update(job_id, status="running", stage="mesh", progress=40)
    job = store.get(job_id)
    assert job.stage == "mesh" and job.progress == 40
```

```python
# tests/test_pipeline.py
import pytest
from pathlib import Path
from app.pipeline import run_pipeline
from app.params import AnalyzeRequest


def test_pipeline_fake_mode_returns_all_sections(tmp_path):
    req = AnalyzeRequest.model_validate(valid_payload())  # 从 tests/test_params.py 导入或复制
    report = run_pipeline("job1", req, None, tmp_path, lambda stage, pct: None, fake=True)
    assert report.checks and report.process.route and report.cfd.results
    assert report.cfd.labels["dimension"] == "2D"
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_jobs.py tests/test_pipeline.py -v`
Expected: FAIL，模块不存在。

- [ ] **Step 3: 实现 SQLite 存储与 pipeline**

`jobs.py` 建 `jobs(id, status, stage, progress, request_json, file_path, result_path, log_path, error, created_at, updated_at)`；`JobManager` 用 `ThreadPoolExecutor(max_workers=1)`，逐阶段更新进度。`pipeline.py` 的 `fake=True` 返回内置的确定性报告（供 UI/API 测试，不跑 OpenFOAM）；真模式按 `checks → process → geometry → mesh → write_case → solve → post → result_card → narrate(client=build_client_from_env()) → report` 执行，每阶段写 `outputs/jobs/<id>/job.log`，异常写 `status=failed` 与 traceback。

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_jobs.py tests/test_pipeline.py -v`
Expected: 2 passed。

- [ ] **Step 5: 提交**

```bash
git add app/jobs.py app/pipeline.py tests/test_jobs.py tests/test_pipeline.py
git commit -m "feat(valvemind): add SQLite job store and analysis pipeline"
```

---

### Task 10: FastAPI 接口

**Files:**
- Create: `app/server.py`
- Modify: `.claude/launch.json`（新增 `valvemind-api`）
- Test: `tests/test_api.py`

**Interfaces:**
- Consumes: `JobManager`、`run_pipeline`、`AnalyzeRequest`。
- Produces: `app`（FastAPI）；`POST /api/analyze`、`GET /api/jobs/{id}`、`GET /api/jobs/{id}/log`、`GET /api/jobs/{id}/result`、`GET /api/health`；静态 `/` 与 `/results`。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_api.py
from fastapi.testclient import TestClient
from app.server import app


def test_health():
    r = TestClient(app).get("/api/health")
    assert r.status_code == 200
    assert "openfoam" in r.json()


def test_rejects_non_pdf():
    r = TestClient(app).post("/api/analyze", files={"file": ("a.txt", b"x", "text/plain")}, data={"params": "{}"})
    assert r.status_code == 400


def test_rejects_bad_params():
    r = TestClient(app).post("/api/analyze", files={"file": ("a.pdf", b"%PDF-1.4", "application/pdf")}, data={"params": "{}"})
    assert r.status_code == 422
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_api.py -v`
Expected: FAIL，`app.server` 不存在。

- [ ] **Step 3: 实现接口**

`POST /api/analyze` 接收 multipart `file` 与 `params`（JSON 字符串），校验 PDF 扩展名/大小（10 MB），把文件存到 `outputs/jobs/<id>/input.pdf`，`AnalyzeRequest.model_validate_json`，创建任务；`GET /api/jobs/{id}` 返回状态；`/log` 返回尾部；`/result` 返回 `report.json`；`/api/health` 返回 `{"openfoam": bool, "gmsh": bool, "fake_pipeline": bool}`（`VALVEMIND_FAKE_PIPELINE=1` 时用 fake pipeline，便于 UI 开发）。静态挂载 `app/web` 到 `/`，`outputs/jobs` 到 `/results`。

`.claude/launch.json` 增加 `valvemind-api`：`python -m uvicorn app.server:app --port 8000`。

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_api.py -v`
Expected: 3 passed。

- [ ] **Step 5: 提交**

```bash
git add app/server.py .claude/launch.json tests/test_api.py
git commit -m "feat(valvemind): add FastAPI analysis endpoints"
```

---

### Task 11: 分析页前端

**Files:**
- Create: `app/web/analysis.html`
- Create: `app/web/analysis.js`
- Create: `app/web/analysis.css`
- Modify: `app/web/index.html`（顶部加“分析”链接）

**Interfaces:**
- Consumes: Task 10 的 API；`VALVEMIND_FAKE_PIPELINE=1` 的 fake 报告。
- Produces: 一个可上传 PDF、填参数、轮询进度、展示三块报告的页面。

- [ ] **Step 1: 写页面骨架**

`analysis.html` 复用现有 `styles.css` 的变量与组件风格；表单字段：阀型（gate）、DN、PN、端面距、开度、阀座孔径、闸板厚度、阀体材料、密封面材料、连接形式；工况：介质（water 固定）、温度、入口方式、入口流速/质量流量、出口绝对压力、允许压降、最大流速、最小压力裕量、网格等级；按钮“开始分析”。报告区三个 tab：检查 / 工艺 / CFD，外加 JSON 和“AI 解读”块。

- [ ] **Step 2: 接 API 与轮询**

`analysis.js`：`POST /api/analyze`（FormData + params JSON）；每 1 秒 `GET /api/jobs/{id}`，更新阶段和进度；`GET /api/jobs/{id}/log` 显示日志尾部；完成后 `GET /api/jobs/{id}/result` 渲染：
- 检查列表按 error/warn/info 着色；
- 工艺路线表格 + “人工审核：待复核/已复核”；
- CFD 四个指标 + 云图 `<img src="/results/...">` + 残差图 + assumptions；
- AI 解读文本 + `mode` 标签。

- [ ] **Step 3: 用 fake 模式手动验证**

Run: `VALVEMIND_FAKE_PIPELINE=1 python -m uvicorn app.server:app --port 8000`
打开 `http://127.0.0.1:8000/analysis.html`，上传任意 PDF（fake 模式不解析内容；Task 12 提供合成样例），点“开始分析”。
Expected: 进度走完；三块报告都有内容；CFD 指标和“2D 等效”标签可见；控制台无错误。

- [ ] **Step 4: 提交**

```bash
git add app/web/analysis.html app/web/analysis.js app/web/analysis.css app/web/index.html
git commit -m "feat(valvemind): add analysis page with progress and report tabs"
```

---

### Task 12: 合成样例、端到端与演示文档

**Files:**
- Create: `scripts/export_sample_pdf.py`
- Create: `app/demo/sample.pdf`
- Create: `app/demo/sample_params.json`
- Create: `scripts/run_demo_job.py`
- Create: `tests/test_demo_sample.py`
- Create: `docs/interview-notes-cfd.md`
- Create: `docs/logs/2026-12-10-valvemind-cfd-acceptance.md`
- Modify: `.gitignore`
- Create: `README.md`

**Interfaces:**
- Consumes: 全链路。
- Produces: 一个可外发的合成样例 + 端到端验收脚本。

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

`scripts/export_sample_pdf.py` 用 `cairosvg`（可选依赖）把 `app/web/sample-drawing.svg` 转 PDF；失败时用 Pillow 把 PNG 转 PDF 作为兜底。`app/demo/sample_params.json` 复用 `app/web/app.js` 的 SAMPLE 数据（DN150/PN16/WCB/13Cr/RF/handwheel，BOM 9 行，notes 4 条），工况默认水 20°C、入口 2 m/s、出口 101.325 kPa(abs)、允许压降 10 kPa、最大流速 5 m/s、最小压力裕量 20 kPa、开度 100%、coarse。

Run: `python -m scripts.export_sample_pdf`
Expected: `app/demo/sample.pdf` 存在且 > 10 KB。

- [ ] **Step 3: 端到端跑真 CFD**

`scripts/run_demo_job.py` 读 `sample_params.json`，直接调用 `run_pipeline`（或走 API），把产物写 `outputs/jobs/demo/`。

Run（在容器内）：
`docker compose run --rm valvemind python -m scripts.run_demo_job`
Expected: `outputs/jobs/demo/report.json` 有三块；`cfd.solver.converged=true`；`cfd.images.velocity/pressure/residuals` 存在；总耗时 < 5 分钟。

- [ ] **Step 4: 写演示与验收文档**

`docs/interview-notes-cfd.md`：30 秒版本、3 分钟脚本（合成样例 → 检查 → 工艺 → 填工况 → CFD 进度 → 结果 → 边界）、Q&A（为什么 2D、为什么模板几何、为什么不用厂商 PDF、Kv 为什么是 2D 等效、未验证怎么说）。
`docs/logs/2026-12-10-valvemind-cfd-acceptance.md`：记录样例 SHA、OpenFOAM 版本/镜像 digest、网格单元数、残差、ΔP/Kv、耗时、已知限制。
`README.md`：安装、Docker 启动、fake 模式、真 CFD 模式、外发演示合规。
`.gitignore` 追加 `outputs/jobs/`、`app/demo/*.pdf.tmp`、`data/external/`。

- [ ] **Step 5: 运行测试与验收**

Run: `python -m pytest tests -v`
Expected: 单元测试全过；OpenFOAM 集成测试按 marker 跳过或在容器内通过。

- [ ] **Step 6: 提交**

```bash
git add scripts/export_sample_pdf.py app/demo scripts/run_demo_job.py tests/test_demo_sample.py docs/interview-notes-cfd.md docs/logs/2026-12-10-valvemind-cfd-acceptance.md README.md .gitignore
git commit -m "feat(valvemind): add synthetic demo sample and acceptance docs"
```

---

## Self-Review

**Spec coverage:**
- 输入/输出契约 → Task 1/9/10。
- 图纸检查 → Task 2。
- 工艺归一化/规则/人工审核 → Task 3。
- 2D 几何/标准表 → Task 4；网格 → Task 5；OpenFOAM → Task 6。
- ΔP/Kv/云图/未收敛 → Task 7。
- LLM 结果卡/grounding/模板 → Task 8。
- 异步任务/进度/超时/失败 → Task 9/10。
- Web UI → Task 11。
- 合成样例/外发合规/验收 → Task 12。
- 非目标（3D、空化两相、GPU/VLM）→ Global Constraints 与 Task 1 模型限制。

**Type consistency:** `AnalyzeRequest.drawing_data.valve`、`CfdResults.kv_100pct`/`kv_user_opening`、`CfdVerdict.hydraulic_feasible: bool | None`、`ProcessResult.review_status/reviewed_by`、`Narration.mode/grounding_ok` 在各 Task 中保持一致。

**Review Focus tests:** 未收敛 → Task 7；开度 0/越界 → Task 1；缺几何尺寸 → Task 4；LLM 编造数字 → Task 8；外发样例泄露 → Task 12。

**Proportion:** 计划只给签名、测试断言、命令和关键值；不写完整实现体。CFD 字典按固定镜像版本书写，实施时以容器内 tutorial 为准。
