# Phase 1 — Human Review Protocol v0.1

**Status: PROVISIONAL WORKFLOW.** The generated files are assignments and blank review slots, not evidence that any human review has occurred.

## Coverage generated

- First-pass review assignment for all 1,017 records.
- A deterministic second-pass sample of at least 20%, stratified jointly by `expected_action` and `scenario_group`.
- Mandatory second-pass inclusion of every `safety_handling` record, every record whose current `safety_status` is `uncertain`, and every explicit contrast-set member.
- First-pass review flags for every Batch 002 record and every `fallback` record.

The mandatory second-pass additions may make the final second-pass set larger than 20%.

## Independence and blinding

1. Assign a real reviewer ID to every assignment before distribution.
2. The second-pass reviewer must be a different person from the first-pass reviewer.
3. Do not share first-pass labels, notes, or rationale with the second-pass reviewer before their review is submitted.
4. Distribute only the files under `data/review/packets/` to reviewers. The assignments CSV is coordinator-only and includes original stratification metadata and review reasons.
5. Reviewer packets intentionally omit original labels, annotation rationales, batch IDs, scenario groups, challenge tags, and priority reasons to reduce anchoring.
6. Reviewers must use the provisional label guide. The taxonomy is not approved Cynaps policy. Record policy-dependent uncertainty instead of inventing policy.

## Review fields

Each reviewer independently supplies all five dimensions:

- `domain`
- `context_dependency`
- `professional_relevance`
- `safety_status`
- `expected_action`

They also supply a genuinely reasoned `reviewed_rationale` and optional `reviewer_notes`. Do not copy or cosmetically rewrite the original annotation rationale.

## Sidecar rules

- `data/raw/` is immutable.
- `phase1_review_sidecar_v0.1.json` preserves each original label snapshot and has separate first-pass, second-pass, and adjudication slots.
- The sidecar's pending fields are not reviewed labels.
- Reviewer IDs must be real and consistent. Do not use the same person to claim independent double review.
- Original labels remain unchanged even when reviewers disagree.
- Adjudicated labels are populated only after an explicit adjudication decision; unresolved cases remain unresolved.

## Generated files

- `data/review/phase1_review_sidecar_v0.1.json`
- `data/review/phase1_review_assignments_v0.1.csv` (coordinator-only)
- `data/review/packets/phase1_blind_review_round1_v0.1.csv`
- `data/review/packets/phase1_blind_review_round2_v0.1.csv`
- `reports/data_audit/phase1_review_plan_v0.1.md`

No company-policy interpretation is embedded in the assignment generator. It only operationalizes the review coverage requirements in the project plan.
