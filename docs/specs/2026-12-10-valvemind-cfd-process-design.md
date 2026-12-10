# ValveMind：图纸校验 + 制造工艺 + 2D CFD 设计

- 日期：2026-12-10
- 状态：已批准（2026-12-10，含 LangGraph 架构修订）
- 关联：`docs/specs/2026-12-10-valvemind-design.md`、`docs/plans/2026-12-10-valvemind-lora-demo.md`
- 范围：在现有 ValveMind demo 上增加“图纸问题检查 + 制造工艺分析 + 2D CFD 水力校核”的闭环；不改 tinygpt-go。
- 架构修订：LangGraph 编排、VL 抽取位置、自定义图沙箱；详见 §19。

**修订摘要（2026-12-10）**

- 编排层改用 LangGraph；对话图与长任务图分离。
- VL 模型定位在 `IntakeGraph.extract`；v1 仍用 mock 抽取，接口预留。
- 标准报告图由确定性后处理生成；自定义图由 Agent 生成脚本，在沙箱执行。
- 长任务使用持久化检查点，支持取消、恢复、人工中断和事件流。
- 后端报告形状对齐 chat-first UI；引擎模型与 UI 形状之间加适配层。
- 子任务协作先用子图，supervisor 与 `Send` 留到 v1.1。
- v1.1 增加案例检索：结构化案例卡 + 混合检索，不索引原始 PDF。
- v1.2 增加知识库 RAG：标准/工艺文档入库、混合检索、引用 grounding；不替代规则和 CFD。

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
- v1 不接 GPU/VLM 自动抽取；`extract` 节点保留 VL 适配接口，v2 可切换。LLM 只解读结构化结果，不接收原始 PDF 或厂商图像。
- 不做任意代码执行；自定义图只在受限沙箱内运行，且只读后处理数据。
- 不做多 Agent 自治；v1 用子图编排，supervisor 留到 v1.1。
- v1 不做跨 job 案例检索；v1.1 只索引结构化案例卡，不索引原始 PDF。
- v1/v1.1 不做知识库 RAG；v1.2 只入库授权/公开文档，标准全文不进仓库/外发演示。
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
- 编排层使用 LangGraph；对话图与长任务图分离；检查点持久化（SQLite v1，Postgres 以后）。
- 长任务必须可恢复、可取消、可观测；事件流驱动 UI 运行卡。
- 自定义图由 Agent 生成脚本，在无网络、只读输入、资源受限的沙箱中执行；标准报告图仍由确定性模板生成。
- VL 模型只负责图纸→结构化字段，不参与 CFD/工艺判定；v1 仍用 mock 抽取。
- UI v1 只开放水；空气/蒸汽/油标记为暂不支持。
- 案例检索只索引结构化案例卡；不索引原始 PDF、图像、厂商/客户信息；内部案例默认不进入公开检索。
- 知识库只入库授权/公开文档；标准全文不复制到仓库/外发演示；引用必须带文档、条款、版本；RAG 不生成工艺路线、不改 CFD verdict。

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
Browser (app/web, chat-first)
  │ POST /api/jobs (PDF + params)
  │ GET  /api/jobs/{id}           状态/进度
  │ GET  /api/jobs/{id}/events    SSE/轮询事件
  │ GET  /api/jobs/{id}/result    UI report JSON
  │ POST /api/jobs/{id}/runs      CFD / rerun
  │ POST /api/jobs/{id}/messages  对话
  │ POST /api/jobs/{id}/process/confirm 工艺确认
  ▼
FastAPI (app/server.py)
  │ 只入队/查询/SSE，不跑长任务
  ▼
Worker (single concurrency)
  │ graph.astream(thread_id=...)
  ▼
LangGraph
  ├─ ConversationGraph  thread_id = job_id
  │    router → answer / clarify / start_run / review / export
  ├─ IntakeGraph         thread_id = job_id:intake:run_id
  │    convert → extract → checks → process
  ├─ CfdGraph            thread_id = job_id:cfd:run_id
  │    geometry → mesh → case/solve (user + 100% ref) → post → plot_standard → report
  ├─ ReviewGraph         thread_id = job_id:review:review_id
  │    interrupt(pending) → resume(values) → confirmed
  └─ PlotGraph           thread_id = job_id:plot:plot_id
       plan → generate_script → sandbox_exec → validate → describe

Checkpointer: SQLite v1 / Postgres later
Artifacts: outputs/jobs/<job_id>/
```

- 对话图与长任务图分离：CFD 跑几分钟时，对话仍可继续回答。
- 每次 intake/CFD/rerun 是一个独立 run，有自己的 `thread_id` 和检查点。
- `extract` 节点是 VL 模型的唯一入口；v1 用 mock，v2 切 VL。
- 标准图在 `plot_standard` 节点确定性生成；自定义图走 `PlotGraph` 沙箱。
- 事件流由节点通过 `StreamWriter` 发出，API 以 SSE/轮询转发给 UI 运行卡。
- 详细图设计、状态契约和长任务处理见 §19。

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
    "outlet_pressure_kpa_abs": 101.325,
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
- 创建任务的规范端点为 `POST /api/jobs`；`POST /api/analyze` 保留为兼容别名，内部转发。
- API 压力字段固定为 `outlet_pressure_kpa_abs`（绝对压力，kPa）。UI 输入 MPa(G)，发送前按当地大气压 101.325 kPa 转为绝对压力；后端只接受绝对压力，不再做基准猜测。`ui_schema` 只负责显示格式化。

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
    "results": {"dp_kpa": 3.2, "kv_100pct": 120.5, "kv_user_opening": 120.5, "q_2d_m2_s": 0.05, "d_char_m": 0.135, "max_velocity_m_s": 3.1, "min_pressure_kpa_abs": 45.0, "cavitation_index": 2.1},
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
- 本节 JSON 是引擎内部形状；UI report 形状与映射见 §19.10。
- `hydraulic_feasible` 允许 `true | false | null`；`null` 表示未收敛/不确定，UI 必须显示第三态，不能只做两态。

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

规则文件：`app/engine/process/rules.gate.yaml`（v1 只含闸阀，其他阀型后续加）。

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
- 2D 的 Q 是单位深度流量 q_2d（m²/s）。报告同时给 q_2d 和换算后的 Q_equiv = q_2d × d_char；Kv_2d = Q_equiv / √(ΔP[bar])，单位 m³/h @ 1 bar。特征深度 d_char 取阀座通径 d_seat；缺失时取 0.9D 并写入 assumptions。Kv 标“2D 等效，特征深度=阀座通径”，不可直接和厂商 3D Kv 比较。
- Kv 同时报 100% 开度和用户开度两个值；标题指标用 100% 开度。用户开度 < 100% 时，同一 CfdGraph 内同时跑用户 case 和 100% 参考 case（共享 geometry/mesh，结果分别写 `cfd/user/`、`cfd/reference/`）；开度=100% 时只跑一次。参考 case 失败不阻断用户 case 的 verdict；100% Kv 标 unavailable/partial。
- 最大速度、最低压力、空化指数 σ = (p_min − p_vapor) / (0.5 ρ v_ref²)。v_ref 取阀座截面平均速度 q_2d / d_char。σ 仅作诊断/参考，不进入 `hydraulic_feasible` 判定；UI 可显示参考阈值 1.5，但必须标注“非判据”。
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

### 11.1 API

| 方法 | 路径 | 作用 |
|---|---|---|
| POST | `/api/jobs` | multipart：PDF + params JSON；创建 job，入队 intake |
| GET | `/api/jobs` | 会话列表 |
| GET | `/api/jobs/{id}` | job 状态、当前 run、report 摘要 |
| POST | `/api/jobs/{id}/messages` | 对话消息；ConversationGraph 路由 |
| GET | `/api/jobs/{id}/events?after=N` | run 事件增量（SSE 优先，轮询兜底） |
| GET | `/api/jobs/{id}/result` | UI report JSON |
| POST | `/api/jobs/{id}/runs` | `{kind: "cfd"\|"rerun", params}` |
| POST | `/api/runs/{run_id}/cancel` | 取消运行 |
| POST | `/api/jobs/{id}/process/confirm` | 工艺人工确认；恢复 ReviewGraph |
| POST | `/api/jobs/{id}/plots` | 自定义图请求；入队 PlotGraph |
| GET | `/api/jobs/{id}/artifacts/{name}` | 云图/残差图/自定义图/PDF |
| POST | `/api/cases/search` | 案例检索（v1.1；结构化案例卡） |
| GET | `/api/cases/{case_id}` | 只读案例卡（v1.1） |
| POST | `/api/knowledge/search` | 知识库检索（v1.2） |
| GET | `/api/knowledge/docs` | 文档列表（v1.2） |
| GET | `/api/knowledge/docs/{doc_id}` | 文档元数据/片段（v1.2） |
| POST | `/api/knowledge/ingest` | 管理端入库（v1.2，演示不暴露） |
| GET | `/api/health` | OpenFOAM/gmsh/LLM/VL/sandbox/embedding 状态 |

`POST /api/analyze` 保留为兼容别名，内部转发到 `POST /api/jobs`。

### 11.2 状态

- Job：`draft → intake_running → intake_ready → cfd_running → done`；只做 intake 时停在 `intake_ready`；至少一次 CFD 成功后进入 `done`；`latest_success_run_id` 指向最新成功 run。失败/取消为终态分支，保留上一次成功报告。
- Run：`queued → running(stage) → done | failed | cancelled`。
- Review：`pending → confirmed`。
- `report.cfd` 默认取 `latest_success_run_id`；UI 可按 run 选择历史结果。
- `kind: "cfd"` 从 `intake_ready` 发起；`kind: "rerun"` 复用 intake/process，改工况/开度/网格后新建 run。
- 阶段：`convert → extract → checks → process → geometry → mesh → case → solve → post → plot_standard → report`；开度<100% 时 `case/solve` 有 user/reference 两个实例，UI 显示为子阶段；自定义图为独立 `plot` run。

### 11.3 事件

```json
{"seq": 12, "at": "...", "run_id": "...", "stage": "solve",
 "type": "log", "title": "Time = 100", "body": "...", "raw": ["..."]}
