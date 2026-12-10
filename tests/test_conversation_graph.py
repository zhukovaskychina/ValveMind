from app.agent.conversation.graph import build_conversation_graph


class FakeRunService:
    def __init__(self):
        self.calls = []

    def enqueue(self, job_id, kind, params):
        self.calls.append((job_id, kind, params))
        return "run-1"


def test_conversation_graph_enqueues_at_most_once():
    service = FakeRunService()
    graph = build_conversation_graph(checkpointer=None, run_service=service)
    state = graph.invoke({"job_id": "j", "messages": [("user", "算一下水力")], "events": []})
    assert len(service.calls) == 1
    assert state["last_action"] == "start_cfd"
