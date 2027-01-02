import csv
import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

from scope_checker.data.grouping import build_semantic_group_map, load_frozen_records
from scope_checker.data.schema import RecordValidationError, validate_record
from scope_checker.data.splitting import assign_group_splits

DATA = Path(__file__).resolve().parents[1] / "data"


def test_split_cli_accepts_relative_output(tmp_path, monkeypatch):
    from scripts.prepare_splits import main

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["prepare_splits", "--output", "out", "--report", "report.json"])
    assert main() == 0
    report = json.loads(Path("report.json").read_text(encoding="utf8"))
    for name in report["artifacts"]:
        assert Path(name).read_bytes() == (DATA / "splits" / Path(name).name).read_bytes()


def test_frozen_map_reproduces_and_seed_links_are_transitive():
    records, _ = load_frozen_records(next((DATA / "raw").glob("*.jsonl")))
    with (DATA / "splits/semantic_group_map_v0.1.csv").open(encoding="utf-8-sig") as stream:
        assert build_semantic_group_map(records) == list(csv.DictReader(stream))
    a, b, c = deepcopy(records[:3])
    for i, item in enumerate([a, b, c]):
        item["intent_cluster_id"] = item["lineage_root_id"] = str(i)
        item["metadata"]["conversation_id"] = None
        item["contrast_set_id"] = None
    a["metadata"]["seed_id"] = b["metadata"]["seed_id"] = "shared"
    b["metadata"]["conversation_id"] = c["metadata"]["conversation_id"] = "thread"
    groups = build_semantic_group_map([a, b, c])
    assert len({r["split_group_id"] for r in groups}) == 1
    assert "seed_id" in groups[0]["grouping_basis"]


def test_invalid_group_allocations():
    records = [{"id": str(i)} for i in range(3)]
    rows = [{"record_id": r["id"], "split_group_id": r["id"]} for r in records]
    for broken in (rows + rows[:1], rows[:2], rows[:2] + [dict(rows[2], split_group_id=" ")]):
        with pytest.raises(ValueError):
            assign_group_splits(records, broken)
    with pytest.raises(ValueError):
        assign_group_splits(records, rows, ratios=dict(train=float("nan"), validation=1, locked_test=1))


@pytest.mark.parametrize("role, content", [([], "ok"), ("user", "  "), ("assistant", None)])
def test_invalid_history(role, content):
    records, _ = load_frozen_records(next((DATA / "raw").glob("*.jsonl")))
    records[0]["input"]["conversation_history"] = [dict(role=role, content=content)]
    with pytest.raises(RecordValidationError):
        validate_record(records[0])
