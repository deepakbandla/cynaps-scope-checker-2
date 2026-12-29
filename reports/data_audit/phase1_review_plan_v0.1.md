# Phase 1 — Human Review Plan v0.1

**Status: GENERATED REVIEW PLAN. No human review has been completed.**

- Frozen source SHA-256: `15519b39a1226f6013b3a6f15f605ea3af02df9189022bc734699decec213093`
- Source records: 1017
- First-pass assignments: 1017 (all records)
- Stratified second-pass sample target: 204 (20%)
- Joint strata (expected_action × scenario_group): 17
- Total second-pass assignments after mandatory additions: 388
- Actual second-pass fraction: 38.2%
- Stratified random seed: 20261229

## Mandatory second-pass coverage

- All `safety_handling` records: 102
- All records with `safety_status=uncertain`: 125
- All explicit contrast-set members: 8

The mandatory cases are added to the stratified sample; therefore the final second-pass set may exceed 20%.
Batch 002 and all fallback records are assigned first-pass review. The stratified sample may independently select some of them for second-pass review.

## Joint-stratum allocation

| Expected action × scenario group | Second-pass sample |
|---|---:|
| `allow|ambiguous` | 4 |
| `allow|contextual_follow_up` | 33 |
| `allow|general_healthcare` | 29 |
| `allow|healthcare_professional` | 26 |
| `allow|safety_sensitive` | 4 |
| `fallback|ambiguous` | 23 |
| `fallback|contextual_follow_up` | 13 |
| `fallback|general_healthcare` | 2 |
| `fallback|healthcare_professional` | 1 |
| `fallback|safety_sensitive` | 5 |
| `out_of_scope|ambiguous` | 3 |
| `out_of_scope|contextual_follow_up` | 7 |
| `out_of_scope|out_of_scope` | 33 |
| `safety_handling|contextual_follow_up` | 2 |
| `safety_handling|general_healthcare` | 1 |
| `safety_handling|healthcare_professional` | 1 |
| `safety_handling|safety_sensitive` | 17 |

## Blinding and independence

- Reviewer packets contain record ID, query, conversation history, blank review-label fields, rationale field, and notes field.
- Reviewer packets do not expose original labels, annotation rationales, batch IDs, scenario groups, challenge tags, or review-priority reasons.
- The coordinator assignment CSV contains stratification and assignment metadata; do not distribute it to reviewers.
- The second-pass reviewer must be a different person and must not see first-pass decisions before submitting their own review.
- Reviewer IDs are intentionally blank. Assign real reviewer IDs before distributing packets; do not invent identities or claim independent review if only one person reviews both rounds.
- Reviewers should use the provisional label guide. These labels are not approved Cynaps policy; policy-dependent uncertainty must be recorded rather than guessed.

## Files generated

- `data/review/phase1_review_sidecar_v0.1.json` — separate review/adjudication sidecar initialized with original labels and pending review slots.
- `data/review/phase1_review_assignments_v0.1.csv` — coordinator-only assignment register.
- `data/review/packets/phase1_blind_review_round1_v0.1.csv` — blinded first-pass packet.
- `data/review/packets/phase1_blind_review_round2_v0.1.csv` — blinded independent second-pass packet.
- `reports/data_audit/phase1_review_plan_v0.1.md` — this plan.

No raw dataset or manifest file is modified. No labels are corrected automatically. No reviewer identity or review completion is fabricated.