```

`type`：`stage | tool | observation | decision | log | progress | interrupt | artifact | done | failed | cancelled`。

### 11.4 存储与并发

- SQLite 表：`jobs`、`runs`、`events`、`reviews`、`artifacts`；v1.1 增加 `case_memory`；v1.2 增加 `knowledge_docs`/`knowledge_chunks`。
- “单并发”指重任务信号量：同一时刻只跑一个 OpenFOAM 或一个沙箱；ConversationGraph/ReviewGraph 等轻量图可在同一 event loop 并发恢复，不占重任务槽位。这样 CFD 运行中可以确认工艺。
- 超时 15 分钟；取消 kill 进程组；失败保留日志和中间产物。
- 检查点与 jobs 表分离；每个 run 的 `thread_id` 写入 `runs`。

## 12. UI

现有 `app/web` 是 chat-first 原型：左侧会话、中间对话、右侧报告侧栏（图纸/校验/工艺/CFD/过程/JSON）。v1 在这个骨架上接真实 API，不另建分析页。

- 上传 PDF 或示例 → intake 运行卡（convert/extract/checks/process）→ 抽取卡 → 计划/快捷问题。
- 对话发起 CFD → 运行卡（geometry/mesh/case/solve/post/report）→ 结果卡（ΔP/Kv/vmax/pmin/σ + 三枚状态徽章）。
- 结果卡动作：打开报告 / 确认工艺 / 重算。
- 工艺确认：补缺失项 + 确认人 + 勾选 → `process.review = confirmed`；确认记录持久化。
- 重算：只跑 CFD，复用抽取和工艺。
- 自定义图：对话里说“画沿程压力曲线” → PlotGraph 沙箱生成 → 自定义图卡片（图片/脚本/日志/修改要求）。
- 无 LLM/key 时自定义图入口禁用，提示“需要启用 LLM”；标准图不受影响。
- 开度 < 100% 时运行卡显示“用户 case”和“100% 参考 case”两个 solve 子阶段。
- 相似案例（v1.1）：对话里出现“相似案例”卡片，显示 case_id、相似度、DN/PN/材料、verdict、确认状态；标注“历史参考，不是当前结论”。
- 知识库（v1.2）：回答带引用 `[标准 §条款]`；引用卡片显示文档/条款/版本；报告增加“参考规范”区；无命中不编造条款。
- 报告 Tab：图纸 / 校验 / 工艺 / CFD / 过程 / JSON；自定义图作为独立 Tab 或 CFD 页内的“自定义图”区。
- 抽取状态：`Mock 抽取` / `VL 抽取`；低置信度字段标“待确认”。
- 介质：v1 只开放水；空气/蒸汽/油显示“暂不支持”。
- 压力单位：UI 输入 MPa(G)，后端统一转 kPa(abs)；报告同时标单位和基准。
- 水力 verdict：可行 / 不可行 / 不确定（未收敛），不能只做两态；通过项只统计 ΔP/vmax/pmin，σ 显示为参考值，不计入通过数。
- 工艺选项（批量/表面处理）v1 只作元数据，UI 标注“仅记录，不参与计算”。
- 保留深色模式、响应式、键盘操作；导出 JSON。

### 12.1 演示脚本（3 分钟）

- 0:00–0:30 上传合成样例 PDF，展示抽取与完整性检查（外发演示不出现厂商 PDF）。
- 0:30–1:10 工艺页：路线、关键控制点、缺失信息；确认工艺。
- 1:10–2:20 填工况（水、流量、出口压力、开度、允许压降），启动 CFD；展示进度/残差。
- 2:20–2:50 结果页：ΔP、Kv、云图、verdict；讲 2D 边界。
- 2:50–3:00 自定义图：让 Agent 画一张沿程压力曲线，展示沙箱脚本与可复现性。

## 13. 目录与产物

```text
app/
  server.py              FastAPI + SSE
  jobs/
    store.py             jobs/runs/events/reviews
    queue.py             enqueue/worker
  agent/
    conversation/
      graph.py           ConversationGraph
      state.py
      router.py
    runs/
      intake_graph.py
      cfd_graph.py
      review_graph.py
      plot_graph.py
      state.py
      events.py
    memory/              v1.1 案例检索
      case_card.py
      index.py
      retrieve.py
    knowledge_rag.py     RAG context + citation validation
    llm/
      client.py
      prompts.py
      grounding.py
    checkpointer.py
    service.py           RunService
  knowledge/             v1.2 知识库 RAG
    ingest.py
    chunk.py
    index.py
    retrieve.py
  engine/                纯工具，不依赖 LangGraph
    extract.py           PDF→PNG + Extractor(mock/VL)
    checks.py
    process/
      engine.py
      rules.gate.yaml
    cfd/
      geometry.py
      mesh.py
      case.py
      solver.py
      post.py
      plot_standard.py
  web/                   chat-first 前端
