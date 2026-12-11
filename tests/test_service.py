import json
from pathlib import Path

from app.agent.memory import CaseStore
from app.agent.service import RunService
from app.jobs.store import JobStore
from tests.test_case_memory import report_fixture


class FakeGraph:
    def __init__(self, events, report=None):
        self.events = events
        self.report = report

    def invoke(self, state, config=None):
        out = {**state, "events": self.events}
        if self.report is not None:
            out["report"] = self.report
        return out


def _new(tmp_path, graphs):
    store = JobStore(tmp_path / "jobs.db")
    service = RunService(
        store, checkpointer=None, graphs=graphs, output_dir=tmp_path / "jobs"
    )
    return store, service, store.create("{}", None)


def test_service_runs_and_records_events(tmp_path):
    store, service, job_id = _new(
        tmp_path,
        {
            "intake": FakeGraph(
                [
                    {"seq": 1, "type": "stage", "stage": "convert"},
                    {"seq": 2, "type": "done", "stage": "process"},
                ]
            )
        },
    )
    run_id = service.enqueue(job_id, "intake", {})
    service.run_once(run_id)
    assert [e["seq"] for e in service.events(run_id)] == [1, 2]
    assert store.get(job_id).status == "intake_ready"


def test_events_after_seq(tmp_path):
    store, service, job_id = _new(
        tmp_path,
        {
            "intake": FakeGraph(
                [
                    {"seq": 1, "type": "stage", "stage": "a"},
                    {"seq": 2, "type": "stage", "stage": "b"},
                ]
            )
        },
    )
    run_id = service.enqueue(job_id, "intake", {})
    service.run_once(run_id)
    assert [e["seq"] for e in service.events(run_id, after=1)] == [2, 3]


def test_missing_graph_marks_failed_and_returns(tmp_path):
    store, service, job_id = _new(tmp_path, {})
    run_id = service.enqueue(job_id, "cfd", {})
    service.run_once(run_id)
    assert store.get_run(run_id)["status"] == "failed"
    assert service.events(run_id)[-1]["type"] == "failed"
    assert store.get(job_id).status == "failed"


def test_graph_without_done_event_gets_terminal_event(tmp_path):
    store, service, job_id = _new(
        tmp_path,
        {"intake": FakeGraph([{"seq": 1, "type": "stage", "stage": "convert"}])},
    )
    run_id = service.enqueue(job_id, "intake", {})
    service.run_once(run_id)
    assert service.events(run_id)[-1]["type"] == "done"


def test_graph_with_done_event_does_not_get_duplicate(tmp_path):
    store, service, job_id = _new(
        tmp_path,
        {"intake": FakeGraph([{"seq": 1, "type": "done", "stage": "process"}])},
    )
    run_id = service.enqueue(job_id, "intake", {})
    service.run_once(run_id)
    assert [e["type"] for e in service.events(run_id)] == ["done"]


def test_full_run_with_verdict_is_saved_as_case(tmp_path):
    store = JobStore(tmp_path / "jobs.db")
    cases = CaseStore(tmp_path / "cases.db")
    service = RunService(
        store,
        checkpointer=None,
        graphs={"full": FakeGraph([{"seq": 1, "type": "done", "stage": "full"}], report=report_fixture())},
        output_dir=tmp_path / "jobs",
        cases=cases,
    )
    job_id = store.create("{}", None)
    run_id = service.enqueue(job_id, "full", {})
    service.run_once(run_id)
    cards = cases.list()
    assert len(cards) == 1
    assert cards[0]["case_id"] == job_id
    assert cards[0]["verdict"]["state"] == "feasible"


def test_internal_case_requires_explicit_sensitivity(tmp_path):
    store = JobStore(tmp_path / "jobs.db")
    cases = CaseStore(tmp_path / "cases.db")
    service = RunService(
        store,
        checkpointer=None,
        graphs={"full": FakeGraph([{"seq": 1, "type": "done", "stage": "full"}], report=report_fixture())},
        output_dir=tmp_path / "jobs",
        cases=cases,
    )
    job_id = store.create("{}", None)
    run_id = service.enqueue(job_id, "full", {"sensitivity": "internal"})
    service.run_once(run_id)
    assert cases.list() == []
    assert cases.list(public_only=False)[0]["sensitivity"] == "internal"


def test_cancel_during_run_marks_run_cancelled(tmp_path):
    store = JobStore(tmp_path / "jobs.db")
    job_id = store.create("{}", None)

    class CancellingGraph:
        def __init__(self):
            self.service = None

        def invoke(self, state, config=None):
            self.service.cancel(state["run_id"])
            return {**state, "events": [], "report": {"status": "done"}}

    graph = CancellingGraph()
    service = RunService(
        store, checkpointer=None, graphs={"cfd": graph}, output_dir=tmp_path / "jobs"
    )
    graph.service = service
    run_id = service.enqueue(job_id, "cfd", {})
    service.run_once(run_id)
    assert store.get_run(run_id)["status"] == "cancelled"
    assert service.events(run_id)[-1]["type"] == "cancelled"
    assert store.get(job_id).status == "cancelled"
    assert store.get(job_id).result_path is None


def test_solver_cancellation_marks_run_cancelled_not_failed(tmp_path):
    from app.engine.cfd.solver import SolverCancelled

    class AbortingGraph:
        def invoke(self, state, config=None):
            raise SolverCancelled("run cancelled")

    store, service, job_id = _new(tmp_path, {"cfd": AbortingGraph()})
    run_id = service.enqueue(job_id, "cfd", {})
    service.run_once(run_id)
    run = store.get_run(run_id)
    assert run["status"] == "cancelled"
    assert run["error"] is None
    assert service.events(run_id)[-1]["type"] == "cancelled"


def test_report_is_persisted_and_result_path_updated(tmp_path):
    store, service, job_id = _new(
        tmp_path,
        {
            "cfd": FakeGraph(
                [{"seq": 1, "type": "done", "stage": "cfd"}],
                report={"status": "done"},
            )
        },
    )
    run_id = service.enqueue(job_id, "cfd", {})
    service.run_once(run_id)
    job = store.get(job_id)
    assert job.result_path
    saved = Path(job.result_path)
    assert saved.exists()
    assert json.loads(saved.read_text(encoding="utf-8")) == {"status": "done"}
