# Phase 2 Handoff — Grouping, Splits and Exploratory Baselines

**Milestone status:** `PHASE2_EXPLORATORY_BASELINE_COMPLETE_WITH_LIMITATIONS`  
**Full validation status:** NOT ESTABLISHED

## Completed

- Frozen source dataset integrity retained.
- Deterministic provisional semantic grouping and group-aware train / validation / locked-test partitions generated.
- Contrast-set members remain grouped.
- Query-only dummy, TF-IDF + Logistic Regression, and TF-IDF + LinearSVC baselines trained.
- Validation metrics, per-class metrics, confusion matrices and prediction-level export generated.
- Locked test was not evaluated.
- `safety_handling` was excluded from baseline fitting and evaluation.
- Automated tests passed in the user's environment: 29 passed.
- Dataset integrity verification passed.

## Dataset and split snapshot

- Source records: 1,017.
- Semantic groups: 551.
- Multi-record groups: 57.
- Largest group: 12.
- Train: 711 total / 639 baseline-eligible.
- Validation: 153 total / 138 baseline-eligible.
- Locked test: 153 total / 138 baseline-eligible; not used.
- Raw dataset SHA-256: `15519b39a1226f6013b3a6f15f605ea3af02df9189022bc734699decec213093`.

The grouping is provisional. It uses hard links and exact-match signals, but no embedding-based semantic review or human semantic review was completed. Group integrity tests passing does not prove that all semantically related records were identified.

## Validation baseline results

| Model | Accuracy | Macro F1 | Balanced accuracy |
|---|---:|---:|---:|
| Dummy most-frequent | 0.5290 | 0.2306 | 0.3333 |
| TF-IDF + Logistic Regression | 0.7536 | 0.7201 | 0.6860 |
| TF-IDF + LinearSVC | **0.8188** | **0.8061** | **0.7775** |

LinearSVC is the current leading lexical baseline. It is not production-ready and is not a policy authority.

## Review deviation

Human semantic review and adjudication were not completed because independent review was unavailable. All labels remain unreviewed synthetic annotations. The review workflow artifacts describe a planned process, not completed review. This deviation must remain visible in future reports and demos.

## What the results mean

The metrics measure agreement with the supplied synthetic labels on the validation partition. They do not establish:
- semantic or policy correctness;
- real-world generalization;
- safety-routing performance;
- superiority to Cynaps' existing checker;
- production readiness.

The validation error analysis is documented in `docs/phase2_error_analysis_v0.1.md`. Notably, 24 of 25 LinearSVC errors were Batch 002 examples, including nine `out_of_scope` → `allow` and ten `fallback` → `allow` predictions. This is an observed concentration, not a causal diagnosis.

## Phase 3 starting point

Proceed to frozen MiniLM embeddings and context ablations:
1. Query only.
2. Query + full role-marked history.
3. Query + prior user messages only.

Use the same group-aware train and validation partitions. Keep the locked test sealed. Fit the embedding classifier only on training records and select configurations using validation. Inspect assistant-history leakage and topic-switch/stale-context behaviour. Do not train on `safety_handling` or claim safety performance.

## Remaining limitations

- Labels are unreviewed synthetic annotations.
- Batch 002 contains repeated generic annotation rationales.
- Semantic grouping remains provisional.
- No independent human-authored challenge set exists.
- No real Cynaps policy or existing-checker access has been supplied.
- No production claims are justified.
