from __future__ import annotations

import json
from pathlib import Path

from scope_checker.data.audit import audit_dataset, write_audit_outputs

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "data" / "raw" / "cynaps_batches_001_002_003_004_v1.2.0.jsonl"
MANIFEST = ROOT / "data" / "raw" / "cynaps_batches_001_002_003_004_manifest.json"


def test_frozen_dataset_audit_integrity_and_counts():
    report = audit_dataset(DATASET, MANIFEST)
    assert report["dataset"]["parsed_records"] == 1017
    assert report["dataset"]["hash_matches_frozen_snapshot"] is True
    assert report["dataset"]["record_count_matches_frozen_snapshot"] is True
    assert report["manifest"]["hash_matches_frozen_snapshot"] is True
    assert report["manifest"]["record_count_matches_dataset"] is True
    assert report["validation"]["json_parse_error_count"] == 0
    assert report["validation"]["schema_error_count"] == 0
    assert report["validation"]["duplicate_id_count"] == 0


def test_audit_reproduces_known_action_and_batch_distributions():
    report = audit_dataset(DATASET, MANIFEST)
    assert report["distributions"]["by_expected_action"] == {
        "allow": 484,
        "fallback": 214,
        "out_of_scope": 217,
        "safety_handling": 102,
    }
    assert report["distributions"]["by_batch"] == {
        "BATCH_001": 25,
        "BATCH_002": 515,
        "BATCH_003": 241,
        "BATCH_004": 236,
    }


def test_duplicate_audit_and_context_coverage_match_snapshot():
    report = audit_dataset(DATASET, MANIFEST)
    assert report["duplicates"]["exact_normalised_query_duplicate_group_count"] == 0
    assert report["duplicates"]["exact_normalised_query_and_history_duplicate_group_count"] == 0
    assert report["context"]["records_with_history"] == 294
    assert report["context"]["history_4plus"] == 161
    assert report["context"]["history_6plus"] == 57


def test_review_queue_covers_every_record_and_priority_groups():
    report = audit_dataset(DATASET, MANIFEST)
    queue = report["review_queue"]
    assert queue["record_count"] == 1017
    assert queue["priority_counts"]["P0"] == 102
    assert queue["priority_counts"]["P1"] == 214
    assert queue["flag_counts"]["batch_002_mandatory_label_review"] == 515
    assert queue["flag_counts"]["safety_handling_independent_review_required"] == 102
    assert queue["flag_counts"]["fallback_label_review_required"] == 214
    assert sum(queue["priority_counts"].values()) == 1017


def test_batch_002_repeated_rationales_are_reported_without_rewriting():
    report = audit_dataset(DATASET, MANIFEST)
    batch_002 = report["labels_and_consistency"]["rationale_summary_by_batch"]["BATCH_002"]
    assert batch_002["unique_rationales"] == 21
    assert batch_002["records_in_repeated_rationale_groups"] == 498
    assert batch_002["repeated_rationale_groups"] >= 4


def test_audit_outputs_are_created_and_source_hash_stays_unchanged(tmp_path):
    before = DATASET.read_bytes()
    report = audit_dataset(DATASET, MANIFEST)
    outputs = write_audit_outputs(report, tmp_path)
    after = DATASET.read_bytes()
    assert before == after
    assert len(outputs) == 4
    assert all(path.is_file() for path in outputs)
    parsed = json.loads(outputs[0].read_text(encoding="utf-8"))
    assert parsed["dataset"]["parsed_records"] == 1017
