from __future__ import annotations

import json
from uuid import uuid4

from app.jobs.store import JobStore


class RunManager:
    def __init__(self, store: JobStore, runner=None):
        self.store = store
        self.runner = runner
        self._queue: list[dict] = []

    def submit(self, job_id: str, kind: str, params: dict) -> str:
        run_id = uuid4().hex
        self.store.create_run(run_id, job_id, kind, json.dumps(params, ensure_ascii=False))
        self.store.update(job_id, current_run_id=run_id, status="queued", stage="queued")
        self._queue.append(
            {"run_id": run_id, "job_id": job_id, "kind": kind, "params": params}
        )
        return run_id

    def cancel(self, run_id: str) -> None:
        self.store.update_run(run_id, status="cancelled")