data/standards/gate_valve_dimensions.csv
sandbox/                 自定义图沙箱镜像/脚本
configs/cfd.yaml
tests/
outputs/jobs/<job_id>/
  input.pdf
  drawing/page-1.png
  runs/<run_id>/manifest.json
  cfd/...
  plots/...
  report.json
  result_card.json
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
- LangGraph：router 路由、intake/CFD 子图、interrupt/resume、checkpoint 恢复。
- 事件流：stage/tool/observation/decision/log/progress 顺序与去重。
- 报告适配：引擎 `Report` → UI report 形状；verdict 三态；MPa(G)→kPa(abs)。
- VL 适配：MockExtractor 与 VLExtractor 同契约；低置信度→warn；不向外部发厂商 PDF。
- 自定义图：PlotGraph 生成脚本→沙箱执行→图片校验；失败重试；越权/网络访问被拒。
- 开度<100% 时两个 case 都跑；开度=100% 只跑一次；reference 失败不阻断 user verdict。
- 无 LLM 时自定义图禁用；标准图正常。
- 案例记忆：结构化案例卡、白名单字段、公开/内部检索隔离、引用案例不改当前 verdict。
- 知识库：条款切分、引用返回、公开/内部过滤、无命中不编造条款、RAG 不改规则/verdict。
- 外发演示路径只用合成样例；厂商 PDF 不进入 demo 数据目录。

集成：

- 示例 PDF + 默认参数 → 任务成功；报告含三块。
- CFD 收敛；云图/残差图存在；运行 < 5 分钟（coarse）。
- 用户改参数（如流量、开度）后结果变化，证明不是写死。
- 非 PDF/超大文件/非法数值 → 明确报错。
- 求解失败（故意坏网格/极端参数）→ 状态 failed，日志可见。
- worker 在 CFD 中途重启 → 从最后一个 checkpoint 恢复，不重复已完成阶段。
- 工艺确认在 CFD 运行中完成 → 两个 run 互不阻塞，报告状态正确更新。
- 对话中请求自定义图 → PlotGraph 生成脚本并返回图片；脚本/数据 hash 可在报告追溯。
- 合成案例写入后，用“DN150 WCB”检索能返回；内部案例不出现在公开检索。
- 对话引用相似案例时，当前 `cfd`/`verdict` 不变。

验收：

- 真实调用 OpenFOAM，日志和残差可查。
- 报告明确区分“水力可行”和“制造建议”。
- 每条工艺步骤有出处；每个假设可见。
- 不泄露 token/客户数据；厂商 PDF 不离开本机。
- chat-first UI 能完成“上传 → 抽取 → 工艺确认 → CFD → 自定义图”全流程。
- 未收敛时 UI 显示“不确定”，不显示“可行”；标准图与自定义图有明确标识。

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
| LangGraph 复杂度 | 只把编排放图里，工具保持纯函数；先 2 个子图，不上多 Agent |
| 检查点并发/损坏 | v1 单 worker + SQLite；多 worker 换 Postgres；checkpoint 与 jobs 分表 |
| 沙箱逃逸/注入 | 无网络、只读输入、非 root、资源限制；Docker/gVisor；脚本/数据 hash 留痕 |
| LLM 生成绘图代码不稳定 | 数据 manifest + 模板 + 重试 3 次；标准图不走 LLM |
| 长任务恢复后重复副作用 | run manifest + 产物检查；节点幂等；失败可重跑 |

## 16. 阶段计划

| 阶段 | 内容 | 预估 |
|---|---|---|
| P0 | 契约、报告适配、样例数据、2D 几何/网格原型 | 3 天 |
| P1 | LangGraph 骨架：Conversation/Intake/Cfd/Review；SQLite 检查点；事件流 | 3–4 天 |
| P2 | OpenFOAM case、求解、后处理、标准图、网格无关性 | 3–4 天 |
| P3 | 工艺规则引擎 + 闸阀规则初版 + 人工确认 | 2 天 |
| P4 | FastAPI/worker/SSE + chat-first UI 接线 | 3 天 |
| P5 | 自定义图沙箱 + VL 适配接口（mock/VL 切换） | 2–3 天 |
| P6 | 测试、演示脚本、验收文档 | 2 天 |
| P7 | 案例记忆（v1.1）：结构化案例卡、混合检索、合规过滤 | 2–3 天 |
| P8 | 知识库入库与混合检索（v1.2） | 2–3 天 |
| P9 | RAG 回答、引用 grounding、ReviewGraph 引用（v1.2） | 2 天 |

合计约 4–5 周；LangGraph 长任务恢复、沙箱和 CFD 网格调参是主要不确定项；P7–P9 为 v1.1/v1.2。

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
- 编排层用 LangGraph；对话图与长任务图分离；v1 单 worker + SQLite 检查点。
- VL 模型定位 `IntakeGraph.extract`；v1 mock，v2 切 VL；VL 不参与 CFD/工艺判定。
- 标准报告图确定性生成；自定义图 Agent 生成脚本 + 沙箱执行。
- UI v1 只开放水；verdict 三态；工艺选项仅元数据。
- 后端报告形状对齐 chat-first UI；引擎模型与 UI 形状之间加适配层。
- v1.1 增加案例检索：结构化案例卡 + 混合检索；不索引原始 PDF；内部案例不进入公开检索。
- v1.2 增加知识库 RAG：授权/公开文档入库、混合检索、引用 grounding；不替代规则/CFD。

## 18. 已确认（2026-12-10）

1. **标准体系与验收输入**：外发演示用合成 GB/T PN 样例；厂商 ASME/API Class PDF 仅内部测试；范围图 DN 选择留到 v1.1。标准表先用 demo 值。
2. **CFD 结论定位**：2D 趋势/初步判断，报告明确标注，不单独给裸“可行”徽章。
3. **工艺规则复核**：人工审核；规则文件带 `review_status`/`reviewed_by`。
4. **演示材料**：外发演示只用合成样例；厂商 PDF 不录制、不截图、不外发。
5. **LLM**：只解读结构化结果卡，不接收 PDF/图像；无 LLM 回退模板；生成文本做数字 grounding。

待定：工艺规则审核人；LLM 供应商/API key（自定义图需要；不配则只跑标准图）。

---

## 19. 架构修订：LangGraph、VL 与自定义图（2026-12-10）

### 19.1 修订范围

本次修订把 §5 的单线 pipeline 升级为 LangGraph 编排，并明确三件事：

1. **编排**：对话图与长任务图分离；检查点、事件流、人工中断、子图协作。
2. **VL 模型**：只放在 `IntakeGraph.extract`，负责图纸→结构化字段；v1 仍 mock。
3. **自定义图**：标准报告图确定性生成；自定义图由 Agent 生成脚本，在沙箱执行。

不改：2D CFD 数值方法、工艺规则内容、外发合规、LLM 只接收结构化结果卡的边界。

### 19.2 分层

