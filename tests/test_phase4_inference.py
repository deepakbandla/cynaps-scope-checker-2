import joblib
import numpy as np
import pytest

from sklearn.linear_model import LogisticRegression

from scope_checker.models.inference import (
    EXPECTED_MODEL_ID,
    SCORE_SEMANTICS,
    load_model_artifact,
    predict_from_embedding,
    validate_model_artifact,
)


def make_artifact():
    vectors = np.zeros((6, 384), dtype=np.float32)

    vectors[0, 0] = 1.0
    vectors[1, 0] = 0.9
    vectors[1, 1] = 0.1

    vectors[2, 1] = 1.0
    vectors[3, 1] = 0.9
    vectors[3, 2] = 0.1

    vectors[4, 2] = 1.0
    vectors[5, 2] = 0.9
    vectors[5, 3] = 0.1

    labels = [
        "allow",
        "allow",
        "out_of_scope",
        "out_of_scope",
        "fallback",
        "fallback",
    ]

    classifier = LogisticRegression(
        max_iter=2000,
        solver="lbfgs",
        random_state=42,
    )
    classifier.fit(vectors, labels)

    return {
        "classifier": classifier,
        "model_id": EXPECTED_MODEL_ID,
        "model_revision": "1110a243fdf4706b3f48f1d95db1a4f5529b4d41",
        "max_seq_length": 256,
        "context_mode": "user_history",
        "class_labels": ("allow", "out_of_scope", "fallback"),
        "embedding_dimension": 384,
        "random_seed": 20261229,
        "label_status": "exploratory_unreviewed_synthetic_labels",
    }


def test_valid_artifact_passes_validation():
    artifact = make_artifact()
    validate_model_artifact(artifact)


def test_prediction_contract_contains_required_fields():
    artifact = make_artifact()
    embedding = np.zeros(384, dtype=np.float32)
    embedding[0] = 1.0

    result = predict_from_embedding(artifact, embedding)

    assert result["predicted_action"] in {
        "allow",
        "out_of_scope",
        "fallback",
    }
    assert set(result["class_scores"]) == {
        "allow",
        "out_of_scope",
        "fallback",
    }
    assert result["score_semantics"] == SCORE_SEMANTICS
    assert 0.0 <= result["top_class_score"] <= 1.0
    assert 0.0 <= result["top_two_margin"] <= 1.0
    assert result["model"]["context_mode"] == "user_history"


def test_class_scores_sum_to_one():
    artifact = make_artifact()
    result = predict_from_embedding(
        artifact,
        np.zeros(384, dtype=np.float32),
    )

    assert sum(result["class_scores"].values()) == pytest.approx(1.0)


def test_invalid_embedding_dimension_is_rejected():
    artifact = make_artifact()

    with pytest.raises(ValueError, match="one-dimensional"):
        predict_from_embedding(artifact, np.zeros(100))


def test_non_finite_embedding_is_rejected():
    artifact = make_artifact()
    embedding = np.zeros(384, dtype=np.float32)
    embedding[0] = np.nan

    with pytest.raises(ValueError, match="non-finite"):
        predict_from_embedding(artifact, embedding)


def test_unknown_context_mode_is_rejected():
    artifact = make_artifact()
    artifact["context_mode"] = "unknown"

    with pytest.raises(ValueError, match="context mode"):
        validate_model_artifact(artifact)


def test_missing_artifact_key_is_rejected():
    artifact = make_artifact()
    del artifact["model_revision"]

    with pytest.raises(ValueError, match="missing keys"):
        validate_model_artifact(artifact)


def test_wrong_classifier_classes_are_rejected():
    artifact = make_artifact()
    artifact["classifier"].classes_ = np.asarray(
        ["allow", "out_of_scope", "unknown"]
    )

    with pytest.raises(ValueError, match="Classifier classes"):
        validate_model_artifact(artifact)


def test_artifact_loader(tmp_path):
    artifact = make_artifact()
    path = tmp_path / "test_model.joblib"
    joblib.dump(artifact, path)

    loaded = load_model_artifact(path)

    assert loaded["model_id"] == EXPECTED_MODEL_ID
    assert loaded["context_mode"] == "user_history"