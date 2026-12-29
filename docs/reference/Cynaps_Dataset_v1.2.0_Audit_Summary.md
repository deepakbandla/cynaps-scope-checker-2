# Cynaps synthetic dataset v1.2.0 — structural audit summary

**File audited:** `cynaps_batches_001_002_003_004_v1.2.0.jsonl`  
**Rows:** 1,017  
**SHA-256:** `15519b39a1226f6013b3a6f15f605ea3af02df9189022bc734699decec213093`

## Basic integrity

- 1,017 JSONL records parsed.
- 1,017 unique IDs.
- All records declare schema `1.2.0`.
- All records have the expected top-level and nested input/label/metadata keys.
- Zero exact normalized query duplicates.
- Zero exact normalized query + history duplicates.
- All 265 `context_dependency = follow_up` records have non-empty history.
- Safety label/action consistency checks passed structurally.

## Action distribution

| Expected action | Count | Share |
|---|---:|---:|
| allow | 484 | 47.6% |
| out_of_scope | 217 | 21.3% |
| fallback | 214 | 21.0% |
| safety_handling | 102 | 10.0% |

## Scenario group × expected action

| Scenario group | Total | allow | out_of_scope | fallback | safety_handling |
|---|---:|---:|---:|---:|---:|
| general_healthcare | 155 | 144 | 0 | 10 | 1 |
| healthcare_professional | 135 | 133 | 0 | 1 | 1 |
| contextual_follow_up | 276 | 164 | 34 | 64 | 14 |
| out_of_scope | 167 | 0 | 167 | 0 | 0 |
| ambiguous | 152 | 21 | 16 | 115 | 0 |
| safety_sensitive | 132 | 22 | 0 | 24 | 86 |

## Context coverage

| Measure | Count |
|---|---:|
| Records with any history | 294 |
| Records labelled follow_up | 265 |
| Records with 4+ history messages | 161 |
| Records with 6+ history messages | 57 |
| Records with 8+ history messages | 6 |
| Records without history | 723 |

## Tag gaps

Sparse tags requiring attention in future reviewed data include:

| Tag | Count |
|---|---:|
| abbreviation | 1 |
| long_query | 1 |
| informal_language | 2 |
| indirect_request | 4 |
| near_scope_boundary | 4 |
| multiple_questions | 6 |
| stale_context | 6 |
| context_available_but_irrelevant | 7 |

## Provenance / review

- 1,017 / 1,017 records are `pending`.
- 1,017 / 1,017 have `is_challenge_example = false`.
- 540 Batch 001/002 records have `authoring_model = not_recorded_in_source`.
- Batch 002 has 21 unique rationales across 515 records; four generic rationales repeat across 498 records.
- Batch 003 has 241 unique rationales.
- Batch 004 has 236 unique rationales.

## Lineage and split caution

- `generation_family` is unique per record, so it does not currently group related variants.
- Batch 002 mostly uses coarse intent-family clusters.
- Batch 003 and Batch 004 mostly use one cluster per record.
- Four contrast sets contain two records each and must remain intact during splitting.
- Create a separately reviewed `split_group_id` / semantic cluster map before splitting. Do not rely on these existing grouping fields alone.

## Interpretation

The JSONL is suitable as a frozen candidate corpus for data review and initial baseline experiments. It is not a reviewed ground-truth dataset, an independent challenge set, or evidence of production readiness. Structural validity and duplicate checks do not establish semantic correctness, policy alignment or safety.