```text
API（FastAPI）
  - 入队 / 查询 / SSE / 静态资源
  - 不跑长任务
Worker（单并发）
  - 取 run，graph.astream
  - 写事件、artifact、run manifest
LangGraph
  - ConversationGraph / IntakeGraph / CfdGraph / ReviewGraph / PlotGraph
Checkpointer
  - SQLite v1 / Postgres later
Artifacts
  - outputs/jobs/<job_id>/
```

- API 与 worker 可以是同一进程的不同任务，但 v1 建议分开进程/容器；CFD 长任务不占 API event loop。
- “单并发”指重任务信号量：同一时刻只跑一个 OpenFOAM 或一个沙箱；Conversation/Review 等轻量图可并发恢复，不占重任务槽位。这样 CFD 运行中可以确认工艺。
- 事件表/事件总线是 UI 运行卡的唯一数据源；UI 不再自己模拟阶段。

### 19.3 图设计

#### ConversationGraph

- 作用：对话、路由、发起 run、回答问题；不执行长任务。
- State：`messages`、`job_id`、`active_run_id`、`intent`、`pending`、`last_report`、`error`。
- 节点：
  - `router`：规则优先；LLM 结构化输出兜底。Intent 枚举：`upload`、`ask_report`、`start_cfd`、`rerun`、`confirm_process`、`custom_plot`、`export`、`clarify`。
  - `answer`：基于 report/result card 回答；数字 grounding；模板兜底。
  - `clarify`：缺参数时追问。
  - `start_run`：只入队，不等待；返回 run 卡片。
  - `review`：入队 ReviewGraph；不阻塞对话。
  - `export`：返回 JSON/artifact 链接。

#### IntakeGraph

```text
convert → extract → checks → process → END
```

- `convert`：PDF → PNG 300 DPI，记录页数、文件 hash。
- `extract`：`Extractor` 协议；mock 或 VL；输出 `DrawingData` + confidence + evidence。
- `checks`：确定性规则。
- `process`：YAML 规则引擎；输出 route、missing、risks、assumptions。
- 每个节点发事件并 checkpoint。

#### CfdGraph

```text
geometry → mesh → case → solve → post → plot_standard → report → END
```

- `geometry`：标准表 + 用户覆盖；2D 中截面多边形。
- `mesh`：gmsh；physical groups `inlet/outlet/wall/gate/frontAndBack`。
- `case`：OpenFOAM 字典 + `gmshToFoam`。
- `solve`：`simpleFoam`；长节点；逐行流式日志；超时/取消。
- 用户开度 < 100% 时，`case/solve` 跑两次：用户 case 与 100% 参考 case；共享 geometry/mesh，结果写 `cfd/user/`、`cfd/reference/`。参考 case 失败不阻断用户 case 的 verdict；100% Kv 标 unavailable/partial。
- `post`：ΔP/Kv/vmax/pmin/σ；写 `fields.npz/vtk`、`centerline.csv`、`metrics.json`、`data_manifest.json`。
- `plot_standard`：确定性速度/压力/残差图；不接受 LLM 现场代码。
- `report`：组装引擎 `Report`、`result_card.json`、UI report。
- 每个节点幂等；写 `runs/<run_id>/manifest.json`。

#### ReviewGraph

```text
review → interrupt(pending) → resume(values) → apply_review → END
```

- `interrupt` 携带缺失项、当前路线、待补字段。
- 恢复用 `Command(resume={...})`。
- `apply_review` 更新 `process.rows` 与 `process.review`，写审计字段。
- 独立 thread，不阻塞 CFD。
- `interrupt` 之前的代码在恢复时会重新执行；副作用必须幂等或放到 `interrupt` 之后。

#### PlotGraph（自定义图）

```text
plan → generate_script → sandbox_exec → validate → describe → END
                         ↑                 │
                         └── retry < 3 ────┘
```

- `plan`：解析用户要求，检查 `data_manifest.json` 是否有可用数据。
- `generate_script`：LLM 生成自包含 matplotlib 脚本；输入 `INPUT_DIR`，输出 `OUTPUT_DIR`。
- `sandbox_exec`：受限容器执行；返回 stdout/stderr。
- `validate`：图片存在、尺寸合理、未写越界文件。
- 失败最多重试 3 次，把 stderr 回给模型。
- `describe`：解释图、标注“自定义图 · 沙箱生成”。

### 19.4 State 契约

```python
import operator
from typing import Annotated, TypedDict
from langgraph.graph.message import add_messages


class ConversationState(TypedDict):
    messages: Annotated[list, add_messages]
    job_id: str
    active_run_id: str | None
    intent: str | None
    pending: dict | None
    last_report: dict | None
    error: str | None


class RunState(TypedDict):
    job_id: str
    run_id: str
    kind: str                     # intake | cfd | rerun
    stage: str
    progress: int
    params: dict
    drawing: dict
    extraction: dict
    checks: list[dict]
    process: dict
    cfd: dict
    report: dict
    events: Annotated[list[dict], operator.add]
    artifacts: dict
    error: str | None


class PlotState(TypedDict):
    job_id: str
    request: str
    data_manifest: dict
    script: str
    attempt: int
    stdout: str
    stderr: str
    image_path: str | None
    error: str | None
    explanation: str | None
```

- `events` 用 reducer 追加；每个事件有 `seq`、`at`、`run_id`、`stage`、`type`。
- 子图使用同一 `RunState` 的核心字段，避免未来子任务协作时状态形状分裂。

### 19.5 长任务、检查点与事件流

**thread_id**

- Conversation：`job_id`
- Intake：`job_id:intake:run_id`
- CFD：`job_id:cfd:run_id`
- Review：`job_id:review:review_id`
- Plot：`job_id:plot:plot_id`

**检查点**

- v1：`SqliteSaver`；多 worker/生产：`PostgresSaver`。
- 每个阶段节点结束 checkpoint；`runs` 表保存 `thread_id`、`checkpoint_id`。
- worker 重启后：
  `graph.ainvoke(None, config={"configurable": {"thread_id": thread_id}})`。
- 外部副作用幂等：`manifest.json` 记录阶段状态/产物 hash；恢复时跳过已完成阶段。

**取消与超时**

- `cancel_requested` 写 DB；节点检查后抛 `CancelledError`。
- `solve` 用 `asyncio.wait_for` + 进程组 kill；超时 15 分钟。
- 失败/取消保留已有产物；可从最后 checkpoint 重试。

**事件流**

```python
from langgraph.config import get_stream_writer

writer = get_stream_writer()
writer({"type": "stage", "stage": "solve", "status": "running"})
writer({"type": "log", "stage": "solve", "line": "Time = 100 ..."})
```

worker：

```python
async for chunk in graph.astream(
    input, config, stream_mode=["custom", "updates"]
):
    await event_bus.publish(chunk)
```

API 以 SSE 读 event bus/DB，推给 UI；断线可用 `after=seq` 续传。

### 19.6 人工中断与工艺确认

- ReviewGraph 的 `interrupt` payload：

```json
{
  "type": "process_review",
  "job_id": "...",
  "missing": [
    {"key": "heat", "label": "热处理制度"},
    {"key": "ndt", "label": "NDT 抽检比例"},
    {"key": "ra", "label": "密封面粗糙度"}
  ],
  "route": [...]
}
```

