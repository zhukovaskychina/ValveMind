# ValveMind 合成数据集 v1

- 生成器：`valvemind/generator.py` + `valvemind/render.py`
- seed：`20261210`
- 规模：1,250 张 A3 图（2400×1600）
  - `train` 1000，模板 0–7
  - `dev` 100，模板 8
  - `test` 100，模板 9
  - `hard_test` 50，模板 9 + 扫描/拍照增强
- 每行 JSONL：`id`、`image`、`template`、`seed`、`gt`（完整 `DrawingGT`）
- `hard_test` 图片为 JPEG（质量 85），其余为 PNG。

## 文件

- `train.jsonl` / `dev.jsonl` / `test.jsonl` / `hard_test.jsonl`
- `train-sft.jsonl` / `dev-sft.jsonl`：ms-swift 对话格式
- `mini-train.jsonl` / `mini-dev.jsonl`：20 / 10 条冒烟
- `manifest.json`：counts、templates、seed、git commit、每个文件 SHA256
- `images/`：图片目录，gitignored

## 重新生成

```powershell
python -m scripts.gen_dataset --out data/v1 --train 1000 --dev 100 --test 100 --hard-test 50 --seed 20261210
python -m scripts.validate_dataset --data data/v1
python -m scripts.build_sft_dataset --input data/v1/train.jsonl --out data/v1/train-sft.jsonl
python -m scripts.build_sft_dataset --input data/v1/dev.jsonl --out data/v1/dev-sft.jsonl
```

同一 seed 会复现相同图片 SHA。`validate_dataset` 检查：

- JSONL 行数与 manifest 一致
- `DrawingGT` schema
- 图号全局唯一
- train/dev/test 模板两两不相交；hard-test 只与 test 共享模板
- 图片存在且 SHA256 一致
- BOM `qty>0`、`item`/`part_no` 唯一
- 尺寸 4–8 个且 `nominal_mm>0`
- 各 split 图片 SHA 零重叠

## 用途

只用于 LoRA SFT。真实厂商 78 页在 `data/real-eval/v1/`，只评测、不训练、不上传 HF。
