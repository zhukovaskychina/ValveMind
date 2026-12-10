# ValveMind：图纸垂直领域小模型设计方案

- 产品名：ValveMind
- 日期：2026-12-10
- 状态：已批准（2026-12-10：闸阀 + Qwen3-VL-4B + LoRA demo）
- 范围：在 `D:\workspaces\ValveMind` 新建独立项目，不改 tinygpt-go 的文本模型与生产产物。
- 本次落地：闸阀装配图 + Qwen3-VL-4B-Instruct + LoRA，具体任务见 `docs/plans/2026-12-10-valvemind-lora-demo.md`。

## 1. 目标

产出一个可部署的“图纸专业小模型”：

- 单一模型权重：以 MechVL-4B-RL（Qwen3-VL-4B，Apache 2.0）为基线，先零样本验证，再按需 LoRA 微调；备选 Qwen3-VL-4B/8B。
- 运行时只接收“图纸图片 + 问题”，直接输出字段抽取、符号计数、尺寸读取、视图关系判断、缺件/矛盾检查；不依赖外部 OCR 或图纸解析器。
- 在留出合成图纸集和真实图纸样本上达到第 8 节的验收线。

## 2. 非目标

- 不做 tinygpt 式 20M 级小多模态压缩。
- 不改造 Go 标准库推理去跑视觉编码器。
- 不修改 tinygpt-go 的 `out/*.json` 里已发布的文本模型。
- 不做通用 VLM，只服务图纸垂直领域。
- 第一阶段不追求真实扫描件的全量鲁棒性，先打通“合成图纸 → 教师造数 → 学生微调”的闭环。

## 3. 硬性约束（沿用项目规则）

1. 所有产物写本项目目录；tinygpt-go 生产检查点只读。
2. 实验权重 `deployment=false`，验收前不进入交付。
3. 教师快照、数据、生成器参数、评测集全部记录 SHA256；原始教师输出与拒绝行保留。
4. 每个阶段在 `docs/logs/` 留档。
5. 教师使用独立 venv，不修改已冻结的教师环境。
6. 图像数据不进 tinygpt-go 的课程合同；本项目使用 `data/v1/manifest.json` 记录图像与 GT。

## 4. 方案选择

| 方案 | 结论 |
|---|---|
| A. MechVL-4B-RL 基线上领域微调 | **选定**：已有 4B 机械图纸专用权重，满足“学生自己看图”，交付单一小模型 |
| B. tinygpt 式小多模态 | 否决：20M 级容量只够窄任务，Go 侧视觉推理工程量大，周期与失败风险不可控 |
| C. VL 离线教师 + 文本学生 | 否决：运行时不看图，不满足“图纸专业模型” |

## 5. 总体架构

```text
合成图纸生成器（自带 ground truth）+ MechVQA 种子数据
        │  PNG + gt.json
        ▼
Qwen3-VL-32B/72B 教师（离线，难例校准）
        │  多族问答 + CoT
        ▼
程序校验（答案 vs ground truth）
        │  通过 / rejected（都保留）
        ▼
冻结数据集（manifest + SHA256）
        │
        ▼
MechVL-4B-RL 学生（零样本基线 → LoRA/全参微调）
        │
        ▼
vLLM OpenAI 接口 → Go Gin 代理 → 业务调用
```

最终运行时不挂 OCR、不挂图纸解析器：图片直接进模型。

## 6. 数据方案

### 6.1 合成图纸生成器

新增 `valvemind/generator.py`（参数化绘图）与 `scripts/gen_dataset.py`（批量生成与划分）：

- Python + Pillow，生成 `image.png` 与 `gt.json`（实体、尺寸、公差、标题栏、符号表、视图关系）。
- 变化维度：图幅、比例、线宽、字体、标注位置、旋转/噪声/扫描模糊、干扰标注、同类符号不同外观。
- 每次生成写 manifest：seed、生成参数、图片 SHA、GT SHA。
- 训练/评测按 seed 和风格分区；评测风格不得出现在训练中。

### 6.2 任务族与答案格式

| 族 | 输出 |
|---|---|
| 字段抽取 | JSON：图号、材料、比例等 |
| 符号计数 | 整数或计数表 |
| 尺寸读取 | 数值 + 公差；按文本或数值容差判分 |
| 视图关系 | 是/否/无法确定 + 依据视图 |
| 缺件/矛盾检查 | 缺陷类型 + 位置；整组全对才算通过 |

每张图生成 4–6 题；答案统一可解析（JSON 或严格短文本），便于程序校验。

### 6.3 教师造数与程序校验

