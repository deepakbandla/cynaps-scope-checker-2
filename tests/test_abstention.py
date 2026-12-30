import pytest

from scope_checker.decision.abstention import AbstentionThresholds, apply_abstention


def prediction(action="allow", score=0.82, margin=0.51):
    return {
        "predicted_action": action,
        "top_class_score": score,
        "top_two_margin": margin,
        "score_semantics": "uncalibrated_predict_proba",
    }


def test_disabled_gate_preserves_model_action():
    result = apply_abstention(prediction(), enabled=False)
    assert result["final_action"] == "allow"
    assert result["abstained"] is False
    assert result["abstention_reason_codes"] == ["ABSTENTION_DISABLED"]


def test_enabled_gate_accepts_scores_meeting_both_thresholds():
    thresholds = AbstentionThresholds(0.75, 0.45)
    result = apply_abstention(prediction(), enabled=True, thresholds=thresholds)
    assert result["final_action"] == "allow"
    assert result["abstained"] is False
    assert result["abstention_reason_codes"] == ["ABSTENTION_GATE_ACCEPTED"]


@pytest.mark.parametrize(
    "score,margin,expected_reasons",
    [
        (0.70, 0.50, ["TOP_CLASS_SCORE_BELOW_THRESHOLD", "ABSTAINED_TO_FALLBACK"]),
        (0.80, 0.30, ["TOP_TWO_MARGIN_BELOW_THRESHOLD", "ABSTAINED_TO_FALLBACK"]),
        (
            0.70,
            0.30,
            [
                "TOP_CLASS_SCORE_BELOW_THRESHOLD",
                "TOP_TWO_MARGIN_BELOW_THRESHOLD",
                "ABSTAINED_TO_FALLBACK",
            ],
        ),
    ],
)
def test_low_score_or_margin_abstains(score, margin, expected_reasons):
    thresholds = AbstentionThresholds(0.75, 0.45)
    result = apply_abstention(
        prediction(score=score, margin=margin), enabled=True, thresholds=thresholds
    )
    assert result["final_action"] == "fallback"
    assert result["abstained"] is True
    assert result["abstention_reason_codes"] == expected_reasons


def test_model_fallback_is_preserved_without_gate_abstention():
    result = apply_abstention(prediction(action="fallback"), enabled=True)
    assert result["final_action"] == "fallback"
    assert result["abstained"] is False
    assert result["abstention_reason_codes"] == ["MODEL_PREDICTED_FALLBACK"]


def test_enabled_gate_requires_thresholds_for_non_fallback_prediction():
    with pytest.raises(ValueError, match="thresholds are required"):
        apply_abstention(prediction(), enabled=True)


def test_thresholds_reject_out_of_range_values():
    with pytest.raises(ValueError):
        AbstentionThresholds(1.1, 0.4)


def test_invalid_prediction_score_is_rejected():
    with pytest.raises(ValueError, match="top_class_score"):
        apply_abstention(prediction(score=float("nan")), enabled=True,
                         thresholds=AbstentionThresholds(0.75, 0.45))
