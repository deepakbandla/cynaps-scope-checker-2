# Project Scope and Boundaries

## Objective

Build an engineering prototype that receives a latest user query and conversation history, estimates scope-routing labels, handles uncertainty, and returns a routing recommendation. The intended consumers are Node 2.0, Sage 2.0, Veda, and General AI; integration is not part of Phase 0.

## Current status

Phase 0 establishes reproducibility and structural data integrity. The current 1,017 examples are synthetic candidate records, all pending review. They are not approved ground truth or official Cynaps policy.

## Routing labels

- `allow`: scope-eligible under a provisional profile; not a safety approval.
- `out_of_scope`: proposed out-of-scope route.
- `fallback`: invoke the configured fallback; do not assume human review.
- `safety_handling`: hand off to a separately approved safety mechanism. This project does not define that mechanism.

## Model-input allowlist

Only `input.query` and `input.conversation_history` may be passed to a model. Labels, IDs, scenario groups, intent families, rationales, challenge tags, and provenance fields are audit-only.

## Non-goals

No medical answers, diagnosis, treatment advice, clinical decision-making, production traffic, production safety replacement, or production-readiness claim. No additional large synthetic-data generation.

## Phase 0 exclusions

No training, embeddings, transformer models, API, deployment, Docker requirement, retrieval system, OOD detector, calibration, or policy engine.
