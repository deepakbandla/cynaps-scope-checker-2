"""Deterministic context formatting for Phase 3 embedding experiments.

Only the latest query and prior conversation history are accepted. Dataset
labels and provenance metadata cannot enter through this interface.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

CONTEXT_MODES = {"query_only", "full_history", "user_history"}
ALLOWED_HISTORY_ROLES = {"user", "assistant"}


def _selected_history(
    history: Sequence[Mapping[str, Any]],
    mode: str,
    max_history_messages: int,
) -> list[tuple[str, str]]:
    if mode not in CONTEXT_MODES:
        raise ValueError(f"Unsupported context mode: {mode!r}")
    if max_history_messages < 0:
        raise ValueError("max_history_messages cannot be negative")
    if mode == "query_only" or max_history_messages == 0:
        return []

    selected: list[tuple[str, str]] = []
    for message in history:
        role = message.get("role")
        content = message.get("content")
        if role == "system":
            # System messages are not part of the dataset's conversational evidence.
            continue
        if role not in ALLOWED_HISTORY_ROLES:
            raise ValueError(f"Unsupported history role: {role!r}")
        if mode == "user_history" and role != "user":
            continue
        if not isinstance(content, str) or not content.strip():
            continue
        selected.append((role, content.strip()))
    return selected[-max_history_messages:]


def format_context(
    query: str,
    conversation_history: Sequence[Mapping[str, Any]],
    mode: str,
    max_history_messages: int = 8,
) -> str:
    """Format query and history with stable role markers and chronological order.

    The latest query is always first and clearly separated. History is assumed
    to be supplied oldest-to-newest, as in the frozen v1.2.0 records. Only the
    most recent configured number of eligible messages is retained.
    """
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must be a non-empty string")

    lines = [f"LATEST_USER_QUERY:\n{query.strip()}"]
    history = _selected_history(conversation_history, mode, max_history_messages)
    if history:
        rendered = [f"[{role.upper()}] {content}" for role, content in history]
        lines.append("PRIOR_CONVERSATION (oldest to newest):\n" + "\n".join(rendered))
    return "\n\n".join(lines)


def fit_context_to_token_window(
    query: str,
    conversation_history: Sequence[Mapping[str, Any]],
    mode: str,
    tokenizer: Any,
    max_seq_length: int = 256,
    max_history_messages: int = 8,
) -> str:
    """Keep the latest query and the newest complete history messages in-window.

    History is selected from newest to oldest under the model token budget, then
    restored to chronological order. The query has priority. If the query alone
    exceeds the model window, it is deterministically truncated by token IDs.
    No model output or dataset metadata is accepted by this function.
    """
    if max_seq_length < 8:
        raise ValueError("max_seq_length must be at least 8")
    if mode not in CONTEXT_MODES:
        raise ValueError(f"Unsupported context mode: {mode!r}")

    query_block = f"LATEST_USER_QUERY:\n{query.strip()}"
    query_ids = tokenizer.encode(query_block, add_special_tokens=True)
    if len(query_ids) > max_seq_length:
        content_ids = tokenizer.encode(query_block, add_special_tokens=False)
        truncated = tokenizer.decode(
            content_ids[: max(1, max_seq_length - 2)],
            skip_special_tokens=True,
            clean_up_tokenization_spaces=False,
        )
        return truncated

    history = _selected_history(
        conversation_history, mode, max_history_messages
    )
    if not history:
        return query_block

    selected_reversed: list[tuple[str, str]] = []
    for message in reversed(history):
        candidate = [message, *selected_reversed]
        rendered = [f"[{role.upper()}] {content}" for role, content in candidate]
        candidate_text = (
            query_block
            + "\n\nPRIOR_CONVERSATION (oldest to newest):\n"
            + "\n".join(rendered)
        )
        token_count = len(tokenizer.encode(candidate_text, add_special_tokens=True))
        if token_count > max_seq_length:
            # Keep a contiguous suffix of recent history; do not jump over a
            # long recent message and accidentally include older context.
            break
        selected_reversed = candidate

    if not selected_reversed:
        return query_block
    rendered = [f"[{role.upper()}] {content}" for role, content in selected_reversed]
    return query_block + "\n\nPRIOR_CONVERSATION (oldest to newest):\n" + "\n".join(rendered)
