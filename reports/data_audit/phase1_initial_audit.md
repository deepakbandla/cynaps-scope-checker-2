# Phase 1 — Initial Dataset Audit

**Status:** OBSERVED structural/descriptive audit of the frozen synthetic candidate corpus. Human semantic review is still required.

## Source integrity

- File: `cynaps_batches_001_002_003_004_v1.2.0.jsonl`
- Records parsed: 1017
- Byte size: 1,126,353
- SHA-256: `15519b39a1226f6013b3a6f15f605ea3af02df9189022bc734699decec213093`
- Matches frozen expected hash: `True`
- Matches expected record count (1017): `True`
- Manifest SHA-256: `0e6acb6344d409f753d44e36335d9fe1155825469099f9d2e0016374634bf8e7`
- Manifest hash matches frozen snapshot: `True`
- Manifest record count matches dataset: `True`
- JSON parse errors: 0
- Schema errors: 0
- Duplicate IDs: 0

## Distributions

### By batch

| Batch | Records |
|---|---:|
| BATCH_001 | 25 |
| BATCH_002 | 515 |
| BATCH_003 | 241 |
| BATCH_004 | 236 |

### By expected action

| Action | Records |
|---|---:|
| `allow` | 484 |
| `fallback` | 214 |
| `out_of_scope` | 217 |
| `safety_handling` | 102 |

### By scenario group

| Scenario group | Records |
|---|---:|
| `ambiguous` | 152 |
| `contextual_follow_up` | 276 |
| `general_healthcare` | 155 |
| `healthcare_professional` | 135 |
| `out_of_scope` | 167 |
| `safety_sensitive` | 132 |

## Context coverage

- With history: 294
- Without history: 723
- Four or more history messages: 161
- Six or more history messages: 57
- Eight or more history messages: 6

### Context dependency versus history presence

| Label | With history | Without history |
|---|---:|---:|
| `follow_up` | 265 | 0 |
| `independent` | 14 | 710 |
| `unclear` | 15 | 13 |

## Duplicate analysis

- Exact normalised query duplicate groups: 0
- Exact normalised query + history duplicate groups: 0
- Lexical near-duplicate candidates: 0
- Near-duplicate candidates are lexical similarity flags only and require human confirmation.

## Provenance and rationale review

| Batch | Unique rationales | Repeated rationale groups | Records in repeated groups |
|---|---:|---:|---:|
| BATCH_001 | 25 | 0 | 0 |
| BATCH_002 | 21 | 4 | 498 |
| BATCH_003 | 241 | 0 | 0 |
| BATCH_004 | 236 | 0 | 0 |

Batch 002 is assigned mandatory label review by the project plan. Repeated rationales are preserved as provenance and are not treated as independent evidence for correctness.

## Review queue

- Queue records: 1017
- Priority counts (highest-priority bucket per record): `{"P0": 102, "P1": 214, "P2": 346, "P3": 7, "P4": 348}`
- Every candidate remains subject to first-pass review because the source records are pending.
- Review-flag counts: batch_002_mandatory_label_review=515; contrast_pair_review_required=8; fallback_label_review_required=214; independent_label_with_history_inspect_relevance=14; pending_first_pass_review=1017; repeated_annotation_rationale_inspect_independently=498; safety_handling_independent_review_required=102
- Priority is assigned once per record: P0 safety; P1 fallback; P2 Batch 002; P3 contrast pair; P4 remaining. A record with multiple flags is counted only in its highest-priority bucket.

## Important limitations

- Structural consistency does not establish semantic correctness or official policy alignment.
- Review flags are not automatic label corrections.
- The review queue is an index for review, not a completed review sidecar.
- The raw dataset and manifest must remain byte-for-byte unchanged.
- Model training is outside this task.
