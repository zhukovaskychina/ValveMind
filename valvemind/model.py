from __future__ import annotations

from typing import Any

from PIL import Image

from valvemind.prompts import EXTRACTION_PROMPT


def _load_auto_model(base_id: str) -> Any:
    import torch
    from transformers import AutoModelForImageTextToText

    last_error: Exception | None = None
    for key in ("dtype", "torch_dtype"):
        try:
            return AutoModelForImageTextToText.from_pretrained(
                base_id,
                **{key: torch.bfloat16},
                device_map="auto",
                trust_remote_code=True,
            )
        except TypeError as exc:
            last_error = exc
    if last_error is not None:
        raise last_error
    raise RuntimeError(f"could not load {base_id}")


def load_model(
    base_id: str,
    adapter_path: str | None = None,
) -> tuple[Any, Any]:
    from transformers import AutoProcessor

    processor = AutoProcessor.from_pretrained(base_id, trust_remote_code=True)
    model = _load_auto_model(base_id)
    if adapter_path:
        from peft import PeftModel

        model = PeftModel.from_pretrained(model, adapter_path)
    model.eval()
    return model, processor


def extract_from_image(
    image: Image.Image,
    model: Any,
    processor: Any,
    max_new_tokens: int = 1024,
    prompt: str = EXTRACTION_PROMPT,
) -> str:
    import torch
    from qwen_vl_utils import process_vision_info

    messages = [
        {
            "role": "user",
            "content": [
                {"type": "image", "image": image},
                {"type": "text", "text": prompt},
            ],
        }
    ]
    text = processor.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True
    )
    image_inputs, video_inputs = process_vision_info(messages)
    inputs = processor(
        text=[text],
        images=image_inputs,
        videos=video_inputs,
        padding=True,
        return_tensors="pt",
    )
    device = next(model.parameters()).device
    inputs = {key: value.to(device) for key, value in inputs.items()}
    with torch.inference_mode():
        generated = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=False,
        )
    trimmed = [
        output[len(input_ids):]
        for input_ids, output in zip(inputs["input_ids"], generated)
    ]
    return processor.batch_decode(
        trimmed,
        skip_special_tokens=True,
        clean_up_tokenization_spaces=False,
    )[0]
