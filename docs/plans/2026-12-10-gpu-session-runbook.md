# ValveMind GPU 会话运行手册

- 日期：2026-12-10
- 状态：**2026-12-11 实机开机：冒烟通过，正式训练进行中**
- 目标：在 AutoDL 上完成 LoRA 冒烟、正式训练、基座 vs LoRA 评测
- 主计划：`docs/plans/2026-12-10-valvemind-lora-demo.md`

## 0. 2026-12-11 实机修正（RTX 5090 32GB）

实际机器为 RTX 5090 32GB（Blackwell），镜像自带 PyTorch 2.12+cu130，
无需安装 4090D 时代的 cu121 torch。以下四点与初版假设不同：

1. **ms-swift 4.6.2 的 YAML 用法**：配置必须作为第一个位置参数
   `swift sft configs/xxx.yaml`；`--config xxx.yaml` 会被静默忽略。
   `run_train.sh` 已修正。
2. **`train_type` 改名 `tuner_type`**，否则
   `ValueError: remaining_argv: ['--train_type', 'lora']`。
3. **依赖矩阵**：ms-swift 4.6.2 需要 `datasets<4.8.5` 且其补丁依赖
   `datasets.features.Json`（4.8.4 有，4.1–4.7 没有），而带 Json 的
   datasets 4.8.4 要求 `huggingface_hub<2`，因此 transformers 必须用
   4.57.x 而不是 5.x（Qwen3-VL 在 4.57 已支持）。可用组合：
   `transformers==4.57.6 datasets==4.8.4 huggingface_hub<2`。
4. **max_length 要用 8192**：合成图 2400×1600，Qwen3-VL 单图约 3750
   token，加上提示词与 GT 超过 4096，所有样本都会触发 MaxLengthError，
   表象是 `Failed to retrieve the dataset`。

另外：远端无 CJK 字体时从清华镜像装 `fonts-noto-cjk` 的 deb 解压即可；
合成图可在远端按同一 seed 重新生成（`gen_dataset`），不必上传 200MB
图片；JSONL 重建 SFT 时务必带 `--image-root /root/autodl-tmp/valvemind`，
且不要在重建后再次上传本地的相对路径 JSONL。

## 1. 已准备好的本地产物

| 产物 | 路径 | 状态 |
|---|---|---|
| GT/预测 schema | `valvemind/schema.py` | 完成 |
| 抽取提示词 | `valvemind/prompts.py` | 完成 |
| 指标与 JSON 解析 | `valvemind/metrics.py` | 完成 |
| 模型加载/单图抽取 | `valvemind/model.py` | 完成（GPU 才导入 torch） |
| 批量评测 | `scripts/eval.py` | 完成，支持 `--dry-run` |
| 真实评测集转换 | `scripts/build_real_eval_dataset.py` | 完成 |
| 真实评测集 | `data/real-eval/v1/eval.jsonl` | 78 行，10 YINKE + 68 Fevisa |
| 合成图生成器 | `valvemind/render.py`、`generator.py` | 完成 |
| 合成数据集 | `data/v1/` | 1,250 张 + 4 个 JSONL，`errors=0` |
| SFT 数据 | `data/v1/train-sft.jsonl`、`dev-sft.jsonl`、`mini-*.jsonl` | 完成 |
| SFT 数据转换 | `scripts/build_sft_dataset.py` | 完成 |
| LoRA 配置 | `configs/ms_swift_lora.yaml` | 完成 |
| 冒烟配置 | `configs/ms_swift_lora_mini.yaml` | 完成 |
| 训练启动器 | `scripts/run_train.sh` | 完成 |
| 训练元数据 | `scripts/write_train_meta.py` | 完成 |
| 模块名检查 | `scripts/inspect_model.py` | 完成 |

本地已跑：

```powershell
python -m pytest tests/test_schema.py tests/test_metrics.py tests/test_eval_data.py tests/test_build_sft_dataset.py -q
# 21 passed

python -m scripts.build_real_eval_dataset
# wrote data/real-eval/v1/eval.jsonl rows=78

python -m scripts.eval --data data/real-eval/v1/eval.jsonl --dry-run
# validated 78 rows
```

**还没有做**：GPU 冒烟、正式训练与正式评测。合成数据已生成；除非换 seed，不需要重新造数。

## 2. GPU 开机前检查

```bash
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
python -c "import torch; print(torch.cuda.is_available(), torch.cuda.get_device_name(0))"
```

目标：RTX 4090D，24GB，`torch.cuda.is_available() == True`。

