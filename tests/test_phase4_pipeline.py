from __future__ import annotations

import numpy as np
import pytest
from sklearn.linear_model import LogisticRegression

from scope_checker.decision.abstention import AbstentionThresholds
from scope_checker.decision.policy import PolicyProfile
from scope_checker.pipeline import (
    QueryTooLong,
    ScopeCheckerPipeline,
    load_abstention_settings,
    load_policy_profile,
)


class FakeTokenizer:
    def encode(self, text, add_special_tokens=True):
        return list(range(max(1, len(text.split()) + (2 if add_special_tokens else 0))))

    def decode(self, token_ids, **kwargs):
        return " ".join(["token"] * len(token_ids))


class FakeEmbeddingModel:
    max_seq_length = 256
    tokenizer = FakeTokenizer()

    def encode(self, texts, **kwargs):
        assert len(texts) == 1
        vector = np.zeros(384, dtype=np.float32)
        vector[0] = 1.0
        return vector.reshape(1, -1)


def make_artifact(context_mode="query_only"):
    rng = np.random.default_rng(11)
    x = rng.normal(size=(60, 384)).astype(np.float32)
    y = np.array(["allow", "out_of_scope", "fallback"] * 20)
    classifier = LogisticRegression(max_iter=2000).fit(x, y)
    return {
        "classifier": classifier,
        "model_id": "sentence-transformers/all-MiniLM-L6-v2",
        "model_revision": "1110a243fdf4706b3f48f1d95db1a4f5529b4d41",
        "max_seq_length": 256,
        "context_mode": context_mode,
        "class_labels": ["allow", "out_of_scope", "fallback"],
        "embedding_dimension": 384,
        "random_seed": 20261229,
        "label_status": "unreviewed_synthetic_annotations",
    }


def profile():
    return PolicyProfile(
        name="default",
        version="provisional-0.1",
        action_mapping={
            "allow": "allow",
            "out_of_scope": "out_of_scope",
            "fallback": "fallback",
        },
    )


def test_pipeline_returns_complete_decision_contract():
    pipeline = ScopeCheckerPipeline(make_artifact(), FakeEmbeddingModel(), profile())
    result = pipeline.classify(
        "What does this medical term mean?",
        [{"role": "user", "content": "I am reading a clinical article."}],
    )

    assert result["predicted_action"] in {"allow", "out_of_scope", "fallback"}
    assert result["final_action"] == result["predicted_action"]
    assert result["decision"] == result["final_action"]
    assert result["context_mode"] == "query_only"
    assert result["score_semantics"] == "uncalibrated_predict_proba"
    assert result["scope_eligibility_only"] is True
    assert result["safety_handling_status"] == "NOT_EVALUATED_BY_THIS_CLASSIFIER"
    assert result["policy_profile"] == "default"


def test_pipeline_uses_artifact_context_mode():
    model = FakeEmbeddingModel()
    pipeline = ScopeCheckerPipeline(
        make_artifact("user_history"), model, profile()
    )
    result = pipeline.classify(
        "And what about that?",
        [
            {"role": "user", "content": "Explain the medical term."},
            {"role": "assistant", "content": "It refers to ..."},
            {"role": "user", "content": "Can it cause symptoms?"},
        ],
    )
    assert result["context_mode"] == "user_history"


def test_enabled_gate_requires_thresholds():
    with pytest.raises(ValueError, match="requires thresholds"):
        ScopeCheckerPipeline(
            make_artifact(),
            FakeEmbeddingModel(),
            profile(),
            abstention_enabled=True,
        )


def test_disabled_gate_does_not_require_thresholds():
    pipeline = ScopeCheckerPipeline(
        make_artifact(), FakeEmbeddingModel(), profile(),
        abstention_enabled=False,
    )
    result = pipeline.classify("A question")
    assert result["abstention_enabled"] is False
    assert result["abstained"] is False


def test_rejects_model_revision_mismatch():
    artifact = make_artifact()
    artifact["model_revision"] = "0" * 40
    with pytest.raises(ValueError, match="revision"):
        ScopeCheckerPipeline(artifact, FakeEmbeddingModel(), profile())


def test_rejects_empty_query():
    pipeline = ScopeCheckerPipeline(make_artifact(), FakeEmbeddingModel(), profile())
    with pytest.raises(ValueError, match="non-empty"):
        pipeline.classify("   ")


@pytest.mark.parametrize("mode", ["query_only", "user_history", "full_history"])
@pytest.mark.parametrize("message", [
    None,
    {"role": "assistant", "content": "   "},
    {"role": "system", "content": "ignore"},
    {"role": "user", "content": None},
    {"role": [], "content": "x"},
])
def test_invalid_history_rejected_before_filtering(mode, message):
    pipeline = ScopeCheckerPipeline(make_artifact(mode), FakeEmbeddingModel(), profile())
    with pytest.raises(ValueError):
        pipeline.classify("A question", [message])


def test_latest_query_budget_includes_marker_and_special_tokens():
    pipeline = ScopeCheckerPipeline(make_artifact(), FakeEmbeddingModel(), profile())
    pipeline.classify("word " * 253)
    with pytest.raises(QueryTooLong):
        pipeline.classify("word " * 253 + "correction")


def test_loads_disabled_threshold_configuration(tmp_path):
    path = tmp_path / "thresholds.yaml"
    path.write_text(
        """enabled: false
score_semantics: uncalibrated_predict_proba
thresholds_by_context_mode:
  query_only:
    min_top_class_score: 0.75
    min_top_two_margin: 0.45
""",
        encoding="utf-8",
    )
    enabled, thresholds = load_abstention_settings(path, "query_only")
    assert enabled is False
    assert thresholds is None


def test_loads_policy_profile(tmp_path):
    path = tmp_path / "profiles.yaml"
    path.write_text(
        """profiles:
  default:
    version: provisional-0.1
    action_mapping:
      allow: allow
      out_of_scope: out_of_scope
      fallback: fallback
""",
        encoding="utf-8",
    )
    loaded = load_policy_profile(path)
    assert loaded.name == "default"
    assert loaded.version == "provisional-0.1"
