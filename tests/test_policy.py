import pytest

from scope_checker.decision.policy import PolicyProfile, apply_policy


def test_default_profile_preserves_model_actions():
    profile = PolicyProfile(name="default", version="provisional-0.1")
    assert apply_policy("allow", profile) == {
        "decision": "allow",
        "requires_fallback": False,
        "reason_codes": ["SCOPE_ELIGIBLE_UNDER_PROVISIONAL_PROFILE"],
        "policy_profile": "default",
        "policy_version": "provisional-0.1",
    }
    assert apply_policy("out_of_scope", profile)["decision"] == "out_of_scope"
    assert apply_policy("fallback", profile)["requires_fallback"] is True


def test_profile_can_be_configured_without_product_specific_defaults():
    profile = PolicyProfile(
        name="test-profile",
        version="test-1",
        action_mapping={
            "allow": "allow",
            "out_of_scope": "fallback",
            "fallback": "fallback",
        },
    )
    result = apply_policy("out_of_scope", profile)
    assert result["decision"] == "fallback"
    assert result["requires_fallback"] is True


def test_policy_profile_cannot_define_safety_handling_mapping():
    with pytest.raises(ValueError, match="safety_handling is a separate"):
        PolicyProfile(
            name="invalid",
            version="1",
            action_mapping={
                "allow": "safety_handling",
                "out_of_scope": "out_of_scope",
                "fallback": "fallback",
            },
        )


def test_policy_rejects_unknown_action():
    profile = PolicyProfile(name="default", version="provisional-0.1")
    with pytest.raises(ValueError, match="action must be"):
        apply_policy("safety_handling", profile)


def test_policy_cannot_override_a_fallback_or_change_after_validation():
    mapping = {"allow": "allow", "fallback": "fallback", "out_of_scope": "out_of_scope"}
    profile = PolicyProfile("test", "1", mapping)
    mapping["fallback"] = "allow"
    assert apply_policy("fallback", profile)["requires_fallback"] is True
    with pytest.raises(TypeError):
        profile.action_mapping["fallback"] = "allow"
    with pytest.raises(ValueError, match="preserve fallback"):
        PolicyProfile("test", "1", mapping)