## 3. 上传与环境

```bash
cd /root/autodl-tmp
git clone <repo-url> ValveMind || true
cd ValveMind
python -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu121
pip install -r requirements-vlm.txt
```

大文件放 `/root/autodl-tmp/valvemind/`，日志放 `/root/runs/`，不要占 `/root` 系统盘。

同步本地数据（在 Windows 上执行，端口以 AutoDL 控制台为准）：

```powershell
scp -P 33090 -r data\v1 root@<host>:/root/autodl-tmp/valvemind/data/
scp -P 33090 -r data\real-eval\v1 root@<host>:/root/autodl-tmp/valvemind/data/real-eval/
scp -P 33090 -r configs scripts valvemind root@<host>:/root/autodl-tmp/ValveMind/
```

`data/real-eval/v1/pages/` 是评测用 PNG；`raw/` 是厂商 PDF，内部评测用，不上传 HF、不训练。

## 4. 训练数据

数据已在本地生成并校验：

```bash
python -m scripts.gen_dataset --out data/v1 --train 1000 --dev 100 --test 100 --hard-test 50 --seed 20261210
python -m scripts.validate_dataset --data data/v1
# errors=0
```

已经生成：

- `data/v1/train.jsonl`（1000）、`dev.jsonl`（100）、`test.jsonl`（100）、`hard_test.jsonl`（50）
- `data/v1/train-sft.jsonl`（1000）、`dev-sft.jsonl`（100）
- `data/v1/mini-train.jsonl`（20）、`mini-dev.jsonl`（10）
- `data/v1/manifest.json`：模板、seed、每张图 SHA256

如果换了 seed 或改了生成器，重新跑：

```bash
python -m scripts.gen_dataset --out data/v1 --train 1000 --dev 100 --test 100 --hard-test 50 --seed 20261210
python -m scripts.validate_dataset --data data/v1
python -m scripts.build_sft_dataset --input data/v1/train.jsonl --out data/v1/train-sft.jsonl
python -m scripts.build_sft_dataset --input data/v1/dev.jsonl --out data/v1/dev-sft.jsonl
python -m scripts.build_sft_dataset --input data/v1/train.jsonl --out data/v1/mini-train.jsonl --limit 20
python -m scripts.build_sft_dataset --input data/v1/dev.jsonl --out data/v1/mini-dev.jsonl --limit 10
```

`--image-root` 把 JSONL 里的相对路径改成远端绝对路径；本机转换可省略。

图片在 `data/v1/images/`，已被 `.gitignore` 忽略；JSONL 与 manifest 可提交，换机器用同一 seed 重生成即可复现。

数据传到远端后，先重建一次 SFT JSONL，把图片改成远端绝对路径：

```bash
cd /root/autodl-tmp/ValveMind
python -m scripts.build_sft_dataset \
  --input /root/autodl-tmp/valvemind/data/v1/train.jsonl \
  --out /root/autodl-tmp/valvemind/data/v1/train-sft.jsonl \
  --image-root /root/autodl-tmp/valvemind
python -m scripts.build_sft_dataset \
  --input /root/autodl-tmp/valvemind/data/v1/dev.jsonl \
  --out /root/autodl-tmp/valvemind/data/v1/dev-sft.jsonl \
  --image-root /root/autodl-tmp/valvemind
python -m scripts.build_sft_dataset \
  --input /root/autodl-tmp/valvemind/data/v1/train.jsonl \
  --out /root/autodl-tmp/valvemind/data/v1/mini-train.jsonl \
  --limit 20 --image-root /root/autodl-tmp/valvemind
python -m scripts.build_sft_dataset \
  --input /root/autodl-tmp/valvemind/data/v1/dev.jsonl \
  --out /root/autodl-tmp/valvemind/data/v1/mini-dev.jsonl \
  --limit 10 --image-root /root/autodl-tmp/valvemind
```

## 5. LoRA 冒烟

```bash
bash scripts/run_train.sh configs/ms_swift_lora_mini.yaml mini
tail -n 30 /root/runs/valvemind-mini-*.log
```

通过标准：

- 进程 30 秒内没退出
- 日志出现 `step` / `loss` / `it/s` / `epoch`
- `/root/autodl-tmp/valvemind/outputs/lora-mini/` 出现 `adapter_config.json` 和 `adapter_model.safetensors`

如果 ms-swift 参数名不兼容，先跑 `swift sft --help` 核对，再改 YAML；仍不行则按主计划回退到 `transformers + PEFT` 训练循环。

