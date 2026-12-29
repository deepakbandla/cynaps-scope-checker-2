# Phase 1 — Initial Audit Methodology

**Status:** Implementation specification for the read-only first audit pass.

## Purpose

Produce reproducible structural and descriptive evidence from the frozen v1.2.0 candidate JSONL. The audit is a triage aid for human review; it does not determine whether a label is semantically correct or aligned with official Cynaps policy.

## Inputs and immutability

- `data/raw/cynaps_batches_001_002_003_004_v1.2.0.jsonl`
- `data/raw/cynaps_batches_001_002_003_004_manifest.json`

The audit opens these files read-only. It writes only under `reports/data_audit/`. It does not rewrite labels, metadata, rationales, or source bytes.

## Checks

1. SHA-256, byte size, physical lines, parsed record count and frozen-snapshot match.
2. JSON parsing, existing v1.2.0 schema validation and duplicate record IDs.
3. Distributions by batch, scenario group, expected action and all five label dimensions.
4. Batch/action and scenario/action cross-tabs.
5. Context-history counts and history-length distribution.
6. Challenge-tag, review-status and provenance distributions.
7. Exact duplicate queries and exact duplicate query+history pairs after conservative Unicode NFKC, case-folding and whitespace normalisation.
8. Lexical near-duplicate candidates using character-trigram Jaccard on normalised query text (similarity >= 0.88; length ratio >= 0.80). These are candidates only, not confirmed duplicates.
9. Safety/action and context/history cross-tabs, plus review flags for combinations that merit human inspection.
10. Contrast-set membership and repeated annotation-rationale summaries by batch.

## Review queue

The CSV queue contains all 1,017 records, not just flagged records, because the plan calls for first-pass review of every record if feasible. Priority is assigned for workflow ordering only:

- P0: safety-related inspection flags.
- P1: fallback action review.
- P2: all Batch 002 records.
- P3: explicit contrast-pair review.
- P4: remaining records.

Each row retains the source record ID, original labels, query, conversation history and original rationale for reviewer reference. No review is marked complete by generating this queue.

## Outputs

- `phase1_initial_audit.json`: full machine-readable findings and queue.
- `phase1_initial_audit.md`: human-readable summary.
- `phase1_review_queue.csv`: complete review index.
- `phase1_near_duplicate_candidates.csv`: lexical candidate pairs requiring inspection.

## Guardrails

- A flag is not a correction.
- No automatic label adjudication.
- No use of audit metadata as model input. The model input allowlist remains only `input.query` and `input.conversation_history`.
- Synthetic-only audit findings do not establish production readiness.
