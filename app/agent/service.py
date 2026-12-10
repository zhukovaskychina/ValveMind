from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from uuid import uuid4

from app.jobs.store import JobStore


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class RunService:
    def __init__(self, store: JobStore, checkpointer, graphs: dict):
        self.store = store
        self.checkpointer = checkpointer
        self.graphs = graphs
        self._semaphore = asyncio.Semaphore(1)
        self._pending: list[str] = []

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

    def run_once(self, run_id: str) -> None:
        run = self.store.get_run(run_id)
        if run is None:
            return
        graph = self.graphs.get(run["kind"])
        if graph is None:
            raise KeyError(f"no graph for run kind: {run['kind']}")

        job_id = run["job_id"]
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
        except Exception as exc:
            self.store.append_event(
                run_id,
                job_id,
                {
                    "seq": 1,
                    "type": "failed",
                    "stage": run["kind"],
                    "title": str(exc),
                },
            )
            self.store.update_run(
                run_id, status="failed", error=str(exc), finished_at=_now()
            )
            self.store.update(job_id, status="failed", error=str(exc))
            raise

        events = result.get("events", []) if isinstance(result, dict) else []
        for item in events:
            self.store.append_event(run_id, job_id, item)

        self.store.update_run(run_id, status="done", progress=100, finished_at=_now())
        if run["kind"] == "intake":
            status = "intake_ready"
        elif run["kind"] in ("cfd", "rerun"):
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
        self.store.update_run(run_id, status="cancel_requested")
        if run is not None:
            self.store.update(run["job_id"], status="cancelled")

    def events(self, run_id: str, after: int = 0) -> list[dict]:
        return self.store.list_events(run_id, after)
