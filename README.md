# ValveMind

面向闸阀 PDF 图纸的 Agent 演示：读取图纸参数、做规则检查、匹配制造工艺路线，并用 2D 中截面 OpenFOAM 计算给出压降、速度/压力云图和初步水力结论。

另含离线图纸理解模型链路：合成阀门图纸 → Qwen3-VL-4B LoRA SFT → 结构化字段抽取评测（`valvemind/`、`scripts/`、`configs/`）。

> 结论定位：2D 趋势/初步判断，不是工程放行；未做实验验证。

## 效果预览

对话是主界面：图纸在对话中读取，水力分析按需触发，报告作为可展开的画布。

![ValveMind 对话入口](docs/images/valvemind-landing.png)

| 读图与图纸问答 | 水力结果与报告画布 |
| --- | --- |
| ![读图与追问](docs/images/valvemind-conversation.png) | ![水力结果与报告](docs/images/valvemind-result-report.png) |

<p align="center">
  <img src="docs/images/valvemind-process-review.png" alt="对话内工艺确认" width="600">
  <img src="docs/images/valvemind-mobile.png" alt="移动端水力结果" width="200">
</p>

| 登录工作台 | 用户管理 |
| --- | --- |
| ![登录页](docs/images/valvemind-login.png) | ![用户管理](docs/images/valvemind-users.png) |

![知识库管理](docs/images/valvemind-knowledge.png)

> 截图使用内置合成示例图纸和 Mock CFD 数据，不含厂商或客户图纸；桌面、移动端和深色模式均已适配。登录页与用户管理为管理员视角，默认演示账号 `admin` / `valvemind` 仅用于本地。

## 架构

![ValveMind 架构总览：运行时 Agent + 离线 VLM 训练](docs/images/valvemind-architecture.png)

架构分两层：`app/` 是在线运行时（对话、规则与工艺、CFD）；`valvemind/` + `scripts/` + `configs/` 是离线模型链路（合成数据 → Qwen3-VL LoRA 训练与评测）。

> 架构图源文件：`docs/architecture.html`，修改后用浏览器重新导出 PNG。

- `app/agent/`：LangGraph 编排。`intake` 读图 + 检查 + 工艺，`cfd` 几何 → 网格 → OpenFOAM → 后处理 → 结果卡，`review` 人工复核工艺缺失项。
- `app/engine/`：确定性工具。PDF、抽取、规则检查、工艺规则、图纸轮廓提取、gmsh 网格、OpenFOAM case/求解、后处理、标准图。CFD 几何优先使用图纸剖面里提取的真实 2D 流道轮廓，提取失败时回退参数化模板，报告标注 `geometry.source`。
- `app/llm/`：只做路由与解释；只接收结构化结果卡，不接收 PDF/图片。无 Key 时回退模板。
- `app/jobs/`：SQLite 任务、运行、事件、复核记录。
- `app/web/`：chat-first 前端；示例图纸走内置演示数据。
- `valvemind/`：合成图纸生成与渲染、SFT 数据构建、模型加载/推理、评测指标。
- `scripts/`：数据集生成/校验、训练、评测、适配器导出与 vLLM 服务脚本。
- `configs/`：ms-swift LoRA 训练配置。

## 图纸理解模型（Qwen3-VL LoRA）

离线侧先生成带标注的合成阀门图纸，再把“图纸 → 结构化字段”（图号、阀型、DN/PN、材料、BOM、标注尺寸）构造成 SFT 数据，用 ms-swift 对 `Qwen3-VL-4B-Instruct` 做 LoRA SFT。模型只负责抽取；规则检查、工艺匹配和 CFD 判定仍由 `app/engine/` 的确定性逻辑完成。

| 合成图纸（2400×1600） | 标题栏局部 |
| --- | --- |
| ![合成阀门图纸](docs/images/valvemind-drawing-sample.png) | ![标题栏](docs/images/valvemind-titleblock.png) |

对应标注（GT）节选：

```json
{
  "drawing_no": "TE-GV-0001",
  "title": "PN25 DN250 闸阀装配图",
  "valve": {"type": "gate", "dn": 250, "pn": 25, "body_material": "CF8M", "trim_material": "Monel"},
  "bom": [{"part_no": "GV110-001", "description": "阀体", "material": "CF8M", "qty": 1}],
  "dimensions": [{"name": "L", "nominal_mm": 349.4}, {"name": "H", "nominal_mm": 920.3}]
}
```

