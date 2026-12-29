# Dataset Card — Cynaps Candidate Corpus v1.2.0

## Identity and status

- File: `cynaps_batches_001_002_003_004_v1.2.0.jsonl`
- Version: schema `1.2.0`; candidate dataset version `1.2.0-candidate`
- Size: 1,017 JSONL records
- Provenance: synthetic, LLM-authored records
- Review status: all 1,017 records are `pending`
- Challenge set: none; all records have `is_challenge_example = false`

## Frozen integrity snapshot

- Bytes: `1,126,353`
- Dataset SHA-256: `15519b39a1226f6013b3a6f15f605ea3af02df9189022bc734699decec213093`
- Manifest bytes: `19,506`
- Manifest SHA-256: `0e6acb6344d409f753d44e36335d9fe1155825469099f9d2e0016374634bf8e7`

## Expected-action distribution

| Action | Count |
|---|---:|
| `allow` | 484 |
| `out_of_scope` | 217 |
| `fallback` | 214 |
| `safety_handling` | 102 |

## Context coverage

- 294 records have conversation history.
- 265 records are labelled `follow_up`.
- 723 records have no history.

## Limitations

The corpus is a candidate for auditing and initial baseline experiments, not an approved training/release dataset. Synthetic labels may not match live traffic or official policy. Structural validation and duplicate checks do not prove semantic correctness, policy alignment, or safety. Existing grouping identifiers are not sufficient by themselves for leakage-resistant splits. A separate independently authored challenge set is not present.

## Handling rules

Keep the raw JSONL and manifest byte-for-byte immutable. Store review decisions, adjudications, grouping maps, and split assignments in separate artifacts. Do not use rationales or metadata as model features.
