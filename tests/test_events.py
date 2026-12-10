import pytest
from pydantic import ValidationError
from app.agent.events import Event


def test_event_requires_stage_and_type():
    event = Event(seq=1, at="2026-12-10T00:00:00Z", run_id="r1",
                  stage="solve", type="log", title="Time = 1")
    assert event.type == "log"
    with pytest.raises(ValidationError):
        Event(seq=2, at="...", run_id="r1", stage="solve", type="bogus", title="x")