- 数据：`data/v1` 共 1,250 张（train 1000 / dev 100 / test 100 / hard-test 50），模板隔离；图片目录不入库，可用 `scripts/gen_dataset.py` 按同一 seed 重新生成；`scripts/validate_dataset.py` 校验 schema、图号唯一、图片 SHA 与 split 不重叠。
- 训练：`configs/ms_swift_lora.yaml`，LoRA r=32 / α=64，视觉塔冻结，2 epoch；适配器与 `training_meta.json` 输出到 `outputs/lora-adapter/`。
- 评测：`scripts/eval.py` 对比基座与 LoRA 的 JSON 合法率、字段准确率、BOM P/R/F1、尺寸 1 mm 命中与幻觉率；真实图纸 `data/real-eval/v1`（78 页）只评测、不训练、不上传。

## 安装

```bash
python -m pip install -e .
```

需要 Python 3.10+。本地做几何/网格/演示图需要 `gmsh`、`matplotlib`；真实 CFD 需要 OpenFOAM（推荐用 Docker）。

## 快速开始（fake 演示）

不需要 OpenFOAM，使用合成样例与合成 CFD 指标，验证全链路：

```bash
VALVEMIND_FAKE_PIPELINE=1 python -m scripts.run_demo_job
```

产物：

- `outputs/jobs/demo/report.json`：完整报告（intake/process/cfd）
- `outputs/jobs/demo/ui_report.json`：UI 适配后的报告
- `outputs/jobs/demo/cfd/plots/`：速度、压力、残差图

查看前端：

```bash
python -m uvicorn app.server:app --port 8000
```

浏览器打开 `http://127.0.0.1:8000/`。

## 真实 CFD（Docker）

```bash
docker compose build
docker compose run --rm valvemind python -m scripts.run_demo_job
```

镜像基于 `opencfd/openfoam-run:2312`。流程：

1. 从合成图纸抽取 DN150/PN16 参数；
2. gmsh 生成 2D 中截面网格；
3. gmshToFoam 导入 case；
4. simpleFoam + kOmegaSST 求解；
5. postProcess/foamToVTK 后处理，输出 ΔP、Kv、云图与残差。

开度 < 100% 时同时跑用户工况与 100% 参考 case；参考 case 失败不会阻断用户工况结论。

单次示例计算预期 1–5 分钟（coarse 网格）。

## LLM 解释

```bash
export VALVEMIND_LLM_API_KEY=...
export VALVEMIND_LLM_BASE_URL=https://api.openai.com/v1
export VALVEMIND_LLM_MODEL=gpt-4o-mini
```

未配置 Key 时使用确定性模板。LLM 只能基于结果卡/工艺/检查摘要生成结论，数字必须能在结构化结果中找到，否则回退模板。

## 自定义图与知识库

- 标准/工艺规则入库：`POST /api/knowledge/ingest`，接受 PDF/TXT/MD + 元数据，按条款切分后写入 SQLite FTS5。
- 检索：`POST /api/knowledge/search`，按条款与元数据过滤；公开检索默认排除 `sensitivity=internal`。
- 管理：`GET /api/knowledge/docs`、`GET /api/knowledge/docs/{doc_id}`、`DELETE /api/knowledge/docs/{doc_id}`；前端“知识库”页可直接上传和检索。
- 登录：首次启动创建管理员账号，`VALVEMIND_ADMIN_USER` / `VALVEMIND_ADMIN_PASSWORD` 可配置（默认 `admin` / `valvemind`，仅适合本地演示，部署前务必修改）。会话使用 HttpOnly Cookie，默认 12 小时，可由 `VALVEMIND_SESSION_HOURS` 调整。
- 用户管理：管理员可在“用户管理”页新建账号、调整角色（管理员 / 工程师 / 只读）、禁用账号和重置密码；禁用或重置密码会立即失效该用户会话。
- 自动化兼容：仍可用 `VALVEMIND_ADMIN_TOKEN` + `X-Admin-Token` 调用管理接口，适合脚本和 CI。
- 数据位置：`outputs/knowledge.db`、`outputs/auth.db` 与 `outputs/knowledge/`（已忽略）；首次启动会 seed 演示条目，`VALVEMIND_SEED_KNOWLEDGE=0` 可关闭。
- 自定义图（沙箱执行用户/Agent 生成代码）：v1.1 计划，v1 未启用；案例检索仍为演示数据。

## 外发合规

- 外发演示只使用 `app/demo/sample.pdf` 合成样例，不含厂商 ASME/API 图纸。
- 厂商/客户 PDF 仅限内部，不上传外部服务、不进入公开案例库、不用于训练。
- 仓库与演示不包含标准全文；只引用条款号或短摘录。
- LLM 只接收结构化结果卡，不接收 PDF/图片。
- `data/external/`、`outputs/jobs/` 已被 `.gitignore` 排除。

## 测试

```bash
python -m pytest tests -q
```

OpenFOAM 集成测试标记为 `openfoam`，无 OpenFOAM 时跳过。
