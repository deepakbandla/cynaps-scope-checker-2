from __future__ import annotations

import warnings

import pytest

from scope_checker.models.evaluation import CLASS_LABELS, metrics


def test_single_class_slice_has_no_warning_and_undefined_balanced_accuracy():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        result = metrics(
            ["out_of_scope"] * 10,
            ["out_of_scope"] * 9 + ["allow"],
        )

    assert result["record_count"] == 10
    assert result["accuracy"] == pytest.approx(0.9)
    assert result["macro_f1"] == pytest.approx(0.9473684211)
    assert result["balanced_accuracy"] is None
    assert result["balanced_accuracy_defined"] is False
    assert result["classes_present_in_y_true"] == ["out_of_scope"]
    assert result["per_class"]["allow"]["support"] == 0
    assert result["per_class"]["allow"]["precision"] is None
    assert result["per_class"]["allow"]["recall"] is None
    assert result["per_class"]["allow"]["f1"] is None


def test_fixed_confusion_matrix_order_is_preserved_for_single_class():
    result = metrics(["out_of_scope", "out_of_scope"], ["allow", "out_of_scope"])
    assert result["confusion_matrix"]["labels_order"] == list(CLASS_LABELS)
    assert result["confusion_matrix"]["rows_actual_columns_predicted"] == [
        [0, 0, 0],
        [1, 1, 0],
        [0, 0, 0],
    ]


def test_two_class_slice_averages_only_supported_classes():
    result = metrics(
        ["allow", "allow", "fallback", "fallback"],
        ["allow", "fallback", "fallback", "allow"],
    )
    assert result["macro_f1"] == pytest.approx(0.5)
    assert result["macro_f1_all_classes"] == pytest.approx(1 / 3)
    assert result["balanced_accuracy"] == pytest.approx(0.5)
    assert result["per_class"]["out_of_scope"]["f1"] is None


def test_three_class_metrics_keep_standard_macro_f1_and_balanced_accuracy():
    result = metrics(
        ["allow", "allow", "out_of_scope", "out_of_scope", "fallback", "fallback"],
        ["allow", "fallback", "out_of_scope", "allow", "fallback", "out_of_scope"],
    )
    assert result["macro_f1"] == pytest.approx(result["macro_f1_all_classes"])
    assert result["balanced_accuracy"] == pytest.approx(0.5)
    assert result["classes_present_in_y_true"] == list(CLASS_LABELS)


def test_allow_fallback_boundary_errors_are_counted():
    result = metrics(
        ["allow", "fallback"],
        ["fallback", "allow"],
    )
    assert result["allow_boundary_errors"]["allow_predicted_fallback"] == 1
    assert result["allow_boundary_errors"]["fallback_predicted_allow"] == 1


def test_empty_input_returns_null_metrics():
    result = metrics([], [])
    assert result["record_count"] == 0
    assert result["accuracy"] is None
    assert result["macro_f1"] is None
    assert result["balanced_accuracy"] is None
    assert result["confusion_matrix"]["rows_actual_columns_predicted"] == [
        [0, 0, 0], [0, 0, 0], [0, 0, 0]
    ]


def test_mismatched_lengths_and_unknown_labels_fail_closed():
    with pytest.raises(ValueError, match="equal lengths"):
        metrics(["allow"], [])
    with pytest.raises(ValueError, match="Unexpected class labels"):
        metrics(["allow"], ["safety_handling"])


def test_history_free_context_text_is_identical_across_modes():
    from scope_checker.features.context import format_context

    query = "What should I do about knee pain?"
    outputs = {
        mode: format_context(query, [], mode=mode)
        for mode in ("query_only", "full_history", "user_history")
    }
    assert len(set(outputs.values())) == 1
    assert outputs["query_only"] == "LATEST_USER_QUERY:\nWhat should I do about knee pain?"
