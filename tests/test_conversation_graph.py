from app.agent.conversation.graph import build_conversation_graph


class FakeRunService:
    def __init__(self):
        self.calls = []

    def enqueue(self, job_id, kind, params):
        self.calls.append((job_id, kind, params))
        return "run-1"


class FakeKnowledge:
    def search(self, query, filters=None, k=6, public_only=True):
        return [
            {
                "standard": "GB/T 12234-2019",
                "clause": "5.3",
                "version": "2019",
                "effective_date": "2020-07-01",
                "title": "钢制闸阀",
                "excerpt": "WCB 阀体应进行正火或回火处理。",
                "doc_id": "doc-1",
            }
        ]


class FakeClient:
    def __init__(self, response):
        self.response = response

    def chat(self, messages):
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


def test_conversation_graph_uses_model_router():
    service = FakeRunService()
    graph = build_conversation_graph(
        checkpointer=None,
        run_service=service,
        client=FakeClient('{"kind": "start_cfd", "params": {"flow": 99}}'),
    )
    state = graph.invoke(
        {"job_id": "j", "messages": [("user", "跑一版吧")], "events": []}
    )
    assert state["intent"] == "start_cfd"
    assert service.calls == [("j", "cfd", {"flow": 99})]


def test_conversation_graph_falls_back_when_model_fails():
    graph = build_conversation_graph(
        checkpointer=None,
        run_service=FakeRunService(),
        client=FakeClient(RuntimeError("down")),
    )
    state = graph.invoke(
        {
            "job_id": "j",
            "messages": [("user", "算一下水力性能，水 180 方，出口 0.3 MPa")],
            "events": [],
        }
    )
    assert state["intent"] == "start_cfd"


def test_conversation_graph_enqueues_at_most_once():
    service = FakeRunService()
    graph = build_conversation_graph(checkpointer=None, run_service=service)
    state = graph.invoke({"job_id": "j", "messages": [("user", "算一下水力")], "events": []})
    assert len(service.calls) == 1
    assert state["last_action"] == "start_cfd"


def test_knowledge_question_routes_to_retrieval():
    graph = build_conversation_graph(
        checkpointer=None, run_service=FakeRunService(), knowledge=FakeKnowledge()
    )
    state = graph.invoke(
        {
            "job_id": "j",
            "messages": [("user", "GB/T 12234 对热处理怎么说？")],
            "events": [],
        }
    )
    assert state["intent"] == "ask_knowledge"
    assert "GB/T 12234" in state["knowledge_answer"]
    assert state["knowledge_hits"]


def test_knowledge_answer_does_not_change_report():
    graph = build_conversation_graph(
        checkpointer=None, run_service=FakeRunService(), knowledge=FakeKnowledge()
    )
    before = {"dp_kpa": 4.2}
    state = graph.invoke(
        {
            "job_id": "j",
            "messages": [("user", "规范依据？")],
            "last_report": before,
            "events": [],
        }
    )
    assert state["last_report"] == before


def test_knowledge_not_connected_says_so():
    graph = build_conversation_graph(checkpointer=None, run_service=FakeRunService())
    state = graph.invoke(
        {"job_id": "j", "messages": [("user", "规范依据？")], "events": []}
    )
    assert "未接入" in state["knowledge_answer"]
