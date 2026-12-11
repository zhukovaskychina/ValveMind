from __future__ import annotations

import argparse

from valvemind.model import load_model


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="Qwen/Qwen3-VL-4B-Instruct")
    parser.add_argument("--max-print", type=int, default=200)
    args = parser.parse_args()

    model, _ = load_model(args.base)
    shown = 0
    for name, _module in model.named_modules():
        lowered = name.lower()
        if any(token in lowered for token in ("q_proj", "v_proj", "visual")):
            print(name)
            shown += 1
            if shown >= args.max_print:
                break
    print(f"printed={shown}")


if __name__ == "__main__":
    main()
