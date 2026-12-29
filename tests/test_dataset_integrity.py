import hashlib
import json
from pathlib import Path

import pytest

from scope_checker.data.schema import (
    RecordValidationError,
    validate_record,
    validate_records,
)

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
DATASET = RAW_DIR / "cynaps_batches_001_002_003_004_v1.2.0.jsonl"
MANIFEST = RAW_DIR / "cynaps_batches_001_002_003_004_manifest.json"

EXPECTED_DATASET_SHA256 = "15519b39a1226f6013b3a6f15f605ea3af02df9189022bc734699decec213093"
EXPECTED_MANIFEST_SHA256 = "0e6acb6344d409f753d44e36335d9fe1155825469099f9d2e0016374634bf8e7"
EXPECTED_ACTION_COUNTS = {
    "allow": 484,
    "out_of_scope": 217,
    "fallback": 214,
    "safety_handling": 102,
}


def load_records():
    return [json.loads(line) for line in DATASET.read_text(encoding="utf-8").splitlines()]


def test_raw_dataset_hash_is_unchanged():
    assert hashlib.sha256(DATASET.read_bytes()).hexdigest() == EXPECTED_DATASET_SHA256


def test_raw_manifest_hash_is_unchanged():
    assert hashlib.sha256(MANIFEST.read_bytes()).hexdigest() == EXPECTED_MANIFEST_SHA256


def test_manifest_snapshot_matches_candidate_dataset():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert manifest["schema_version"] == "1.2.0"
    assert manifest["cumulative_candidate_count"] == 1017
    assert manifest["all_records_pending"] is True


def test_all_candidate_records_pass_schema_validation():
    assert validate_records(load_records()) == 1017


def test_candidate_dataset_has_expected_action_counts():
    records = load_records()
    counts = {}
    for record in records:
        action = record["labels"]["expected_action"]
        counts[action] = counts.get(action, 0) + 1
    assert counts == EXPECTED_ACTION_COUNTS


def test_schema_rejects_unapproved_input_field():
    record = load_records()[0]
    record["input"]["scenario_group"] = "not_allowed"
    with pytest.raises(RecordValidationError, match="unexpected keys"):
        validate_record(record)
