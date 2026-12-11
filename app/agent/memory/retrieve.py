from __future__ import annotations


def _number(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _opening(card: dict) -> float | None:
    value = card.get("opening")
    if value is None:
        value = (card.get("conditions") or {}).get("opening_pct")
    return _number(value)


def _dp(card: dict) -> float | None:
    return _number((card.get("metrics") or {}).get("dp_kpa"))


def similar_cases(card: dict, cases: list[dict], k: int = 5) -> list[dict]:
    dn = _number(card.get("dn"))
    pn = card.get("pn")
    material = card.get("material")
    opening = _opening(card)
    dp = _dp(card)

    scored = []
    for candidate in cases:
        if candidate.get("case_id") == card.get("case_id"):
            continue
        if _number(candidate.get("dn")) != dn:
            continue
        if pn is not None and candidate.get("pn") is not None and str(candidate["pn"]) != str(pn):
            continue
        if material and candidate.get("material") and candidate["material"] != material:
            continue

        score = 0.5
        candidate_opening = _opening(candidate)
        if opening is not None and candidate_opening is not None:
            score += 0.25 * max(0.0, 1.0 - abs(opening - candidate_opening) / 100.0)
        candidate_dp = _dp(candidate)
        if dp is not None and candidate_dp is not None:
            score += 0.25 * max(0.0, 1.0 - abs(dp - candidate_dp) / max(abs(dp), 1.0))

        item = dict(candidate)
        item["similarity"] = round(score, 3)
        scored.append(item)

    scored.sort(key=lambda item: item["similarity"], reverse=True)
    return scored[:k]
