# ValveMind：阀门图纸 VLM LoRA 面试 Demo 实施计划

- **产品名**：ValveMind（项目根目录 `D:\workspaces\ValveMind`，HF 仓库统一 `valvemind-` 前缀）。

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 用一个 Qwen3-VL-4B-Instruct 基座 + 一个阀门图纸 LoRA 适配器 + 一个可运行的 Agent demo，完成“图纸上传 → 结构化抽取 → 规则校验 → BOM/问答”的面试演示，并把适配器、合成数据集和模型卡发布到 HuggingFace。

**Architecture:** 本地生成带 ground truth 的闸阀装配图（Pillow 参数化绘图），在 AutoDL GPU 上用 ms-swift 做 LoRA SFT；评测同时跑基座与适配器，比较字段准确率、BOM F1、JSON 合法率和延迟；Agent 只做“VLM 抽取 + 确定性校验 + 基于抽取结果的问答”，不挂外部 OCR、不做从零训练。

**Tech Stack:** Python 3.10+、PyTorch、transformers、PEFT、ms-swift、qwen-vl-utils、Pillow、Pydantic、Gradio、huggingface_hub；GPU 为 AutoDL RTX 4090D 24GB（Linux），本地 Windows 负责造数与文档。

**Spec:** `docs/specs/2026-12-10-valvemind-design.md`

## 执行摘要

- **交付物**：ValveMind = 1 个 LoRA 适配器（HF 模型仓库）+ 1 个合成数据集（HF 数据集仓库）+ 1 个 Gradio Agent demo + 1 份评测报告 + 1 套面试材料。
- **基座**：`Qwen/Qwen3-VL-4B-Instruct`，不从零训练；视觉编码器冻结，只训语言侧 LoRA。
- **数据**：Pillow 生成 1,250 张闸阀装配图（train 1,000 / dev 100 / test 100 / hard-test 50），每张自带 GT JSON；train/test 按模板隔离。已下载 78 页厂商真实图纸（YINKE 10 + Fevisa 68），只评测、不训练、不上传。
- **训练**：AutoDL 4090D，ms-swift LoRA，r=32、alpha=64、lr=1e-4、2 epoch、bf16、梯度累积 16。
- **评测**：基座 vs LoRA，报 JSON 合法率、字段准确率、BOM P/R/F1、尺寸命中、幻觉率、延迟；合成清晰图与 hard-test 分开报。
- **面试**：3 分钟演示“上传图纸 → 抽取 JSON → 规则校验 → BOM/问答”，主动讲失败案例和真实数据计划。

## 准备状态（2026-12-10，GPU 未开机）

- 已完成：`valvemind/schema.py`、`prompts.py`、`metrics.py`、`eval_data.py`、`sft_data.py`、`model.py`；`scripts/eval.py`、`build_real_eval_dataset.py`、`build_sft_dataset.py`、`inspect_model.py`、`write_train_meta.py`、`run_train.sh`；`configs/ms_swift_lora*.yaml`。
- 真实评测集：`data/real-eval/v1/eval.jsonl` 78 行（10 YINKE + 68 Fevisa），已通过 `DrawingGT` 校验；`scripts.eval --dry-run` 已校验 78 行。
- 合成数据：`data/v1/` 已生成 1,250 张（train 1000 / dev 100 / test 100 / hard-test 50），`validate_dataset` 返回 `errors=0`；`train-sft.jsonl`、`dev-sft.jsonl`、`mini-*.jsonl` 已生成。
- 本机测试：VLM 相关 28 passed（`test_schema/metrics/eval_data/build_sft_dataset/generator/dataset/demo_sample`）；全仓 `pytest -q` 91 passed（含并行 CFD 测试）。
- 尚未完成：Task 6–7 GPU 冒烟/正式训练；Task 8 正式评测。
- GPU 会话按 `docs/plans/2026-12-10-gpu-session-runbook.md` 执行；当前不启动 GPU。
- 实现口径：`DrawingGT` 顶层字段放宽为可选，以兼容真实图缺失图号/日期；`ValveSpec` 仍 `extra="forbid"`，并支持 `plug`、`WAFER`、`dn_range`、`pressure_class`。

## Global Constraints

- **不从零训练。** 基座固定为 `Qwen/Qwen3-VL-4B-Instruct`，只训练 LoRA 适配器；视觉编码器冻结。
- **不碰生产产物。** 不修改 tinygpt-go 的 `out/*.json`；本项目是独立仓库，代码写 `valvemind/`，数据写 `data/v1/`，日志写 `docs/logs/`。
- **实验权重 `deployment=false`。** HF 模型卡必须写明“合成数据 demo，非生产精度”。
- **训练数据只用合成图。** 外部数据只用于评测/参考，逐项记录来源与许可，不混入训练。
- **冻结与留档。** 每个数据集写 `manifest.json`（规模、模板、seed、每个文件 SHA256、生成命令、git commit）；每次训练写 `docs/logs/2026-12-10-valvemind-*.md`，记录数据/初始化 SHA、epoch、最终 loss、`started_at`/`finished_at`。
- **原始输出保留。** 评测把逐题原始输出写到 `outputs/eval/predictions.jsonl`，不只留汇总分数。
- **运行时不挂 OCR。** VLM 直接看图输出 JSON；Agent 的规则只做确定性校验，不是求解器，也不做题型路由。
- **不泄露凭据。** HF token 用 `huggingface-cli login` 或 `HF_TOKEN` 环境变量；不写进仓库、日志、模型卡。
- **GPU 训练可跟踪。** `python -u` / `nohup`、固定日志 `/root/runs/<name>.log`、`--logging_steps 10`、`--save_steps 200`、结束写 `finished_at`。
- **与 tinygpt-go 隔离。** 本项目是独立 Python 仓库，不改 tinygpt-go 的 Go 代码和生产产物；不需要在本仓库跑 Go 测试。

## Review Focus

- **小字被缩放后读错**：标题栏、BOM 表、尺寸标注在 1600px 输入下可能糊；用 100 张“扫描/照片增强”测试集单独报字段准确率，不把合成清晰图分数当真实能力。
- **模型编造零件号或 BOM 行**：BOM 精确率必须惩罚“GT 里没有的行”，不能只看召回；测试 `test_bom_precision_penalizes_invented_lines`。
- **输出被 Markdown 包裹或带解释**：解析器要能处理纯 JSON、```json 围栏、前后有说明三种情况；测试 `test_parse_json_output_variants`。
- **训练/测试模板泄漏**：同一模板的图同时出现在 train 和 test 会让分数虚高；`validate_dataset.py` 必须检查模板与图号零重叠。
- **HF 适配器加载失败**：`adapter_config.json` 的 `base_model_name_or_path` 必须指向 `Qwen/Qwen3-VL-4B-Instruct`；上传后做一次 `PeftModel.from_pretrained` 冒烟测试。

---

## 文件结构

```text
D:\workspaces\ValveMind\
  pyproject.toml
  README.md
  .gitignore
  valvemind/
    __init__.py
    schema.py          # Pydantic GT/预测结构
    prompts.py         # 抽取提示词
    generator.py       # 参数化闸阀装配图 + GT
    render.py          # Pillow 绘图原语
    io.py              # JSONL/manifest/SHA256
    metrics.py         # 字段、BOM、尺寸、JSON 合法率
    model.py           # 基座/适配器加载与生成
  scripts/
    __init__.py
    gen_dataset.py     # 生成 data/v1
    validate_dataset.py
    inspect_model.py   # 打印 Qwen3-VL 模块名，确认 LoRA 目标层
    eval.py            # 基座 vs 适配器
    write_train_meta.py
    upload_hf.py
  configs/
    ms_swift_lora.yaml
  app/
    __init__.py
    agent.py           # 抽取 + 校验 + 问答编排
    rules.py           # 确定性校验
    ui.py              # Gradio
  tests/
    test_schema.py
    test_generator.py
    test_dataset.py
    test_metrics.py
    test_rules.py
    test_agent.py
    test_model_card.py
  docs/
    plans/
      2026-12-10-valvemind-lora-demo.md
    specs/
      2026-12-10-valvemind-design.md
    logs/                # 每次训练/问题定位的留档
    model-card.md
    dataset-card.md
    eval-report.md
    interview-notes.md
  data/
    v1/
      images/            # gitignored
      train.jsonl
      dev.jsonl
      test.jsonl
      hard_test.jsonl
      manifest.json
    real-eval/
      v1/
        raw/             # 厂商 PDF，gitignored
        pages/           # 150 DPI PNG，gitignored
        manifest.csv     # URL/日期/SHA256/license_note
        labels.jsonl     # 人工标注子集
  outputs/               # gitignored：适配器、评测、日志