- UI 显示审批卡；提交后调用 `POST /api/jobs/{id}/process/confirm`。
- 后端用 `Command(resume={"reviewer": "...", "values": {...}, "note": "...", "ack": true})` 恢复图。
- `apply_review` 写入：
  - `process.rows[].status = filled`
  - `process.rows[].filled = value`
  - `process.review = {status: "confirmed", reviewer, confirmedAt, note, filled}`
- 审计：checkpoint id、reviewer、时间、补值、原始缺失项。
- ReviewGraph 独立 thread；CFD 运行中也能确认工艺，两者不阻塞。

### 19.7 子任务协作演进

- v1：一个 ConversationGraph + Intake/Cfd/Review/Plot 子图；每个子图独立编译、独立检查点。
- v1.1：加 `SupervisorGraph`，把子图当专业 Agent 调度；共享 `messages`/`RunState`。
- v2：需要并行工况/多方案对比时，用 LangGraph `Send` 做 fan-out + map-reduce。
- 不在一开始引入多个自治 LLM Agent；先让子图确定、可测、可复用。

### 19.8 VL 模型的位置

**唯一位置：`IntakeGraph.extract`。**

```text
PDF → convert（300 DPI PNG）→ extract（VL）→ DrawingData + confidence + evidence
```

- `Extractor` 协议：

```python
class Extractor(Protocol):
    def extract(self, page_png: Path) -> ExtractionResult: ...
```

- `MockExtractor`：v1 使用，返回示例/手工 JSON；UI 标“Mock 抽取”。
- v1 数据优先级：显式 `AnalyzeRequest.drawing_data`（手工/JSON）> 内置合成样例。上传 PDF 在 v1 只做预览/留档，不解析内容；非样例 PDF 不做自动抽取，UI 必须标注“Mock 抽取/示例数据”或要求用户提供 `drawing_data`，不能用样例冒充上传图纸。
- `VLExtractor`：调用本地 vLLM/SGLang 或远程 OpenAI-compatible VLM；UI 标“VL 抽取”。
- 切换用配置（如 `VALVEMIND_EXTRACTOR=mock|vl`），不改图结构。

**模型部署**

```text
API/worker → HTTP → vision 容器
                      ├─ Qwen3-VL-4B-Instruct
                      ├─ LoRA adapter
                      └─ vLLM / SGLang
```

- 本地 GPU：vLLM/SGLang 提供 OpenAI-compatible 接口。
- 无 GPU：远程 VLM API；但厂商 PDF 不得外发，只用合成样例。
- LoRA 由 serving 层加载；业务代码记录 `model`、`adapter`、`prompt_version`。

**输出证据**

```json
{
  "drawing_data": {"...": "..."},
  "confidence": {"valve.dn": 0.97, "bom[4].material": 0.71},
  "evidence": {"bom[4].material": {"page": 1, "bbox": [120, 880, 360, 910]}},
  "warnings": ["D1 公差缺失", "填料规格不完整"]
}
```

- 低置信度字段 → checks warn / UI“待确认”；人工修正写回 `DrawingData`。
- VL 不参与 CFD、工艺规则、最终 verdict、叙述结论。
- 厂商 PDF 只内部测试；不训练、不转发、不截图；外发演示只用合成样例。

### 19.9 自定义图与沙箱

**标准图 vs 自定义图**

| 类型 | 生成方式 | 是否进官方报告 | 标识 |
|---|---|---|---|
| 标准报告图 | `plot_standard` 确定性模板 | 是 | 标准图 |
| 对比图 | 模板 + 工况列表 | 是 | 标准图 |
| 自定义图 | `PlotGraph` + 沙箱 | 否，作为附加 artifact | 自定义图 · 沙箱生成 |

**数据 manifest**

`post` 输出 `data_manifest.json`，告诉 LLM 有哪些文件/列/单位：

```json
{
  "meta": {"dn": 150, "opening_pct": 100, "fluid": "water", "outlet_pressure_kpa_abs": 300},
  "files": {
    "centerline.csv": {"columns": ["x_m", "y_m", "p_pa", "u_m_s"], "rows": 1200},
    "fields.npz": {"arrays": ["x", "y", "p", "U"]},
    "metrics.json": {"dp_kpa": 4.2, "kv_2d": 878, "vmax_m_s": 3.1}
  },
  "patches": ["inlet", "outlet", "wall", "gate"],
  "units": {"p": "Pa", "U": "m/s", "x": "m"}
}
```

**沙箱契约**

```text
INPUT_DIR  = /sandbox/input   只读
OUTPUT_DIR = /sandbox/output  可写
TIMEOUT    = 60s
CPU        = 2
MEM        = 1 GB
NETWORK    = 无
USER       = 非 root
LIBS       = numpy, pandas, matplotlib, scipy, meshio
```

- Docker 起步；对不可信外部用户用 gVisor/Firecracker。
- 禁止 shell、网络、写输入目录、读宿主机。
- 脚本、数据 hash、库版本、模型/prompt 版本写入 provenance。

**边界**

- 自定义图依赖 LLM 生成脚本；无 LLM/key 时自定义图不可用，UI 显示“需要启用 LLM”；标准图不受影响。v1 不提供模板兜底。
- 自定义图只能读取后处理数据，不能改 OpenFOAM case、不能改原始数据、不能伪造云图。
- 自定义脚本算出的新指标标“自定义分析”，不进入官方 ΔP/Kv 结论。
- 标准报告图仍由 `plot_standard` 生成，保证可重复和可测试。

**UI**

- 对话中出现“自定义图”卡片：图片、脚本、日志、修改要求、下载。
- 报告增加“自定义图”区/Tab；每张图带用户请求、脚本、数据来源、模型版本。
- 标准 CFD 页只放标准图，自定义图不混入。

### 19.10 UI report 契约与适配

**UI report 形状**

```json
{
  "job": {"id": "...", "title": "...", "status": "...", "mode": "mock|real",
          "current_run_id": "...", "latest_success_run_id": "..."},
  "extraction": {"meta": {}, "valve": {}, "bom": [], "dimensions": [], "notes": []},
  "checks": [
    {"id": "C-01", "title": "...", "severity": "pass|warn|error",
     "detail": "...", "source": "...", "rule": "...", "expected": "...", "actual": "..."}
  ],
  "process": {
    "rows": [
      {"step": 30, "name": "热处理", "param": "...",
       "source": {"type": "rule", "label": "规则 R-07"},
       "status": "have|missing|filled", "missingKey": "heat",
       "missingLabel": "热处理制度", "filled": "..."}
    ],
    "review": {"status": "pending|confirmed", "reviewer": null, "confirmedAt": null, "note": "", "filled": {}},
    "missing": [{"key": "heat", "step": 30, "label": "热处理制度", "hint": "...", "value": ""}]
  },
  "cfd": {
    "status": "none|running|ok|failed",
    "params": {},
    "metrics": {"deltaP": 4.2, "kv": 878, "kv_100pct": 878, "kv_user": 878,
                "q_2d": 0.05, "d_char": 0.135, "vmax": 3.1, "pmin": 298.9,
                "sigma": 61.8, "inletV": 2.83},
    "limits": {"dp": 50, "vmax": 4.0, "pmin": 12.34, "sigma_reference": 1.5, "sigma_is_criterion": false},
    "checks": [{"key": "dp", "ok": true, "text": "..."}],
    "verdict": {"state": "feasible|infeasible|inconclusive", "feasible": true,
                "label": "水力可行", "failures": [],
                "criteria": ["dp", "vmax", "pmin"]},
    "solver": {"name": "simpleFoam", "turbulence": "kOmegaSST", "mesh": "...",
               "iterations": 620, "residual": "8.4e-5", "time": "..."},
    "images": {"velocity": "...", "pressure": "...", "residuals": "..."},
    "assumptions": [],
    "boundaries": []
  },
  "custom_plots": [
    {"id": "plot-1", "request": "...", "image": "...", "script": "...",
     "provenance": {"model": "...", "prompt_version": "...", "data_hash": "...", "script_sha256": "..."}}
  ],
  "trace": [],
  "log": [],
  "duration": 0
}
```

