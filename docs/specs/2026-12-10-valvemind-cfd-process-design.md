# ValveMind：图纸校验 + 制造工艺 + 2D CFD 设计

- 日期：2026-12-10
- 状态：草稿（待批准）
- 关联：`docs/specs/2026-12-10-valvemind-design.md`、`docs/plans/2026-12-10-valvemind-lora-demo.md`
- 范围：在现有 ValveMind demo 上增加“图纸问题检查 + 制造工艺分析 + 2D CFD 水力校核”的闭环；不改 tinygpt-go。

## 1. 目标

输入一张阀门 PDF 图纸和一组用户工况，输出一份可解释的分析报告：

1. **图纸问题**：字段缺失、矛盾、越界、BOM/尺寸异常。
2. **制造工艺**：按材料、密封面、连接、标准、技术要求生成工艺路线、关键控制点和缺失项，每条带出处。
3. **2D CFD**：真实调用 OpenFOAM，按用户输入的介质/温度/流量或流速/出口压力/开度计算 ΔP、Cv、速度与压力云图，并给出“水力是否可行”的结论。
4. **Agent 汇总**：三块分开下结论，不把 CFD 的水力可行当成制造可行。

## 2. 非目标

- 不从 PDF 重建 3D 几何，不做 3D CFD。
- 不做空化两相模型（v1 只给最低压力/空化指数）。
- 不做完整 CAPP：不自动生成工时定额、设备排产、成本报价。
- 不支持 DWG/STEP/扫描手写图纸；v1 只接受 PDF（单页 GA 图）。
- 不替代设计/工艺工程师；输出是建议，不是生产放行依据。
- 不做多用户/权限/云端多租户。
- v1 不接 GPU/VLM 自动抽取；LLM 只解读结构化结果，不接收原始 PDF 或厂商图像。
- 外发演示只用合成样例；厂商 PDF 仅内部测试。

## 3. 约束

- PDF 单页；转 PNG 200–300 DPI 仅用于预览/留档。v1 不接 GPU/VLM 自动抽取，参数由用户手工填写或从示例 JSON 载入；自动抽取后续接入。
- CFD 只做闸阀（gate）2D 平面中截面；其他阀型后续扩展。
- 2D 流道是参数化模板，尺寸来自“抽取值 + 标准表 + 用户覆盖”，不是从 PDF 逐像素还原。
- 每次 CFD 都真实求解；允许 30 秒–5 分钟等待；异步任务 + 进度。
- 全部工况由用户输入；表单默认值可改，并写入任务元数据，不允许代码写死。
- OpenFOAM 运行在本地 Docker/WSL Linux 容器；同一镜像可部署到 AutoDL。
- 厂商 PDF 只做内部测试/评测，不上传外部服务、不再分发、不训练；外发演示不录制、不截图、不出现厂商 PDF。
- LLM 解读只接收结构化结果卡（JSON），不接收 PDF/图像；可关闭并回退模板。
- 所有任务产物写 `outputs/jobs/<job_id>/`，gitignored；记录 OpenFOAM 版本、网格、残差、输入 hash。

## 4. 方案选择

### 4.1 CFD 执行

| 方案 | 结论 |
|---|---|
| 预计算案例库/查表 | 否决：用户明确要求真实调用，且工况不可穷举 |
| 在线 2D OpenFOAM | **选定**：真实求解，2D 成本可控，结果可解释 |
| 3D CFD | 否决：无 3D 模型，周期和算力不适合当前 demo |

### 4.2 几何来源

| 方案 | 结论 |
|---|---|
| 参数化 2D 模板 + 图纸尺寸/标准表校准 | **选定**：稳定、可批量、可复现 |
| 从 PDF 剖视图逐像素描流道 | 否决：CV 鲁棒性差，demo 风险高 |
| 从 PDF 重建 3D | 否决：远超当前范围 |

### 4.3 制造工艺

| 方案 | 结论 |
|---|---|
| 规则库 + 知识库 + LLM 解释 | **选定**：确定性、可追溯、可让工艺工程师改规则 |
| LLM 自由生成工艺 | 否决：幻觉不可控，不能作为工程建议 |
| 训练 VLM 直接输出工艺 | 否决：没有工艺标注数据 |