```

---

## 数据与许可

### 训练数据（唯一来源：合成）

- 生成器每次输出 `PNG + GT JSON`；GT 由生成参数直接得到，不靠人标注。
- 规模：train 1,000 / dev 100 / test 100 / hard-test 50。
- 划分：train 用模板 0–7，dev 用模板 8，test 用模板 9；hard-test 用模板 9 加扫描/照片增强。模板与图号零重叠。
- 变化维度：阀门类型（闸阀为主，球/截止/止回/蝶阀作干扰）、DN 50–600、PN 10–100、阀体/阀杆/垫片材料、法兰连接形式、操作方式、BOM 行数与顺序、尺寸标注位置、标题栏布局、字体、线宽、剖面线角度、图幅、旋转/噪声/JPEG/阴影/印章。
- 每张图同时保留清晰版和增强版；增强版只进 hard-test，不混入 train。

### 外部数据（可选，仅评测/参考）

以下来源在 2026-12-10 核验过页面；**“公开可下载”不等于“可用于训练或再分发”**。

| 来源 | 内容（核验结果） | 用途 | 许可/限制 |
|---|---|---|---|
| [YINKE / Flowvalve 资源页](https://flowvalvetech.com/resources/) | 10 份 A3 单页 GA PDF；抽查 API 602 闸阀：剖视图、16 项 BOM、1–16 序号、尺寸表齐全 | **首选真实评测集**，尤其闸阀/截止阀/止回阀 | 页面标 “Website sample · Not for fabrication”，© 2026 YINKE VALVE；无复用许可 |
| [Valvulas Fevisa 资源页](https://valvulasfevisa.com/resources.html) | 9 份目录 + 68 份图纸：球阀 30、闸阀 14、截止阀 12、止回阀 11；PDF 约 0.24–0.65MB；抽查 1 份 150lb 闸阀有剖视、10 项 BOM、1–10 序号 | 扩充真实评测数量 | © 2026；页面无复用许可；其余 67 份内容待逐份确认 |
| [Shinjo Valve 下载页](https://www.shinjovalve.com/catalogue/P2.html) | 22 份 PDF，至少 8 份标题含 “Drawing”；覆盖球/闸/截止/止回/蝶/减压/安全阀 | 补充多阀型版式 | 页面未说明是否含剖视/BOM；© 2016–2026；无复用许可 |
| [NSV Valve 下载中心](https://www.nsvvalve.com/download.html) | 17 份产品目录 PDF；不是工程图 | 参数/版式参考，优先级低 | © 2021；无复用许可；部分文件私有需销售授权 |
| [Babcock Valves 下载页](https://babcockvalves.com/downloads/) | 22 份 datasheet PDF；页面没有工程图/BOM | 参数/标准参考，优先级低 | © 2013–2025；无复用许可 |
| [ASAHI YUKIZAI](https://www.asahi-yukizai.co.jp/en/product_ppm_datasheet/) | Drawings & Manuals + 2D/3D CAD（partcommunity 需注册） | 可选补充，需登录 | © ASAHI YUKIZAI；条款未在页面列出 |
| [Innerscene Drawing Library](https://www.innerscene.com/tools/library/drawings/p-id-symbol-legend-19f6f15c) | 34 个 P&ID 符号，DXF/PDF/SVG；**不是阀门装配图** | 合成 P&ID/符号增广 | CC0，可商用、可修改、可再分发 |
| [Spoolyard（GitHub）](https://github.com/braedonsaunders/spoolyard) | 开源管道轴测图编辑器，生成 BOM/零件号/焊口图；**无阀门装配图数据集** | 学习 BOM 与零件号关联方式 | AGPL-3.0；代码许可，不是数据许可 |
| [Engineering Data Explorer（GitHub）](https://github.com/baldodroid/engineering-data-explorer) | 119 条管道组件结构化参数；不是图纸集 | 参数/标准参考 | All rights reserved；复用需作者许可 |
| MechVQA（HF 搜索 `MechVQA`） | 机械图纸 VQA；不是阀门装配图 | 机械图纸参考/辅助评测 | Apache 2.0；下载前核对 repo id |
| MechVL-4B-RL（ModelScope `xiaofengalg/MechVL-4B-RL`） | 机械图纸基线模型 | 基线对照 | Apache 2.0；不是数据 |
| `lg227210/valve-detection-dataset` | 阀门外观/类型检测 | 定性检查 | CC BY-NC 4.0，非商用；不进训练 |
| `gas-valve-anomaly-dataset` | 阀门异常参考 | 定性检查 | MIT；检测数据，不是装配图 |
| AtomGit 222 类工业阀门数据集 | 阀门类别参考 | 定性参考 | CC BY 4.0；无权重 |
| PID2Graph / PIDQA | P&ID 版式与符号 | 版式参考 | CC BY-SA 4.0 / CC0；不是阀门装配图 |

**许可结论**：厂商 PDF 只做内部评测，**不上传 HF、不再分发、不用于训练**，除非拿到书面许可。真实评测集只保存 `source_url`、`access_date`、`sha256`、`license_note`，不把原 PDF 提交进 git。

### 第一批真实评测集（`data/real-eval/v1/`）

| 项 | 规格 |
|---|---|
| 规模 | 已下载 78 份 / 78 页（YINKE 10 + Fevisa 68，均 1 页）；78 页已全部人工标注 |
| 来源顺序 | YINKE 10 + Fevisa 68 已落盘；Shinjo 8 份 Drawing 可选补充 |
| 处理 | PDF 转 PNG 150 DPI；保留原 PDF 路径与页码；不裁剪、不美化 |
| 标注 | 先标 20–30 页：`drawing_no`、`valve.type`、`DN` 或 `dn_range`、`PN` 或 `pressure_class`、`body_material`、`operator`、`has_section_view`、`has_bom`、`bom_line_count`、前 3 条 BOM（`part_no/description/qty`） |
| 指标 | 字段准确率、BOM 行数误差、BOM 前 3 条 P/R、JSON 合法率；与合成 test 分开报 |
| 用途 | 只做 domain gap 对照；不混入 train，不参与调参 |

`manifest.csv` 已记录每份的来源 URL、SHA256、大小、页数、页面声明、是否人工打开确认和许可备注；`raw/` 与 `pages/` 不提交 git。

当前进度：`labels.jsonl` 已完成 **78 份人工标注**（10 YINKE + 68 Fevisa），每份含字段、BOM 前 3 行、完整 BOM 行数（7–42 行）。Fevisa 68 份为闸阀 14、截止阀 12、止回阀 11、球阀 31，覆盖 Class 150/300/600/800/900/1500/2500；范围图记录 `dn_range`/`pressure_class`，图纸无图号时 `drawing_no` 留空并标 `drawing_no_visible=false`。真实评测集标注已全部完成。

如果拿到某家厂商的书面训练许可，再按 **70% 合成 + 30% 真实** 混合做一次 200–500 页的 SFT，重跑基座 vs LoRA 与真实评测；没有许可就保持纯合成训练。

### 下载命令（可选）

```powershell
# MechVQA（repo id 以 HF 搜索结果为准，先确认许可）
huggingface-cli download XiaofengAlg/MechVQA --repo-type dataset --local-dir data/external/mechvqa

# MechVL-4B-RL（可选参考）
modelscope download --model xiaofengalg/MechVL-4B-RL --local_dir data/external/MechVL-4B-RL
```

外部数据只放 `data/external/`，真实评测 PDF/PNG 只放 `data/real-eval/`；都不写入 `data/v1/`。

---

## 环境搭建

### 本地 Windows（造数、文档、上传）

```powershell
cd D:\workspaces\ValveMind
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip
pip install pillow pydantic pyyaml pytest huggingface_hub
```

本地不需要装 PyTorch；造数只用 Pillow/Pydantic。中文字体优先 `C:\Windows\Fonts\msyh.ttc`，缺失时用 `simhei.ttf`，再缺失则报错而不是画方框。

### AutoDL GPU（训练/评测/demo）

SSH 端口以当前实例为准：1 号机 `33090`，2 号机 `32837`；实例重开后地址/端口可能变化，先按 AutoDL 控制台核对。以下命令以 `33090` 为例。

```bash
cd /root/autodl-tmp
git clone <本仓库地址> ValveMind || true
cd ValveMind
python -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu121
pip install -U transformers accelerate peft ms-swift qwen-vl-utils pillow pydantic gradio huggingface_hub
```

训练数据放 `/root/autodl-tmp/valvemind/`，日志放 `/root/runs/`，不放大文件到 `/root` 系统盘。GPU 开机后先确认：

```bash
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
python -c "import torch; print(torch.cuda.is_available(), torch.cuda.get_device_name(0))"
```

---

## Task 1: 项目骨架与 JSON Schema

**Files:**
- Create: `pyproject.toml`
- Create: `valvemind/__init__.py`
- Create: `scripts/__init__.py`
- Create: `app/__init__.py`
- Create: `valvemind/schema.py`
- Create: `valvemind/prompts.py`
- Create: `tests/test_schema.py`
- Create: `.gitignore`
- Create: `README.md`

**Interfaces:**
- Produces: `ValveSpec`, `BomLine`, `Dimension`, `DrawingGT`（Pydantic 模型）；`EXTRACTION_PROMPT: str`；`drawing_json_schema() -> dict`。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_schema.py
import pytest
from pydantic import ValidationError
from valvemind.schema import DrawingGT
from valvemind.prompts import EXTRACTION_PROMPT


def valid_gt():
    return {
        "drawing_no": "GV-2026-0001",
        "title": "闸阀装配图",
        "project": "PN16 DN150 闸阀",
        "revision": "A",
        "date": "2026-12-10",
        "scale": "1:5",
        "sheet": "1/1",
        "valve": {
            "type": "gate", "dn": 150, "dn_range": None,
            "pn": 16, "pressure_class": None,
            "body_material": "WCB", "trim_material": "13Cr",
            "seat_material": "STELLITE 6",
            "gasket_material": "石墨", "end_connection": "RF",
            "operator": "handwheel", "face_to_face_mm": 280.0,
            "height_mm": 620.0, "design_standard": "GB/T 12234",
            "test_standard": "GB/T 13927",
        },
        "bom": [
            {"item": 1, "part_no": "GV-001", "description": "阀体",
             "material": "WCB", "qty": 1, "remark": None},
        ],
        "dimensions": [
            {"name": "L", "nominal_mm": 280.0, "tolerance": "±2"},
        ],
        "notes": ["未注公差按 GB/T 1804-m"],
    }


def test_schema_accepts_valid_gt():
    gt = DrawingGT.model_validate(valid_gt())
    assert gt.valve.dn == 150
    assert gt.bom[0].part_no == "GV-001"


def test_schema_rejects_unknown_valve_type():
    data = valid_gt()
    data["valve"]["type"] = "needle"
    with pytest.raises(ValidationError):
        DrawingGT.model_validate(data)


def test_prompt_requires_json_and_null():
    assert "JSON" in EXTRACTION_PROMPT
    assert "null" in EXTRACTION_PROMPT
    assert "不要编造" in EXTRACTION_PROMPT
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/test_schema.py -v`
Expected: FAIL，`ModuleNotFoundError: No module named 'valvemind'`。