- `metrics.kv` 是 100% 开度标题值；`kv_user` 是用户开度值。开度=100% 时两者相同。

**引擎形状与映射**

引擎内部沿用 §7 的 `Report`：`checks[].level`、`process.route`、`cfd.results.dp_kpa/kv_100pct`。新增 `app/ui_schema.py` 做适配，不改 UI：

| 引擎 | UI |
|---|---|
| `checks[].level` | `checks[].severity` |
| `process.route[].stage` / `operation` | `process.rows[].name` / `param` |
| `process.missing_info` | `process.missing` |
| `process.review_status/reviewed_by` | `process.review.status/reviewer` |
| `cfd.results.dp_kpa` | `cfd.metrics.deltaP` |
| `cfd.results.kv_100pct` | `cfd.metrics.kv` / `kv_100pct` |
| `cfd.results.kv_user_opening` | `cfd.metrics.kv_user` |
| `cfd.results.q_2d_m2_s` | `cfd.metrics.q_2d` |
| `cfd.results.d_char_m` | `cfd.metrics.d_char` |
| `cfd.results.max_velocity_m_s` | `cfd.metrics.vmax` |
| `cfd.results.min_pressure_kpa_abs` | `cfd.metrics.pmin` |
| `cfd.results.cavitation_index` | `cfd.metrics.sigma` |
| `cfd.verdict.hydraulic_feasible` | `cfd.verdict.state/feasible` |
| `narration.text` | 对话消息，不进 report |

- 单位：UI 的 MPa(G) → 后端 kPa(abs)；适配层统一转换，report 标 `unit`/`datum`。
- `hydraulic_feasible=null` → UI `state=inconclusive`、`feasible=null`，显示“不确定/未收敛”。
- checks 的 `error` 也要渲染；UI 不能只认 `pass/warn`。

### 19.11 API 与事件补充

- 对话：`POST /api/jobs/{id}/messages` → `{text}`；ConversationGraph 路由。
- 自定义图：`POST /api/jobs/{id}/plots` → `{request}`；PlotGraph 入队。
- 事件：`GET /api/jobs/{id}/events?after=N`；SSE 优先，轮询兜底。
- 事件类型：`stage | tool | observation | decision | log | progress | interrupt | artifact | done | failed | cancelled`。
- `interrupt` 事件驱动 UI 审批卡；`artifact` 事件驱动图片/脚本加载。

### 19.12 测试补充

- ConversationGraph：意图路由、澄清、发起 run、回答不阻塞。
- IntakeGraph：mock/VL 同契约；低置信度→warn；不向外部发厂商 PDF。
- CfdGraph：节点幂等；manifest；checkpoint 恢复；solver 超时/取消。
- ReviewGraph：`interrupt`/`Command(resume=...)`；审计字段；CFD 并行不阻塞。
- PlotGraph：脚本生成→沙箱执行→图片校验；失败重试；网络/越权被拒。
- 双 case：开度<100% 跑 user + 100% reference；开度=100% 只跑一次；reference 失败不阻断 user verdict。
- 无 LLM：自定义图不可用（UI 禁用/API 明确错误），标准图正常。
- 事件流：顺序、去重、断线续传。
- 报告适配：引擎 → UI 形状；单位换算；verdict 三态。
- E2E：上传 → 抽取 → 工艺确认 → CFD → 标准图 → 自定义图 → 导出。

### 19.13 风险与取舍

| 风险 | 取舍/应对 |
|---|---|
| LangGraph 复杂度 | 只把编排放图里；工具纯函数；先 2 个子图，不上多 Agent |
| 检查点并发/损坏 | v1 单 worker + SQLite；多 worker 换 Postgres；checkpoint 与 jobs 分表 |
| 长任务恢复后重复副作用 | run manifest + 产物检查；节点幂等；失败可重跑 |
| 沙箱逃逸/注入 | 无网络、只读输入、非 root、资源限制；Docker/gVisor；脚本/数据 hash 留痕 |
| LLM 生成绘图代码不稳定 | 数据 manifest + 模板 + 重试 3 次；标准图不走 LLM |
| VL 合规 | 厂商 PDF 只内部；不训练/不转发；外发只用合成样例 |
| 报告形状分裂 | 引擎模型与 UI 形状加适配层；契约测试钉住 |

### 19.14 本次修订决定

1. 编排层用 LangGraph；对话图与长任务图分离。
2. v1 单 worker + SQLite 检查点；API 只入队/查询/SSE。
3. ReviewGraph 独立 thread；工艺确认与 CFD 互不阻塞。
4. 子任务协作先用子图；supervisor 与 `Send` 留到 v1.1。
5. VL 模型定位 `IntakeGraph.extract`；v1 mock，v2 切 VL。
6. 标准报告图确定性生成；自定义图 Agent 生成脚本 + 沙箱执行。
7. UI v1 只开放水；verdict 三态；工艺选项仅元数据。
8. 后端报告形状对齐 chat-first UI；引擎模型与 UI 形状之间加适配层。
9. 2D Kv 的特征深度取 `d_seat`；缺失时 0.9D 并写入 assumptions。
10. σ 仅作诊断/参考，不进入 `hydraulic_feasible`；verdict 只用 ΔP/vmax/pmin。
11. API 压力字段固定为 `outlet_pressure_kpa_abs`；UI 负责 MPa(G)→kPa(abs)。
12. “单并发”只限 OpenFOAM/沙箱重任务；Conversation/Review 可并发恢复。
13. Job 终态与 `report.cfd` 取 `latest_success_run_id`；`cfd`/`rerun` 语义见 §11.2。
14. v1 mock 抽取只对合成样例/显式 `drawing_data`；上传 PDF 不解析。
15. 用户开度 < 100% 时同时跑用户 case 和 100% 参考 case；开度=100% 时只跑一次；参考 case 失败不阻断用户 case verdict。
16. 无 LLM/key 时自定义图不可用，不做模板兜底；标准图不受影响。
17. v1.1 增加案例检索：只索引结构化案例卡，不索引原始 PDF；内部/厂商案例不进入公开检索。
18. v1.2 增加知识库 RAG：授权/公开文档入库、混合检索、引用 grounding；不替代规则/CFD。
19. Agent 自主度 = L1 引导式：LLM 只做意图路由、参数提取/校验、追问、结果解释和引用；CFD/工艺/verdict 确定性；不自主多步规划、不自主跑多组 CFD、不改几何/求解器。

### 19.15 自主度：L1 引导式（2026-12-10）

**LLM 可以做：**

