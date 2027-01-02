from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from scope_checker.models.baseline import (
    _metrics,
    run_exploratory_baselines,
)
from scope_checker.data.experiments import _read_assignments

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
        _read_assignments(path.read_bytes(), validation_only=False)


def test_full_baseline_pipeline_keeps_locked_test_sealed_and_excludes_safety(tmp_path: Path):
    splits_path = ROOT / "data/splits/split_assignments_v0.1.csv"
    report_path = ROOT / "reports/data_audit/phase2_split_report_v0.1.json"
    result = run_exploratory_baselines(
        dataset_path=DATASET,
        split_assignments_path=splits_path,
        split_report_path=report_path,
        output_dir=tmp_path / "reports",
        model_path=tmp_path / "models/tfidf.joblib",
    )

    assert result["report_version"] == "0.2.0"
    assert str(tmp_path) not in json.dumps(result)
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
    locked_ids = {line.split(",")[0] for line in splits_path.read_text(encoding="utf-8-sig").splitlines() if line.split(",")[2] == "locked_test"}
    assert not ({row["record_id"] for row in predictions} & locked_ids)
