"""Exploratory selective risk and coverage evaluation."""
from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from typing import Any

ACTIONS = frozenset({"allow", "out_of_scope", "fallback"})


def evaluate_at_thresholds(
    rows: Iterable[Mapping[str, Any]],
    *,
    min_top_class_score: float,
    min_top_two_margin: float,
) -> dict[str, Any]:
    """Evaluate the existing OR-based abstention gate on prediction rows."""
    for name, value in (
        ("min_top_class_score", min_top_class_score),
        ("min_top_two_margin", min_top_two_margin),
    ):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{name} must be numeric")
        if not math.isfinite(float(value)) or not 0.0 <= float(value) <= 1.0:
            raise ValueError(f"{name} must be between 0 and 1")

    records = list(rows)
    if not records:
        raise ValueError("rows must not be empty")

    total = len(records)
    model_fallbacks = 0
    gate_abstentions = 0
    accepted = 0
    accepted_errors = 0
    final_action_correct = 0

    for row in records:
        actual = row.get("actual")
        predicted = row.get("predicted")

        if actual not in ACTIONS or predicted not in ACTIONS:
            raise ValueError("rows contain an unsupported action label")

        try:
            score = float(row["top_class_score"])
            margin = float(row["top_two_margin"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("rows require numeric score and margin") from exc

        if not math.isfinite(score) or not 0.0 <= score <= 1.0:
            raise ValueError("top_class_score must be between 0 and 1")
        if not math.isfinite(margin) or not 0.0 <= margin <= 1.0:
            raise ValueError("top_two_margin must be between 0 and 1")

        if predicted == "fallback":
            model_fallbacks += 1
            final_action = "fallback"
        elif (
            score < min_top_class_score
            or margin < min_top_two_margin
        ):
            gate_abstentions += 1
            final_action = "fallback"
        else:
            accepted += 1
            accepted_errors += int(predicted != actual)
            final_action = predicted

        final_action_correct += int(final_action == actual)

    return {
        "total_records": total,
        "min_top_class_score": float(min_top_class_score),
        "min_top_two_margin": float(min_top_two_margin),
        "covered_records": accepted,
        "coverage": accepted / total,
        "selective_errors": accepted_errors,
        "selective_risk": (
            accepted_errors / accepted if accepted else None
        ),
        "selective_accuracy": (
            1.0 - accepted_errors / accepted if accepted else None
        ),
        "model_fallbacks": model_fallbacks,
        "gate_abstentions": gate_abstentions,
        "final_action_correct": final_action_correct,
        "final_action_accuracy": final_action_correct / total,
    }


def evaluate_threshold_grid(
    rows: Iterable[Mapping[str, Any]],
    *,
    threshold_values: Iterable[float],
) -> list[dict[str, Any]]:
    """Evaluate a deterministic grid; does not select a threshold."""
    records = list(rows)
    values = sorted(set(float(value) for value in threshold_values))

    if not values:
        raise ValueError("threshold_values must not be empty")

    results = []
    for score_threshold in values:
        for margin_threshold in values:
            results.append(
                evaluate_at_thresholds(
                    records,
                    min_top_class_score=score_threshold,
                    min_top_two_margin=margin_threshold,
                )
            )
    return results