from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "data" / "raw" / "cynaps_batches_001_002_003_004_v1.2.0.jsonl"
sys.path.insert(0, str(ROOT / "src"))

from scope_checker.data.review import (  # noqa: E402
    EXPECTED_DATASET_SHA256,
    LABEL_DIMENSIONS,
    prepare_review_artifacts,
    validate_review_sidecar,
)


def _load_source_records():
    return [json.loads(line) for line in DATASET.read_text(encoding="utf-8").splitlines()]


def _generate(tmp_path: Path):
    return prepare_review_artifacts(
        dataset_path=DATASET,
        output_dir=tmp_path / "data" / "review",
        report_dir=tmp_path / "reports" / "data_audit",
    )


def test_review_plan_covers_all_records_and_meets_stratified_double_review(tmp_path):
    result = _generate(tmp_path)
    sidecar = json.loads(result["sidecar_path"].read_text(encoding="utf-8"))
    source = _load_source_records()

    assert result["record_count"] == 1017
    assert result["first_pass_assignments"] == 1017
    assert result["stratified_second_pass_target"] == math.ceil(1017 * 0.20) == 204
    assert result["second_pass_assignments"] >= 204
    assert result["second_pass_fraction"] >= 0.20
    assert sidecar["source_dataset"]["sha256"] == EXPECTED_DATASET_SHA256
    assert len(sidecar["records"]) == 1017
    validate_review_sidecar(sidecar, source)


def test_all_safety_uncertain_safety_handling_and_contrast_records_get_second_pass(tmp_path):
    _generate(tmp_path)
    sidecar = json.loads(
        (tmp_path / "data" / "review" / "phase1_review_sidecar_v0.1.json").read_text(
            encoding="utf-8"
        )
    )
    by_id = {entry["record_id"]: entry for entry in sidecar["records"]}
    source = _load_source_records()

    required_ids = {
        record["id"]
        for record in source
        if record["labels"]["expected_action"] == "safety_handling"
        or record["labels"]["safety_status"] == "uncertain"
        or record["contrast_set_id"] is not None
    }
    assert required_ids
    assert all(by_id[record_id]["second_pass_required"] for record_id in required_ids)


def test_batch_002_and_all_fallback_records_are_in_first_pass(tmp_path):
    _generate(tmp_path)
    assignments_path = tmp_path / "data" / "review" / "phase1_review_assignments_v0.1.csv"
    with assignments_path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    first_pass = {row["record_id"]: row for row in rows if row["review_round"] == "first_pass"}

    source = _load_source_records()
    for record in source:
        reasons = first_pass[record["id"]]["assignment_reasons_coordinator_only"]
        if record["metadata"]["batch_id"] == "BATCH_002":
            assert "batch_002_mandatory_first_pass_label_review" in reasons
        if record["labels"]["expected_action"] == "fallback":
            assert "all_fallback_first_pass_review" in reasons


def test_reviewer_packets_are_blinded_from_original_labels_and_provenance(tmp_path):
    _generate(tmp_path)
    packet_dir = tmp_path / "data" / "review" / "packets"
    for name in (
        "phase1_blind_review_round1_v0.1.csv",
        "phase1_blind_review_round2_v0.1.csv",
    ):
        with (packet_dir / name).open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            assert "query" in reader.fieldnames
            assert "conversation_history_json" in reader.fieldnames
            assert not any(field in reader.fieldnames for field in LABEL_DIMENSIONS)
            assert not any("original" in field for field in reader.fieldnames)
            assert not any("rationale" in field and field != "reviewed_rationale" for field in reader.fieldnames)
            assert not any("batch" in field or "scenario" in field for field in reader.fieldnames)
            rows = list(reader)
            assert rows
            assert all(not row["review_expected_action"] for row in rows)


def test_review_plan_is_deterministic_and_source_dataset_is_unchanged(tmp_path):
    before = DATASET.read_bytes()
    first = _generate(tmp_path / "first")
    second = _generate(tmp_path / "second")
    assert DATASET.read_bytes() == before
    assert first["dataset_sha256"] == second["dataset_sha256"]
    first_sidecar = json.loads(first["sidecar_path"].read_text(encoding="utf-8"))
    second_sidecar = json.loads(second["sidecar_path"].read_text(encoding="utf-8"))
    first_ids = [entry["record_id"] for entry in first_sidecar["records"] if entry["second_pass_required"]]
    second_ids = [entry["record_id"] for entry in second_sidecar["records"] if entry["second_pass_required"]]
    assert first_ids == second_ids


def test_review_plan_rejects_modified_source_dataset(tmp_path):
    modified = tmp_path / "modified.jsonl"
    modified.write_bytes(DATASET.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="Frozen dataset hash mismatch"):
        prepare_review_artifacts(modified, tmp_path / "review", tmp_path / "reports")


def test_sidecar_validator_rejects_changed_original_label(tmp_path):
    _generate(tmp_path)
    sidecar = json.loads(
        (tmp_path / "data" / "review" / "phase1_review_sidecar_v0.1.json").read_text(
            encoding="utf-8"
        )
    )
    source = _load_source_records()
    sidecar["records"][0]["original_labels"]["expected_action"] = "fallback"
    with pytest.raises(ValueError, match="Original labels mismatch"):
        validate_review_sidecar(sidecar, source)


def test_sidecar_validator_rejects_same_reviewer_for_independent_passes(tmp_path):
    _generate(tmp_path)
    sidecar = json.loads(
        (tmp_path / "data" / "review" / "phase1_review_sidecar_v0.1.json").read_text(
            encoding="utf-8"
        )
    )
    source = _load_source_records()
    entry = next(item for item in sidecar["records"] if item["second_pass_required"])
    entry["first_pass"]["reviewer_id"] = "reviewer_x"
    entry["second_pass"]["reviewer_id"] = "reviewer_x"
    with pytest.raises(ValueError, match="reviewers must differ"):
        validate_review_sidecar(sidecar, source)
