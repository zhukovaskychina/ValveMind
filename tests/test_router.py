from app.agent.conversation.router import route


def test_router_detects_start_cfd():
    intent = route("算一下水力性能，水 180 方，出口 0.3 MPa")
    assert intent.kind == "start_cfd"
    assert intent.params["flow"] == 180


def test_router_clarifies_missing_opening():
    intent = route("算一下这个阀")
    assert intent.kind == "clarify"
