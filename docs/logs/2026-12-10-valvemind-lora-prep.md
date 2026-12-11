# 2026-12-10 ValveMind LoRA 本地准备

## 范围

用户要求：把 LoRA 训练脚本、评测集、计划准备好，当前不开启 GPU。本次只做本地代码与数据准备，不加载模型、不训练、不评测。

## 已完成

- `valvemind/schema.py`：`ValveSpec`、`BomLine`、`Dimension`、`DrawingGT`、`drawing_json_schema`
- `valvemind/prompts.py`：固定抽取提示词，要求纯 JSON、`null`、不编造，覆盖 `dn_range`/`pressure_class`/`plug`/`WAFER`
- `valvemind/metrics.py`：JSON 解析、字段准确率、BOM P/R/F1、尺寸命中/MAE、聚合、幻觉率
- `valvemind/eval_data.py`：把人工标注转换为评测 JSONL
- `valvemind/sft_data.py`：把 `image + gt` 转成 ms-swift 对话格式
- `valvemind/model.py`：基座/适配器加载、单图抽取（torch/transformers 延迟导入）
- `valvemind/render.py`、`valvemind/generator.py`：参数化闸阀装配图 + GT；A3 2400×1600
- `valvemind/io.py`：JSONL/SHA256
- `scripts/gen_dataset.py`、`scripts/validate_dataset.py`：1,250 张数据生成与校验
- `scripts/eval.py`：批量评测，支持 `--dry-run`、逐题 `predictions.jsonl`、`summary.json`
- `scripts/build_real_eval_dataset.py`：生成 `data/real-eval/v1/eval.jsonl`
- `scripts/build_sft_dataset.py`：生成 SFT 训练 JSONL
- `scripts/run_train.sh`、`scripts/write_train_meta.py`、`scripts/inspect_model.py`
- `configs/ms_swift_lora.yaml`、`configs/ms_swift_lora_mini.yaml`
- `requirements-vlm.txt`
- `docs/plans/2026-12-10-gpu-session-runbook.md`

## 验证

```text
python -m pytest tests/test_schema.py tests/test_metrics.py tests/test_eval_data.py tests/test_build_sft_dataset.py tests/test_generator.py tests/test_dataset.py tests/test_demo_sample.py -q
28 passed

python -m pytest -q
91 passed（含并行 CFD 测试）

python -m scripts.build_real_eval_dataset
wrote data/real-eval/v1/eval.jsonl rows=78

python -m scripts.eval --data data/real-eval/v1/eval.jsonl --dry-run
validated 78 rows

python -m scripts.gen_dataset --out data/v1 --train 1000 --dev 100 --test 100 --hard-test 50 --seed 20261210
{"train": 1000, "dev": 100, "test": 100, "hard_test": 50}

python -m scripts.validate_dataset --data data/v1
errors=0

python -m scripts.eval --data data/v1/test.jsonl --dry-run
validated 100 rows

python -m scripts.eval --data data/v1/hard_test.jsonl --dry-run
validated 50 rows

python -m scripts.eval --data data/real-eval/v1/eval.jsonl --dry-run
validated 78 rows
```

`eval.jsonl`：10 YINKE + 68 Fevisa；每行含 `gt`、前 3 行 BOM、`bom_scope=first3`。

`data/v1/`：1,250 张图，`train 1000 / dev 100 / test 100 / hard_test 50`；train 模板 0–7、dev 模板 8、test 与 hard-test 模板 9；`train-sft.jsonl` 1000 行、`dev-sft.jsonl` 100 行、mini 20/10 行。

## 裁决

- **Ruling: 在仓库根目录执行，不另开 worktree** — 78 页真实图的 `labels.jsonl`、`pages/` 是本地未跟踪数据，worktree 不会带上；另开会丢失评测集。代价：改动落在主工作区，提交时机由用户决定。
- **Ruling: `DrawingGT` 顶层字段放宽为可选** — Fevisa 图纸无图号、日期、比例、图幅；强制必填会让 68 页无法进入评测。`ValveSpec` 仍 `extra="forbid"`。代价：模型输出缺失标题栏字段时不会在 schema 层报错，由评测字段准确率体现。
- **Ruling: 真实集 BOM 只比较前 3 行** — 人工标注只标了前 3 行；`bom_scope=first3` 会把预测 BOM 截到前 3 行，避免把模型多输出的正确行误判为幻觉。代价：真实集不衡量第 4 行以后的 BOM 召回。
- **Ruling: 合成图用简化参数化工程图，不追求制造级精确** — 目标是让 Qwen3-VL 学会标题栏/BOM/尺寸/剖视的版式与字段对应，不是出可加工图。代价：视觉细节少于真实厂商图，真实 78 页仍单独报 domain gap。
- **Ruling: 数据集图号按 split 顺序重编号** — 生成器随机图号在 1,000 张时出现碰撞；改为 `TR-GV-0001` 等顺序号，保证全局唯一且可复现。代价：图号不再模拟厂商随机编号格式，但评测不依赖编号格式。
- **Ruling: 不提交 git** — 用户未要求提交；工作区已有未跟踪的 `app/` 等并行产物，避免误提交。

## 下一步

1. GPU 开机后按 `docs/plans/2026-12-10-gpu-session-runbook.md` 跑 20 条冒烟。
2. 冒烟通过后跑正式 LoRA，再跑基座 vs LoRA 的合成 test / hard-test / 真实 78 页评测。
3. 训练结束写 `docs/logs/` 日志并下载 adapter 与评测产物。
