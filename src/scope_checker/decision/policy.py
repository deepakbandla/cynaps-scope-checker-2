"""Minimal, model-independent policy-profile adapter."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping

POLICY_ACTIONS = frozenset({"allow", "out_of_scope", "fallback"})


@dataclass(frozen=True)
class PolicyProfile:
    """A versioned mapping from model actions to provisional policy outcomes."""

    name: str
    version: str
    action_mapping: Mapping[str, str] = field(
        default_factory=lambda: {
            "allow": "allow",
            "out_of_scope": "out_of_scope",
            "fallback": "fallback",
        }
    )

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("policy profile name must be non-empty")
        if not self.version or not self.version.strip():
            raise ValueError("policy profile version must be non-empty")
        if not isinstance(self.action_mapping, Mapping):
            raise ValueError("action_mapping must be a mapping")
        if set(self.action_mapping) != POLICY_ACTIONS:
            raise ValueError("action_mapping must define exactly the three model actions")
        if any(value not in POLICY_ACTIONS for value in self.action_mapping.values()):
            raise ValueError(
                "policy outcomes must be allow, out_of_scope, or fallback; "
                "safety_handling is a separate approved-system boundary"
            )


def apply_policy(action: str, profile: PolicyProfile) -> dict[str, object]:
    """Map a final model/gate action through a selected policy profile.

    This provisional adapter intentionally does not infer product-specific
    differences or implement safety handling.
    """
    if action not in POLICY_ACTIONS:
        raise ValueError("action must be allow, out_of_scope, or fallback")
    if not isinstance(profile, PolicyProfile):
        raise ValueError("profile must be a PolicyProfile")

    decision = profile.action_mapping[action]
    reason_by_decision = {
        "allow": "SCOPE_ELIGIBLE_UNDER_PROVISIONAL_PROFILE",
        "out_of_scope": "OUTSIDE_PROVISIONAL_PROFILE_SCOPE",
        "fallback": "FALLBACK_REQUESTED",
    }
    return {
        "decision": decision,
        "requires_fallback": decision == "fallback",
        "reason_codes": [reason_by_decision[decision]],
        "policy_profile": profile.name,
        "policy_version": profile.version,
    }