- [ ] **Step 3: 实现 schema 与提示词**

`pyproject.toml`：

```toml
[project]
name = "valvemind"
version = "0.1.0"
requires-python = ">=3.10"
dependencies = ["pillow", "pydantic>=2", "pyyaml", "huggingface_hub", "pytest"]

[project.optional-dependencies]
gpu = ["torch", "transformers", "accelerate", "peft", "qwen-vl-utils", "gradio", "ms-swift"]

[tool.pytest.ini_options]
pythonpath = ["."]
testpaths = ["tests"]
```

先创建空的 `valvemind/__init__.py`、`scripts/__init__.py`、`app/__init__.py`，保证测试与脚本都能按包导入。

`valvemind/schema.py` 定义：

```python
from typing import Literal
from pydantic import BaseModel, ConfigDict

ValveType = Literal["gate", "ball", "globe", "check", "butterfly", "plug"]
EndConnection = Literal["RF", "RTJ", "BW", "SW", "NPT", "WAFER"]
Operator = Literal[
    "handwheel", "gear", "pneumatic", "electric", "automatic",
    "lever", "lever / gear", "handwheel / wrench",
]


class ValveSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: ValveType | None
    dn: int | None
    dn_range: str | None
    pn: int | None
    pressure_class: str | None
    body_material: str | None
    trim_material: str | None
    seat_material: str | None
    gasket_material: str | None
    end_connection: EndConnection | None
    operator: Operator | None
    face_to_face_mm: float | None
    height_mm: float | None
    design_standard: str | None
    test_standard: str | None


class BomLine(BaseModel):
    model_config = ConfigDict(extra="forbid")
    item: int
    part_no: str
    description: str
    material: str | None
    qty: int
    remark: str | None


class Dimension(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    nominal_mm: float
    tolerance: str | None


class DrawingGT(BaseModel):
    model_config = ConfigDict(extra="forbid")
    drawing_no: str
    title: str
    project: str | None
    revision: str
    date: str
    scale: str
    sheet: str
    valve: ValveSpec
    bom: list[BomLine]
    dimensions: list[Dimension]
    notes: list[str]


def drawing_json_schema() -> dict:
    return DrawingGT.model_json_schema()
```

`valvemind/prompts.py`：

```python
EXTRACTION_PROMPT = """你是阀门图纸抽取助手。只看图和问题，输出一个 JSON 对象。
不要 Markdown，不要解释，不要输出 JSON 以外的文字。
字段：drawing_no, title, project, revision, date, scale, sheet,
valve{type,dn,dn_range,pn,pressure_class,body_material,trim_material,seat_material,
gasket_material,end_connection,operator,face_to_face_mm,height_mm,
design_standard,test_standard},
bom[{item,part_no,description,material,qty,remark}],
dimensions[{name,nominal_mm,tolerance}], notes[]。
看不到的字段用 null，不要编造。type 只能是 gate/ball/globe/check/butterfly/plug。
end_connection 只能是 RF/RTJ/BW/SW/NPT/WAFER。
单一公称尺寸填 dn；图纸给尺寸范围时填 dn_range，dn 用 null。
PN 填 pn；ASME Class 填 pressure_class。两者都看不到就都用 null。
"""
```

`.gitignore` 至少忽略：

```gitignore
.venv/
__pycache__/
outputs/
data/*/images/
data/external/
data/real-eval/
*.safetensors
*.pt
*.log
```

- [ ] **Step 4: 运行测试确认通过**

Run: `pytest tests/test_schema.py -v`
Expected: 3 passed。

- [ ] **Step 5: 提交**

```bash
git add pyproject.toml valvemind tests/test_schema.py .gitignore README.md
git commit -m "feat(valvemind): add drawing schema and extraction prompt"
```

---

## Task 2: 参数化闸阀装配图生成器

**Files:**
- Create: `valvemind/render.py`
- Create: `valvemind/generator.py`
- Create: `tests/test_generator.py`

**Interfaces:**
- Produces: `generate_drawing(seed: int, template: int, scan: bool = False) -> tuple[Image.Image, DrawingGT]`；`save_drawing(image: Image.Image, gt: DrawingGT, image_path: Path, gt_path: Path) -> None`。
- 常量：`IMAGE_SIZE = (2400, 1600)`、`VALVE_DNS`、`VALVE_PNS`、`BODY_MATERIALS`、`TRIM_MATERIALS`、`GASKETS`、`END_CONNECTIONS`、`OPERATORS`。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_generator.py
from PIL import Image
from valvemind.generator import generate_drawing, IMAGE_SIZE


def test_generator_returns_valid_gt_and_image():
    image, gt = generate_drawing(seed=7, template=0)
    assert isinstance(image, Image.Image)
    assert image.size == IMAGE_SIZE
    assert gt.valve.type in {"gate", "ball", "globe", "check", "butterfly"}
    assert 50 <= gt.valve.dn <= 600
    assert 10 <= gt.valve.pn <= 100
    assert 8 <= len(gt.bom) <= 14
    assert 4 <= len(gt.dimensions) <= 8
    assert all(line.qty > 0 for line in gt.bom)


def test_generator_is_deterministic():
    image_a, gt_a = generate_drawing(seed=11, template=2)
    image_b, gt_b = generate_drawing(seed=11, template=2)
    assert image_a.tobytes() == image_b.tobytes()
    assert gt_a.model_dump() == gt_b.model_dump()


def test_generator_varies_by_seed():
    _, gt_a = generate_drawing(seed=1, template=0)
    _, gt_b = generate_drawing(seed=2, template=0)
    assert gt_a.drawing_no != gt_b.drawing_no
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/test_generator.py -v`
Expected: FAIL，`ImportError`。

- [ ] **Step 3: 实现生成器**

`render.py` 提供原语：

- `load_cjk_font(size: int) -> ImageFont.FreeTypeFont`：按 `C:/Windows/Fonts/msyh.ttc` → `simhei.ttf` → Linux `NotoSansCJK-Regular.ttc` 顺序查找，找不到抛 `RuntimeError`。
- `draw_frame(draw, size)`：图框、分区标记 A–D/1–8。
- `draw_title_block(draw, gt, layout)`：右下角标题栏，含图号、名称、材料、比例、图幅、日期、设计/审核。
- `draw_revision_table(draw, gt, layout)`：版本、日期、说明。
- `draw_bom_table(draw, gt, layout)`：序号、零件号、名称、材料、数量、备注。
- `draw_notes(draw, gt, layout)`：技术要求。
- `draw_gate_valve_section(draw, gt, layout)`：主视图剖面，含阀体、阀盖、阀杆、闸板、手轮、法兰、螺栓、剖面线、中心线。
- `draw_top_view(draw, gt, layout)`：俯视图。
- `draw_dimensions(draw, gt, layout)`：L/H/D/D1/b/f 尺寸线与箭头。
- `draw_callouts(draw, gt, layout)`：零件序号引线。
- `apply_scan_effects(image, rng, strength)`：旋转 ±1.5°、高斯模糊、JPEG、噪声、阴影、印章。

`generator.py`：

- `build_gt(rng, template) -> DrawingGT`：按 DN/PN 查表得到 face-to-face 和高度，加 ±5 mm 抖动；BOM 由零件模板生成；图号 `GV-2026-{rng.randint(1, 9999):04d}`。
- `render_drawing(gt, rng, template, scan=False) -> Image.Image`：A3 横版 2400×1600，白底黑线；按模板选择标题栏/BOM/视图位置。
- `generate_drawing(seed, template, scan=False)`：`rng = random.Random(seed)`；`build_gt` → `render_drawing`；`scan=True` 时再调 `apply_scan_effects`；返回 `(image, gt)`。
- `save_drawing`：PNG + `gt.model_dump_json(indent=2)`。

闸阀剖面不用追求工程级精确，但要满足：法兰、阀体、阀盖、阀杆、闸板、手轮、剖面线、中心线、尺寸线、零件序号都能被看出；文字字号不小于 22px（2400×1600 画布）。

- [ ] **Step 4: 运行测试确认通过**

Run: `pytest tests/test_generator.py -v`
Expected: 3 passed。

- [ ] **Step 5: 人工看一张图**

```powershell
python -c "from valvemind.generator import generate_drawing; from pathlib import Path; img, gt = generate_drawing(7, 0); Path('outputs/samples').mkdir(parents=True, exist_ok=True); img.save('outputs/samples/sample-7-0.png'); print(gt.model_dump_json(indent=2))"
```

检查：中文不是方框；标题栏、BOM、尺寸、序号可读；没有文字重叠到无法辨认。

- [ ] **Step 6: 提交**

```bash
git add valvemind/render.py valvemind/generator.py tests/test_generator.py
git commit -m "feat(valvemind): add parametric gate valve drawing generator"
```

---

## Task 3: 数据集生成、划分与校验

**Files:**
- Create: `valvemind/io.py`
- Create: `scripts/gen_dataset.py`
- Create: `scripts/validate_dataset.py`
- Create: `tests/test_dataset.py`

**Interfaces:**
- Produces: `build_dataset(out_dir: Path, train: int, dev: int, test: int, hard_test: int, seed: int) -> dict`；`validate_dataset(out_dir: Path) -> list[str]`；`sha256_file(path: Path) -> str`；`write_jsonl(path: Path, rows: list[dict]) -> None`；`iter_jsonl(path: Path) -> Iterator[dict]`。
- JSONL 行格式：`{"id": str, "image": str, "template": int, "seed": int, "gt": dict, "messages": [{"role": "user", "content": "<image>..."}, {"role": "assistant", "content": "..."}]}`。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_dataset.py
import json
from pathlib import Path

from scripts.gen_dataset import build_dataset
from scripts.validate_dataset import validate_dataset


def test_build_dataset_splits_by_template(tmp_path):
    manifest = build_dataset(tmp_path, train=4, dev=2, test=2, hard_test=1, seed=42)
    assert manifest["counts"] == {"train": 4, "dev": 2, "test": 2, "hard_test": 1}
    train = [json.loads(x) for x in (tmp_path / "train.jsonl").read_text(encoding="utf-8").splitlines()]
    test = [json.loads(x) for x in (tmp_path / "test.jsonl").read_text(encoding="utf-8").splitlines()]
    assert {r["template"] for r in train}.isdisjoint({r["template"] for r in test})


def test_validate_dataset_reports_no_errors(tmp_path):
    build_dataset(tmp_path, train=4, dev=2, test=2, hard_test=1, seed=42)
    assert validate_dataset(tmp_path) == []


def test_validate_dataset_detects_duplicate_drawing_no(tmp_path):
    build_dataset(tmp_path, train=4, dev=2, test=2, hard_test=1, seed=42)
    rows = [json.loads(x) for x in (tmp_path / "test.jsonl").read_text(encoding="utf-8").splitlines()]
    rows[1]["gt"]["drawing_no"] = rows[0]["gt"]["drawing_no"]
    (tmp_path / "test.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
    errors = validate_dataset(tmp_path)
    assert any("duplicate drawing_no" in e for e in errors)
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/test_dataset.py -v`
Expected: FAIL，`ModuleNotFoundError: scripts.gen_dataset`。

