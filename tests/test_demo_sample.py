from pathlib import Path


def test_demo_dir_contains_only_synthetic_sample():
    files = {p.name for p in Path("app/demo").glob("*")}
    assert "sample.pdf" in files
    assert "sample_params.json" in files
    assert not any("fevisa" in f.lower() or "yinke" in f.lower() for f in files)