## 6. 正式训练

```bash
bash scripts/run_train.sh configs/ms_swift_lora.yaml full
tail -f /root/runs/valvemind-full-*.log
```

训练结束后写元数据：

```bash
python -m scripts.write_train_meta \
  --out outputs/lora-adapter \
  --started-at "<from log>" \
  --steps 2000 \
  --final-loss <from log> \
  --base Qwen/Qwen3-VL-4B-Instruct \
  --data /root/autodl-tmp/valvemind/data/v1/train-sft.jsonl \
  --data /root/autodl-tmp/valvemind/data/v1/dev-sft.jsonl
```

默认 `deployment=false`。查看 `outputs/lora-adapter/training_meta.json` 确认 `init`、`data_sha256`、`finished_at`。

## 7. 基座 vs LoRA 评测

合成 test：

```bash
python -m scripts.eval --data /root/autodl-tmp/valvemind/data/v1/test.jsonl --root /root/autodl-tmp/valvemind --base Qwen/Qwen3-VL-4B-Instruct --out outputs/eval-base
python -m scripts.eval --data /root/autodl-tmp/valvemind/data/v1/test.jsonl --root /root/autodl-tmp/valvemind --base Qwen/Qwen3-VL-4B-Instruct --adapter outputs/lora-adapter --out outputs/eval-lora
```

hard-test：

```bash
python -m scripts.eval --data /root/autodl-tmp/valvemind/data/v1/hard_test.jsonl --root /root/autodl-tmp/valvemind --base Qwen/Qwen3-VL-4B-Instruct --out outputs/eval-hard-base
python -m scripts.eval --data /root/autodl-tmp/valvemind/data/v1/hard_test.jsonl --root /root/autodl-tmp/valvemind --base Qwen/Qwen3-VL-4B-Instruct --adapter outputs/lora-adapter --out outputs/eval-hard-lora
```

真实 78 页（只评测，不训练）：

```bash
python -m scripts.eval --data /root/autodl-tmp/valvemind/data/real-eval/v1/eval.jsonl --root /root/autodl-tmp/valvemind --base Qwen/Qwen3-VL-4B-Instruct --out outputs/eval-real-base
python -m scripts.eval --data /root/autodl-tmp/valvemind/data/real-eval/v1/eval.jsonl --root /root/autodl-tmp/valvemind --base Qwen/Qwen3-VL-4B-Instruct --adapter outputs/lora-adapter --out outputs/eval-real-lora
```

每组产物：

- `predictions.jsonl`：逐题原始输出、解析结果、GT、延迟
- `summary.json`：JSON 合法率、字段准确率、BOM P/R/F1、BOM 行数误差、尺寸命中、幻觉率、平均延迟

真实集 BOM 只标了前 3 行，`eval.jsonl` 的 `bom_scope=first3` 会让评测只比较预测 BOM 的前 3 行。

## 8. 失败处理

| 现象 | 处理 |
|---|---|
| 24GB OOM | `per_device_train_batch_size=1`、`gradient_accumulation_steps=16`、`gradient_checkpointing=true`；仍 OOM 降 `max_pixels` 或 QLoRA 4-bit |
| ms-swift 不认 Qwen3-VL | 先 `swift sft --help` 核对参数；回退 `transformers + PEFT`，复用 `valvemind/model.py` 的加载逻辑 |
| adapter 加载失败 | 检查 `adapter_config.json` 的 `base_model_name_or_path` 是否为 `Qwen/Qwen3-VL-4B-Instruct` |
| 真实集分数远低于合成 | 正常 domain gap；按阀型/版式分组报，不合并成单一总分 |
| 输出带 Markdown | 解析器已处理纯 JSON、```json 围栏、前后说明三种情况；看 `predictions.jsonl` 的 `raw` |

## 9. 收尾

```bash
ls -lh outputs/lora-adapter
cat outputs/lora-adapter/training_meta.json
cat outputs/eval-lora/summary.json
```

把 `outputs/lora-adapter/`、`predictions.jsonl`、`summary.json` 下载回本地：

```powershell
scp -P 33090 -r root@<host>:/root/autodl-tmp/valvemind/outputs/lora-adapter outputs\
scp -P 33090 -r root@<host>:/root/autodl-tmp/valvemind/outputs/eval-* outputs\
```

训练完成后在 `docs/logs/` 写当天日志，记录 base/init、数据 SHA256、epoch、最终 loss、`started_at`/`finished_at`、评测结论。