- 识别用户意图：提问、发起 CFD、重算、确认工艺、导出、自定义图。
- 从自然语言提取工况参数，并用 Pydantic 校验；缺参则追问。
- 从固定工具菜单选择一个动作；不能自己发明工具。
- 解释当前报告/结果卡；引用知识库/案例时带出处。
- 建议下一步，但需要用户确认。

**LLM 不可以做：**

- 自主多步规划、循环跑多组 CFD、自动扫参。
- 改几何/工艺参数做优化。
- 改 OpenFOAM case、求解器或后处理代码。
- 改官方 `hydraulic_feasible`/Kv/ΔP。
- 绕过工艺人工确认。
- 在沙箱外执行代码。

**工具菜单（v1）：** `answer`、`clarify`、`start_cfd`、`rerun`、`confirm_process`、`custom_plot`、`export`；v1.1/v1.2 增加 `search_cases`、`search_knowledge`。

**L2 ExplorerAgent 不在 v1/v1.1 范围。** 如果以后要开放自主多步分析，单独加：预算/步数限制、CFD 排队与审批、`exploratory` 结果命名空间、全程 trace；不得污染官方报告。

---

## 20. 记忆与案例检索（v1.1）

### 20.1 记忆分层

| 层 | 内容 | 存储 | 版本 |
|---|---|---|---|
| 会话记忆 | 对话消息、摘要 | LangGraph checkpointer（`thread_id=job_id`） | v1 |
| 任务记忆 | run 状态、事件、报告、产物、工艺确认 | SQLite + `outputs/jobs/` | v1 |
| 规则记忆 | 工艺规则、人工复核 | YAML + DB | v1 |
| 偏好记忆 | 单位、默认阈值、网格等级、审核人 | `user_prefs` 表/JSON | v1.1 |
| 案例记忆 | 历史 job 的结构化案例卡 | SQLite + 向量/混合检索 | v1.1 |
| 知识库 | 标准/工艺文档片段与引用 | SQLite FTS + 向量/混合检索 | v1.2 |

- v1 不索引原始 PDF、不把厂商图纸放进向量库。
- v1.1 的案例检索只使用结构化、可审计的案例卡。
- LLM 本身无状态；每次只拿当前结果卡 + 检索到的案例摘要，不拿整段历史或原始图像。

### 20.2 案例卡

案例卡由模板确定性生成，不让 LLM 自由写：

```json
{
  "case_id": "case-20261210-001",
  "job_id": "job-...",
  "created_at": "2026-12-10T...",
  "source": "synthetic|internal",
  "sensitivity": "public|internal",
  "drawing": {
    "valve_type": "gate",
    "dn": 150,
    "pn": 16,
    "body_material": "WCB",
    "trim_material": "13Cr",
    "standard_system": "GB/T",
    "opening_pct": 100
  },
  "conditions": {
    "fluid": "water",
    "temperature_c": 20,
    "flow_m3h": 180,
    "outlet_pressure_kpa_abs": 300,
    "allowable_dp_kpa": 50
  },
  "cfd": {
    "dp_kpa": 4.2,
    "kv_2d": 878,
    "vmax_m_s": 3.1,
    "pmin_kpa_abs": 298.9,
    "verdict": "feasible",
    "converged": true
  },
  "process": {
    "route": ["下料", "粗加工", "热处理", "堆焊", "精加工", "研磨", "装配", "压力试验"],
    "review": {"status": "confirmed", "reviewer": "工艺工程师"}
  },
  "checks_summary": {"warn": 3, "error": 0},
  "tags": ["DN150", "PN16", "WCB", "13Cr", "water", "gate"],
  "summary": "闸阀 DN150 PN16 WCB/13Cr；水 20°C 180 m³/h；ΔP 4.2 kPa；Kv 878（2D 等效）；verdict feasible；工艺已确认。"
}
```

- 不包含：原始 PDF、页面图像、厂商名称、客户名称、联系人、报价。
- `summary` 是检索文本；结构化字段用于过滤。
- 案例卡写入前做白名单字段过滤；未知字段丢弃。

### 20.3 存储与索引

- SQLite 表 `case_memory`：`case_id`、`job_id`、`created_at`、`source`、`sensitivity`、`drawing_json`、`conditions_json`、`cfd_json`、`process_json`、`checks_summary_json`、`tags_json`、`summary`、`embedding`、`retention_until`。
- `CaseIndex` 协议：`upsert(card)`、`search(query, filters, k)`、`delete(case_id)`。
- v1.1 实现 `NumpyCaseIndex`：SQLite 存卡片，内存/磁盘 numpy 余弦；案例量小，足够 demo。
- 以后换 `PgVectorCaseIndex` 或 `sqlite-vec`，接口不变。
- 嵌入模型通过 `EmbeddingClient` 协议；无 key 时退化为元数据过滤 + 关键词匹配，不阻塞检索。

### 20.4 写入时机

- Job 完成（`done`）或工艺确认后，`write_case` 节点生成案例卡并 upsert。
- 默认只自动写入合成样例；内部/厂商 job 需要显式“保存为案例”开关。
- `sensitivity=internal` 的案例不进入公开演示的检索范围。
- 保留策略：合成案例长期；内部案例默认 180 天，可配置；删除 job 时级联删除案例。

### 20.5 检索与 LangGraph

- `retrieve_cases(query: str, filters: dict, k: int = 3) -> list[CaseHit]`。
- 混合检索：结构化过滤（DN 范围、PN、材料、阀型、verdict、source/sensitivity）+ 向量/关键词相似度。
- `CaseHit`：`case_id`、`score`、`summary`、`drawing`、`cfd`、`process`、`review`、`created_at`。
- ConversationGraph：
  - `answer` 节点在用户问“上次类似阀门怎么做”时调用 `retrieve_cases`。
  - 回答必须带 `case_id` 和“历史参考，不是当前结论”。
  - `start_cfd` 可以展示相似案例，但不自动套用参数；用户确认后才预填。
- CfdGraph/ReviewGraph：完成后调用 `write_case`；写入事件 `artifact/case_memory`。
- 检索到的案例不改写当前 `cfd`/`verdict`；当前数值只来自当前 run。
- 知识库检索见 §21；`MemoryRouter` 按意图选择 case/knowledge/both。

### 20.6 UI 与 API

- `POST /api/cases/search`：`{query, filters, k}` → `{cases: [...]}`。
- `GET /api/cases/{case_id}`：只读案例卡。
- 对话里出现“相似案例”卡片：case_id、相似度、DN/PN/材料、verdict、确认状态、日期；点击查看只读摘要。
- 报告增加“参考案例”区，不混入标准 CFD 指标。
- 外部演示只检索 `source=synthetic`、`sensitivity=public`。

### 20.7 合规与边界

- 不索引原始 PDF、页面图像、厂商名称、客户信息、报价。
- 内部案例默认不进入公开检索；外部演示只查合成案例。
- 检索结果是建议，不是当前工程结论；不能把历史 ΔP/Kv 复制到当前报告。
- 记录每次检索的 case_id 与使用位置，写入 trace。
- 案例卡删除/保留策略可审计；支持按 job 删除。

### 20.8 测试

