import pytest
from app.agent.service import RunService
from app.jobs.store import JobStore


class FakeGraph:
    def __init__(self, events):
        self.events = events

    def invoke(self, state, config=None):
        return {**state, "events": self.events}


def test_service_runs_and_records_events(tmp_path):
    store = JobStore(tmp_path / "jobs.db")
    job_id = store.create("{}", None)
    service = RunService(store, checkpointer=None, graphs={"intake": FakeGraph([
        {"seq": 1, "type": "stage", "stage": "convert"},
        {"seq": 2, "type": "done", "stage": "process"},
    ])})
    run_id = service.enqueue(job_id, "intake", {})
    service.run_once(run_id)
    assert [e["seq"] for e in service.events(run_id)] == [1, 2]
    assert store.get(job_id).status == "intake_ready"


def test_events_after_seq(tmp_path):
    store = JobStore(tmp_path / "jobs.db")
    job_id = store.create("{}", None)
    service = RunService(store, checkpointer=None, graphs={"intake": FakeGraph([
        {"seq": 1, "type": "stage", "stage": "a"},
        {"seq": 2, "type": "stage", "stage": "b"},
    ])})
    run_id = service.enqueue(job_id, "intake", {})
    service.run_once(run_id)
    assert [e["seq"] for e in service.events(run_id, after=1)] == [2]
