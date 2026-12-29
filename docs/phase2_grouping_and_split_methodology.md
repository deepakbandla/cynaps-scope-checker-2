# Phase 2 — Semantic Grouping and Split Methodology v0.1

**Status:** PROVISIONAL / EXPLORATORY. The source corpus contains 1,017 synthetic records whose labels remain pending review.

## Source protection

The source JSONL is verified against its frozen SHA-256 before processing. Group IDs and split assignments are written only to sidecar CSV/JSON artifacts. The raw dataset is never modified.

## Group construction

A union-find connected-component map links records sharing any of these signals:

- repeated `intent_cluster_id` (a candidate semantic signal, not accepted as ground truth by itself);
- repeated `lineage_root_id`;
- repeated `conversation_id`;
- explicit `contrast_set_id`;
- exact normalized latest-query match;
- exact normalized latest-query plus ordered role-marked history match.

`intent_family` is deliberately not used as a hard grouping key because it is a broad family label and could merge distinct intents. `generation_family` is one-per-record in this corpus and therefore adds no grouping value.

The map records the grouping basis for every record. This is a provisional automated map, not a completed human semantic review. No embedding-based semantic similarity pass or human confirmation has been performed. Inspect the group map before treating the split as final.

## Split construction

A deterministic greedy assignment allocates whole groups to train, validation and locked test, targeting 70/15/15 while balancing record counts and the four source action counts. The seed is `20261229`. Group integrity takes precedence over exact percentages.

The locked test partition must not be used for model selection, threshold tuning or iterative development.

## Training eligibility under the Phase 1 deviation

All five labels remain unreviewed synthetic annotations. The `safety_handling` action (102 records in the frozen snapshot) is explicitly excluded from exploratory baseline fitting and evaluation. This follows the project requirement not to train a safety-sensitive action head on unreviewed synthetic safety labels. The current exploratory classifier can therefore learn only `allow`, `out_of_scope` and `fallback`; it is not a four-class classifier and makes no safety-routing capability claim.

Auxiliary-dimension models are deferred because no labels have completed review.

## Limitations

- Synthetic labels are not verified company policy.
- Automated grouping may miss paraphrases or connect records that should remain separate.
- Existing `intent_cluster_id` values are only one grouping signal and require inspection.
- Group-aware percentages may differ from the targets.
- Results cannot establish production readiness, clinical safety, or parity with the existing checker.
