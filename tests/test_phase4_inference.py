from pathlib import Path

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


@pytest.mark.parametrize("mode", ["query_only", "full_history", "user_history"])
@pytest.mark.parametrize("version", ["0.1", "0.2"])
def test_artifact_loader(mode, version):
    path = Path(__file__).resolve().parents[1] / "models" / f"phase3_minilm_{mode}_v{version}.joblib"
    loaded = load_model_artifact(path)

    assert loaded["model_id"] == EXPECTED_MODEL_ID
    assert loaded["context_mode"] == mode


@pytest.mark.parametrize("name", ["unknown.joblib", "phase3_minilm_user_history_v0.2.joblib"])
def test_untrusted_bytes_never_reach_deserializer(tmp_path, monkeypatch, name):
    path = tmp_path / name
    path.write_bytes(b"untrusted")
    monkeypatch.setattr(joblib, "load", lambda _: pytest.fail("unexpected load"))
    with pytest.raises(ValueError, match="Unknown|SHA-256"):
        load_model_artifact(path)


@pytest.mark.parametrize("field,value", [
    ("model_revision", "0" * 40),
    ("random_seed", None),
    ("label_status", "approved"),
    ("class_labels", ["allow", "allow", "out_of_scope", "fallback"]),
])
def test_reject_invalid_metadata(field, value):
    artifact = make_artifact()
    artifact[field] = value
    with pytest.raises(ValueError):
        validate_model_artifact(artifact)


def test_duplicate_classifier_classes_rejected():
    artifact = make_artifact()
    artifact["classifier"].classes_ = np.array(["allow", "allow", "out_of_scope", "fallback"])
    with pytest.raises(ValueError, match="Classifier classes"):
        validate_model_artifact(artifact)


@pytest.mark.parametrize("dtype", [str, bool, int, complex])
def test_reject_nonfloating_embedding(dtype):
    with pytest.raises(ValueError, match="floating-point"):
        predict_from_embedding(make_artifact(), np.ones(384, dtype=dtype))


@pytest.mark.parametrize("scores", [
    [[0.2, 0.3, 0.5], [0.1, 0.5, 0.4]],
    [[0.1, 0.9]],
    [[np.nan, 0.1, 0.9]],
    [[0.8, 0.1, 0.2]],
    [["0.2", "0.3", "0.5"]],
])
def test_reject_bad_scores(monkeypatch, scores):
    artifact = make_artifact()
    monkeypatch.setattr(artifact["classifier"], "predict_proba", lambda _: scores)
    with pytest.raises(ValueError, match="score"):
        predict_from_embedding(artifact, np.ones(384))
