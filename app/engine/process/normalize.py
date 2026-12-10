from __future__ import annotations

import re


def normalize_material(raw: str | None) -> str | None:
    if raw is None:
        return None
    text = re.sub(r"\s+", " ", raw.strip().upper())
    if not text:
        return None
    if "WCB" in text:
        return "WCB"
    if "F91" in text:
        return "F91"
    if "2CR13" in text:
        return "2Cr13"
    if "13CR" in text or re.search(r"\b410\b", text):
        return "410/13Cr"
    return raw.strip()


def normalize_standard(raw: str | None) -> str | None:
    if raw is None:
        return None
    compact = re.sub(r"\s+", "", raw.strip().upper())
    if not compact:
        return None
    if "API598" in compact:
        return "GB/T 13927"
    if "GB/T13927" in compact:
        return "GB/T 13927"
    return raw.strip()
