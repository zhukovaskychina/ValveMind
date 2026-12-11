from app.llm.narrate import narrate, template_narration
from app.params import ProcessResult, CheckItem


CARD = {
    "results": {"dp_kpa": 3.2, "kv_100pct": 120.5, "max_velocity_m_s": 3.1,
                "min_pressure_kpa_abs": 45.0, "cavitation_index": 2.1},
    "verdict": {"hydraulic_feasible": True, "reasons": ["ΔP 3.2 ≤ 10.0 kPa"]},
    "labels": {"dimension": "2D", "kv": "2D 等效"},
    "solver": {"converged": True},
}


class FakeClient:
    def __init__(self, text): self.text = text
    def chat(self, messages): return self.text


def test_template_contains_key_numbers():
    text = template_narration(CARD, ProcessResult(route=[], missing_info=[], risks=[], assumptions=[], review_status="draft", reviewed_by=None), [])
    assert "3.2" in text and "45.0" in text


def test_hallucinated_number_falls_back_to_template():
    n = narrate(CARD, ProcessResult(route=[], missing_info=[], risks=[], assumptions=[], review_status="draft", reviewed_by=None), [], FakeClient("ΔP 是 9.9 kPa，完全没问题。"))
    assert n.mode == "template"
    assert n.grounding_ok is False


def test_numbers_embedded_in_strings_do_not_ground():
    from app.params import ProcessStep

    process = ProcessResult(
        route=[ProcessStep(stage="检验", operation=["压力试验"], source=["GB/T 13927"])],
        missing_info=[], risks=[], assumptions=[], review_status="draft",
        reviewed_by=None,
    )
    n = narrate(CARD, process, [], FakeClient("按 GB/T 13927 执行。"))
    assert n.mode == "template"
    assert n.grounding_ok is False


def test_client_using_card_numbers_is_kept():
    n = narrate(CARD, ProcessResult(route=[], missing_info=[], risks=[], assumptions=[], review_status="draft", reviewed_by=None), [], FakeClient("ΔP 3.2 kPa，最低压力 45.0 kPa，结论可行。"))
    assert n.mode == "llm"
    assert n.grounding_ok is True


class RecordingClient:
    def __init__(self): self.messages = []
    def chat(self, messages): self.messages = messages; return "ΔP 3.2 kPa。"


def test_prompt_does_not_include_pdf_or_image_paths():
    client = RecordingClient()
    narrate(CARD, ProcessResult(route=[], missing_info=[], risks=[], assumptions=[], review_status="draft", reviewed_by=None), [], client)
    assert "sample.pdf" not in str(client.messages)
    assert "image_url" not in str(client.messages)


def test_client_is_none_without_env(monkeypatch):
    from app.llm.client import build_client_from_env
    monkeypatch.delenv("VALVEMIND_LLM_API_KEY", raising=False)
    assert build_client_from_env() is None
