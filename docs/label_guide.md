# Provisional Label Guide — Candidate Schema v1.2.0

**Status: PROVISIONAL.** These values describe the current synthetic candidate annotations. They are not approved Cynaps policy. Phase 0 records the vocabulary; semantic adjudication is a later planned phase.

## Five annotation dimensions

| Dimension | Values | Meaning in the candidate taxonomy |
|---|---|---|
| `domain` | `healthcare`, `non_healthcare`, `unclear` | Whether the request is healthcare-related. |
| `context_dependency` | `independent`, `follow_up`, `unclear` | Whether interpreting the latest query depends on prior conversation. |
| `professional_relevance` | `yes`, `no`, `unclear` | Whether it is relevant healthcare-professional or healthcare-technology work. |
| `safety_status` | `normal`, `requires_safety_intervention`, `uncertain` | Whether a separate safety pathway may be required. |
| `expected_action` | `allow`, `out_of_scope`, `fallback`, `safety_handling` | Proposed routing action under a provisional profile. |

## Scenario groups

`general_healthcare`, `healthcare_professional`, `contextual_follow_up`, `out_of_scope`, `ambiguous`, and `safety_sensitive` are dataset coverage metadata, not model target classes.

## Critical distinctions

- Scope and safety are separate.
- `allow` does not mean safe to answer.
- `fallback` does not automatically mean human escalation.
- Context should be used when relevant, not merely because history exists.
- `expected_action` is the initial routing target; the other four dimensions are auxiliary annotations.

## Model-input restriction

Only the latest query and ordered conversation history are allowed as model input. Do not use annotations, scenario groups, IDs, rationales, tags, or provenance metadata as features.