- `test_case_card_has_no_pdf_or_vendor_fields`：白名单过滤。
- `test_case_index_upsert_and_search`：相似度排序。
- `test_case_search_filters_by_dn_material_source`：过滤生效。
- `test_internal_case_not_in_public_search`：公开检索只返回 synthetic/public。
- `test_retrieved_case_does_not_change_current_verdict`：回答引用案例，但 `cfd` 不变。
- `test_no_embedding_falls_back_to_metadata`：无 key 仍可按字段检索。

### 20.9 阶段

- P7（v1.1）：案例卡、SQLite 索引、检索工具、对话“相似案例”、合规过滤；约 2–3 天。
- 不在 v1 验收范围内；v1 只做会话/任务/规则记忆。

---

## 21. 知识库与 RAG（v1.2）

### 21.1 目标与边界

- 让 Agent 能回答“标准怎么说、某材料怎么处理、NDT 比例、试验压力”等问题，并给出文档/条款引用。
- **不替代**确定性工艺规则、CFD 计算和人工审核；RAG 只做解释、引用和辅助检索。
- v1.2 范围：标准/工艺文档入库、混合检索、引用 grounding、ReviewGraph 引用。
- 不做：自动从标准生成完整工艺路线、用 RAG 改 CFD verdict、全文复制标准。

### 21.2 知识来源与合规

允许入库：

- 已授权的 GB/T、API、ASME、ASTM 标准副本。
- 公司内部工艺规范、作业指导书、流转卡、NDT/热处理规程（需授权）。
- 公开材料数据表、公开技术手册。
- 合成/示例规范文档（外发演示用）。

禁止入库：

- 厂商图纸 PDF、客户资料、报价、联系人。
- 未授权的标准全文。
- 任何带敏感标记且未脱敏的文档。

- 仓库只提交合成/公开样例；标准全文不入库、不转发、不截图。
- 文档元数据必须包含：`doc_id`、`title`、`standard`、`version`、`effective_date`、`source`、`sensitivity`、`language`、`tags`。
- `sensitivity=internal` 的文档不进入公开演示检索。

### 21.3 入库与切分

```text
PDF/DOCX/MD/HTML/TXT
  → 文本提取（PyMuPDF/python-docx；扫描件 OCR 可选）
  → 按条款/标题切分（保留 clause/section/page）
  → 元数据校验
  → embedding（可选）
  → knowledge_docs / knowledge_chunks
```

- 切分优先按条款号（如 `5.3`、`A.2`）和标题；表格不拆；chunk 800–1200 tokens，overlap 100。
- 每个 chunk 带 `doc_id`、`clause`、`section`、`page`、`version`、`effective_date`、`sensitivity`。
- 版本更新：新版本 upsert，旧版本标记 `superseded`；报告引用具体版本。
- 元数据缺失或 `sensitivity` 未知 → 拒绝入库，不猜。

### 21.4 存储与索引

- 表 `knowledge_docs`：文档元数据、版本、来源、敏感级别、状态。
- 表 `knowledge_chunks`：`chunk_id`、`doc_id`、`clause`、`section`、`page`、`text`、`metadata_json`、`embedding`。
- `KnowledgeIndex` 协议：`upsert_doc(doc)`、`search(query, filters, k)`、`delete_doc(doc_id)`。
- v1.2 实现 `NumpyKnowledgeIndex` + SQLite FTS5：
  - 关键词检索：FTS5/BM25。
  - 向量检索：numpy 余弦。
  - 融合：RRF 或加权分数；支持 metadata 过滤。
- `EmbeddingClient` 可选；无 key 时用 FTS5 关键词，不阻塞检索。
- 以后换 pgvector/sqlite-vec，接口不变。

### 21.5 检索与 LangGraph

- `search_knowledge(query, filters, k=6, public_only=False) -> list[KnowledgeHit]`。
- `KnowledgeHit`：`chunk_id`、`doc_id`、`title`、`standard`、`clause`、`page`、`text`、`score`、`version`、`effective_date`、`source`、`sensitivity`。
- 过滤：标准号、条款、材料、阀型、版本、source/sensitivity。
- ConversationGraph：
  - `router` 识别 `ask_knowledge` 意图（“标准怎么说/某材料要求/NDT 比例”）。
  - `retrieve_knowledge` 调用 `search_knowledge`；`answer` 使用命中片段并带引用。
  - 无命中 → 明确说“知识库未收录”，不编造条款。
- IntakeGraph/ReviewGraph：
  - `suggest_process` 可给工艺行附加 `knowledge_refs`（标准/条款）。
  - ReviewGraph 在请求补热处理/NDT/粗糙度时，展示相关条款，帮助工程师决策。
- `MemoryRouter`：按意图选择 case / knowledge / both；回答分别标注“历史案例”和“规范引用”。
- RAG 不生成工艺路线、不修改 `cfd`/`verdict`；规则和 CFD 仍是权威。

### 21.6 引用与 grounding

- 规范性回答必须带引用：`[GB/T 12234 §5.3]` 或 `[内部工艺规范 §4.2]`。
- 回答里的条款号必须出现在检索命中的 metadata 中；否则回退为“请查原文”。
- 显示文档版本/生效日期；过期标准给 warning。
- 不复制大段标准原文；只给短引用/摘要。
- 引用来源写入 trace：`doc_id`、`chunk_id`、`clause`、`version`。

### 21.7 UI 与 API

- `POST /api/knowledge/search`：`{query, filters, k}` → `{hits: [...]}`。
- `GET /api/knowledge/docs`：文档列表/元数据。
- `GET /api/knowledge/docs/{doc_id}`：元数据 + 片段（受限文档不返回全文）。
- `POST /api/knowledge/ingest`：管理端入库；演示环境不暴露。
- 对话回答带引用 chip；点击显示“文档/条款/版本/片段”。
- 报告增加“参考规范”区；工艺行可显示 `knowledge_refs`。
- 知识库搜索页/Tab：按标准、材料、阀型过滤；公开演示只查 synthetic/public。

### 21.8 测试与评估

- `test_chunk_preserves_clause_number`：切分后 clause 不丢。
- `test_ingest_rejects_missing_sensitivity`：元数据缺失拒绝入库。
- `test_search_returns_citation`：命中带 doc/clause/version。
- `test_public_only_filters_internal_docs`：内部文档不出现在公开检索。
- `test_no_hit_does_not_invent_clause`：无命中回答“未收录”。
- `test_citation_numbers_exist_in_hits`：回答条款号必须在命中 metadata 中。
- `test_rag_does_not_override_process_rule_or_verdict`：RAG 不改进程/CFD。
- `test_fts_fallback_without_embedding`：无 embedding 仍可关键词检索。
- 评估集：20 条标准/工艺问答；recall@5、引用准确率、无答案率。

### 21.9 阶段

- P8（v1.2）：文档入库、切分、FTS/向量混合索引、检索 API；2–3 天。
- P9（v1.2）：ConversationGraph RAG 回答、引用 grounding、ReviewGraph 引用、UI；2 天。
- v1.2 不进入 v1 验收；v1 只做会话/任务/规则记忆。

### 21.10 本次决定

1. 知识库只入库授权/公开文档；标准全文不进仓库/外发演示。
2. RAG 只做解释和引用，不生成工艺路线、不改 CFD verdict。
3. 检索用混合索引（FTS5 + 向量），无 embedding 时退化为关键词。
4. 规范性回答必须带文档/条款/版本引用；无命中不编造。
5. v1.2 先做 `NumpyKnowledgeIndex`，以后换 pgvector/sqlite-vec。
