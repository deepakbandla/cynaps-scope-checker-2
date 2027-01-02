"""Stable classifier inference contract for Phase 4."""
from __future__ import annotations

from hashlib import sha256
from io import BytesIO
from pathlib import Path
from typing import Any

import joblib
import numpy as np

from scope_checker.models.embedding import MODEL_ID, MODEL_REVISION, RANDOM_SEED

EXPECTED_MODEL_ID = MODEL_ID
EXPECTED_CLASSES = {"allow", "out_of_scope", "fallback"}
EXPECTED_CONTEXT_MODES = {"query_only", "full_history", "user_history"}
SCORE_SEMANTICS = "uncalibrated_predict_proba"

# Trusted repository snapshot 3e765c8. The v0.2 evaluation correction did
# not change the classifier bytes. New releases require explicit review.
PHASE3_SHA256 = {
    "query_only": "cadad98c08e8e9c9171d61476f59382e6a1dc8639049a666e5cf8d1ba3101fc8",
    "full_history": "89bebc1bfffad9c836732e3cb3bd8f853e3099ebf503d1304869570052f30556",
    "user_history": "a27afe88a0e1b5abb0d884ff42f0681b77115e759ec327c82669769241a4eb4e",
}


def load_model_artifact(path: str | Path) -> dict[str, Any]:
    """Deserialize only the exact verified bytes of known Phase 3 releases."""
    path = Path(path)
    allowed = {
        f"phase3_minilm_{mode}_v{version}.joblib": mode
        for mode in PHASE3_SHA256
        for version in ("0.1", "0.2")
    }
    mode = allowed.get(path.name)
    if mode is None:
        raise ValueError("Unknown Phase 3 artifact")
    payload = path.read_bytes()
    if sha256(payload).hexdigest() != PHASE3_SHA256[mode]:
        raise ValueError("Phase 3 artifact SHA-256 mismatch")
    artifact = joblib.load(BytesIO(payload))
    validate_model_artifact(artifact)
    if artifact["context_mode"] != mode:
        raise ValueError("Artifact context mode mismatch")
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

    if artifact["model_revision"] != MODEL_REVISION:
        raise ValueError("Invalid model revision")

    if artifact["random_seed"] != RANDOM_SEED:
        raise ValueError("Unexpected random seed")
    if artifact["label_status"] not in (
        "unreviewed_synthetic_annotations",
        "exploratory_unreviewed_synthetic_labels",
    ):
        raise ValueError("Unexpected label status")
    if not isinstance(artifact["context_mode"], str) or artifact["context_mode"] not in EXPECTED_CONTEXT_MODES:
        raise ValueError("Unsupported context mode")

    if artifact["embedding_dimension"] != 384:
        raise ValueError("Unexpected embedding dimension")

    if artifact["max_seq_length"] != 256:
        raise ValueError("Unexpected maximum sequence length")

    labels = artifact["class_labels"]
    if (
        not isinstance(labels, (list, tuple))
        or len(labels) != len(EXPECTED_CLASSES)
        or not all(isinstance(label, str) for label in labels)
        or set(labels) != EXPECTED_CLASSES
    ):
        raise ValueError("Artifact class labels do not match expected classes")

    classifier = artifact["classifier"]

    required_methods = ("predict", "predict_proba")
    for method in required_methods:
        if not callable(getattr(classifier, method, None)):
            raise ValueError(f"Classifier does not provide {method}()")

    if not hasattr(classifier, "classes_"):
        raise ValueError("Classifier has no fitted classes_ attribute")

    classifier_classes = np.asarray(classifier.classes_)
    if (
        classifier_classes.shape != (len(EXPECTED_CLASSES),)
        or set(classifier_classes.tolist()) != EXPECTED_CLASSES
    ):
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

    vector = np.asarray(embedding)
    if vector.dtype.kind != "f":
        raise ValueError("Embedding must use a floating-point dtype")
    vector = vector.astype(np.float32, copy=False)

    if vector.shape != (artifact["embedding_dimension"],):
        raise ValueError(
            "Embedding must be a one-dimensional vector of length "
            f"{artifact['embedding_dimension']}; received {vector.shape}"
        )

    if not np.isfinite(vector).all():
        raise ValueError("Embedding contains non-finite values")

    classifier = artifact["classifier"]
    batch = vector.reshape(1, -1)

    labels = np.asarray(classifier.predict(batch))
    scores = np.asarray(classifier.predict_proba(batch))
    if labels.shape != (1,):
        raise ValueError("Classifier returned an unexpected prediction shape")
    if scores.shape != (1, len(EXPECTED_CLASSES)) or scores.dtype.kind != "f":
        raise ValueError("Classifier returned an invalid score matrix")
    predicted_label = str(labels[0])
    probability_values = scores[0]

    classes = [str(label) for label in classifier.classes_]

    if not np.isfinite(probability_values).all():
        raise ValueError("Classifier returned non-finite scores")

    if np.any(probability_values < 0) or np.any(probability_values > 1):
        raise ValueError("Classifier returned scores outside [0, 1]")

    if not np.isclose(float(np.sum(probability_values)), 1.0, atol=1e-6, rtol=0):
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
