from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.agent.memory.case_card import build_case_card
from app.engine.cfd.solver import SolverCancelled
from app.jobs.store import JobStore


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class RunService:
    def __init__(
        self,
        store: JobStore,
        checkpointer,
        graphs: dict,
        output_dir: str | Path = "outputs/jobs",
        cases=None,
    ):
        self.store = store
        self.checkpointer = checkpointer
        self.graphs = graphs
        self.output_dir = Path(output_dir)
        self.cases = cases
        self._semaphore = asyncio.Semaphore(1)
        self._pending: list[str] = []
        self._cancelled: set[str] = set()

    def enqueue(self, job_id: str, kind: str, params: dict) -> str:
        run_id = uuid4().hex
        self.store.create_run(
            run_id, job_id, kind, json.dumps(params, ensure_ascii=False)
        )
        self.store.update(
            job_id, current_run_id=run_id, status="queued", stage="queued", progress=0
        )
        self._pending.append(run_id)
        return run_id

    def _fail(self, run_id: str, job_id: str, kind: str, message: str) -> None:
        self.store.append_event(
            run_id,
            job_id,
            {
                "seq": 0,
                "type": "failed",
                "stage": kind,
                "title": message,
            },
        )
        self.store.update_run(run_id, status="failed", error=message, finished_at=_now())
        self.store.update(job_id, status="failed", error=message)

    def _mark_cancelled(self, run_id: str, job_id: str, kind: str) -> None:
        self.store.append_event(
            run_id,
            job_id,
            {"seq": 0, "type": "cancelled", "stage": kind, "title": "已取消"},
        )
        self.store.update_run(run_id, status="cancelled", finished_at=_now())
        self.store.update(job_id, status="cancelled", stage=kind)

    def _save_case(self, job_id: str, params: dict, result: dict) -> None:
        report = result.get("report")
        if self.cases is None or not isinstance(report, dict):
            return
        card = build_case_card(job_id, report)
        if card["verdict"]["state"] not in ("feasible", "infeasible"):
            return
        if params.get("sensitivity") == "internal":
            card["sensitivity"] = "internal"
        self.cases.upsert(card)

    def _persist_result(self, job_id: str, run_id: str, result: dict) -> str | None:
        report = result.get("report")
        result_path = result.get("result_path")
        if result_path:
            self.store.update(job_id, result_path=str(result_path))
            return str(result_path)
        if report is None:
            return None
        path = self.output_dir / job_id / "runs" / run_id / "report.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        self.store.update(job_id, result_path=str(path))
        return str(path)

    def run_once(self, run_id: str) -> None:
        run = self.store.get_run(run_id)
        if run is None:
            return
        job_id = run["job_id"]
        graph = self.graphs.get(run["kind"])
        if graph is None:
            self._fail(run_id, job_id, run["kind"], f"no graph for run kind: {run['kind']}")
            return

        params = json.loads(run["params_json"] or "{}")
        self.store.update_run(run_id, status="running", started_at=_now())
        self.store.update(
            job_id, status=f"{run['kind']}_running", stage=run["kind"], progress=5
        )

        state = {
            "job_id": job_id,
            "run_id": run_id,
            "params": params,
            "events": [],
        }
        config = {
            "configurable": {"thread_id": f"{job_id}:{run['kind']}:{run_id}"}
        }
        try:
            result = graph.invoke(state, config)
        except SolverCancelled:
            self._mark_cancelled(run_id, job_id, run["kind"])
            return
        except Exception as exc:
            self._fail(run_id, job_id, run["kind"], str(exc))
            raise

        if self.is_cancelled(run_id):
            self._mark_cancelled(run_id, job_id, run["kind"])
            return

        events = result.get("events", []) if isinstance(result, dict) else []
        for item in events:
            self.store.append_event(run_id, job_id, item)
        if not any(item.get("type") in ("done", "failed") for item in events):
            self.store.append_event(
                run_id,
                job_id,
                {"seq": 0, "type": "done", "stage": run["kind"], "title": "完成"},
            )

        if isinstance(result, dict):
            self._persist_result(job_id, run_id, result)
            if run["kind"] == "full":
                self._save_case(job_id, params, result)

        self.store.update_run(run_id, status="done", progress=100, finished_at=_now())
        if run["kind"] == "intake":
            status = "intake_ready"
        elif run["kind"] in ("cfd", "rerun", "full"):
            status = "done"
            self.store.update(job_id, latest_success_run_id=run_id)
        else:
            status = "done"
        self.store.update(job_id, status=status, stage=run["kind"], progress=100)

    async def run_guarded(self, run_id: str) -> None:
        run = self.store.get_run(run_id)
        if run is not None and run["kind"] in ("cfd", "rerun", "plot"):
            async with self._semaphore:
                self.run_once(run_id)
        else:
            self.run_once(run_id)

    def cancel(self, run_id: str) -> None:
        run = self.store.get_run(run_id)
        self._cancelled.add(run_id)
        self.store.update_run(run_id, status="cancel_requested")
        if run is not None:
            self.store.update(run["job_id"], status="cancelled")

    def is_cancelled(self, run_id: str) -> bool:
        return run_id in self._cancelled

    def events(self, run_id: str, after: int = 0) -> list[dict]:
        return self.store.list_events(run_id, after)