- 教师：Qwen3-VL-32B/72B（以 ModelScope 官方冻结快照为准）；本地 32B 批量生成，72B 走 API 做难例校准。已有 MechVQA（3.3K 图 / 21K 问答，Apache 2.0）可作种子数据，减少纯合成依赖。
- 快照按文件 SHA 冻结，复用 `scripts/fetch_course_teacher.py` 的校验模式；新建独立 venv（transformers ≥ 4.49），不改现有教师环境。
- 每题要求 JSON 输出；推理族保留 CoT。
- 抽取/计数/尺寸题直接用 GT 核对；视图关系与缺件题用生成器已知关系核对。
- 不一致、截断、解析失败的样本进 `rejected`，不静默补数；原始输出逐条保留。
- 目标量：pilot 500 图，正式 5k 图 × 4–6 题 ≈ 2–3 万条。

### 6.4 真实图纸阶段

- 合成数据只证明链路。真实扫描件/照片单独建 100 图对照集，先测教师与学生，再决定是否补真实数据微调。
- 真实图纸逐张记录来源与许可，人工抽检，不与留出集混用。

## 7. 训练方案

- 学生：MechVL-4B-RL（Qwen3-VL-4B，Apache 2.0）为初始化；不要从 Qwen2.5-VL 从头训。
- 首轮 QLoRA：4-bit NF4，`r=32`，`alpha=64`，`dropout=0.05`，`lr=1e-4`（cosine），warmup 3%，2–3 epoch，梯度累积，限制 `max_pixels`；4090D 可跑。
- 数据配比：图纸 80% + 通用 VQA/OCR/聊天回放 20%，防止领域微调把通用能力挤掉；回放集冻结并记录 SHA。
- 框架：ms-swift 或 LLaMA-Factory 的 Qwen3-VL SFT/LoRA 模板，不自己写训练循环。
- 升级路径：4B 留出差距过大时，改用 Qwen3-VL-8B LoRA；或在 6000D 上对 4B 做全参微调（bf16 + 梯度检查点）。
- 每次训练记录数据 SHA、教师 SHA、初始化 SHA、步数/epoch、最终损失、通用回归结果。

## 8. 评测与验收

- 留出集：MechVQA 官方验证/去污染评测 + 同生成器不同 seed/风格 500 图；真实图纸 100 图。
- 指标：每族准确率、整组全对率（三态/缺陷类）、结构化字段 exact match、数值容差命中、幻觉率（自信答错）、拒答率、教师-学生差距。
- 验收线（pilot 后按教师上限校准，先记录再调整）：
  - 字段抽取、符号计数 ≥ 90%；
  - 尺寸读取 ≥ 85%；
  - 视图关系 ≥ 80%；
  - 缺件/矛盾 ≥ 75%，整组全对单独报；
  - 教师-学生差距 ≤ 10 个百分点；
  - 通用 VQA/OCR/聊天回放下降 ≤ 5 个百分点。
- 合成集分数不得当作真实图纸能力；两者分开报告。

## 9. 服务与交付

- 推理：vLLM 起 OpenAI 兼容接口。
- 接入：Go Gin 增加 `/v1/drawing/chat` 代理，multipart 图片上传，限制大小与分辨率，设置超时；现有服务不动。
- 交付：合并后的单一 checkpoint + `meta.json`（教师/学生/数据 SHA、评测数字、`deployment=false`）；命名 `drawing-YYYY-MM-DD-HHMMSS-<slug>`。
- 通过验收后才把 `deployment` 置真并记录到 `docs/logs/`。

## 10. 阶段计划

| 阶段 | 内容 | 预估 |
|---|---|---|
| P0 | 任务族、答案格式、评测规格、pilot 集定义 | 1 天 |
| P1 | MechVL 零样本基线 + 合成图纸生成器 + 500 图 pilot | 3 天 |
| P2 | 教师管线 + 5k 图造数 + 冻结数据集 | 2–3 天 |
| P3 | MechVL-4B LoRA + 评测 + 错误分析 | 2–3 天 |
| P4 | 数据/任务迭代；Qwen3-VL-8B 或全参；真实 100 图对照 | 1 周 |
| P5 | vLLM 服务 + Go 代理 + 验收留档 | 1 周 |

## 11. 风险与应对

| 风险 | 应对 |
|---|---|
| 合成→真实分布差距 | 真实 100 图单独评测；加扫描/噪声增广；必要时补真实数据微调 |
| 教师本身在某族达不到上限 | 每族先跑 pilot；教师不到 80% 的族不进训练 |
| 小字/密标注分辨率不足 | 动态分辨率、切块推理、针对标题栏/尺寸区域裁剪；必要时升级 8B |
| 4B 容量不足 | 保留 Qwen3-VL-8B 升级路径；不用 tinygpt 压缩兜底 |
| MechVL 只覆盖机械图 | 其他图纸类型用 MechVL 初始化后领域微调，不假设直接迁移 |
| 真实图纸许可 | 逐张记录来源与许可，留出集与训练集分离 |

## 12. 产物目录与留档

