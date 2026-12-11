from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path


MODEL_CARD = """---
license: apache-2.0
base_model: {base_id}
library_name: transformers
tags:
  - qwen3-vl
  - valve
  - drawing-extraction
  - lora
  - vision-language
language:
  - zh
  - en
---

# {model_name}

{model_name} is a LoRA-tuned vision-language model for extracting structured
data (drawing metadata, valve parameters, BOM and dimensions) from gate valve
engineering drawings. It is derived from [{base_id}](https://huggingface.co/{base_id})
with PEFT LoRA merged into the base weights.

## Intended use

- Internal valve engineering assistant: read a gate-valve drawing image and
  return a single JSON object matching the `DrawingGT` schema
  (drawing number, valve DN/PN/materials, BOM rows, dimensions, notes).
- **Not** for safety-critical decisions without human review. The training
  data is synthetic; field values must be verified against the drawing.

## Training

| item | value |
|---|---|
| base model | `{base_id}` |
| method | LoRA r=32, alpha=64, target modules q/k/v/o/gate/up/down proj |
| epochs | {epochs} |
| steps | {steps} |
| final train loss | {loss} |
| train / dev rows | {train_rows} / {dev_rows} |
| max length | 8192 |

Training data: 1,000 synthetic gate-valve drawing images generated with a
fixed seed (20261210) and paired JSON ground truth. No vendor or customer
drawings were used for training.

## Usage

### vLLM (OpenAI-compatible)

```bash
vllm serve {model_id} --served-model-name valvemind-vl-4b --max-model-len 8192
```

Then point the ValveMind access layer at it:

```bash
export VALVEMIND_EXTRACTOR=vlm
export VALVEMIND_VLM_BASE_URL=http://127.0.0.1:8001/v1
export VALVEMIND_VLM_MODEL=valvemind-vl-4b
```

### transformers

```python
from transformers import AutoProcessor, AutoModelForImageTextToText

processor = AutoProcessor.from_pretrained("{model_id}")
model = AutoModelForImageTextToText.from_pretrained("{model_id}", dtype="bfloat16")
```

## Evaluation

{eval_section}

## Limitations

- Trained only on synthetic gate-valve drawings; performance on real vendor
  drawings (different title blocks, languages, scan quality) is expected to
  degrade and must be evaluated before production use.
- Supports gate valves only. Non-gate types are rejected by the access layer.
- The adapter was trained to output JSON only; see `training_meta.json` for
  data hashes and provenance.
"""


def _rows(path: Path | None) -> int | None:
    if path is None or not path.is_file():
        return None
    return sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip())


def _eval_table(summaries: list[dict]) -> str:
    if not summaries:
        return "No evaluation summary attached yet."
    lines = [
        "| dataset | model | JSON valid | field acc | BOM F1 | dims ≤1mm | latency ms |",
        "|---|---|---|---|---|---|---|",
    ]
    for s in summaries:
        lines.append(
            "| {data} | {model} | {jv:.1%} | {fa:.1%} | {bf1:.1%} | {dim:.1%} | {lat:.0f} |".format(
                data=Path(s.get("data", "?")).name,
                model="LoRA" if s.get("adapter") else "base",
                jv=s.get("json_valid", 0.0),
                fa=s.get("field_accuracy_mean", 0.0),
                bf1=s.get("bom", {}).get("f1", 0.0),
                dim=s.get("dimensions", {}).get("exact_within_1mm", 0.0),
                lat=s.get("latency_ms_mean", 0.0),
            )
        )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True, help="base model id or local path")
    parser.add_argument(
        "--base-id",
        default=None,
        help="public base model id used in the model card (defaults to --base)",
    )
    parser.add_argument("--adapter", required=True, help="LoRA adapter directory")
    parser.add_argument("--out", type=Path, required=True, help="output model repo dir")
    parser.add_argument("--name", default="valvemind-vl-4b")
    parser.add_argument("--model-id", default=None, help="HF repo id, e.g. user/valvemind-vl-4b")
    parser.add_argument("--training-meta", type=Path, default=None)
    parser.add_argument("--eval-summary", type=Path, action="append", default=[])
    parser.add_argument("--train-data", type=Path, default=None)
    parser.add_argument("--dev-data", type=Path, default=None)
    parser.add_argument(
        "--readme-only",
        action="store_true",
        help="regenerate README/meta for an already exported dir without merging",
    )
    args = parser.parse_args()

    out = args.out
    out.mkdir(parents=True, exist_ok=True)

    if not args.readme_only:
        import torch
        from peft import PeftModel
        from transformers import AutoModelForImageTextToText, AutoProcessor

        processor = AutoProcessor.from_pretrained(args.base, trust_remote_code=True)
        processor.save_pretrained(out)

        model = AutoModelForImageTextToText.from_pretrained(
            args.base,
            dtype=torch.bfloat16,
            device_map="auto",
            trust_remote_code=True,
        )
        model = PeftModel.from_pretrained(model, args.adapter)
        model = model.merge_and_unload()
        model.save_pretrained(out, safe_serialization=True)

    adapter_dir = out / "adapter"
    adapter_dir.mkdir(exist_ok=True)
    for name in ("adapter_config.json", "adapter_model.safetensors"):
        src = Path(args.adapter) / name
        if src.is_file():
            shutil.copy2(src, adapter_dir / name)

    meta = {}
    if args.training_meta and args.training_meta.is_file():
        meta = json.loads(args.training_meta.read_text(encoding="utf-8"))
        shutil.copy2(args.training_meta, out / "training_meta.json")

    summaries = []
    for path in args.eval_summary:
        if path.is_file():
            summaries.append(json.loads(path.read_text(encoding="utf-8")))

    model_id = args.model_id or args.name
    card = MODEL_CARD.format(
        model_name=args.name,
        base_id=args.base_id or args.base,
        model_id=model_id,
        epochs="2",
        steps=meta.get("steps", "?"),
        loss=meta.get("final_loss", "?"),
        train_rows=_rows(args.train_data) or "?",
        dev_rows=_rows(args.dev_data) or "?",
        eval_section=_eval_table(summaries),
    )
    (out / "README.md").write_text(card, encoding="utf-8")

    print(f"exported {args.name} to {out}")
    for path in sorted(out.iterdir()):
        size = path.stat().st_size if path.is_file() else 0
        print(f"  {path.name:<40} {size/1024/1024:8.1f} MB")
    print(
        "\nupload with:\n"
        f"  huggingface-cli upload {model_id} {out} --repo-type model"
    )


if __name__ == "__main__":
    main()
