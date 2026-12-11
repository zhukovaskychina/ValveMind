from __future__ import annotations

import re
from typing import Callable

_STANDARD_RE = re.compile(
    r"\b([A-Z]{2,6}(?:/[A-Z]{1,3})?)\s*([A-Z]?\d[\d.]*(?:-\d{4})?)"
)
_CLAUSE_RE = re.compile(r"§\s*([\d.]+)")
_ARTICLE_RE = re.compile(r"第\s*([\d.]+)\s*条")
_RULE_RE = re.compile(r"\bR-?\d+\b", re.IGNORECASE)
_TRAILING_DOT = re.compile(r"\.+$")


def _rule_code(hit: dict) -> str | None:
    doc_id = str(hit.get("doc_id", ""))
    if not doc_id.startswith("rule-"):
        return None
    tail = doc_id.split("-", 1)[1].upper()
    if tail.startswith("R") and tail[1:].isdigit():
        return f"R-{tail[1:]}"
    return f"R-{tail}" if tail.isdigit() else tail


def _rule_key(value: str) -> str:
    return value.upper().replace("-", "")


def _standard_key(prefix: str, code: str) -> tuple[str, str | None]:
    year = None
    if match := re.search(r"-(\d{4})$", code):
        year = match.group(1)
        code = code[: match.start()]
    return f"{prefix.upper().replace('/', '')}{code.upper()}", year


def _answer_citations(
    answer: str,
) -> tuple[set[tuple[str, str | None]], set[str], set[str]]:
    standards = {
        _standard_key(prefix, code)
        for prefix, code in _STANDARD_RE.findall(answer or "")
    }
    clauses = set(_CLAUSE_RE.findall(answer or "")) | set(_ARTICLE_RE.findall(answer or ""))
    rules = {_rule_key(match) for match in _RULE_RE.findall(answer or "")}
    return standards, {_TRAILING_DOT.sub("", clause) for clause in clauses}, rules


def _citation(hit: dict) -> str:
    rule = _rule_code(hit)
    if rule:
        return rule
    clause = str(hit.get("clause", "")).strip()
    return f"{hit.get('standard', '')} §{clause}" if clause else str(hit.get("standard", ""))


def _hit_standard(hit: dict) -> tuple[str, str | None]:
    match = _STANDARD_RE.search(str(hit.get("standard", "")))
    if not match:
        return str(hit.get("standard", "")).upper().replace(" ", ""), hit.get("version")
    return _standard_key(match.group(1), match.group(2))


def validate_citations(answer: str, hits: list[dict]) -> bool:
    standards, clauses, rules = _answer_citations(answer)
    if not hits:
        return not standards and not clauses and not rules
    if not standards and not clauses and not rules:
        return False

    known: dict[str, set[str]] = {}
    for key, known_year in {_hit_standard(hit) for hit in hits}:
        known.setdefault(key, set()).add(known_year or "")
    for key, year in standards:
        if key not in known:
            return False
        if year is not None and year not in known[key] and known[key] != {""}:
            return False

    known_rules = {
        _rule_key(rule)
        for hit in hits
        if (rule := _rule_code(hit)) is not None
    }
    if not rules <= known_rules:
        return False

    known_clauses = {
        _TRAILING_DOT.sub("", str(hit.get("clause", "")))
        for hit in hits
        if str(hit.get("clause", "")).strip()
    }
    return clauses <= known_clauses


def build_knowledge_context(hits: list[dict]) -> str:
    blocks = []
    for index, hit in enumerate(hits, start=1):
        citation = _citation(hit)
        citation += f" · {hit.get('version', '')}"
        if hit.get("effective_date"):
            citation += f" · 生效 {hit['effective_date']}"
        excerpt = hit.get("excerpt") or hit.get("text") or ""
        blocks.append(f"[{index}] {citation}\n{hit.get('title', '')}\n{excerpt}")
    return "\n\n".join(blocks)


def _template_answer(hits: list[dict]) -> str:
    parts = []
    for hit in hits[:3]:
        citation = _citation(hit)
        citation += f"（{hit.get('version', '')}）"
        excerpt = (hit.get("excerpt") or hit.get("text") or "").strip().rstrip("。")
        parts.append(f"{citation}：{excerpt}")
    return "根据知识库命中的条款：" + "；".join(parts) + "。"


def answer_question(
    search: Callable[..., list[dict]],
    query: str,
    *,
    k: int = 6,
    filters: dict | None = None,
    public_only: bool = True,
    client=None,
) -> dict:
    query = (query or "").strip()
    if not query:
        return {"answer": "请提供要检索的问题。", "hits": [], "grounded": True}

    hits = search(query, filters=filters or {}, k=k, public_only=public_only) or []
    if not hits:
        return {
            "answer": f"知识库未收录与“{query}”直接匹配的条款。",
            "hits": [],
            "grounded": True,
        }

    if client is not None:
        context = build_knowledge_context(hits)
        try:
            text = client.chat(
                [
                    {
                        "role": "system",
                        "content": (
                            "Answer using ONLY the supplied excerpts. Cite every claim as "
                            "'GB/T 12234 §5.3'. Never invent clause numbers or standard text. "
                            "If the excerpts do not answer the question, say the knowledge "
                            "base does not cover it. Answer in the user's language, at most "
                            "five sentences."
                        ),
                    },
                    {
                        "role": "user",
                        "content": f"问题：{query}\n\n参考资料：\n{context}",
                    },
                ]
            )
        except Exception:
            text = None
        if text and validate_citations(text, hits):
            return {"answer": text, "hits": hits, "grounded": True}

    answer = _template_answer(hits)
    return {"answer": answer, "hits": hits, "grounded": validate_citations(answer, hits)}
