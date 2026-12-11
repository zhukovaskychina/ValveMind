import json

from app.agent.conversation.router import route


class FakeClient:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def chat(self, messages):
        self.calls.append(messages)
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


def test_model_route_handles_paraphrase_rules_would_miss():
    client = FakeClient(
        json.dumps(
            {
                "kind": "start_cfd",
                "params": {"flow": 120, "outlet_pressure_mpa": 0.4, "opening_pct": 50},
            }
        )
    )
    intent = route("帮我按这个流量跑一版水力", client=client)
    assert intent.kind == "start_cfd"
    assert intent.params["flow"] == 120
    assert intent.params["opening_pct"] == 50


def test_model_decision_wins_over_rules():
    client = FakeClient('{"kind": "rerun", "params": {"opening_pct": 50}}')
    intent = route("把开度调到一半再跑一遍", client=client)
    assert intent.kind == "rerun"
    assert intent.params["opening_pct"] == 50


def test_model_route_rejects_unknown_kind_and_params():
    client = FakeClient(
        json.dumps({"kind": "drop_tables", "params": {"job_id": 7, "flow": 180}})
    )
    intent = route("算一下水力性能，水 180 方，出口 0.3 MPa", client=client)
    assert intent.kind == "start_cfd"
    assert "job_id" not in intent.params


def test_model_failure_falls_back_to_rules():
    client = FakeClient(RuntimeError("model unavailable"))
    intent = route("算一下水力性能，水 180 方，出口 0.3 MPa", client=client)
    assert intent.kind == "start_cfd"
    assert intent.params["flow"] == 180


def test_model_json_fence_is_parsed():
    client = FakeClient('```json\n{"kind": "ask_knowledge", "params": {}}\n```')
    intent = route("热处理依据是什么", client=client)
    assert intent.kind == "ask_knowledge"


def test_model_receives_compact_report_without_drawing():
    client = FakeClient('{"kind": "answer", "params": {}}')
    report = {
        "status": "done",
        "drawing": {"drawing_no": "SECRET-001"},
        "cfd": {
            "results": {"dp_kpa": 4.2},
            "verdict": {"hydraulic_feasible": True},
        },
    }
    route("刚才结果怎么样", report=report, client=client)
    payload = json.loads(client.calls[0][-1]["content"])
    assert payload["last_report"]["results"]["dp_kpa"] == 4.2
    assert "drawing" not in payload["last_report"]
    assert "SECRET-001" not in client.calls[0][-1]["content"]


def test_invalid_model_json_falls_back_to_rules():
    client = FakeClient("not json")
    intent = route("算一下这个阀", client=client)
    assert intent.kind == "clarify"


def test_no_client_keeps_rule_behavior():
    assert route("算一下水力性能").kind == "start_cfd"