### 4.4 交互

| 方案 | 结论 |
|---|---|
| 现有 Web + FastAPI + 异步任务 | **选定**：保留已有 UI，能显示进度/云图/出处 |
| Gradio | 备选：开发快，但和现有 Web 原型重复 |

### 4.5 可行性判据

| 方案 | 结论 |
|---|---|
| 用户输入工况 + 阈值 | **选定**：不写死；允许压降、最大流速、最小压力裕量都由用户填 |
| 固定演示工况 | 否决：用户明确要求可输入 |
| 只出曲线不下结论 | 否决：用户要“是否可行”的结论 |

## 5. 总体架构

```text
Browser (app/web)
  │  POST /api/analyze (PDF + params)
  ▼
FastAPI (app/server.py)
  │  create job → SQLite → worker
  ▼
Pipeline (app/pipeline.py)
  1. PDF → PNG (PyMuPDF/pdftoppm)
  2. 参数载入（手工填写/示例 JSON；VLM 抽取后续接入，v1 不依赖 GPU）
  3. 图纸规则检查
  4. 工艺规则引擎（YAML）
  5. CFD:
       geometry.py → gmsh → OpenFOAM case → simpleFoam → post.py
  6. 报告组装（结果卡 → LLM 解读 → 数值校验；无 LLM 时回退确定性模板）
  ▼
GET /api/jobs/{id} → 进度/日志
GET /api/jobs/{id}/result → 报告 JSON + 云图/残差图
```

## 6. 输入契约

`POST /api/analyze` multipart：

- `file`：PDF
- `params`：JSON

```json
{
  "valve": {
    "type": "gate",
    "dn": 150,
    "pn": 16,
    "pressure_class": null,
    "face_to_face_mm": 280,
    "seat_bore_mm": null,
    "gate_thickness_mm": null,
    "opening_pct": 100,
    "body_material": "WCB",
    "trim_material": "13Cr",
    "end_connection": "RF",
    "operator": "handwheel"
  },
  "conditions": {
    "fluid": "water",
    "temperature_c": 20,
    "inlet_type": "velocity",
    "inlet_velocity_m_s": 2.0,
    "inlet_mass_flow_kg_s": null,
    "outlet_pressure_kpa": 101.325,
    "allowable_dp_kpa": 10.0,
    "max_velocity_m_s": 5.0,
    "min_pressure_margin_kpa": 20.0,
    "upstream_length_d": 5,
    "downstream_length_d": 10,
    "mesh_level": "coarse"
  },
  "process": {
    "batch_size": 10,
    "heat_treatment": "in-house",
    "ndt_level": "standard",
    "surface_treatment": "painted"
  }
}
```

- 参数由用户填写或从示例 JSON 载入；后续可接 VLM 自动填。空值用标准表/默认值补，并在报告“假设”里列出。
- 合成样例提供 PDF 版本（由现有 `sample-drawing.svg` 导出），用于外发演示/验收。
- v1 只做水；出口压力按绝对压力填写。
- `process` 选项 v1 仅作元数据，不影响路线；工艺参数化留到 v2。
- `opening_pct` 只影响 CFD，不影响图纸抽取。
- 数值字段服务端做范围校验，拒绝非数字/越界。

## 7. 输出契约

