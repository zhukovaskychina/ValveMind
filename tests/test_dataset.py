import json

from scripts.gen_dataset import build_dataset
from scripts.validate_dataset import validate_dataset


def test_build_dataset_splits_by_template(tmp_path):
    manifest = build_dataset(tmp_path, train=4, dev=2, test=2, hard_test=1, seed=42)
    assert manifest["counts"] == {"train": 4, "dev": 2, "test": 2, "hard_test": 1}
    train = [
        json.loads(x)
        for x in (tmp_path / "train.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    test = [
        json.loads(x)
        for x in (tmp_path / "test.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert {row["template"] for row in train}.isdisjoint(
        {row["template"] for row in test}
    )


def test_validate_dataset_reports_no_errors(tmp_path):
    build_dataset(tmp_path, train=4, dev=2, test=2, hard_test=1, seed=42)
    assert validate_dataset(tmp_path) == []


def test_validate_dataset_detects_duplicate_drawing_no(tmp_path):
    build_dataset(tmp_path, train=4, dev=2, test=2, hard_test=1, seed=42)
    rows = [
        json.loads(x)
        for x in (tmp_path / "test.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    rows[1]["gt"]["drawing_no"] = rows[0]["gt"]["drawing_no"]
    (tmp_path / "test.jsonl").write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows),
        encoding="utf-8",
    )
    errors = validate_dataset(tmp_path)
    assert any("duplicate drawing_no" in error for error in errors)
