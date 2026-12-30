# Phase 3 — Context and Semantic Experiments v0.2

**Status:** EXPLORATORY ONLY — SYNTHETIC, UNREVIEWED LABELS

- Dataset SHA-256: `15519b39a1226f6013b3a6f15f605ea3af02df9189022bc734699decec213093`
- Training: 639 eligible records; safety excluded: 72.
- Validation: 138 eligible records; safety excluded: 15.
- Locked test: SEALED; 0 records evaluated or materialized for modelling.
- Frozen encoder: `sentence-transformers/all-MiniLM-L6-v2` at revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`; 384 dimensions; CPU; 256-token window.

## Validation results

| Model/input | Accuracy | Macro F1 | Balanced accuracy |
|---|---:|---:|---:|
| MiniLM + Logistic Regression — query_only | 0.7826 | 0.7788 | 0.7817 |
| MiniLM + Logistic Regression — full_history | 0.8406 | 0.8177 | 0.8007 |
| MiniLM + Logistic Regression — user_history | 0.8478 | 0.8314 | 0.8170 |
| Phase 2 TF-IDF + LinearSVC reference | 0.8188 | 0.8061 | 0.7775 |

Validation-leading embedding variant by macro F1, then balanced accuracy: **user_history**. This is an exploratory validation comparison, not a production selection.

## Context and leakage interpretation

- Query-only, full role-marked history, and prior-user-only history use identical group-aware train/validation partitions.
- The latest query is separate and has priority in the 256-token input window.
- History is oldest-to-newest; the most recent complete messages are retained first when the token budget is constrained.
- System messages are excluded. Full-history mode includes user and assistant messages; user-history mode includes only user messages.
- 1 validation examples are candidates for manual inspection because full-history predictions match the synthetic label while user-only predictions do not. This is not proof of leakage.
- See `phase3_assistant_history_review_v0.2.csv` and the validation slice metrics in the JSON report.
- For history-free records, all three formatters produce identical query text; prediction differences arise from the separately trained mode-specific classifiers.

## Metric interpretation (v0.2 correction)

- Macro F1 averages only classes present in each slice's true labels; the JSON also reports `macro_f1_all_classes` for the fixed three-class view.
- Per-class precision, recall and F1 are null when that class has zero true support in a slice.
- Balanced accuracy is null for one-class slices because it is not a useful multi-class balance measure there.
- Confusion matrices always retain the fixed class order: allow, out_of_scope, fallback.
- Added allow-to-fallback and fallback-to-allow counts alongside the allow/out-of-scope boundary errors.
- Overall validation contains all three classes, so its original macro F1 and balanced-accuracy values remain comparable to v0.1.

## Required limitations

- Labels are unreviewed synthetic annotations; metrics do not establish semantic or Cynaps policy correctness.
- No safety_handling model was trained or evaluated.
- The provisional grouping map has not received human semantic review.
- The locked test remains sealed and unused.
- Metadata-based healthcare-technology and generic-programming slices are proxies, not independent ground truth.
- Do not infer production readiness or real-world generalization from these results.