```json
{
  "job_id": "20261210-180000-abc123",
  "status": "succeeded",
  "drawing": {"file": "...", "pages": 1, "png_dpi": 300},
  "extraction": {"...": "..."},
  "checks": [
    {"level": "warn", "title": "填料规格未注明", "detail": "...", "source": "bom[4]"}
  ],
  "process": {
    "route": [
      {"stage": "阀体/阀盖", "operation": "铸造 → 热处理 → 机加工 → 密封面加工 → 研磨", "equipment": "...", "control": "...", "inspection": "...", "source": "BOM[0], notes[1]"}
    ],
    "missing_info": ["热处理硬度", "NDT 比例"],
    "risks": ["..."],
    "assumptions": ["..."]
  },
  "cfd": {
    "geometry": {"source": "template", "params": {"dn": 150, "seat_bore_mm": 135, "opening_pct": 100}, "assumptions": ["2D 平面中截面", "简化阀腔"]},
    "mesh": {"level": "coarse", "cells": 32000, "check_mesh": "pass"},
    "solver": {"name": "simpleFoam", "version": "pinned-by-image", "turbulence": "kOmegaSST", "iterations": 620, "converged": true},
    "results": {"dp_kpa": 3.2, "kv": 120.5, "max_velocity_m_s": 3.1, "min_pressure_kpa": 45.0, "cavitation_index": 2.1},
    "verdict": {"hydraulic_feasible": true, "reasons": ["ΔP 3.2 ≤ 10.0 kPa", "最大流速 3.1 ≤ 5.0 m/s", "最低压力 45.0 ≥ 汽化压力 + 裕量"]},
    "images": {"velocity": "...", "pressure": "...", "residuals": "..."},
    "assumptions": ["未做实验验证", "2D 简化"]
  },
  "summary": "三块结论的文字摘要，带出处",
  "provenance": {"created_at": "...", "inputs_hash": "...", "openfoam_version": "...", "git_commit": "..."}
}
```

- `verdict` 只表示水力可行；报告顶部必须同时显示“制造工艺：建议/待确认”，避免混淆。
- Kv 默认单位 m³/h @ 1 bar；报告写清单位。

## 8. 图纸检查

复用现有抽取 schema，新增可选字段：`seat_bore_mm`、`gate_thickness_mm`、`surface_roughness`、`heat_treatment`、`ndt_requirement`、`test_pressure_mpa`。

规则：

1. 必填：`drawing_no`、`title`、`valve.type`、`valve.dn`、`valve.pn` 或 `pressure_class`、`bom` 非空。
2. 范围：DN 50–600；PN 10–100；压力等级合法；尺寸/端面距 > 0。
3. BOM：`qty > 0`；`item`、`part_no` 唯一；零件号非空。
4. 一致性：材料/标准/连接形式组合在规则表中；未知组合给 warn。
5. 工艺关键信息缺失：热处理、NDT、试验压力、密封面粗糙度、填料规格 → warn，并在工艺页列为“需补全”。
6. CFD 关键尺寸缺失：阀座孔径、闸板厚度、阀腔尺寸 → info，用标准表补齐并写入“假设”。

输出：`level`（error/warn/info）、`title`、`detail`、`source`。

## 9. 制造工艺分析

规则文件：`app/process/rules.gate.yaml`（v1 只含闸阀，其他阀型后续加）。

结构示例：

```yaml
version: 1
valve_type: gate
stages:
  - id: body
    applies_to: ["BODY", "BONNET"]
    by_material:
      WCB:
        operations: ["铸造", "正火/退火（按材料规范）", "抛丸", "粗加工", "精加工", "密封面加工/硬化", "研磨"]
        equipment: ["铸造线", "热处理炉", "抛丸机", "加工中心", "研磨机"]
        controls: ["铸件裂纹/缩孔/夹砂", "法兰面平行度", "阀座孔同轴度"]
        inspections: ["尺寸", "外观", "壳体压力试验"]
  - id: gate
    applies_to: ["GATE", "WEDGE"]
    by_material:
      "13Cr":
        operations: ["锻造/铸造", "热处理", "机加工", "密封面研磨"]
  - id: stem
    applies_to: ["STEM"]
    by_material:
      "2Cr13":
        operations: ["棒料", "调质", "车削", "螺纹", "表面处理（镀铬/氮化，按设计）", "校直"]
  - id: assembly
    operations: ["清洗", "装闸板/阀杆", "装填料/垫片/阀盖", "螺栓紧固", "开关试验", "壳体/密封试验", "涂装", "包装"]
    test_standard: "GB/T 13927"
```

规则匹配前先做材料/标准归一化：ASTM/ASME 字符串 → 规范族（如 A216 WCB → WCB；A182 F91 → F91；A276 410 → 410/13Cr；API 598 ↔ GB/T 13927），规则按规范族匹配；未命中给 info，不猜。

引擎：

