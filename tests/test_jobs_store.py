from app.jobs.store import JobStore


def test_job_lifecycle(tmp_path):
    store = JobStore(tmp_path / "jobs.db")
    job_id = store.create("{}", None)
    assert store.get(job_id).status == "queued"
    store.update(job_id, status="running", stage="mesh", progress=40)
    job = store.get(job_id)
    assert job.stage == "mesh" and job.progress == 40
