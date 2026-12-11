from app.agent.knowledge_rag import build_knowledge_context, validate_citations


def hit(clause="5.3", standard="GB/T 12234-2019"):
    return {
        "standard": standard,
        "clause": clause,
        "version": "2019",
        "effective_date": "2020-07-01",
        "title": "钢制闸阀",
        "excerpt": "WCB 阀体应进行正火或回火处理。",
    }


def test_no_hit_does_not_invent_clause():
    assert validate_citations("按 GB/T 12234 §9.9 执行", []) is False


def test_citation_numbers_exist_in_hits():
    assert validate_citations("按 GB/T 12234 §5.3 执行", [hit()]) is True
    assert validate_citations("按 GB/T 12234 §5.4 执行", [hit()]) is False


def test_clause_article_form_is_checked():
    assert validate_citations("按 GB/T 12234 第 5.3 条执行", [hit()]) is True
    assert validate_citations("按 GB/T 12234 第 5.9 条执行", [hit()]) is False


def test_unknown_standard_is_rejected():
    assert validate_citations("按 JB/T 9092 §5.3 执行", [hit()]) is False


def test_answer_without_citation_is_not_grounded_when_hits_exist():
    assert validate_citations("WCB 需要热处理。", [hit()]) is False


def test_rule_hit_can_be_cited_by_rule_code():
    rule = {
        "standard": "演示工艺规则 R-07",
        "clause": "R-07",
        "version": "v1",
        "title": "热处理",
        "excerpt": "WCB 正火 + 回火。",
        "kind": "rule",
        "doc_id": "rule-r07",
    }
    assert validate_citations("按 R-07 执行正火 + 回火。", [rule]) is True
    assert validate_citations("按 R-08 执行。", [rule]) is False


def test_context_contains_citation_metadata():
    text = build_knowledge_context([hit()])
    assert "GB/T 12234-2019" in text and "§5.3" in text and "2019" in text
