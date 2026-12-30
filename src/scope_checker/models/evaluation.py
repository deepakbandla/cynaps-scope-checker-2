"""Slice-safe evaluation metrics for the three eligible Phase 3 classes."""
from __future__ import annotations

from typing import Any

CLASS_LABELS = ("allow", "out_of_scope", "fallback")


def metrics(y_true: list[str], y_pred: list[str]) -> dict[str, Any]:
    """Return fixed-order confusion matrix and slice-safe classification metrics.

    ``macro_f1`` averages only classes represented in ``y_true``.
    ``macro_f1_all_classes`` retains a fixed three-class average as a
    supplementary value, assigning zero to unsupported classes.
    Balanced accuracy is undefined (None) for fewer than two true classes.
    """
    if len(y_true) != len(y_pred):
        raise ValueError("y_true and y_pred must have equal lengths")
    unknown = (set(y_true) | set(y_pred)) - set(CLASS_LABELS)
    if unknown:
        raise ValueError(f"Unexpected class labels: {sorted(unknown)}")

    matrix = [[0 for _ in CLASS_LABELS] for _ in CLASS_LABELS]
    label_to_index = {label: index for index, label in enumerate(CLASS_LABELS)}
    for actual, predicted in zip(y_true, y_pred):
        matrix[label_to_index[actual]][label_to_index[predicted]] += 1

    per_class: dict[str, dict[str, Any]] = {}
    supported_f1: list[float] = []
    supported_recalls: list[float] = []
    all_class_f1: list[float] = []

    for index, label in enumerate(CLASS_LABELS):
        support = sum(matrix[index])
        predicted_count = sum(matrix[row][index] for row in range(len(CLASS_LABELS)))
        true_positive = matrix[index][index]
        if support == 0:
            precision = recall = f1_value = None
            all_class_f1.append(0.0)
        else:
            precision = float(true_positive / predicted_count) if predicted_count else None
            recall = float(true_positive / support)
            f1_value = (
                0.0 if precision is None
                else (2 * precision * recall / (precision + recall) if precision + recall else 0.0)
            )
            supported_f1.append(f1_value)
            supported_recalls.append(recall)
            all_class_f1.append(f1_value)
        per_class[label] = {
            "precision": precision,
            "recall": recall,
            "f1": f1_value,
            "support": support,
        }

    supported_labels = [label for label in CLASS_LABELS if per_class[label]["support"] > 0]
    if not y_true:
        macro_f1 = macro_f1_all = accuracy = balanced_accuracy = None
    else:
        macro_f1 = float(sum(supported_f1) / len(supported_f1))
        macro_f1_all = float(sum(all_class_f1) / len(CLASS_LABELS))
        accuracy = float(sum(matrix[i][i] for i in range(len(CLASS_LABELS))) / len(y_true))
        balanced_accuracy = (
            float(sum(supported_recalls) / len(supported_recalls))
            if len(supported_recalls) >= 2 else None
        )

    return {
        "record_count": len(y_true),
        "accuracy": accuracy,
        "macro_f1": macro_f1,
        "macro_f1_scope": "classes_present_in_y_true",
        "macro_f1_all_classes": macro_f1_all,
        "balanced_accuracy": balanced_accuracy,
        "balanced_accuracy_defined": balanced_accuracy is not None,
        "classes_present_in_y_true": supported_labels,
        "per_class": per_class,
        "confusion_matrix": {
            "labels_order": list(CLASS_LABELS),
            "rows_actual_columns_predicted": matrix,
        },
        "allow_boundary_errors": {
            "false_acceptance_out_of_scope_predicted_allow": sum(
                actual == "out_of_scope" and predicted == "allow"
                for actual, predicted in zip(y_true, y_pred)
            ),
            "false_rejection_allow_predicted_out_of_scope": sum(
                actual == "allow" and predicted == "out_of_scope"
                for actual, predicted in zip(y_true, y_pred)
            ),
            "allow_predicted_fallback": sum(
                actual == "allow" and predicted == "fallback"
                for actual, predicted in zip(y_true, y_pred)
            ),
            "fallback_predicted_allow": sum(
                actual == "fallback" and predicted == "allow"
                for actual, predicted in zip(y_true, y_pred)
            ),
        },
    }
