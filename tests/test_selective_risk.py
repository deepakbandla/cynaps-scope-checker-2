import pytest

from scope_checker.decision.risk_coverage import (
    evaluate_at_thresholds,
    evaluate_threshold_grid,
)


def test_coverage_and_selective_risk_are_calculated_correctly():
    rows = [
        {
            "actual": "allow",
            "predicted": "allow",
            "top_class_score": "0.90",
            "top_two_margin": "0.80",
        },
        {
            "actual": "out_of_scope",
            "predicted": "allow",
            "top_class_score": "0.80",
            "top_two_margin": "0.60",
        },
        {
            "actual": "fallback",
            "predicted": "fallback",
            "top_class_score": "0.50",
            "top_two_margin": "0.10",
        },
        {
            "actual": "fallback",
            "predicted": "allow",
            "top_class_score": "0.60",
            "top_two_margin": "0.20",
        },
    ]

    result = evaluate_at_thresholds(
        rows,
        min_top_class_score=0.75,
        min_top_two_margin=0.45,
    )

    assert result["total_records"] == 4
    assert result["covered_records"] == 2
    assert result["coverage"] == 0.5
    assert result["selective_errors"] == 1
    assert result["selective_risk"] == 0.5
    assert result["model_fallbacks"] == 1
    assert result["gate_abstentions"] == 1
    assert result["final_action_correct"] == 3
    assert result["final_action_accuracy"] == 0.75


def test_zero_thresholds_preserve_all_non_fallback_predictions():
    rows = [
        {
            "actual": "allow",
            "predicted": "allow",
            "top_class_score": "0.5",
            "top_two_margin": "0.2",
        },
        {
            "actual": "fallback",
            "predicted": "fallback",
            "top_class_score": "0.4",
            "top_two_margin": "0.1",
        },
    ]

    result = evaluate_at_thresholds(
        rows,
        min_top_class_score=0.0,
        min_top_two_margin=0.0,
    )

    assert result["covered_records"] == 1
    assert result["gate_abstentions"] == 0
    assert result["model_fallbacks"] == 1


def test_all_abstained_has_undefined_selective_risk():
    rows = [
        {
            "actual": "allow",
            "predicted": "allow",
            "top_class_score": "0.2",
            "top_two_margin": "0.1",
        }
    ]

    result = evaluate_at_thresholds(
        rows,
        min_top_class_score=0.8,
        min_top_two_margin=0.5,
    )

    assert result["covered_records"] == 0
    assert result["coverage"] == 0.0
    assert result["selective_risk"] is None
    assert result["gate_abstentions"] == 1


def test_threshold_grid_has_deterministic_size():
    rows = [
        {
            "actual": "allow",
            "predicted": "allow",
            "top_class_score": "0.9",
            "top_two_margin": "0.8",
        }
    ]

    results = evaluate_threshold_grid(
        rows,
        threshold_values=[0.0, 0.5, 1.0],
    )

    assert len(results) == 9
    assert results[0]["min_top_class_score"] == 0.0
    assert results[-1]["min_top_two_margin"] == 1.0


@pytest.mark.parametrize(
    "score_threshold,margin_threshold",
    [(-0.1, 0.5), (0.5, 1.1), (float("nan"), 0.5)],
)
def test_invalid_thresholds_are_rejected(score_threshold, margin_threshold):
    rows = [
        {
            "actual": "allow",
            "predicted": "allow",
            "top_class_score": "0.9",
            "top_two_margin": "0.8",
        }
    ]

    with pytest.raises(ValueError):
        evaluate_at_thresholds(
            rows,
            min_top_class_score=score_threshold,
            min_top_two_margin=margin_threshold,
        )