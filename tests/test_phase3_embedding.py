from __future__ import annotations

import numpy as np

from scope_checker.models.embedding import (
    CLASS_LABELS,
    MODEL_ID,
    MODEL_REVISION,
    collect_experiment_rows,
    train_classifier,
)


def _record(record_id: str, action: str, split: str, query: str) -> dict:
    return {
        "id": record_id,
        "input": {"query": query, "conversation_history": []},
        "labels": {"expected_action": action, "context_dependency": "independent"},
        "metadata": {
            "scenario_group": "general_healthcare",
            "intent_family": "GH01",
            "batch_id": "B001",
        },
        "challenge_tags": [],
    }


def test_collect_experiment_rows_excludes_safety_and_never_materializes_locked_test():
    records = [
        _record("tr-a", "allow", "train", "train allow"),
        _record("tr-o", "out_of_scope", "train", "train out"),
        _record("tr-f", "fallback", "train", "train fallback"),
        _record("tr-s", "safety_handling", "train", "must exclude"),
        _record("va-a", "allow", "validation", "validation allow"),
        _record("va-o", "out_of_scope", "validation", "validation out"),
        _record("va-f", "fallback", "validation", "validation fallback"),
        _record("va-s", "safety_handling", "validation", "must exclude"),
        _record("te-a", "allow", "locked_test", "locked query must not materialize"),
        _record("te-s", "safety_handling", "locked_test", "locked safety"),
    ]
    split_by_id = {
        record["id"]: {
            "split": split,
            "expected_action": record["labels"]["expected_action"],
            "split_group_id": f"group-{record['id']}",
        }
        for record, split in zip(
            records,
            ["train", "train", "train", "train", "validation", "validation", "validation", "validation", "locked_test", "locked_test"],
        )
    }

    train, validation, counts = collect_experiment_rows(records, split_by_id)
    assert len(train) == 3
    assert len(validation) == 3
    assert {row["label"] for row in train} == set(CLASS_LABELS)
    assert {row["label"] for row in validation} == set(CLASS_LABELS)
    all_materialized_ids = {row["record_id"] for row in train + validation}
    assert "te-a" not in all_materialized_ids
    assert "te-s" not in all_materialized_ids
    assert "tr-s" not in all_materialized_ids
    assert "va-s" not in all_materialized_ids
    assert counts["locked_test_records_evaluated"] == 0
    assert counts["train_safety_excluded"] == 1
    assert counts["validation_safety_excluded"] == 1


def test_classifier_is_lightweight_three_class_logistic_regression():
    vectors = np.asarray([
        [1.0, 0.0], [0.9, 0.1],
        [0.0, 1.0], [0.1, 0.9],
        [-1.0, 0.0], [-0.9, 0.1],
    ], dtype=np.float32)
    labels = ["allow", "allow", "out_of_scope", "out_of_scope", "fallback", "fallback"]
    classifier = train_classifier(vectors, labels)
    assert tuple(classifier.classes_) == tuple(sorted(CLASS_LABELS))
    assert classifier.max_iter == 2000
    assert classifier.C == 1.0


def test_model_revision_is_pinned_to_a_commit_not_a_moving_branch():
    assert MODEL_ID == "sentence-transformers/all-MiniLM-L6-v2"
    assert len(MODEL_REVISION) == 40
    assert all(character in "0123456789abcdef" for character in MODEL_REVISION)
