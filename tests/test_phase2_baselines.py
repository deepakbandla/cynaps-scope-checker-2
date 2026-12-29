from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from scope_checker.models.baseline import (
    _metrics,
    _read_split_assignments,
    run_exploratory_baselines,
)
from scope_checker.data.grouping import build_semantic_group_map, load_frozen_records
from scope_checker.data.splitting import assign_group_splits, build_split_rows, summarize_splits

ROOT = Path(__file__).parents[1]
DATASET = ROOT / "data/raw/cynaps_batches_001_002_003_004_v1.2.0.jsonl"


def test_metrics_reports_all_three_classes_and_boundary_errors():
    result = _metrics(
        ["allow", "out_of_scope", "fallback", "allow"],
        ["out_of_scope", "allow", "fallback", "allow"],
    )
    assert result["record_count"] == 4
    assert result["allow_boundary_errors"]["false_acceptance_out_of_scope_predicted_allow"] == 1
    assert result["allow_boundary_errors"]["false_rejection_allow_predicted_out_of_scope"] == 1
    assert result["confusion_matrix"]["labels_order"] == ["allow", "out_of_scope", "fallback"]


def test_split_reader_rejects_group_crossing_partitions(tmp_path: Path):
    path = tmp_path / "splits.csv"
    fields = [
        "record_id", "split_group_id", "split", "expected_action",
        "exploratory_baseline_eligible", "baseline_exclusion_reason", "scenario_group",
    ]
    rows = [
        {"record_id": "r1", "split_group_id": "g1", "split": "train", "expected_action": "allow", "exploratory_baseline_eligible": "true", "baseline_exclusion_reason": "", "scenario_group": "x"},
        {"record_id": "r2", "split_group_id": "g1", "split": "validation", "expected_action": "allow", "exploratory_baseline_eligible": "true", "baseline_exclusion_reason": "", "scenario_group": "x"},
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    with pytest.raises(ValueError, match="crosses split boundaries"):
        _read_split_assignments(path, expected_count=2)


def test_full_baseline_pipeline_keeps_locked_test_sealed_and_excludes_safety(tmp_path: Path):
    records, _ = load_frozen_records(DATASET)
    group_rows = build_semantic_group_map(records)
    assignments = assign_group_splits(records, group_rows, seed=20261229)
    split_rows = build_split_rows(records, group_rows, assignments)

    splits_path = tmp_path / "split_assignments.csv"
    with splits_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(split_rows[0]))
        writer.writeheader()
        writer.writerows(split_rows)

    report_path = tmp_path / "split_report.json"
    report_path.write_text(json.dumps({"source_sha256": "15519b39a1226f6013b3a6f15f605ea3af02df9189022bc734699decec213093", "split_summary": summarize_splits(split_rows)}), encoding="utf-8")

    result = run_exploratory_baselines(
        dataset_path=DATASET,
        split_assignments_path=splits_path,
        split_report_path=report_path,
        output_dir=tmp_path / "reports",
        model_path=tmp_path / "models/tfidf.joblib",
    )

    assert result["training"]["records"] == 639
    assert result["validation"]["records"] == 138
    assert result["training"]["safety_handling_excluded"] == 72
    assert result["validation"]["safety_handling_excluded"] == 15
    assert result["locked_test"]["status"] == "SEALED_NOT_USED"
    assert result["locked_test"]["records_evaluated"] == 0
    assert set(result["baselines"]) == {
        "dummy_most_frequent",
        "tfidf_word_1_2_char_wb_3_5_logistic_regression",
        "tfidf_word_1_2_char_wb_3_5_linear_svc",
    }
    assert (tmp_path / "models/tfidf.joblib").exists()
    assert (tmp_path / "models/phase2_tfidf_linear_svc_v0.1.joblib").exists()
    assert (tmp_path / "reports/phase2_baseline_v0.2.md").exists()

    with (tmp_path / "reports/phase2_validation_predictions_v0.1.csv").open(encoding="utf-8-sig", newline="") as handle:
        predictions = list(csv.DictReader(handle))
    assert len(predictions) == 138
    assert "tfidf_linear_svm_predicted" in predictions[0]
    locked_ids = {row["record_id"] for row in split_rows if row["split"] == "locked_test"}
    assert not ({row["record_id"] for row in predictions} & locked_ids)