- [ ] **Step 3: 实现生成与校验**

`io.py`：`sha256_file`、`write_jsonl`、`iter_jsonl`（逐行 `json.loads`，空行跳过）。

`gen_dataset.py`：

- CLI：`--out data/v1 --train 1000 --dev 100 --test 100 --hard-test 50 --seed 20261210`。
- 训练模板：`range(0, 8)`；dev 模板 `8`；test 模板 `9`；hard-test 用模板 `9` 且 `scan=True`。
- 每个 split 的图号加前缀 `TR-`/`DV-`/`TE-`/`HD-`，避免跨 split 重复。
- 写 `manifest.json`：`counts`、`templates`、`seed`、`generator_version`、`git_commit`、`command`、`files`（相对路径 → SHA256）、`created_at`。
- 图像保存为 PNG；hard-test 可保存 JPEG 质量 85。

`validate_dataset.py` 检查：

1. 四个 JSONL 存在且行数匹配 manifest。
2. 每行 `gt` 能通过 `DrawingGT.model_validate`。
3. `drawing_no` 全局唯一。
4. train/dev/test/hard-test 的模板集合两两不相交（hard-test 模板必须等于 test 模板，但图号不同；单独允许）。
5. 图像文件存在且 SHA256 与 manifest 一致。
6. BOM：`qty > 0`、`item` 唯一、`part_no` 唯一。
7. 尺寸：`nominal_mm > 0`，数量 4–8。
8. 训练/测试图像 SHA256 零重叠。

输出 `errors: list[str]`；每项检查都执行并累积错误，不提前返回；CLI 打印并 `exit(1)` 如果有错。

- [ ] **Step 4: 运行测试确认通过**

Run: `pytest tests/test_dataset.py -v`
Expected: 3 passed。

- [ ] **Step 5: 生成正式数据并校验**

```powershell
python -m scripts.gen_dataset --out data\v1 --train 1000 --dev 100 --test 100 --hard-test 50 --seed 20261210
python -m scripts.validate_dataset --data data\v1
```

Expected: `errors=0`，manifest 记录 1,250 行。

- [ ] **Step 6: 提交（只提交 JSONL 与 manifest，不提交图片）**

图片在 `.gitignore` 里；新机器用同一 `--seed` 重新生成即可复现相同的图片 SHA。README 必须写清这一点，避免别人 clone 后直接跑 `validate_dataset.py` 报图片缺失。

```bash
git add valvemind/io.py scripts/gen_dataset.py scripts/validate_dataset.py tests/test_dataset.py data/v1/*.jsonl data/v1/manifest.json
git commit -m "feat(valvemind): generate and validate synthetic dataset"
```

---

## Task 4: 评测指标与解析器

**Files:**
- Create: `valvemind/metrics.py`
- Create: `tests/test_metrics.py`

**Interfaces:**
- Produces:
  - `parse_json_output(text: str) -> dict | None`
  - `field_value(data: dict, dotted: str) -> object`
  - `field_accuracy(pred: dict, gt: dict, fields: list[str]) -> dict[str, bool]`
  - `bom_scores(pred: list[dict], gt: list[dict]) -> dict[str, float]`
  - `dimension_scores(pred: list[dict], gt: list[dict]) -> dict[str, float]`
  - `aggregate(rows: list[dict]) -> dict`

- [ ] **Step 1: 写失败测试**

```python
# tests/test_metrics.py
from valvemind.metrics import (
    parse_json_output, field_accuracy, bom_scores, dimension_scores,
)


def test_parse_json_output_variants():
    assert parse_json_output('{"a": 1}') == {"a": 1}
    assert parse_json_output('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json_output('结果如下：\n{"a": 1}\n完成') == {"a": 1}
    assert parse_json_output("not json") is None


def test_field_accuracy_normalizes():
    pred = {"valve": {"dn": 150, "pn": "16"}}
    gt = {"valve": {"dn": 150, "pn": 16}}
    result = field_accuracy(pred, gt, ["valve.dn", "valve.pn"])
    assert result == {"valve.dn": True, "valve.pn": True}


def test_bom_scores_exact_match():
    gt = [
        {"item": 1, "part_no": "GV-001", "description": "阀体", "material": "WCB", "qty": 1, "remark": None},
        {"item": 2, "part_no": "GV-002", "description": "阀盖", "material": "WCB", "qty": 1, "remark": None},
    ]
    scores = bom_scores(gt, gt)
    assert scores["precision"] == 1.0
    assert scores["recall"] == 1.0
    assert scores["f1"] == 1.0
    assert scores["qty_accuracy"] == 1.0


def test_bom_precision_penalizes_invented_lines():
    gt = [{"item": 1, "part_no": "GV-001", "description": "阀体", "material": "WCB", "qty": 1, "remark": None}]
    pred = gt + [{"item": 9, "part_no": "GV-999", "description": "不存在", "material": None, "qty": 1, "remark": None}]
    scores = bom_scores(pred, gt)
    assert scores["precision"] == 0.5
    assert scores["recall"] == 1.0


def test_dimension_scores_tolerance():
    gt = [{"name": "L", "nominal_mm": 280.0, "tolerance": "±2"}]
    pred = [{"name": "L", "nominal_mm": 281.0, "tolerance": "±2"}]
    scores = dimension_scores(pred, gt)
    assert scores["exact_within_1mm"] == 1.0
    assert scores["mae_mm"] == 1.0
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/test_metrics.py -v`
Expected: FAIL，`ImportError`。

- [ ] **Step 3: 实现指标**

- `parse_json_output`：先 `json.loads`；失败则用正则提取 ```json 围栏；再失败则找第一个 `{` 和最后一个 `}` 切片；仍失败返回 `None`。
- `field_accuracy`：按点路径取值；数字统一成 `float`，字符串去空格/大小写，`None` 与缺失都视为 `None`；相等记 `True`。
- `bom_scores`：以 `part_no` 为键（缺失时用 `description` 规范化）；`precision = matched / len(pred)`，`recall = matched / len(gt)`，`f1` 调和平均；`qty_accuracy` 在匹配行上算 `qty` 完全相等的比例。
- `dimension_scores`：以 `name` 为键；`exact_within_1mm` 统计 `abs(pred-gt) <= 1.0`；`mae_mm` 为平均绝对误差；缺失记错。
- `aggregate`：对 `predictions.jsonl` 的行求平均，输出 `json_valid`、`field_accuracy`（按字段平均）、`bom`、`dimensions`、`hallucination_rate`、`latency_ms_mean`。`hallucination_rate` 定义为“GT 为 `null` 但预测非 `null` 的字段数 / GT 为 `null` 的字段总数”，外加 BOM 中不在 GT 的 `part_no` 行数 / 预测 BOM 行数，取两者平均。

- [ ] **Step 4: 运行测试确认通过**

Run: `pytest tests/test_metrics.py -v`
Expected: 5 passed。

- [ ] **Step 5: 提交**

```bash
git add valvemind/metrics.py tests/test_metrics.py
git commit -m "feat(valvemind): add extraction metrics and JSON parser"
```

---

## Task 5: 模型加载与基座零样本评测

**Files:**
- Create: `valvemind/model.py`
- Create: `scripts/inspect_model.py`
- Create: `scripts/eval.py`
- Create: `tests/test_model_smoke.py`

**Interfaces:**
- Produces:
  - `load_model(base_id: str, adapter_path: str | None = None) -> tuple[object, object]`（model, processor）
  - `extract_from_image(image: Image.Image, model, processor, max_new_tokens: int = 1024) -> str`

- [ ] **Step 1: 写失败测试（默认跳过，GPU 环境手动开）**

```python
# tests/test_model_smoke.py
import os
import pytest
from PIL import Image

