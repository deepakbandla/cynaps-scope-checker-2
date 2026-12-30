"""Local end-to-end inference and decision pipeline for the Phase 4 prototype."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np
import yaml

from scope_checker.decision.abstention import AbstentionThresholds, apply_abstention
from scope_checker.decision.policy import PolicyProfile, apply_policy
from scope_checker.features.context import fit_context_to_token_window
from scope_checker.models.embedding import (
    MAX_HISTORY_MESSAGES,
    MAX_SEQ_LENGTH,
    MODEL_ID,
    MODEL_REVISION,
    load_frozen_minilm,
)
from scope_checker.models.inference import load_model_artifact, predict_from_embedding


def load_abstention_settings(
    path: str | Path,
    context_mode: str,
) -> tuple[bool, AbstentionThresholds | None]:
    """Load the Phase 4 gate settings for one artifact context mode."""
    with Path(path).open("r", encoding="utf-8") as handle:
        config = yaml.safe_load(handle)

    if not isinstance(config, dict):
        raise ValueError("Threshold configuration must be a YAML mapping")
    if config.get("score_semantics") != "uncalibrated_predict_proba":
        raise ValueError("Unsupported threshold score semantics")

    enabled = config.get("enabled")
    if not isinstance(enabled, bool):
        raise ValueError("Threshold configuration 'enabled' must be boolean")

    by_mode = config.get("thresholds_by_context_mode")
    if not isinstance(by_mode, dict) or context_mode not in by_mode:
        raise ValueError(f"Missing thresholds for context mode: {context_mode}")

    values = by_mode[context_mode]
    if not isinstance(values, dict):
        raise ValueError(f"Thresholds for {context_mode} must be a mapping")

    thresholds = AbstentionThresholds(
        min_top_class_score=values["min_top_class_score"],
        min_top_two_margin=values["min_top_two_margin"],
    )
    return enabled, thresholds if enabled else None


def load_policy_profile(
    path: str | Path,
    profile_name: str = "default",
) -> PolicyProfile:
    """Load a named provisional policy profile from YAML."""
    with Path(path).open("r", encoding="utf-8") as handle:
        config = yaml.safe_load(handle)

    if not isinstance(config, dict) or not isinstance(config.get("profiles"), dict):
        raise ValueError("Policy configuration must contain a profiles mapping")

    profile_data = config["profiles"].get(profile_name)
    if not isinstance(profile_data, dict):
        raise ValueError(f"Unknown policy profile: {profile_name}")

    return PolicyProfile(
        name=profile_name,
        version=profile_data["version"],
        action_mapping=profile_data["action_mapping"],
    )


class ScopeCheckerPipeline:
    """Run one selected Phase 3 artifact through inference and decision logic.

    The artifact fixes the context mode. The embedding model is frozen and
    loaded at the exact revision used by the Phase 3 experiments.
    """

    def __init__(
        self,
        artifact: dict[str, Any],
        embedding_model: Any,
        policy_profile: PolicyProfile,
        *,
        abstention_enabled: bool = False,
        abstention_thresholds: AbstentionThresholds | None = None,
    ) -> None:
        from scope_checker.models.inference import validate_model_artifact

        validate_model_artifact(artifact)
        if artifact["model_id"] != MODEL_ID:
            raise ValueError("Artifact embedding model ID does not match pipeline")
        if artifact["model_revision"] != MODEL_REVISION:
            raise ValueError("Artifact embedding revision does not match pipeline")
        if artifact["max_seq_length"] != MAX_SEQ_LENGTH:
            raise ValueError("Artifact sequence length does not match pipeline")
        if getattr(embedding_model, "max_seq_length", None) != MAX_SEQ_LENGTH:
            raise ValueError("Embedding model maximum sequence length mismatch")
        if abstention_enabled and abstention_thresholds is None:
            raise ValueError("Enabled abstention requires thresholds")

        self.artifact = artifact
        self.embedding_model = embedding_model
        self.policy_profile = policy_profile
        self.abstention_enabled = abstention_enabled
        self.abstention_thresholds = abstention_thresholds

    @classmethod
    def from_files(
        cls,
        artifact_path: str | Path,
        thresholds_path: str | Path,
        policy_profiles_path: str | Path,
        *,
        policy_profile_name: str = "default",
        device: str = "cpu",
    ) -> "ScopeCheckerPipeline":
        artifact = load_model_artifact(artifact_path)
        embedding_model = load_frozen_minilm(device=device)
        enabled, thresholds = load_abstention_settings(
            thresholds_path, artifact["context_mode"]
        )
        profile = load_policy_profile(policy_profiles_path, policy_profile_name)
        return cls(
            artifact,
            embedding_model,
            profile,
            abstention_enabled=enabled,
            abstention_thresholds=thresholds,
        )

    def classify(
        self,
        query: str,
        conversation_history: Sequence[Mapping[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Classify one request and return the provisional routing decision."""
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query must be a non-empty string")
        if conversation_history is None:
            conversation_history = ()
        if not isinstance(conversation_history, Sequence) or isinstance(
            conversation_history, (str, bytes)
        ):
            raise ValueError("conversation_history must be a sequence of messages")

        context_text = fit_context_to_token_window(
            query=query,
            conversation_history=conversation_history,
            mode=self.artifact["context_mode"],
            tokenizer=self.embedding_model.tokenizer,
            max_seq_length=self.artifact["max_seq_length"],
            max_history_messages=MAX_HISTORY_MESSAGES,
        )
        vectors = self.embedding_model.encode(
            [context_text],
            batch_size=1,
            show_progress_bar=False,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )
        vectors = np.asarray(vectors, dtype=np.float32)
        if vectors.shape != (1, self.artifact["embedding_dimension"]):
            raise ValueError(f"Unexpected embedding shape: {vectors.shape}")
        if not np.isfinite(vectors).all():
            raise ValueError("Embedding contains non-finite values")

        prediction = predict_from_embedding(self.artifact, vectors[0])
        gated = apply_abstention(
            prediction,
            enabled=self.abstention_enabled,
            thresholds=self.abstention_thresholds,
        )
        policy_result = apply_policy(gated["final_action"], self.policy_profile)

        return {
            **gated,
            **policy_result,
            "context_mode": self.artifact["context_mode"],
            "scope_eligibility_only": True,
            "safety_handling_status": "NOT_EVALUATED_BY_THIS_CLASSIFIER",
        }
