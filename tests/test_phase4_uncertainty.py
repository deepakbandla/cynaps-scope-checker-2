import pytest

from scope_checker.models.uncertainty import analyze_uncertainty


def _row(actual, predicted, scores):
    ranked = sorted(scores.values(), reverse=True)

    return {
        "actual": actual,
        "predicted": predicted,
        "class_scores": scores,
        "top_class_score": ranked[0],
        "top_two_margin": ranked[0] - ranked[1],
    }


def test_uncertainty_analysis_separates_correct_and_incorrect_predictions():
    rows = [
        _row(
            "allow",
            "allow",
            {"allow": 0.80, "out_of_scope": 0.10, "fallback": 0.10},
        ),
        _row(
            "fallback",
            "allow",
            {"allow": 0.45, "out_of_scope": 0.30, "fallback": 0.25},
        ),
        _row(
            "out_of_scope",
            "out_of_scope",
            {"allow": 0.10, "out_of_scope": 0.75, "fallback": 0.15},
        ),
    ]

    result = analyze_uncertainty(rows)

    assert result["record_count"] == 3
    assert result["accuracy"] == pytest.approx(2 / 3)
    assert result["correct_predictions"]["record_count"] == 2
    assert result["incorrect_predictions"]["record_count"] == 1

    assert (
        result["correct_predictions"]["top_class_score"]["mean"]
        > result["incorrect_predictions"]["top_class_score"]["mean"]
    )


def test_class_specific_support_is_reported():
    rows = [
        _row(
            "allow",
            "allow",
            {"allow": 0.80, "out_of_scope": 0.10, "fallback": 0.10},
        ),
        _row(
            "fallback",
            "fallback",
            {"allow": 0.10, "out_of_scope": 0.10, "fallback": 0.80},
        ),
    ]

    result = analyze_uncertainty(rows)

    assert result["by_actual_class"]["allow"]["support"] == 1
    assert result["by_actual_class"]["out_of_scope"]["support"] == 0
    assert result["by_actual_class"]["fallback"]["support"] == 1


def test_empty_prediction_list_is_rejected():
    with pytest.raises(ValueError, match="At least one"):
        analyze_uncertainty([])


def test_invalid_class_score_sum_is_rejected():
    rows = [
        {
            "actual": "allow",
            "predicted": "allow",
            "class_scores": {
                "allow": 0.80,
                "out_of_scope": 0.30,
                "fallback": 0.10,
            },
            "top_class_score": 0.80,
            "top_two_margin": 0.50,
        }
    ]

    with pytest.raises(ValueError, match="sum to one"):
        analyze_uncertainty(rows)


def test_inconsistent_top_two_margin_is_rejected():
    rows = [
        {
            "actual": "allow",
            "predicted": "allow",
            "class_scores": {
                "allow": 0.80,
                "out_of_scope": 0.10,
                "fallback": 0.10,
            },
            "top_class_score": 0.80,
            "top_two_margin": 0.20,
        }
    ]

    with pytest.raises(ValueError, match="Top-two margin"):
        analyze_uncertainty(rows)


def test_prediction_must_match_highest_class_score():
    rows = [
        {
            "actual": "allow",
            "predicted": "fallback",
            "class_scores": {
                "allow": 0.80,
                "out_of_scope": 0.10,
                "fallback": 0.10,
            },
            "top_class_score": 0.80,
            "top_two_margin": 0.70,
        }
    ]

    with pytest.raises(ValueError, match="highest class score"):
        analyze_uncertainty(rows)