import operator
from typing import get_type_hints

from app.agent.state import ConversationState, PlotState, RunState


def test_conversation_state_contract():
    assert set(ConversationState.__annotations__) == {
        "messages", "job_id", "active_run_id", "intent", "pending",
        "last_report", "error",
    }


def test_run_state_contract_and_events_reducer():
    assert set(RunState.__annotations__) == {
        "job_id", "run_id", "kind", "stage", "progress", "params",
        "drawing", "extraction", "checks", "process", "cfd", "report",
        "events", "artifacts", "error",
    }
    hints = get_type_hints(RunState, include_extras=True)
    assert operator.add in hints["events"].__metadata__


def test_plot_state_contract():
    assert set(PlotState.__annotations__) == {
        "job_id", "request", "data_manifest", "script", "attempt",
        "stdout", "stderr", "image_path", "error", "explanation",
    }