pytestmark = pytest.mark.skipif(
    os.environ.get("VALVE_VLM_GPU_TEST") != "1",
    reason="set VALVE_VLM_GPU_TEST=1 on a GPU machine",
)


def test_model_can_load_and_generate_one_image():
    from valvemind.model import load_model, extract_from_image
    model, processor = load_model("Qwen/Qwen3-VL-4B-Instruct")
    image = Image.new("RGB", (640, 480), "white")
    text = extract_from_image(image, model, processor, max_new_tokens=16)
    assert isinstance(text, str)
```

- [ ] **Step 2: 运行测试确认跳过/失败**

Run: `pytest tests/test_model_smoke.py -v`
Expected: SKIPPED（本地无 GPU）。

- [ ] **Step 3: 实现模型加载与生成**

`model.py`：

- `load_model`：`AutoProcessor.from_pretrained(base_id)`；`AutoModelForImageTextToText.from_pretrained(base_id, dtype="bfloat16", device_map="auto")`；如果 `adapter_path` 存在，`PeftModel.from_pretrained(model, adapter_path)`；`model.eval()`。
- `extract_from_image`：把 PIL 图存临时文件或直接构造 `messages=[{"role":"user","content":[{"type":"image","image":image},{"type":"text","text":EXTRACTION_PROMPT}]}]`；`processor.apply_chat_template(..., add_generation_prompt=True)`；`qwen_vl_utils.process_vision_info`；`model.generate(..., do_sample=False)`；解码后只返回新 token。
- `inspect_model.py`：打印 `model.named_modules()` 中带 `q_proj`/`v_proj`/`visual` 的模块名，用于确认 LoRA 目标层；输出到 stdout。

`eval.py`：

- CLI：`--data data/v1/test.jsonl --base Qwen/Qwen3-VL-4B-Instruct --adapter outputs/lora-adapter --out outputs/eval --limit 0`。
- 逐行读图、生成、解析；写 `predictions.jsonl`（含 `id`、`raw`、`pred`、`gt`、`latency_ms`）；调用 `aggregate` 写 `summary.json`。
- `--limit 20` 用于快速冒烟。

- [ ] **Step 4: 在 GPU 上跑基座 20 张**

```bash
python -m scripts.eval \
  --data /root/autodl-tmp/valvemind/data/v1/test.jsonl \
  --root /root/autodl-tmp/valvemind \
  --base Qwen/Qwen3-VL-4B-Instruct \
  --out /root/autodl-tmp/valvemind/outputs/eval-base \
  --limit 20
```

Expected: `summary.json` 中 `json_valid` 有数值（基座可能较低）；`predictions.jsonl` 有 20 行原始输出。

- [ ] **Step 5: 提交**

```bash
git add valvemind/model.py scripts/inspect_model.py scripts/eval.py tests/test_model_smoke.py
git commit -m "feat(valvemind): add model loading and baseline evaluation"
```

---

## Task 6: LoRA 训练冒烟（10 步）

**Files:**
- Create: `configs/ms_swift_lora.yaml`
- Create: `scripts/run_train.sh`
- Create: `scripts/write_train_meta.py`

**Interfaces:**
- Produces: `configs/ms_swift_lora.yaml`（ms-swift SFT 配置）；`run_train.sh <config> <mini|full>`；`write_train_meta.py --out <adapter_dir> --started-at <iso> --steps <n> --final-loss <float>`。

- [ ] **Step 1: 写冒烟测试脚本**

`scripts/run_train.sh`：

```bash
#!/usr/bin/env bash
set -euo pipefail
CONFIG="${1:?config path}"
MODE="${2:-mini}"
NAME="valvemind-${MODE}"
LOG="/root/runs/${NAME}.log"
mkdir -p /root/runs
STARTED_AT="$(date -Iseconds)"
echo "started_at=${STARTED_AT}" | tee "${LOG}"
nohup swift sft --config "${CONFIG}" > "${LOG}" 2>&1 &
PID=$!
echo "pid=${PID}" | tee -a "${LOG}"
sleep 30
if ! kill -0 "${PID}" 2>/dev/null; then
  echo "training process died within 30s; check ${LOG}" >&2
  exit 1
fi
if ! grep -qE "step|loss|it/s|epoch" "${LOG}"; then
  echo "no progress log within 30s; check ${LOG}" >&2
  exit 1
fi
echo "training started; tail -f ${LOG}"
```

`configs/ms_swift_lora.yaml`（先按 ms-swift 的实际参数名校对；不同版本字段名可能不同）：

```yaml
model: Qwen/Qwen3-VL-4B-Instruct
train_type: lora
dataset: /root/autodl-tmp/valvemind/data/train.jsonl
val_dataset: /root/autodl-tmp/valvemind/data/dev.jsonl
num_train_epochs: 2
per_device_train_batch_size: 1
gradient_accumulation_steps: 16
learning_rate: 1.0e-4
lr_scheduler_type: cosine
warmup_ratio: 0.03
lora_rank: 32
lora_alpha: 64
lora_dropout: 0.05
target_modules: [q_proj, k_proj, v_proj, o_proj, gate_proj, up_proj, down_proj]
freeze_vit: true
max_length: 4096
bf16: true
gradient_checkpointing: true
logging_steps: 10
save_steps: 200
eval_steps: 200
save_total_limit: 2
output_dir: /root/autodl-tmp/valvemind/outputs/lora-mini
report_to: none
```

冒烟时把 `dataset`/`val_dataset` 换成 `mini-train.jsonl`/`mini-dev.jsonl`（各 20 行），`num_train_epochs: 1`，`output_dir` 换 `lora-mini`。

- [ ] **Step 2: 在 GPU 上跑 10 步**

```bash
cd /root/autodl-tmp/ValveMind
bash scripts/run_train.sh configs/ms_swift_lora.yaml mini
tail -n 20 /root/runs/valvemind-mini.log
```

Expected: 日志出现 `step=10` 左右；`/root/autodl-tmp/valvemind/outputs/lora-mini/` 有 `adapter_config.json` 和 `adapter_model.safetensors`。

- [ ] **Step 3: 写训练 meta**

`write_train_meta.py` 读取参数并写 `<adapter_dir>/training_meta.json`：

```json
{
  "started_at": "2026-12-10T18:00:00+08:00",
  "finished_at": "2026-12-10T18:05:00+08:00",
  "steps": 10,
  "final_loss": 2.31,
  "data_sha256": "...",
  "init": "Qwen/Qwen3-VL-4B-Instruct",
  "deployment": false
}
```

- [ ] **Step 4: 提交配置与脚本**

```bash
git add configs/ms_swift_lora.yaml scripts/run_train.sh scripts/write_train_meta.py
git commit -m "feat(valvemind): add LoRA training config and smoke runner"
```

---

## Task 7: 正式 LoRA 训练与适配器导出

**Files:**
- Modify: `configs/ms_swift_lora.yaml`（full 数据、2 epoch、`output_dir` 改 `lora-adapter`）
- Create: `scripts/package_data.sh`
- Create: `outputs/lora-adapter/`（GPU 产物，下载回本地，gitignored）

**Interfaces:**
- Consumes: Task 3 的 `data/v1/`；Task 6 的配置与 runner。
- Produces: `outputs/lora-adapter/adapter_config.json`、`adapter_model.safetensors`、`training_meta.json`、`outputs/train.log`。

- [ ] **Step 1: 打包并上传数据到 GPU**

```powershell
cd D:\workspaces\ValveMind
tar -cJf valvemind-v1.tar.xz -C data\v1 .
scp -P 33090 valvemind-v1.tar.xz root@connect.cqa1.seetacloud.com:/root/autodl-tmp/
```

远程：

```bash
mkdir -p /root/autodl-tmp/valvemind/data
tar -xJf /root/autodl-tmp/valvemind-v1.tar.xz -C /root/autodl-tmp/valvemind/data
ls /root/autodl-tmp/valvemind/data | head
```

解压后路径必须是 `/root/autodl-tmp/valvemind/data/train.jsonl`，与 config 里的 `dataset` 一致。

- [ ] **Step 2: 启动正式训练**

```bash
cd /root/autodl-tmp/ValveMind
# 把 config 里的 output_dir 改为 lora-adapter，dataset 指向正式数据
bash scripts/run_train.sh configs/ms_swift_lora.yaml full
tail -n 5 /root/runs/valvemind-full.log
nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader
```

30 秒内必须看到进程还活着且日志出现进度行（`step`/`loss`/`it/s`）；否则当场查日志，不允许“等等看”。

- [ ] **Step 3: 训练中检查**

每 10 分钟：

```bash
tail -n 5 /root/runs/valvemind-full.log
grep -c "step=" /root/runs/valvemind-full.log
```

Expected: loss 总体下降；若 200 步内 loss 不降或出现 NaN，停止并查学习率/数据/精度。

- [ ] **Step 4: 结束后写 meta 并下载适配器**

```bash
python -m scripts.write_train_meta \
  --out /root/autodl-tmp/valvemind/outputs/lora-adapter \
  --started-at "$(head -n 1 /root/runs/valvemind-full.log | cut -d= -f2-)" \
  --steps "$(grep -o 'step=[0-9]*' /root/runs/valvemind-full.log | tail -n1 | cut -d= -f2)" \
  --final-loss "$(grep -o 'loss=[0-9.]*' /root/runs/valvemind-full.log | tail -n1 | cut -d= -f2)"
