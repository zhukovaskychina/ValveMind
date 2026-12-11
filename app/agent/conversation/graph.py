from __future__ import annotations

from langgraph.graph import END, StateGraph

from app.agent.conversation.router import route
from app.agent.conversation.state import ConversationState
from app.agent.events import event
from app.agent.knowledge_rag import answer_question


def _message_text(item) -> str:
    if isinstance(item, tuple):
        return str(item[-1])
    if isinstance(item, dict):
        return str(item.get("content", ""))
    return str(getattr(item, "content", item))


def _last_text(messages: list) -> str:
    if not messages:
        return ""
    return _message_text(messages[-1])


def _with_event(state: dict, action: str, title: str, body: str = "") -> list[dict]:
    events = list(state.get("events", []))
    events.append(
        event(
            seq=len(events) + 1,
            run_id=state.get("active_run_id") or "",
            stage="conversation",
            type="decision",
            title=title,
            body=body,
        ).model_dump()
    )
    return events


def build_conversation_graph(checkpointer, run_service, knowledge=None, client=None):
    graph = StateGraph(ConversationState)

    def router(state: dict) -> dict:
        intent = route(
            _last_text(state.get("messages", [])),
            state.get("last_report"),
            client=client,
        )
        return {
            "intent": intent.kind,
            "params": intent.params,
            "last_action": intent.kind,
            "events": _with_event(state, intent.kind, f"意图：{intent.kind}"),
        }

    def start_run(state: dict) -> dict:
        kind = "rerun" if state.get("intent") == "rerun" else "cfd"
        run_id = run_service.enqueue(state.get("job_id", ""), kind, state.get("params", {}))
        return {
            "active_run_id": run_id,
            "last_action": state.get("intent", "start_cfd"),
            "events": _with_event(state, "start_run", "已入队 CFD 任务"),
        }

    def retrieve_knowledge(state: dict) -> dict:
        if knowledge is None:
            return {
                "knowledge_answer": "知识库未接入。",
                "knowledge_hits": [],
                "last_action": "ask_knowledge",
                "events": _with_event(state, "retrieve_knowledge", "知识库未接入"),
            }
        query = _last_text(state.get("messages", []))
        try:
            result = answer_question(knowledge.search, query)
        except Exception as exc:
            result = {"answer": f"知识库检索失败：{exc}", "hits": []}
        return {
            "knowledge_answer": result["answer"],
            "knowledge_hits": result.get("hits", []),
            "last_action": "ask_knowledge",
            "events": _with_event(state, "retrieve_knowledge", "检索知识库"),
        }

    def answer(state: dict) -> dict:
        return {
            "last_action": "answer",
            "events": _with_event(state, "answer", "回答当前问题"),
        }

    def clarify(state: dict) -> dict:
        return {
            "last_action": "clarify",
            "events": _with_event(state, "clarify", "缺少参数，等待补充"),
        }

    def review(state: dict) -> dict:
        return {
            "last_action": "confirm_process",
            "events": _with_event(state, "review", "等待工艺确认"),
        }

    def export(state: dict) -> dict:
        return {
            "last_action": "export",
            "events": _with_event(state, "export", "导出报告"),
        }

    graph.add_node("router", router)
    graph.add_node("start_run", start_run)
    graph.add_node("retrieve_knowledge", retrieve_knowledge)
    graph.add_node("answer", answer)
    graph.add_node("clarify", clarify)
    graph.add_node("review", review)
    graph.add_node("export", export)
    graph.set_entry_point("router")
    graph.add_conditional_edges(
        "router",
        lambda state: state.get("intent", "answer"),
        {
            "start_cfd": "start_run",
            "rerun": "start_run",
            "answer": "answer",
            "clarify": "clarify",
            "confirm_process": "review",
            "custom_plot": "answer",
            "export": "export",
            "ask_knowledge": "retrieve_knowledge",
        },
    )
    for node in ("start_run", "retrieve_knowledge", "answer", "clarify", "review", "export"):
        graph.add_edge(node, END)
    return graph.compile(checkpointer=checkpointer)
