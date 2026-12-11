# ValveMind GPU 训练日志 · 2026-12-11

- 主计划：`docs/plans/2026-12-10-valvemind-lora-demo.md`
- 运行手册：`docs/plans/2026-12-10-gpu-session-runbook.md`
- 机器：AutoDL RTX 5090 32GB（Blackwell），镜像自带 PyTorch 2.12.1+cu130

## 1. 环境

| 组件 | 版本/路径 |
|---|---|
| Python | 3.12.3（/root/miniconda3） |
| torch | 2.12.1+cu130（镜像自带） |
| ms-swift | 4.6.2 |
| transformers | 4.57.6 |
| datasets | 4.8.4 |
| peft / accelerate | 0.22.0 / 1.16.0 |
| 模型 | Qwen/Qwen3-VL-4B-Instruct（ModelScope，/root/autodl-tmp/models） |
| CJK 字体 | fonts-noto-cjk 20220127（清华镜像 deb 解压） |

依赖矩阵的坑：ms-swift 4.6.2 需要 `datasets<4.8.5` 且其补丁依赖
`datasets.features.Json`；带 Json 的 4.8.4 要求 `huggingface_hub<2`，
因此 transformers 必须用 4.57.x（5.x 要求 hub>=2.4）。

## 2. 数据

- 合成数据未上传图片，在远端用同一 seed 重新生成：
  `python -m scripts.gen_dataset --out /root/autodl-tmp/valvemind/data/v1
  --train 1000 --dev 100 --test 100 --hard-test 50 --seed 20261210`
  - 1,250 张 2400×1600 PNG，`validate_dataset` errors=0
  - **注意**：Linux 端由 Noto CJK 渲染，图片与本地 Windows（微软雅黑）
    版本字节不同；同 seed 的 GT/JSONL 一致。基座与 LoRA 评测都在同一批
    远端图片上进行，对比有效；本地 manifest 的 SHA256 不适用于远端图片。
- SFT JSONL 在远端重建（`--image-root /root/autodl-tmp/valvemind`）：
  train 1000 / dev 100 / mini 20+10
- 真实评测集 78 页 PNG 已上传；`eval --dry-run` 通过；只评测不训练。

## 3. 冒烟

`bash scripts/run_train.sh configs/ms_swift_lora_mini.yaml mini`
（EXTRA_ARGS 覆盖本地模型路径）

- 5 步，train_loss 0.247，eval token_acc 0.958，41s
- 适配器 `outputs/lora-mini/v6-*/checkpoint-5` 正常保存，峰值显存 29.6G

## 4. 正式训练

`bash scripts/run_train.sh configs/ms_swift_lora.yaml full`

- 配置：LoRA r32/alpha64，lr 1e-4，2 epoch，batch 1×accum 16，
  max_length 8192，freeze_vit，bf16，gradient checkpointing
- 结果：126/126 步，58m54s，**train_loss 0.0408**，dev **eval_loss 0.0377**，
  **token_acc 0.9897**，峰值显存 29.65G
- 产物：`outputs/lora-adapter/v0-20261211-130945/checkpoint-126`
  - 精简副本 `outputs/lora-adapter/final/`（adapter_config + safetensors）
  - `outputs/lora-adapter/training_meta.json`（started/finished/steps/loss/
    data sha256，deployment=false）

## 5. 评测

评测集：合成 test（100）、hard-test（50）、真实图纸（78，只评不训）。
每组 base（Qwen3-VL-4B-Instruct）与 LoRA 各跑一次，
`--max-new-tokens 1536`（真实图纸 BOM 行多，1024 会截断 JSON）。

评测过程中修复：模型会在尺寸里输出 `"nominal_mm":Ø250.0` 这类非法
JSON，`valvemind/metrics.parse_json_output` 增加了可选的 `json_repair`
回退（GPU 环境已装；缺失时保持原行为），并补了两个单元测试。

结果待评测完成后补：`outputs/eval-{test,hard,real}-{base,lora}/summary.json`。

## 6. 图号数据 bug 与重训（2026-12-11 15:30）

评测中发现图号字段准确率 0%（基座与 LoRA 都是），裁图核对标题栏后确认
是数据生成 bug：

- `scripts/gen_dataset.py` 先生成图片再改写 GT 图号：
  `generate_drawing()` 渲染时标题栏印 `GV-2026-5242`，
  之后 `gt.model_copy(update={"drawing_no": "TE-GV-0001"})` 只改了标签。
- 图文不一致导致模型永远学不会图号，只能输出训练集前缀（`TR-GV-xxxx`）。

修复（TDD，两个测试先红后绿）：

- `valvemind/generator.py`：`generate_drawing(..., drawing_no=None)`
  在渲染前覆盖 GT 图号。
- `scripts/gen_dataset.py`：按 split 生成 `TR/DV/TE/HD-GV-xxxx`
  并作为参数传入，不再事后改写。
- 重新生成数据（errors=0），裁图确认新标题栏为 `TE-GV-0001`，与 GT 一致。
- 旧模型的评测停止（基座 test 结果保留在 `eval-test-base-v1/`，基座不变），
  用修复后的数据重训，之后重跑 test-LoRA、hard 与真实图纸评测。

## 7. 变更文件（未提交，按约定留在工作区）

- `scripts/run_train.sh`：YAML 改为位置参数；首次 loss 等待放宽到 5 分钟
- `configs/*.yaml`：`tuner_type`、`max_length: 8192`
- `valvemind/metrics.py`、`tests/test_metrics.py`：json_repair 回退
- `docs/plans/2026-12-10-gpu-session-runbook.md`：实机修正
