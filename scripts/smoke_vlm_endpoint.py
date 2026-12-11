"""Send one drawing image to the running VLM endpoint and print the DrawingData.

Env:
  VALVEMIND_VLM_BASE_URL  default http://127.0.0.1:8001/v1
  VALVEMIND_VLM_MODEL     default valvemind-vl-4b
  VALVEMIND_VLM_API_KEY   optional
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from app.engine.vlm import build_vlm_extractor_from_env
from app.params import DrawingData


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("image", type=Path)
    parser.add_argument("--base-url", default=os.getenv("VALVEMIND_VLM_BASE_URL", "http://127.0.0.1:8001/v1"))
    parser.add_argument("--model", default=os.getenv("VALVEMIND_VLM_MODEL", "valvemind-vl-4b"))
    args = parser.parse_args()

    os.environ.setdefault("VALVEMIND_VLM_ALLOW_REMOTE", "1")
    os.environ["VALVEMIND_VLM_BASE_URL"] = args.base_url
    os.environ["VALVEMIND_VLM_MODEL"] = args.model

    extractor = build_vlm_extractor_from_env(DrawingData.model_validate({
        "drawing_no": "UNVERIFIED",
        "title": "",
        "valve": {"type": "gate", "dn": 1, "opening_pct": 100},
        "bom": [],
        "dimensions": [],
        "notes": [],
    }))
    result = extractor.extract(args.image)
    print(json.dumps(result.drawing_data.model_dump(mode="json"), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
