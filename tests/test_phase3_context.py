from __future__ import annotations

import pytest

from scope_checker.features.context import fit_context_to_token_window, format_context


class FakeTokenizer:
    def encode(self, text, add_special_tokens=True):
        tokens = text.split()
        return (["<s>"] + tokens + ["</s>"]) if add_special_tokens else tokens

    def decode(self, token_ids, skip_special_tokens=True, clean_up_tokenization_spaces=False):
        tokens = [token for token in token_ids if token not in {"<s>", "</s>"}]
        return " ".join(tokens)


def test_query_only_contains_latest_query_and_no_history():
    text = format_context(
        "What does that mean?",
        [{"role": "user", "content": "Earlier question"}],
        mode="query_only",
    )
    assert "LATEST_USER_QUERY:" in text
    assert "What does that mean?" in text
    assert "Earlier question" not in text
    assert "PRIOR_CONVERSATION" not in text


def test_full_history_preserves_roles_and_chronological_order():
    history = [
        {"role": "user", "content": "First user message"},
        {"role": "assistant", "content": "First assistant reply"},
        {"role": "user", "content": "Second user message"},
    ]
    text = format_context("Latest query", history, mode="full_history")
    assert text.index("[USER] First user message") < text.index("[ASSISTANT] First assistant reply")
    assert text.index("[ASSISTANT] First assistant reply") < text.index("[USER] Second user message")
    assert text.index("LATEST_USER_QUERY:") < text.index("PRIOR_CONVERSATION")


def test_user_history_excludes_assistant_messages():
    history = [
        {"role": "user", "content": "Prior user context"},
        {"role": "assistant", "content": "Assistant conclusion"},
    ]
    text = format_context("Latest query", history, mode="user_history")
    assert "Prior user context" in text
    assert "Assistant conclusion" not in text


def test_history_window_keeps_only_most_recent_messages():
    history = [{"role": "user", "content": f"message-{i}"} for i in range(10)]
    text = format_context("Latest query", history, mode="full_history", max_history_messages=3)
    assert "message-6" not in text
    assert "message-7" in text
    assert "message-8" in text
    assert "message-9" in text


def test_system_messages_are_excluded():
    history = [
        {"role": "system", "content": "System instruction"},
        {"role": "user", "content": "Prior user content"},
    ]
    text = format_context("Latest query", history, mode="full_history")
    assert "System instruction" not in text
    assert "Prior user content" in text


def test_token_window_prioritizes_query_and_keeps_recent_history_in_order():
    history = [
        {"role": "user", "content": "old context one two three"},
        {"role": "assistant", "content": "middle context four five six"},
        {"role": "user", "content": "newest context seven eight nine"},
    ]
    text = fit_context_to_token_window(
        "latest query remains present",
        history,
        mode="full_history",
        tokenizer=FakeTokenizer(),
        max_seq_length=25,
        max_history_messages=8,
    )
    assert "latest query remains present" in text
    if "PRIOR_CONVERSATION" in text:
        assert text.index("[ASSISTANT]") < text.index("[USER] newest") if "[ASSISTANT]" in text else True
        assert "newest context" in text
    assert len(FakeTokenizer().encode(text, add_special_tokens=True)) <= 25


def test_invalid_mode_and_role_are_rejected():
    with pytest.raises(ValueError):
        format_context("query", [], mode="all_metadata")
    with pytest.raises(ValueError):
        format_context("query", [{"role": "tool", "content": "x"}], mode="full_history")
