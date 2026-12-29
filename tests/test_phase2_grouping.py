import json
from pathlib import Path

from scope_checker.data.grouping import build_semantic_group_map, load_frozen_records
from scope_checker.data.splitting import assign_group_splits, build_split_rows

DATASET = Path(__file__).parents[1] / "data/raw/cynaps_batches_001_002_003_004_v1.2.0.jsonl"


def test_frozen_dataset_loads_with_expected_count_and_hash():
    records, digest = load_frozen_records(DATASET)
    assert len(records) == 1017
    assert digest == "15519b39a1226f6013b3a6f15f605ea3af02df9189022bc734699decec213093"


def test_group_map_covers_every_record_once():
    records, _ = load_frozen_records(DATASET)
    rows = build_semantic_group_map(records)
    assert len(rows) == len(records)
    assert len({row["record_id"] for row in rows}) == len(records)
    assert all(row["split_group_id"].startswith("SG_") for row in rows)


def test_contrast_set_members_stay_together():
    records, _ = load_frozen_records(DATASET)
    rows = build_semantic_group_map(records)
    group_by_id = {row["record_id"]: row["split_group_id"] for row in rows}
    contrast_groups = {}
    for record in records:
        contrast_id = record["contrast_set_id"]
        if contrast_id:
            contrast_groups.setdefault(contrast_id, set()).add(group_by_id[record["id"]])
    assert contrast_groups
    assert all(len(group_ids) == 1 for group_ids in contrast_groups.values())


def test_group_assignment_is_deterministic_and_group_safe():
    records, _ = load_frozen_records(DATASET)
    groups = build_semantic_group_map(records)
    first = assign_group_splits(records, groups, seed=20261229)
    second = assign_group_splits(records, groups, seed=20261229)
    assert first == second
    group_splits = {}
    for row in groups:
        group_splits.setdefault(row["split_group_id"], set()).add(first[row["record_id"]])
    assert all(len(splits) == 1 for splits in group_splits.values())
    assert set(first.values()) == {"train", "validation", "locked_test"}


def test_safety_handling_is_excluded_from_exploratory_baseline():
    records, _ = load_frozen_records(DATASET)
    groups = build_semantic_group_map(records)
    assignments = assign_group_splits(records, groups)
    rows = build_split_rows(records, groups, assignments)
    safety = [row for row in rows if row["expected_action"] == "safety_handling"]
    assert len(safety) == 102
    assert all(row["exploratory_baseline_eligible"] == "false" for row in safety)
    assert all(row["baseline_exclusion_reason"] == "unreviewed_safety_sensitive_label" for row in safety)


def test_no_raw_record_fields_are_added_to_group_map():
    records, _ = load_frozen_records(DATASET)
    rows = build_semantic_group_map(records)
    assert set(rows[0]) == {"record_id", "split_group_id", "group_size", "grouping_basis", "record_grouping_evidence"}