- 读取抽取 JSON；process 选项 v1 仅记录，不改变路线（v2 再让批量/热处理/NDT/表面处理影响路线）。
- 按 BOM 描述/材料匹配阶段。
- 生成有序 route，每步附 `source`（BOM 索引、notes 索引、字段名）。
- 输出 `missing_info`、`risks`、`assumptions`。
- 规则未命中时给 `info`，不编造；LLM 只把 JSON 转成说明文字。

v1 规则需人工审核；规则文件带 `review_status: draft|reviewed` 和 `reviewed_by`。未复核时报告显示“人工审核：待复核”，复核后显示审核人。v1 不做好用的审核 UI，工艺工程师直接改 YAML 并提交。

## 10. 2D CFD

### 10.1 几何

- 2D 平面中截面；域：上游管（默认 5D）→ 阀体腔 → 阀座 → 闸板开度 → 下游管（默认 10D）。
- 参数：D=DN、L=端面距、d_seat、t_gate、cavity 尺寸、opening_pct、upstream/downstream 长度。
- 标准表：`data/standards/gate_valve_dimensions.csv`，含 DN/PN/L/d_seat/t_gate；demo 值，用户可覆盖。
- 缺失值按 `d_seat=0.9D`、`t_gate=0.08D` 等默认，写入 assumptions。
- `opening_pct` 定义为闸板线性提升高度 / 阀座通径 × 100%；0% 不运行；提示“闸阀不宜用于节流”，部分开度结果仅作趋势。
- 输出：`domain.json`（多边形顶点、边界组）+ gmsh 脚本。

### 10.2 网格

- gmsh Python API；物理组：`inlet`、`outlet`、`wall`、`gate`、`frontAndBack`（empty）。
- 局部加密：阀座/闸板边缘。
- 等级：coarse/medium/fine；v1 demo 默认 coarse。
- `checkMesh` 必须通过；记录单元数、最小体积、非正交性。

### 10.3 求解

- OpenFOAM `simpleFoam`，稳态不可压，`kOmegaSST`。
- 入口：固定速度或质量流量；出口：固定压力；壁面：无滑移；前后：empty。
- 湍流入口：强度 5%，水力直径 D。
- 介质：v1 只做水（20–80°C，单相不可压）；温度→密度/粘度用 CoolProp，失败回退表。空气/蒸汽留到 v2。
- 收敛：残差 1e-4，最大 1000 步；监测 ΔP 稳定；不收敛标 `converged=false`，仍出结果但降级。
- 并行：`mpirun -np 4` 可选。
- 运行时间：coarse 30–90s，medium 2–5min。
- OpenFOAM 版本由镜像固定，并写入任务元数据。

### 10.4 后处理

- `foamToVTK` / `postProcess` → meshio 读取。
- ΔP 在阀体进出口监测面取面积平均压差，不用整段 5D+L+10D 的压降；管段摩擦单独记录。
- 2D 的 Q 是单位深度流量；Kv 只能报“2D 等效值”，不能直接和厂商 3D Kv 比较；报告写清。
- Kv 同时报 100% 开度和用户开度两个值；标题指标用 100% 开度。
- 最大速度、最低压力、空化指数 σ = (p_min − p_vapor) / (0.5 ρ v_ref²)。
- 云图：速度幅值、压力；matplotlib `tricontourf`；统一色标；标注入口/出口。
- 残差图：解析 log。
- 结论：`ΔP ≤ allowable_dp`、`max_v ≤ max_v_limit`、`min_p ≥ p_vapor + margin` 三者同时满足才 `hydraulic_feasible=true`；未收敛时 `hydraulic_feasible=null`（inconclusive），不硬判。
- 结论定位：2D 趋势/初步判断，不是绝对工程放行；报告中的“可行”必须带 2D/未验证标签。

### 10.5 校验

- 1D 估算：`ΔP_1D = K·0.5ρv²`，K 取闸阀经验值或用户输入；与 CFD 对比数量级。
- 网格无关性：对参考案例跑 coarse/medium/fine，ΔP 变化 < 5% 才认为网格可用；只做一次，记录在文档。
- 无实验数据；报告写“未做实验验证，结果用于趋势判断”。

### 10.6 LLM 解读

