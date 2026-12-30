"""Stable classifier inference contract for Phase 4."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import joblib
import numpy as np

EXPECTED_MODEL_ID = "sentence-transformers/all-MiniLM-L6-v2"
EXPECTED_CLASSES = {"allow", "out_of_scope", "fallback"}
EXPECTED_CONTEXT_MODES = {"query_only", "full_history", "user_history"}
SCORE_SEMANTICS = "uncalibrated_predict_proba"


def load_model_artifact(path: str | Path) -> dict[str, Any]:
    """Load and validate a Phase 3 model artifact."""
    artifact = joblib.load(Path(path))
    validate_model_artifact(artifact)
    return artifact


def validate_model_artifact(artifact: Any) -> None:
    """Validate the artifact structure and classifier compatibility."""
    if not isinstance(artifact, dict):
        raise ValueError("Model artifact must be a dictionary")

    required_keys = {
        "classifier",
        "model_id",
        "model_revision",
        "max_seq_length",
        "context_mode",
        "class_labels",
        "embedding_dimension",
        "random_seed",
        "label_status",
    }

    missing = required_keys - set(artifact)
    if missing:
        raise ValueError(f"Model artifact missing keys: {sorted(missing)}")

    if artifact["model_id"] != EXPECTED_MODEL_ID:
        raise ValueError("Unexpected embedding model ID")

    revision = artifact["model_revision"]
    if (
        not isinstance(revision, str)
        or len(revision) != 40
        or any(c not in "0123456789abcdef" for c in revision)
    ):
        raise ValueError("Invalid model revision")

    if artifact["context_mode"] not in EXPECTED_CONTEXT_MODES:
        raise ValueError("Unsupported context mode")

    if artifact["embedding_dimension"] != 384:
        raise ValueError("Unexpected embedding dimension")

    if artifact["max_seq_length"] != 256:
        raise ValueError("Unexpected maximum sequence length")

    if set(artifact["class_labels"]) != EXPECTED_CLASSES:
        raise ValueError("Artifact class labels do not match expected classes")

    classifier = artifact["classifier"]

    required_methods = ("predict", "predict_proba")
    for method in required_methods:
        if not callable(getattr(classifier, method, None)):
            raise ValueError(f"Classifier does not provide {method}()")

    if not hasattr(classifier, "classes_"):
        raise ValueError("Classifier has no fitted classes_ attribute")

    classifier_classes = set(classifier.classes_.tolist())
    if classifier_classes != EXPECTED_CLASSES:
        raise ValueError("Classifier classes do not match expected classes")

    if getattr(classifier, "n_features_in_", None) != 384:
        raise ValueError("Classifier embedding dimension is not 384")


def predict_from_embedding(
    artifact: dict[str, Any],
    embedding: np.ndarray,
) -> dict[str, Any]:
    """Return a validated, transparent prediction for one embedding.

    Scores are raw predict_proba outputs from the fitted classifier.
    They are not claimed to be calibrated probabilities.
    """
    validate_model_artifact(artifact)

    vector = np.asarray(embedding, dtype=np.float32)

    if vector.shape != (artifact["embedding_dimension"],):
        raise ValueError(
            "Embedding must be a one-dimensional vector of length "
            f"{artifact['embedding_dimension']}; received {vector.shape}"
        )

    if not np.isfinite(vector).all():
        raise ValueError("Embedding contains non-finite values")

    classifier = artifact["classifier"]
    batch = vector.reshape(1, -1)

    predicted_label = str(classifier.predict(batch)[0])
    probability_values = classifier.predict_proba(batch)[0]

    classes = [str(label) for label in classifier.classes_]

    if len(probability_values) != len(classes):
        raise ValueError("Classifier returned an unexpected score count")

    if not np.isfinite(probability_values).all():
        raise ValueError("Classifier returned non-finite scores")

    if np.any(probability_values < 0) or np.any(probability_values > 1):
        raise ValueError("Classifier returned scores outside [0, 1]")

    if not np.isclose(float(np.sum(probability_values)), 1.0, atol=1e-6):
        raise ValueError("Classifier scores do not sum to one")

    class_scores = {
        label: float(score)
        for label, score in zip(classes, probability_values)
    }

    ranked = sorted(
        class_scores.items(),
        key=lambda item: item[1],
        reverse=True,
    )

    top_label, top_score = ranked[0]
    second_score = ranked[1][1]

    if predicted_label not in EXPECTED_CLASSES:
        raise ValueError("Classifier returned an unknown predicted label")

    if predicted_label != top_label:
        raise ValueError("predict() and predict_proba() disagree")

    return {
        "predicted_action": predicted_label,
        "class_scores": class_scores,
        "score_semantics": SCORE_SEMANTICS,
        "top_class_score": float(top_score),
        "top_two_margin": float(top_score - second_score),
        "model": {
            "model_id": artifact["model_id"],
            "model_revision": artifact["model_revision"],
            "context_mode": artifact["context_mode"],
            "max_seq_length": artifact["max_seq_length"],
            "embedding_dimension": artifact["embedding_dimension"],
        },
        "label_status": artifact["label_status"],
    }