tar -cJf /root/autodl-tmp/lora-adapter.tar.xz -C /root/autodl-tmp/valvemind/outputs lora-adapter
```

本地：

```powershell
scp -P 33090 root@connect.cqa1.seetacloud.com:/root/autodl-tmp/lora-adapter.tar.xz .
tar -xJf lora-adapter.tar.xz -C outputs
```

确认 `adapter_config.json` 里 `base_model_name_or_path` 是 `Qwen/Qwen3-VL-4B-Instruct`，`adapter_model.safetensors` 大小约 100–300MB。

- [ ] **Step 5: 留档**

写 `docs/logs/2026-12-10-valvemind-lora-training.md`，必填：数据行数、batch、steps、epoch（`steps × batch ÷ 行数`）、初始化、输出目录、回放比例（本项目纯领域，无文本回放，写明“不适用”）、六能力矩阵“不适用（独立 VLM 实验线）”、代码测试通过/推理能力通过分开写、日志路径、`started_at`/`finished_at`、最终 loss、适配器 SHA256。

- [ ] **Step 6: 提交日志与配置（不提交适配器）**

```bash
git add configs/ms_swift_lora.yaml scripts/package_data.sh docs/logs/2026-12-10-valvemind-lora-training.md
git commit -m "feat(valvemind): train and export valve LoRA adapter"
```

---

## Task 8: 基座 vs LoRA 评测与错误分析

**Files:**
- Modify: `scripts/eval.py`（确保支持 `--adapter` 与 `--out`）
- Create: `docs/eval-report.md`
- Create: `outputs/eval/`（gitignored）

**Interfaces:**
- Consumes: Task 5 的 `eval.py`；Task 7 的适配器。
- Produces: `outputs/eval-base/summary.json`、`outputs/eval-lora/summary.json`、`outputs/eval-hard-base/summary.json`、`outputs/eval-hard-lora/summary.json`、`outputs/eval-real-base/summary.json`、`outputs/eval-real-lora/summary.json`、各自的 `predictions.jsonl`、`docs/eval-report.md`。

- [ ] **Step 1: 跑基座**

```bash
python -m scripts.eval \
  --data /root/autodl-tmp/valvemind/data/v1/test.jsonl \
  --root /root/autodl-tmp/valvemind \
  --base Qwen/Qwen3-VL-4B-Instruct \
  --out /root/autodl-tmp/valvemind/outputs/eval-base
```

- [ ] **Step 2: 跑 LoRA**

```bash
python -m scripts.eval \
  --data /root/autodl-tmp/valvemind/data/v1/test.jsonl \
  --root /root/autodl-tmp/valvemind \
  --base Qwen/Qwen3-VL-4B-Instruct \
  --adapter /root/autodl-tmp/valvemind/outputs/lora-adapter \
  --out /root/autodl-tmp/valvemind/outputs/eval-lora
```

- [ ] **Step 3: 跑 hard-test**

```bash
python -m scripts.eval \
  --data /root/autodl-tmp/valvemind/data/v1/hard_test.jsonl \
  --root /root/autodl-tmp/valvemind \
  --base Qwen/Qwen3-VL-4B-Instruct \
  --out /root/autodl-tmp/valvemind/outputs/eval-hard-base
python -m scripts.eval \
  --data /root/autodl-tmp/valvemind/data/v1/hard_test.jsonl \
  --root /root/autodl-tmp/valvemind \
  --base Qwen/Qwen3-VL-4B-Instruct \
  --adapter /root/autodl-tmp/valvemind/outputs/lora-adapter \
  --out /root/autodl-tmp/valvemind/outputs/eval-hard-lora
```

- [ ] **Step 4: 跑真实图纸对照集（有则跑，无则记录未做）**

先把 `data/real-eval/v1/` 打包上传到 `/root/autodl-tmp/valvemind/data/real-eval/`。没有许可或尚未准备就跳过，报告必须写“真实集未评测”，不能拿合成分数代替。

```bash
python -m scripts.eval \
  --data /root/autodl-tmp/valvemind/data/real-eval/v1/eval.jsonl \
  --root /root/autodl-tmp/valvemind \
  --base Qwen/Qwen3-VL-4B-Instruct \
  --out /root/autodl-tmp/valvemind/outputs/eval-real-base
python -m scripts.eval \
  --data /root/autodl-tmp/valvemind/data/real-eval/v1/eval.jsonl \
  --root /root/autodl-tmp/valvemind \
  --base Qwen/Qwen3-VL-4B-Instruct \
  --adapter /root/autodl-tmp/valvemind/outputs/lora-adapter \
  --out /root/autodl-tmp/valvemind/outputs/eval-real-lora
```

真实集 78 页均有人工标注（10 YINKE + 68 Fevisa）；BOM 只标了前 3 行，`bom_scope=first3` 限定只比较预测前 3 行。报告字段准确率、BOM 行数误差、BOM 前 3 条 P/R，并附定性失败案例。

- [ ] **Step 5: 写报告**

`docs/eval-report.md` 必须包含：

| 指标 | 基座 | LoRA | 说明 |
|---|---:|---:|---|
| JSON 合法率 | | | 解析成功 / 总数 |
| 字段平均准确率 | | | drawing_no/title/valve.* |
| BOM precision / recall / F1 | | | 以 part_no 匹配 |
| BOM 数量准确率 | | | 匹配行上 qty 相等 |
| 尺寸 1mm 内命中率 | | | L/H/D 等 |
| 幻觉率 | | | GT null 却填值 + 编造 BOM 行 |
| 平均延迟 ms | | | batch 1，4090D |

另附：

- **真实图纸对照表**：标注页数、字段准确率、BOM 行数误差、典型失败（小字、扫描、非闸阀）。
- 每类错误 3 个原始例子（图号 + 期望 + 预测 + 原始输出路径）。
- 分模板准确率（模板 9 是否明显低于 0–7）。
- 结论：合成清晰图 vs hard-test vs 真实图纸的差距；能否声称“学会抽取”，不能声称“真实图纸可用”。

- [ ] **Step 6: 下载评测产物到本地**

```powershell
scp -P 33090 -r root@connect.cqa1.seetacloud.com:/root/autodl-tmp/valvemind/outputs/eval-lora outputs\
scp -P 33090 -r root@connect.cqa1.seetacloud.com:/root/autodl-tmp/valvemind/outputs/eval-base outputs\
scp -P 33090 -r root@connect.cqa1.seetacloud.com:/root/autodl-tmp/valvemind/outputs/eval-real outputs\
```

- [ ] **Step 7: 提交报告（不提交 predictions 大文件，保留路径）**

```bash
git add docs/eval-report.md
git commit -m "docs(valvemind): add base vs LoRA evaluation report"
```

---

## Task 9: Agent 校验规则

**Files:**
- Create: `app/rules.py`
- Create: `tests/test_rules.py`

**Interfaces:**
- Produces: `validate_extraction(data: dict) -> list[str]`，返回人类可读的中文警告列表；空列表表示通过。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_rules.py
from app.rules import validate_extraction


def valid_data():
    return {
        "drawing_no": "GV-2026-0001", "title": "闸阀装配图",
        "valve": {"type": "gate", "dn": 150, "pn": 16,
                  "body_material": "WCB", "trim_material": "13Cr",
                  "end_connection": "RF", "operator": "handwheel",
                  "face_to_face_mm": 280.0, "height_mm": 620.0},
        "bom": [{"item": 1, "part_no": "GV-001", "description": "阀体",
                 "material": "WCB", "qty": 1, "remark": None}],
        "dimensions": [{"name": "L", "nominal_mm": 280.0, "tolerance": "±2"}],
        "notes": [],
    }


def test_validate_accepts_valid_data():
    assert validate_extraction(valid_data()) == []


def test_validate_flags_missing_dn():
    data = valid_data()
    data["valve"]["dn"] = None
    assert any("DN" in w for w in validate_extraction(data))


def test_validate_flags_duplicate_part_no():
    data = valid_data()
    data["bom"].append({"item": 2, "part_no": "GV-001", "description": "重复",
                        "material": None, "qty": 1, "remark": None})
    assert any("零件号" in w for w in validate_extraction(data))


def test_validate_flags_negative_qty():
    data = valid_data()
    data["bom"][0]["qty"] = 0
    assert any("数量" in w for w in validate_extraction(data))
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/test_rules.py -v`
Expected: FAIL，`ModuleNotFoundError: app.rules`。

- [ ] **Step 3: 实现校验**

规则：

1. `drawing_no`、`title`、`valve.type`、`valve.dn`、`valve.pn`、`bom` 非空；缺失逐条警告。
2. `50 <= dn <= 600`；`10 <= pn <= 100`；越界警告。
3. `face_to_face_mm`、`height_mm` 若存在必须 `> 0`。
4. BOM 每条 `qty > 0`；`item` 唯一；`part_no` 唯一；`part_no` 非空。
5. 尺寸 `nominal_mm > 0`。
6. 统计 `null` 字段数量，超过 8 个给一条“字段缺失较多”的警告。

