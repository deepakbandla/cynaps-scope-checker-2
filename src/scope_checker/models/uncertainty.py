"""Descriptive uncertainty analysis for Phase 4 validation predictions."""
from __future__ import annotations

from collections import Counter
from typing import Any

import numpy as np

CLASS_LABELS = ("allow", "out_of_scope", "fallback")


def _summary(values: list[float]) -> dict[str, float | int] | None:
    if not values:
        return None

    array = np.asarray(values, dtype=np.float64)

    return {
        "count": int(array.size),
        "mean": float(np.mean(array)),
        "median": float(np.median(array)),
        "min": float(np.min(array)),
        "p10": float(np.quantile(array, 0.10)),
        "p25": float(np.quantile(array, 0.25)),
        "p75": float(np.quantile(array, 0.75)),
        "p90": float(np.quantile(array, 0.90)),
        "max": float(np.max(array)),
    }


def analyze_uncertainty(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize scores, margins, and correctness without selecting thresholds."""
    if not rows:
        raise ValueError("At least one validation prediction is required")

    correct_rows = []
    incorrect_rows = []

    for row in rows:
        actual = row["actual"]
        predicted = row["predicted"]

        if actual not in CLASS_LABELS or predicted not in CLASS_LABELS:
            raise ValueError("Unexpected classification label")

        scores = row["class_scores"]
        if set(scores) != set(CLASS_LABELS):
            raise ValueError("Class scores must contain exactly three classes")

        values = np.asarray(
            [scores[label] for label in CLASS_LABELS],
            dtype=np.float64,
        )

        if not np.isfinite(values).all():
            raise ValueError("Class scores contain non-finite values")

        if np.any(values < 0) or np.any(values > 1):
            raise ValueError("Class scores must be in [0, 1]")

        if not np.isclose(float(values.sum()), 1.0, atol=1e-6):
            raise ValueError("Class scores must sum to one")

        ranked = sorted(values.tolist(), reverse=True)
        expected_top_score = ranked[0]
        expected_margin = ranked[0] - ranked[1]

        if not np.isclose(row["top_class_score"], expected_top_score, atol=1e-6):
            raise ValueError("Top-class score does not match class scores")

        if not np.isclose(row["top_two_margin"], expected_margin, atol=1e-6):
            raise ValueError("Top-two margin does not match class scores")

        if predicted != max(scores, key=scores.get):
            raise ValueError("Predicted class does not match highest class score")

        (correct_rows if actual == predicted else incorrect_rows).append(row)

    def score_summary(group: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "record_count": len(group),
            "top_class_score": _summary(
                [float(row["top_class_score"]) for row in group]
            ),
            "top_two_margin": _summary(
                [float(row["top_two_margin"]) for row in group]
            ),
        }

    by_actual_class = {}
    by_predicted_class = {}

    for label in CLASS_LABELS:
        actual_group = [row for row in rows if row["actual"] == label]
        predicted_group = [row for row in rows if row["predicted"] == label]

        by_actual_class[label] = {
            "support": len(actual_group),
            "accuracy": (
                sum(row["actual"] == row["predicted"] for row in actual_group)
                / len(actual_group)
                if actual_group else None
            ),
            "score_assigned_to_true_class": _summary(
                [float(row["class_scores"][label]) for row in actual_group]
            ),
            **score_summary(actual_group),
        }

        by_predicted_class[label] = {
            "count": len(predicted_group),
            "precision_against_synthetic_labels": (
                sum(row["actual"] == row["predicted"] for row in predicted_group)
                / len(predicted_group)
                if predicted_group else None
            ),
            **score_summary(predicted_group),
        }

    confusion = {
        actual: {
            predicted: sum(
                row["actual"] == actual and row["predicted"] == predicted
                for row in rows
            )
            for predicted in CLASS_LABELS
        }
        for actual in CLASS_LABELS
    }

    return {
        "record_count": len(rows),
        "accuracy": sum(
            row["actual"] == row["predicted"] for row in rows
        ) / len(rows),
        "overall": score_summary(rows),
        "correct_predictions": score_summary(correct_rows),
        "incorrect_predictions": score_summary(incorrect_rows),
        "by_actual_class": by_actual_class,
        "by_predicted_class": by_predicted_class,
        "confusion_matrix": {
            "labels_order": list(CLASS_LABELS),
            "rows_actual_columns_predicted": confusion,
        },
    }