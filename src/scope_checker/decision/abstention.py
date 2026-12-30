"""Experimental score/margin abstention gate for the scope classifier."""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any, Mapping

MODEL_ACTIONS = frozenset({"allow", "out_of_scope", "fallback"})
FALLBACK_ACTION = "fallback"


@dataclass(frozen=True)
class AbstentionThresholds:
    """Thresholds over uncalibrated classifier scores; not probabilities."""

    min_top_class_score: float
    min_top_two_margin: float

    def __post_init__(self) -> None:
        for name, value in (
            ("min_top_class_score", self.min_top_class_score),
            ("min_top_two_margin", self.min_top_two_margin),
        ):
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{name} must be a number")
            if not math.isfinite(float(value)) or not 0.0 <= float(value) <= 1.0:
                raise ValueError(f"{name} must be finite and between 0 and 1")


def apply_abstention(
    prediction: Mapping[str, Any],
    *,
    enabled: bool,
    thresholds: AbstentionThresholds | None = None,
) -> dict[str, Any]:
    """Return a copied prediction with an explicit final action and reasons.

    `enabled=False` is the safe default until a threshold objective is approved.
    If enabled, a low top score OR a low top-two margin requests fallback.
    Existing model predictions of `fallback` remain fallback without being
    counted as gate-triggered abstentions.
    """
    if not isinstance(prediction, Mapping):
        raise ValueError("prediction must be a mapping")

    predicted_action = prediction.get("predicted_action")
    if predicted_action not in MODEL_ACTIONS:
        raise ValueError("prediction contains an unsupported predicted_action")

    result = dict(prediction)
    result["final_action"] = predicted_action
    result["abstained"] = False
    result["abstention_enabled"] = bool(enabled)
    result["abstention_reason_codes"] = []

    if predicted_action == FALLBACK_ACTION:
        result["abstention_reason_codes"] = ["MODEL_PREDICTED_FALLBACK"]
        return result

    if not enabled:
        result["abstention_reason_codes"] = ["ABSTENTION_DISABLED"]
        return result

    if thresholds is None:
        raise ValueError("thresholds are required when abstention is enabled")

    score = prediction.get("top_class_score")
    margin = prediction.get("top_two_margin")
    for name, value in (("top_class_score", score), ("top_two_margin", margin)):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"prediction {name} must be numeric")
        if not math.isfinite(float(value)) or not 0.0 <= float(value) <= 1.0:
            raise ValueError(f"prediction {name} must be finite and between 0 and 1")

    reasons: list[str] = []
    if float(score) < thresholds.min_top_class_score:
        reasons.append("TOP_CLASS_SCORE_BELOW_THRESHOLD")
    if float(margin) < thresholds.min_top_two_margin:
        reasons.append("TOP_TWO_MARGIN_BELOW_THRESHOLD")

    if reasons:
        result["final_action"] = FALLBACK_ACTION
        result["abstained"] = True
        reasons.append("ABSTAINED_TO_FALLBACK")
    else:
        reasons.append("ABSTENTION_GATE_ACCEPTED")

    result["abstention_reason_codes"] = reasons
    return result