注意：只做一致性检查，不替模型计算答案，不根据题型路由。

- [ ] **Step 4: 运行测试确认通过**

Run: `pytest tests/test_rules.py -v`
Expected: 4 passed。

- [ ] **Step 5: 提交**

```bash
git add app/rules.py tests/test_rules.py
git commit -m "feat(valvemind): add deterministic extraction validation rules"
```

---

## Task 10: Gradio Agent Demo

**Files:**
- Create: `app/agent.py`
- Create: `app/ui.py`
- Create: `tests/test_agent.py`
- Create: `scripts/serve_demo.sh`

**Interfaces:**
- Produces:
  - `class ValveAgent: def __init__(self, model=None, processor=None); def extract(self, image: Image.Image) -> dict; def answer(self, question: str, data: dict) -> str`
  - `build_ui(agent: ValveAgent | None = None) -> gr.Blocks`

- [ ] **Step 1: 写失败测试（不加载模型，用假数据测问答）**

```python
# tests/test_agent.py
from app.agent import ValveAgent


def sample():
    return {
        "valve": {"dn": 150, "pn": 16, "body_material": "WCB",
                  "trim_material": "13Cr", "operator": "handwheel"},
        "bom": [
            {"item": 1, "part_no": "GV-001", "description": "阀体", "qty": 1},
            {"item": 2, "part_no": "GV-002", "description": "阀盖", "qty": 1},
        ],
        "dimensions": [{"name": "L", "nominal_mm": 280.0}],
    }


def test_answer_dn():
    agent = ValveAgent()
    assert "150" in agent.answer("这个阀门多大？", sample())


def test_answer_material():
    agent = ValveAgent()
    assert "WCB" in agent.answer("阀体什么材质？", sample())


def test_answer_bom_item():
    agent = ValveAgent()
    assert "阀盖" in agent.answer("BOM 第 2 项是什么？", sample())
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/test_agent.py -v`
Expected: FAIL，`ImportError`。

- [ ] **Step 3: 实现 Agent 与 UI**

`agent.py`：

- **顶层不要 import torch/transformers**；在 `extract` 内部延迟导入 `load_model`/`extract_from_image`，这样本地无 GPU 也能跑 `answer` 的单元测试。
- `ValveAgent.__init__(model=None, processor=None)`；只有 `extract` 需要模型，`answer` 不需要。
- `extract(image)`：调 `load_model`/`extract_from_image`，解析 JSON；失败返回 `{"error": "..."}`。
- `answer(question, data)`：规则匹配常见问题：
  - 含“多大/口径/DN” → 返回 `DN {dn}`。
  - 含“压力/PN” → 返回 `PN {pn}`。
  - 含“材质/材料” → 返回 `body_material`/`trim_material`。
  - 含“BOM/第 N 项/零件” → 解析数字 N，返回对应 BOM 行。
  - 含“尺寸/L/H” → 返回尺寸表。
  - 兜底：返回 JSON 摘要，并注明“当前 demo 只支持基于已抽取 JSON 的问题”。

`ui.py`：

- 页面标题：`ValveMind — 阀门图纸抽取 Agent`。
- 左：`gr.Image(type="pil", label="上传阀门图纸")`。
- 右：`gr.JSON(label="抽取结果")`、`gr.Dataframe(label="BOM")`、`gr.Textbox(label="校验警告", lines=6)`、`gr.Textbox(label="提问")`、`gr.Textbox(label="回答")`。
- 按钮：`抽取`、`校验`、`提问`。
- 页面顶部固定声明：“合成数据 demo，非生产精度；字段缺失请以原图为准。”

`serve_demo.sh`：

```bash
#!/usr/bin/env bash
set -euo pipefail
cd /root/autodl-tmp/ValveMind
nohup python -u -m app.ui --server_name 0.0.0.0 --server_port 7860 > /root/runs/valvemind-demo.log 2>&1 &
echo "demo pid=$!; ssh -L 7860:127.0.0.1:7860 -p 33090 root@connect.cqa1.seetacloud.com"
```

本地 SSH 隧道后打开 `http://127.0.0.1:7860`。

- [ ] **Step 4: 本地/远程启动并手动验证**

```bash
bash scripts/serve_demo.sh
tail -n 20 /root/runs/valvemind-demo.log
```

检查：

1. 上传 `outputs/samples/sample-7-0.png`。
2. 点击“抽取”，JSON 有 `valve.dn` 等字段。
3. 点击“校验”，无红色错误或显示合理警告。
4. 提问“这个阀门多大？”返回 DN。
5. 截图保存到 `docs/demo-screenshot.png`。

- [ ] **Step 5: 运行测试确认通过**

Run: `pytest tests/test_agent.py -v`
Expected: 3 passed。

- [ ] **Step 6: 提交**

```bash
git add app tests/test_agent.py scripts/serve_demo.sh docs/demo-screenshot.png
git commit -m "feat(valvemind): add Gradio valve extraction agent demo"
```

---

## Task 11: HF 模型卡、数据集卡与上传

**Files:**
- Create: `docs/model-card.md`
- Create: `docs/dataset-card.md`
- Create: `scripts/upload_hf.py`
- Create: `tests/test_model_card.py`

**Interfaces:**
- Produces: `upload(repo_id: str, local_dir: Path, repo_type: str) -> str`；模型卡 YAML front matter 可被 `yaml.safe_load` 解析。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_model_card.py
import yaml
from pathlib import Path


MODEL_CARD = Path(__file__).resolve().parents[1] / "docs" / "model-card.md"


def test_model_card_front_matter():
    text = MODEL_CARD.read_text(encoding="utf-8")
    assert text.startswith("---\n")
    front = text.split("---\n", 2)[1]
    meta = yaml.safe_load(front)
    assert meta["base_model"] == "Qwen/Qwen3-VL-4B-Instruct"
    assert meta["library_name"] == "peft"
    assert meta["license"] == "apache-2.0"
    assert "valve" in meta["tags"]


def test_model_card_has_limitations():
    text = MODEL_CARD.read_text(encoding="utf-8")
    assert "Limitations" in text or "限制" in text
    assert "合成" in text
    assert "非生产" in text or "not production" in text.lower()
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/test_model_card.py -v`
Expected: FAIL，文件不存在。

- [ ] **Step 3: 写模型卡**

`docs/model-card.md` 头部：

```yaml
---
base_model: Qwen/Qwen3-VL-4B-Instruct
library_name: peft
pipeline_tag: image-text-to-text
tags:
  - valve
  - gate-valve
  - engineering-drawing
  - lora
  - peft
  - qwen3-vl
  - document-extraction
license: apache-2.0
datasets:
  - <你的HF用户名>/valvemind-synthetic-drawings
language:
  - zh
  - en
---
```

正文必须包含：

1. **Model description**：ValveMind 是面向闸阀装配图的字段抽取 + BOM 助手；本仓库是 LoRA 适配器，基座 4B。
2. **Intended uses**：面试 demo、合成图纸、结构化抽取实验。
3. **Out of scope**：生产图纸、安全关键决策、真实客户数据、非阀门图纸。
4. **Training data**：1,000 张合成图，生成器与 GT 说明；模板划分；无真实数据。
5. **Training procedure**：ms-swift LoRA，r=32/alpha=64，lr=1e-4，2 epoch，bf16，冻结视觉编码器。
6. **Evaluation**：表格（基座 vs LoRA），数据来自 `eval-report.md`；注明测试集是合成留出。
7. **Limitations**：小字、扫描件、手写、非闸阀、复杂装配、表格跨页；幻觉风险；合成→真实差距。
8. **How to use**：`PeftModel.from_pretrained` + `AutoProcessor` 的最小代码。
9. **Citation / contact**：可选。

上传前把 `datasets` 里的 `<你的HF用户名>` 替换成真实数据集仓库；`upload_hf.py` 也应在渲染时注入实际 repo id，避免模型卡指向不存在的地址。

`docs/dataset-card.md`：合成方式、规模、字段、划分、许可（CC BY 4.0）、生成器路径、manifest SHA、限制（纯合成）。

- [ ] **Step 4: 写上传脚本**

`upload_hf.py`：

- `--adapter outputs/lora-adapter --model-repo <user>/valvemind-qwen3-vl-4b-lora --dataset-repo <user>/valvemind-synthetic-drawings --dataset-dir data/v1`
- `HfApi.create_repo(..., exist_ok=True)`；`upload_folder` 上传适配器与数据集；把 `docs/model-card.md` 复制为适配器目录的 `README.md` 后上传。
- 数据集只上传 `*.jsonl`、`manifest.json`、`images/` 的前 200 张（控制体积；完整数据由生成器复现）。若总体积 < 1GB，可全传。
- 打印两个仓库 URL。

```powershell
huggingface-cli login
python -m scripts.upload_hf --model-repo <user>/valvemind-qwen3-vl-4b-lora --dataset-repo <user>/valvemind-synthetic-drawings --dataset-dir data\v1
```

- [ ] **Step 5: 上传后验证**

```powershell
huggingface-cli download <user>/valvemind-qwen3-vl-4b-lora adapter_config.json --local-dir outputs/hf-check
python -c "import json; print(json.load(open('outputs/hf-check/adapter_config.json'))['base_model_name_or_path'])"
```

Expected: 输出 `Qwen/Qwen3-VL-4B-Instruct`。

在 GPU 上做一次加载冒烟：

```python
from peft import PeftModel
from transformers import AutoModelForImageTextToText, AutoProcessor
base = AutoModelForImageTextToText.from_pretrained("Qwen/Qwen3-VL-4B-Instruct", dtype="bfloat16", device_map="auto")
model = PeftModel.from_pretrained(base, "<user>/valvemind-qwen3-vl-4b-lora")
print(type(model).__name__)
```

- [ ] **Step 6: 运行测试确认通过**

Run: `pytest tests/test_model_card.py -v`
Expected: 2 passed。

- [ ] **Step 7: 提交**

```bash
git add docs/model-card.md docs/dataset-card.md scripts/upload_hf.py tests/test_model_card.py
git commit -m "docs(valvemind): add HF model and dataset cards"
```

---

## Task 12: 面试材料与最终验收

**Files:**
- Create: `docs/interview-notes.md`
- Modify: `README.md`
- Create: `docs/logs/2026-12-10-valvemind-demo-acceptance.md`

**Interfaces:**
- Consumes: 所有前序产物。
- Produces: 一页项目说明、3 分钟演示脚本、架构图、Q&A、验收记录。

- [ ] **Step 1: 写面试材料**

`docs/interview-notes.md` 必须包含：

1. **30 秒版本**：ValveMind 解决“阀门图纸字段/BOM 靠人工抄”的问题；做法是 Qwen3-VL-4B + 合成 GT + LoRA；结果报字段准确率/BOM F1/延迟；边界是合成 demo，非生产。
2. **3 分钟演示脚本**：
   - 0:00–0:20 上传一张闸阀装配图，指出标题栏/BOM/尺寸。
   - 0:20–1:00 点“抽取”，展示 JSON 字段。
   - 1:00–1:30 点“校验”，展示 DN/PN/BOM 一致性检查。
   - 1:30–2:00 提问“这个阀门多大/什么材质/BOM 第 2 项”，展示回答。
   - 2:00–2:30 切到 HF 模型卡，展示 base vs LoRA 表格和限制。
   - 2:30–3:00 讲错误案例与真实数据计划。
3. **架构图**（Mermaid）：

```mermaid
flowchart LR
  A[合成图纸生成器<br/>Pillow + GT] --> B[LoRA SFT<br/>Qwen3-VL-4B]
  B --> C[适配器<br/>HF]
  C --> D[Agent<br/>VLM 抽取 + 规则校验]
  D --> E[Gradio Demo]