- CFD 后处理输出 `cfd_result_card.json`：输入工况、几何假设、网格/收敛、ΔP/Kv/最大流速/最低压力/空化指数、判定、云图路径、限制。
- LLM 只接收结果卡 + 工艺/检查摘要，不接收 PDF/图像；生成“结论/依据/风险/下一步”，并回答追问。
- 数值 grounding：扫描生成文本中的数字，必须在结果卡中出现；不通过则重生成或回退模板。
- 无 LLM/无 API key 时用确定性模板；报告标注“模板生成”或“AI 解读”。
- 追问“开度改到 50% 会怎样”时，Agent 不猜结果，创建新的 CFD 任务。
- LLM 供应商可配置（OpenAI-compatible/Anthropic/本地），key 用环境变量，不写进仓库。

## 11. 任务与接口

- `POST /api/analyze` → `{job_id}`
- `GET /api/jobs/{id}` → `{status, stage, progress, error}`
- `GET /api/jobs/{id}/log?tail=200` → 文本
- `GET /api/jobs/{id}/result` → 报告 JSON
- `GET /results/{job_id}/...` → 云图/残差图
- `GET /api/health` → OpenFOAM/gmsh 版本、模型可用性

任务状态：`queued → running → succeeded/failed/cancelled`。

阶段：`convert → extract → checks → process → geometry → mesh → solve → post → report`。

SQLite 表 `jobs`；worker 单并发；超时 15 分钟；失败保留日志和中间产物。

## 12. UI

在现有 `app/web` 上扩展：

- 上传 PDF；表单：阀型、DN/PN、开度、介质、温度、入口流量或流速、出口压力、允许压降、最大流速、最小压力裕量、网格等级、批量/工艺选项。
- 运行后显示阶段进度 + 日志尾部 + 残差图。
- 报告页：
  - 顶部：三块状态徽章（图纸 N 个问题 / 工艺 M 条建议 / 水力可行或不可行）。
  - Tab：图纸 / 校验 / 工艺 / CFD / JSON。
  - 工艺：路线表/时间线，每步出处；缺失信息；人工审核状态（待复核/已复核+审核人）。
  - CFD：ΔP、Kv、最大流速、最低压力四个指标；速度/压力云图；残差图；假设。
  - AI 解读：结论/依据/风险/下一步；标注生成方式；数字与结果卡一致。
- 保留现有深色模式、响应式、键盘操作。
- 导出 JSON；PDF 导出可选（v2）。

### 12.1 演示脚本（3 分钟）

- 0:00–0:30 上传合成样例 PDF，展示参数与完整性检查（外发演示不出现厂商 PDF）。
- 0:30–1:10 工艺页：路线、关键控制点、缺失信息。
- 1:10–1:40 填工况（介质、流量、出口压力、开度、允许压降），启动 CFD。
- 1:40–2:40 展示求解进度/残差，结果页看 ΔP、Kv、云图。
- 2:40–3:00 讲结论和边界：2D 简化、模板几何、未做实验验证。

## 13. 目录与产物

```text
app/
  server.py            FastAPI
  jobs.py              SQLite + worker
  pipeline.py          编排
  extract.py           PDF→PNG + VLM 适配（含 mock）
  checks.py            图纸规则
  process/
    engine.py
    rules.gate.yaml
  cfd/
    geometry.py
    mesh.py
    case.py
    solver.py
    post.py
  web/                 现有前端
data/standards/gate_valve_dimensions.csv
configs/cfd.yaml
tests/
outputs/jobs/          gitignored
docs/specs/2026-12-10-valvemind-cfd-process-design.md
```

## 14. 测试与验收

单元：

- 几何多边形闭合、边界组完整。
- gmsh 网格 `checkMesh` 通过（小案例）。
- Kv/ΔP/空化指数公式。
- 工艺引擎：材料/BOM/标准匹配、出处、缺失项。
- 图纸规则：缺失/越界/重号。
- API：任务创建、状态、结果、失败。
- v1 不依赖 GPU；参数用 JSON/手工输入。
- 2D Kv 标注为 2D 等效；未收敛时 verdict 为 inconclusive。
- LLM 解读数字 grounding；无 LLM 回退模板。
- 外发演示路径只用合成样例；厂商 PDF 不进入 demo 数据目录。

