# Phase 3.1 — Evaluation correction v0.2

**Status:** Evaluation-method correction for exploratory Phase 3 experiments. Synthetic labels remain unreviewed.

## Why this update exists

Phase 3 v0.1 used a fixed three-class macro F1 for every validation slice and called scikit-learn balanced accuracy on slices that sometimes contained only one true class. This caused warnings and made some slice scores misleading. For example, the generic-programming proxy slice contains only `out_of_scope` true labels; averaging F1 across absent `allow` and `fallback` classes obscures performance on the class actually represented.

## Corrected metric contract

- `macro_f1`: unweighted mean F1 over classes with positive support in `y_true`.
- `macro_f1_all_classes`: supplementary fixed three-class mean; unsupported classes contribute zero.
- `balanced_accuracy`: mean recall over represented classes, and `null` when fewer than two classes are represented.
- Per-class precision, recall and F1 are `null` when a class has zero true support.
- The confusion matrix always retains `allow`, `out_of_scope`, `fallback` order.
- `allow`→`fallback` and `fallback`→`allow` errors are reported separately.
- Empty slices return null metrics and an all-zero confusion matrix.

For the complete validation set, all three classes are represented. Therefore the corrected `macro_f1` and `balanced_accuracy` remain comparable to Phase 3 v0.1. Slice metrics can change because their definitions are now appropriate to the slice's true-label support.

## Context formatting audit

`query_only` always excludes history. `full_history` and `user_history` select different history roles. When a record has no history, all three modes return the same `LATEST_USER_QUERY` block. Their predictions may nevertheless differ because Phase 3 trains a separate Logistic Regression classifier for each mode, and the training embeddings differ on records that do contain history. This is expected and is not a formatter inconsistency.

## Reproduction

From the repository root in PowerShell:

```powershell
python -m pytest -v
python scripts\run_phase3_experiments_v0_2.py
python scripts\verify_dataset.py
```

The v0.2 run writes separate versioned reports, predictions, review candidates and model files. It does not overwrite Phase 3 v0.1 artifacts. It uses only train and validation partitions; the locked test remains sealed. It continues to exclude `safety_handling`.

## Interpretation guardrails

- This is still an exploratory comparison against unreviewed synthetic labels.
- No semantic/human review was performed; no AI review is claimed.
- No safety-handling classifier was trained or evaluated.
- The leading validation variant is not a production selection.
- The assistant-history candidate file is an inspection aid, not proof of label leakage.
- No raw dataset, manifest, split assignment or label is modified.