```text
D:\workspaces\ValveMind\
  valvemind/                           生成器与推理代码
  scripts/                             数据、训练、评测入口
  data/v1/images/                      合成图
  data/v1/manifest.json                规模、模板、seed、SHA256
  data/v1/teacher/raw/                 教师原始输出（如启用教师）
  data/v1/teacher/candidates/          校验通过样本
  data/v1/teacher/rejected/            拒绝样本
  outputs/                             适配器、评测、日志
  docs/logs/2026-12-10-valvemind-*.md  阶段留档
```

每个数据集写 `manifest.json`（规模、任务分布、生成器/教师/数据 SHA）；训练与评测报告附原始输出路径。

## 13. 现有可用模型与数据（2026-12-10 调研）

### 13.1 最接近的现成模型：MechVL-4B

| 项 | 内容 |
|---|---|
| 底座 | Qwen3-VL-4B-Instruct（`Qwen3VLForConditionalGeneration`） |
| 领域 | 机械工程图纸 VQA：识别、推理、判断三大类，10 个子类（异常检测、装配关系、一致性判断、尺寸与标注、几何计算、识别计数、项目定位、投影与多视图、结构理解、文字与表格） |
| 训练 | SFT 全参 + 两阶段自博弈 DAPO（EasyR1/verl）；视觉编码器与投影层冻结 |
| 数据 | MechVQA：13,515 条公开 SFT 问答 / 3,371 张图（train 12,749 / val 766）；中文 9,459、英文 4,056；Apache 2.0 |
| 评测 | 公开基准 562 图 / 1,185 题；作者报告 RL 版总分 84.85（SFT 76.36），去污染子集 440 图/732 题答对 649（GLM-4.6V 631） |
| 输出 | `<think>…</think><answer>…</answer>`；需提取 `<answer>` |
| 许可 | Apache 2.0 |
| 权重 | ModelScope `xiaofengalg/MechVL-4B-SFT`、`xiaofengalg/MechVL-4B-RL` 有完整 BF16 权重（约 9–10GB）；HF `XiaofengAlg/*` 目前权重镜像不全，README 建议先用 ModelScope |
| 推理 | transformers `AutoModelForImageTextToText`；社区 GGUF `mradermacher/MechVL-4B-RL-GGUF`；vLLM 批量脚本在 GitHub |
| 注意 | 作者自报成绩、未经独立复现；2026-10 社区审计后补充了去污染评测；只覆盖机械图纸，其他领域未验证 |

### 13.2 其他相邻资产

| 名称 | 类型 | 领域 | 许可 | 位置 | 说明 |
|---|---|---|---|---|---|
| GreenMap qwen3-vl-2b/4b-ru-blueprint-extractor | 模型 | 建筑图纸墙体抽取 | Apache 2.0 | HF `GreenMap/...` | 俄语，输出 JSON（墙类型/长度）；2B 卡片自述“很生，不推荐” |
| GreenMap yolo11x-blueprint-*-detector | 模型 | 图纸版面/图例/墙体检测 | Apache 2.0 | HF `GreenMap/...` | 目标检测，不是问答 |
| CADReasoner | 模型 | 图片→CAD（CadQuery 代码） | Apache 2.0 | HF `kulibinai/cadreasoner*` | Qwen2-VL 底座；不是图纸问答 |
| CAD-Coder | 模型 | 图片→CAD（CadQuery 代码） | Apache 2.0 | HF `CADCODER/CAD-Coder`、`gudo7208/CAD-Coder` | LLaVA / Qwen2.5-7B 两条 |
| open-schematics | 数据集 | 电子原理图 | CC-BY-4.0 | HF `bshada/open-schematics` | 87,931 行 / 317GB；已有 Qwen3-VL-8B LoRA 示例 |
| DrawingVQA | 基准 | 建筑/结构图纸 | 未标注 | HF `S2-MIND/DrawingVQA` | 仅 92 题，只能做评测 |
| Enginuity | 基准 | 工程装配图 + 零件表 | Apache 2.0 | HF `enginuity2025/enginuity-bench` | 110 条验证，评测用 |
| draftforge-cad-engineering-drawings | 数据集 | 合成 CAD 工程图 | CC-BY-4.0 | HF `dattasid/...` | 10K–100K，image-to-text |
| jcrzd/engineering-drawings-as1100 | 数据集 | AS1100 图纸合规问答 | CC-BY-4.0 | HF `jcrzd/...` | <1K，规模小 |

### 13.3 结论

- **机械工程图**：直接用 MechVL-4B-RL 做零样本基线，不够再 LoRA；这是目前唯一“模型 + 训练集 + 评测集”闭环的图纸小模型。
- **建筑/结构图**：没有现成专用小模型；用 MechVL 初始化 + 自建/合成数据，DrawingVQA/Enginuity 只作评测。
- **电子原理图**：open-schematics + Qwen3-VL-8B LoRA 是现成配方。
- **底座选择**：这条线已从 Qwen2.5-VL 转向 Qwen3-VL-4B；若环境只允许 Qwen2.5-VL，仍可按原管线训练，但起点更弱、需要更多领域数据。