```

4. **Q&A**：
   - 为什么不从零训？→ 基座已有视觉/OCR/中文能力，LoRA 只补领域格式；成本和风险低。
   - 为什么合成数据？→ 无真实客户数据；GT 可由生成参数程序化校验；可控制难度和分布。
   - 怎么证明不是背模板？→ train/test 模板隔离，test 模板 9 未出现在训练；报 hard-test。
   - 真实图纸怎么办？→ 先 20–50 张定性评测；许可清晰后补真实 SFT；加扫描增广；不承诺当前可用。
   - 幻觉怎么处理？→ 评测幻觉率；Agent 规则校验；模型卡写明“以原图为准”；生产需人工复核。
   - 为什么还要规则？→ 规则做确定性一致性检查，不替模型识别；VLM 负责看，规则负责查。
   - 延迟/成本？→ 4090D batch 1 的实测 ms/图；生产可 vLLM 批处理/量化。
5. **失败案例**：至少 3 个（小字读错、编造零件号、BOM 数量错），每个写“现象/原因/下一步”。

- [ ] **Step 2: 更新 README**

`README.md` 写：

- 项目一句话：ValveMind 是一个面向阀门装配图的 VLM 抽取 Agent demo；
- 目录结构；
- 快速开始（造数、训练、评测、demo、上传）；
- 当前结果表（指向 `docs/eval-report.md`）；
- 限制与许可；
- 复现命令。

- [ ] **Step 3: 最终验收**

逐项检查（Python 命令先在 ValveMind 根目录下执行）：

1. `pytest tests -v` 全通过（GPU 测试默认跳过）。
2. `python -m scripts.validate_dataset --data data\v1` 输出 `errors=0`。
3. `python -m scripts.eval --data data\v1\test.jsonl --base Qwen/Qwen3-VL-4B-Instruct --out outputs/eval-smoke --limit 5` 能跑通并写 `summary.json`。
4. HF 适配器仓库可下载，`adapter_config.json` 的 base 正确。
5. HF 数据集仓库有 `train.jsonl`、`manifest.json`、至少 200 张图。
6. Gradio demo 能上传、抽取、校验、问答。
7. 模型卡有“合成/非生产/限制”。
8. 没有 token、密码、真实客户数据进仓库。
9. 确认本仓库是独立 Python 项目，没有引入或修改 tinygpt-go 的 Go 代码与生产产物。
10. `docs/logs/2026-12-10-valvemind-demo-acceptance.md` 记录以上结果、HF URL、适配器 SHA256、评测数字。

- [ ] **Step 4: 提交**

```bash
git add docs/interview-notes.md README.md docs/logs/2026-12-10-valvemind-demo-acceptance.md
git commit -m "docs(valvemind): add interview notes and acceptance record"
```

---

## 验收线

合成清晰测试集（test.jsonl，100 张）：

- JSON 合法率 ≥ 98%。
- 字段平均准确率 ≥ 90%（`drawing_no`、`title`、`valve.type`、`valve.dn`、`valve.pn`、`valve.body_material`、`valve.operator`）。
- BOM F1 ≥ 0.90，BOM 数量准确率 ≥ 0.90。
- 尺寸 1mm 内命中率 ≥ 85%。
- 4090D batch 1 平均延迟 ≤ 5s/图。

hard-test（50 张扫描/照片增强）：

- 必须单独报告，不设“必须达标”线；若字段平均 < 70%，模型卡必须写明“扫描件能力不足”，并给出下一步（裁剪标题栏/BOM、补真实增广）。

真实图纸对照集（20–30 页人工标注）：

- 必须单独报告；若未准备或未获许可，模型卡写明“真实图纸未评测”，不能用合成分数代替。
- 真实集字段准确率低于 60% 时，面试叙事改为“数据引擎 + 合成验证”，下一步是获取授权真实数据和裁剪/OCR 辅助，不宣称已解决真实图纸。

交付验收：

- HF 适配器能被 `PeftModel.from_pretrained` 加载，`adapter_config.json` 的 base 正确。
- Gradio demo 能完成上传 → 抽取 → 校验 → 问答。
- 模型卡包含 base vs LoRA 表、合成数据声明、限制、使用代码。
- 所有日志、manifest、原始预测可追溯；没有 token/密码/真实客户数据入库。

---

## 时间表

| 阶段 | 内容 | 预估 |
|---|---|---|
| D1 | Task 1–3：骨架、生成器、1,250 张数据 | 1 天 |
| D2 | Task 4–5：指标、基座评测 | 1 天 |
| D3 | Task 6–7：冒烟 + 正式 LoRA 训练 | 1 天 |
| D4 | Task 8：基座 vs LoRA 评测、错误分析 | 0.5 天 |
| D5 | Task 9–10：Agent 规则 + Gradio demo | 1 天 |
| D6 | Task 11–12：HF 上传、模型卡、面试材料 | 0.5 天 |
| Buffer | 训练失败/调参/重跑 | 1 天 |

GPU 只在 D3–D5 需要开机；D1–D2 可在本地造数、写评测代码。

## 风险与应对

| 风险 | 应对 |
|---|---|
| ms-swift 不支持当前 Qwen3-VL 版本 | 先跑 `swift sft --help` 和 10 步冒烟；失败则改用 `transformers + PEFT` 自定义训练循环（`valvemind/model.py` 已有加载逻辑），只替换训练入口 |
| 4090D 24GB OOM | batch 1 + grad accum 16 + gradient checkpointing + `max_pixels` 降到 1280×28×28；仍 OOM 则 QLoRA 4-bit（Linux） |
| 小字读不准 | 训练/评测分辨率 1600px 起；若标题栏字段 < 85%，把标题栏/BOM 区域裁剪成第二张图输入（生成器已知坐标，推理用固定布局启发式） |
| 合成→真实差距 | hard-test 单独报；模型卡写明；真实图只做定性；不把合成分数当真实能力 |
| HF 免费 Space 跑不动 4B | demo 跑在 AutoDL + SSH 隧道；模型卡放录屏/GIF；Space 只放 mock 或 ZeroGPU（如有） |
| 数据/模型许可 | 训练纯合成；外部数据只评测并记录许可；模型卡 Apache-2.0，数据集 CC BY 4.0 |
| 面试被问“是不是背模板” | train/test 模板隔离 + 新模板 test + hard-test + 错误分析，主动讲失败案例 |

## 自检

- [ ] 设计文档第 6 节（数据）、第 7 节（训练）、第 8 节（评测）、第 9 节（交付）均有对应 Task。
- [ ] 每个 Task 有独立可验证产物（测试、生成数据、适配器、报告、demo、模型卡）。
- [ ] 关键接口名在前后 Task 一致：`DrawingGT`、`generate_drawing`、`build_dataset`、`validate_dataset`、`parse_json_output`、`bom_scores`、`validate_extraction`、`ValveAgent`。
- [ ] Review Focus 的五类失败均有测试：小字 hard-test、JSON 变体、BOM 编造、模板泄漏、HF 加载。
- [ ] 计划中的数字（1,000/100/100/50、r=32、lr=1e-4、2 epoch）与设计文档一致；执行时以实测为准并回写报告。