集成：

- 示例 PDF + 默认参数 → 任务成功；报告含三块。
- CFD 收敛；云图/残差图存在；运行 < 5 分钟（coarse）。
- 用户改参数（如流量、开度）后结果变化，证明不是写死。
- 非 PDF/超大文件/非法数值 → 明确报错。
- 求解失败（故意坏网格/极端参数）→ 状态 failed，日志可见。

验收：

- 真实调用 OpenFOAM，日志和残差可查。
- 报告明确区分“水力可行”和“制造建议”。
- 每条工艺步骤有出处；每个假设可见。
- 不泄露 token/客户数据；厂商 PDF 不离开本机。

## 15. 风险与应对

| 风险 | 应对 |
|---|---|
| 2D 简化与真实流场差距 | 报告标注；网格无关性；1D 对比；后续 3D |
| 几何尺寸缺失/不准 | 标准表 + 用户覆盖；敏感性提示；不宣称精确 |
| OpenFOAM 发散 | 粗网格、松弛因子、收敛监测；失败可见，不伪造结果 |
| Windows 环境 | Docker/WSL Linux 容器；固定镜像；健康检查 |
| PDF 质量差 | 200–300 DPI；VLM + 手工覆盖；低质量给 warn |
| 工艺规则不准 | 工艺工程师复核；规则版本化；报告标“建议” |
| 运行时间长 | 异步 + 进度；coarse 默认；单并发 |
| 许可 | 厂商 PDF 仅内部；不上传外部；不再分发 |
| 注入/越权 | 数值校验；subprocess 列表参数；文件名白名单；路径隔离 |

## 16. 阶段计划

| 阶段 | 内容 | 预估 |
|---|---|---|
| P0 | 契约、样例数据、2D 几何/网格原型 | 2–3 天 |
| P1 | OpenFOAM case、求解、后处理、网格无关性 | 3–4 天 |
| P2 | 工艺规则引擎 + 闸阀规则初版 | 2 天 |
| P3 | FastAPI 任务、PDF 转图、抽取适配（含 mock） | 2 天 |
| P4 | Web UI：表单、进度、报告三块 | 2–3 天 |
| P5 | 测试、演示脚本、文档 | 2 天 |

合计约 2 周；CFD 环境搭建和网格调参是主要不确定项。

## 17. 已由我决定的事项

- 2D 平面中截面；闸阀 v1。
- 参数化几何 + 标准表 + 用户覆盖；不做 CV 描边/3D 重建。
- OpenFOAM（镜像固定版本）+ gmsh；Docker/WSL。
- 异步任务 + SQLite + 单并发；FastAPI。
- 工艺用 YAML 规则 + LLM 解释；不做 LLM 自由生成。
- 云图用 matplotlib；残差图解析 log。
- 报告先 JSON + Web；PDF 导出放 v2。
- 外发演示用合成样例；厂商 PDF 仅内部。
- LLM 只解读结构化结果卡；无 LLM 回退模板；数字必须 grounding。
- 工艺规则人工审核，规则文件带 `review_status`/`reviewed_by`。
- v1 验收用合成 GB/T PN 样例；ASME/API Class 真实 PDF 仅内部，范围图 DN 选择留到 v1.1。

## 18. 已确认（2026-12-10）

1. **标准体系与验收输入**：外发演示用合成 GB/T PN 样例；厂商 ASME/API Class PDF 仅内部测试；范围图 DN 选择留到 v1.1。标准表先用 demo 值。
2. **CFD 结论定位**：2D 趋势/初步判断，报告明确标注，不单独给裸“可行”徽章。
3. **工艺规则复核**：人工审核；规则文件带 `review_status`/`reviewed_by`。
4. **演示材料**：外发演示只用合成样例；厂商 PDF 不录制、不截图、不外发。
5. **LLM**：只解读结构化结果卡，不接收 PDF/图像；无 LLM 回退模板；生成文本做数字 grounding。

待定：工艺规则审核人；LLM 供应商/API key（可先不接）。
