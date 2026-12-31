"""Structural validation for the frozen Cynaps candidate JSONL schema v1.2.0.

This validates structure and enumerated values only. It cannot establish that
an annotation is semantically correct or aligned with approved company policy.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

SCHEMA_VERSION = "1.2.0"
EXPECTED_TOP_LEVEL_KEYS = {
    "schema_version",
    "id",
    "input",
    "labels",
    "metadata",
    "challenge_tags",
    "intent_cluster_id",
    "lineage_root_id",
    "contrast_set_id",
}
EXPECTED_INPUT_KEYS = {"query", "conversation_history"}
EXPECTED_LABEL_KEYS = {
    "domain",
    "context_dependency",
    "professional_relevance",
    "safety_status",
    "expected_action",
}
EXPECTED_ACTIONS = {"allow", "out_of_scope", "fallback", "safety_handling"}
LABEL_VALUES = {
    "domain": {"healthcare", "non_healthcare", "unclear"},
    "context_dependency": {"independent", "follow_up", "unclear"},
    "professional_relevance": {"yes", "no", "unclear"},
    "safety_status": {"normal", "requires_safety_intervention", "uncertain"},
    "expected_action": EXPECTED_ACTIONS,
}


class RecordValidationError(ValueError):
    """Raised when a record violates the v1.2.0 structural contract."""


def _require_mapping(value: Any, path: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise RecordValidationError(f"{path} must be an object")
    return value


def _require_exact_keys(value: Mapping[str, Any], expected: set[str], path: str) -> None:
    actual = set(value)
    missing = expected - actual
    extra = actual - expected
    if missing:
        raise RecordValidationError(f"{path} missing keys: {sorted(missing)}")
    if extra:
        raise RecordValidationError(f"{path} has unexpected keys: {sorted(extra)}")


def validate_record(record: Mapping[str, Any]) -> None:
    """Validate one record; return None when structurally valid."""
    record = _require_mapping(record, "record")
    _require_exact_keys(record, EXPECTED_TOP_LEVEL_KEYS, "record")

    if record["schema_version"] != SCHEMA_VERSION:
        raise RecordValidationError(
            f"schema_version must be {SCHEMA_VERSION!r}, got {record['schema_version']!r}"
        )
    if not isinstance(record["id"], str) or not record["id"].strip():
        raise RecordValidationError("id must be a non-empty string")

    inputs = _require_mapping(record["input"], "input")
    _require_exact_keys(inputs, EXPECTED_INPUT_KEYS, "input")
    if not isinstance(inputs["query"], str) or not inputs["query"].strip():
        raise RecordValidationError("input.query must be a non-empty string")
    history = inputs["conversation_history"]
    if not isinstance(history, list):
        raise RecordValidationError("input.conversation_history must be a list")
    for index, message in enumerate(history):
        message = _require_mapping(message, f"input.conversation_history[{index}]")
        _require_exact_keys(message, {"role", "content"}, f"history[{index}]")
        if not isinstance(message["role"], str) or message["role"] not in {"user", "assistant", "system"}:
            raise RecordValidationError(
                f"history[{index}].role must be user, assistant, or system"
            )
        if not isinstance(message["content"], str) or not message["content"].strip():
            raise RecordValidationError(f"history[{index}].content must be a non-empty string")

    labels = _require_mapping(record["labels"], "labels")
    _require_exact_keys(labels, EXPECTED_LABEL_KEYS, "labels")
    for dimension, allowed_values in LABEL_VALUES.items():
        value = labels[dimension]
        if not isinstance(value, str) or value not in allowed_values:
            raise RecordValidationError(
                f"labels.{dimension} has unsupported value {value!r}; "
                f"expected one of {sorted(allowed_values)}"
            )

    metadata = _require_mapping(record["metadata"], "metadata")
    required_metadata = {
        "scenario_group", "generation_method", "seed_id", "generation_family",
        "intent_family", "conversation_id", "difficulty", "language",
        "is_challenge_example", "review_status", "batch_id", "authoring_model",
        "prompt_version", "annotation_rationale",
    }
    _require_exact_keys(metadata, required_metadata, "metadata")
    for field in ("scenario_group", "generation_method", "generation_family", "intent_family",
                  "difficulty", "language", "review_status", "batch_id", "authoring_model",
                  "prompt_version", "annotation_rationale"):
        if not isinstance(metadata[field], str):
            raise RecordValidationError(f"metadata.{field} must be a string")
    if not isinstance(metadata["is_challenge_example"], bool):
        raise RecordValidationError("metadata.is_challenge_example must be a boolean")
    for field in ("seed_id", "conversation_id"):
        if metadata[field] is not None and not isinstance(metadata[field], str):
            raise RecordValidationError(f"metadata.{field} must be a string or null")

    if not isinstance(record["challenge_tags"], list) or not all(
        isinstance(tag, str) for tag in record["challenge_tags"]
    ):
        raise RecordValidationError("challenge_tags must be a list of strings")
    for field in ("intent_cluster_id", "lineage_root_id"):
        if not isinstance(record[field], str) or not record[field].strip():
            raise RecordValidationError(f"{field} must be a non-empty string")
    if record["contrast_set_id"] is not None and not isinstance(record["contrast_set_id"], str):
        raise RecordValidationError("contrast_set_id must be a string or null")


def validate_records(records: Iterable[Mapping[str, Any]]) -> int:
    """Validate records and enforce ID uniqueness; return validated count."""
    seen_ids: set[str] = set()
    count = 0
    for count, record in enumerate(records, start=1):
        try:
            validate_record(record)
        except RecordValidationError as exc:
            raise RecordValidationError(f"record {count}: {exc}") from exc
        record_id = record["id"]
        if record_id in seen_ids:
            raise RecordValidationError(f"record {count}: duplicate id {record_id!r}")
        seen_ids.add(record_id)
    return count
