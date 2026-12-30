"""Frozen MiniLM embedding and validation helpers for Phase 3."""
from __future__ import annotations

import random
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.linear_model import LogisticRegression

from scope_checker.features.context import fit_context_to_token_window

MODEL_ID = "sentence-transformers/all-MiniLM-L6-v2"
MODEL_REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
MAX_SEQ_LENGTH = 256
MAX_HISTORY_MESSAGES = 8
CLASS_LABELS = ("allow", "out_of_scope", "fallback")
CONTEXT_MODES = ("query_only", "full_history", "user_history")
RANDOM_SEED = 20261229


def collect_experiment_rows(
    records: list[dict[str, Any]],
    split_by_id: dict[str, dict[str, str]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, int]]:
    """Materialize train/validation only; never return locked-test text or labels."""
    train_rows: list[dict[str, Any]] = []
    validation_rows: list[dict[str, Any]] = []
    counts = Counter()

    for record in records:
        record_id = record["id"]
        assignment = split_by_id[record_id]
        action = record["labels"]["expected_action"]
        if assignment["expected_action"] != action:
            raise ValueError(f"Split label snapshot mismatch for {record_id}")

        split = assignment["split"]
        counts[f"{split}_records"] += 1
        if split == "locked_test":
            if action == "safety_handling":
                counts["locked_test_safety_excluded"] += 1
            # Deliberately do not access input.query/history or return labels.
            continue
        if action == "safety_handling":
            counts[f"{split}_safety_excluded"] += 1
            continue
        if action not in CLASS_LABELS:
            raise ValueError(f"Unexpected action {action!r} for {record_id}")

        row = {
            "record_id": record_id,
            "query": record["input"]["query"],
            "conversation_history": record["input"]["conversation_history"],
            "label": action,
            # The following fields are evaluation-slice metadata only. They are
            # never passed to format_context or the classifier.
            "context_dependency": record["labels"]["context_dependency"],
            "scenario_group": record["metadata"]["scenario_group"],
            "intent_family": record["metadata"]["intent_family"],
            "challenge_tags": list(record["challenge_tags"]),
            "batch_id": record["metadata"]["batch_id"],
            "split_group_id": assignment["split_group_id"],
            "split": split,
        }
        if split == "train":
            train_rows.append(row)
        elif split == "validation":
            validation_rows.append(row)
        else:
            raise ValueError(f"Unexpected split {split!r} for {record_id}")

    if not train_rows or not validation_rows:
        raise ValueError("Training and validation partitions must be non-empty")
    if {row["label"] for row in train_rows} != set(CLASS_LABELS):
        raise ValueError("Training partition does not contain all three eligible classes")
    if {row["label"] for row in validation_rows} != set(CLASS_LABELS):
        raise ValueError("Validation partition does not contain all three eligible classes")
    counts["training_records_used"] = len(train_rows)
    counts["validation_records_used"] = len(validation_rows)
    counts["locked_test_records_evaluated"] = 0
    return train_rows, validation_rows, dict(counts)


def load_frozen_minilm(device: str = "cpu") -> Any:
    """Load the exact frozen model revision; fail rather than silently use main."""
    try:
        import torch
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:  # pragma: no cover - exercised by runtime setup
        raise RuntimeError(
            "Phase 3 dependencies are missing. Install the CPU PyTorch wheel, "
            "then install the project dependencies."
        ) from exc

    random.seed(RANDOM_SEED)
    np.random.seed(RANDOM_SEED)
    torch.manual_seed(RANDOM_SEED)
    torch.set_num_threads(4)
    model = SentenceTransformer(
        MODEL_ID,
        revision=MODEL_REVISION,
        device=device,
    )
    model.max_seq_length = MAX_SEQ_LENGTH
    model.eval()
    return model


def encode_rows(model: Any, rows: list[dict[str, Any]], mode: str) -> np.ndarray:
    """Encode rows using only allowlisted query/history content."""
    texts = [
        fit_context_to_token_window(
            row["query"],
            row["conversation_history"],
            mode=mode,
            tokenizer=model.tokenizer,
            max_seq_length=MAX_SEQ_LENGTH,
            max_history_messages=MAX_HISTORY_MESSAGES,
        )
        for row in rows
    ]
    vectors = model.encode(
        texts,
        batch_size=32,
        show_progress_bar=True,
        convert_to_numpy=True,
        normalize_embeddings=True,
    )
    vectors = np.asarray(vectors, dtype=np.float32)
    if vectors.ndim != 2 or vectors.shape[0] != len(rows) or vectors.shape[1] != 384:
        raise ValueError(f"Unexpected MiniLM embedding shape: {vectors.shape}")
    if not np.isfinite(vectors).all():
        raise ValueError("MiniLM embeddings contain non-finite values")
    return vectors


def train_classifier(train_vectors: np.ndarray, train_labels: list[str]) -> LogisticRegression:
    classifier = LogisticRegression(
        C=1.0,
        max_iter=2000,
        solver="lbfgs",
        class_weight=None,
        random_state=RANDOM_SEED,
    )
    classifier.fit(train_vectors, train_labels)
    return classifier
