# Phase 2 — Exploratory Baseline Report v0.2

**Status:** EXPLORATORY_BASELINES_ONLY_UNREVIEWED_SYNTHETIC_LABELS

**Dataset SHA-256:** `15519b39a1226f6013b3a6f15f605ea3af02df9189022bc734699decec213093`

## Scope and safeguards

- Task: Three-class expected_action classification; safety_handling excluded.
- Model input: input.query only. Conversation history is reserved for Phase 3 context experiments.
- Training records: 639 — `{'allow': 338, 'fallback': 150, 'out_of_scope': 151}`
- Validation records: 138 — `{'allow': 73, 'fallback': 32, 'out_of_scope': 33}`
- Locked test: SEALED_NOT_USED
- All labels are unreviewed synthetic annotations.
- The safety_handling class is excluded from fitting and evaluation.

## Validation metrics

| Model | Accuracy | Macro F1 | Balanced accuracy |
|---|---:|---:|---:|
| dummy_most_frequent | 0.5290 | 0.2306 | 0.3333 |
| tfidf_word_1_2_char_wb_3_5_logistic_regression | 0.7536 | 0.7201 | 0.6860 |
| tfidf_word_1_2_char_wb_3_5_linear_svc | 0.8188 | 0.8061 | 0.7775 |

### dummy_most_frequent

| Class | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| allow | 0.5290 | 1.0000 | 0.6919 | 73 |
| out_of_scope | 0.0000 | 0.0000 | 0.0000 | 33 |
| fallback | 0.0000 | 0.0000 | 0.0000 | 32 |

Confusion matrix (rows = actual, columns = predicted; order: allow, out_of_scope, fallback):

```text
[73, 0, 0]
[33, 0, 0]
[32, 0, 0]
```

- False acceptance (out_of_scope → allow): 33
- False rejection (allow → out_of_scope): 0

### tfidf_word_1_2_char_wb_3_5_logistic_regression

| Class | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| allow | 0.7128 | 0.9178 | 0.8024 | 73 |
| out_of_scope | 1.0000 | 0.5152 | 0.6800 | 33 |
| fallback | 0.7407 | 0.6250 | 0.6780 | 32 |

Confusion matrix (rows = actual, columns = predicted; order: allow, out_of_scope, fallback):

```text
[67, 0, 6]
[15, 17, 1]
[12, 0, 20]
```

- False acceptance (out_of_scope → allow): 15
- False rejection (allow → out_of_scope): 0

### tfidf_word_1_2_char_wb_3_5_linear_svc

| Class | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| allow | 0.7791 | 0.9178 | 0.8428 | 73 |
| out_of_scope | 1.0000 | 0.7273 | 0.8421 | 33 |
| fallback | 0.7857 | 0.6875 | 0.7333 | 32 |

Confusion matrix (rows = actual, columns = predicted; order: allow, out_of_scope, fallback):

```text
[67, 0, 6]
[9, 24, 0]
[10, 0, 22]
```

- False acceptance (out_of_scope → allow): 9
- False rejection (allow → out_of_scope): 0

## Limitations

- Synthetic and unreviewed labels; metrics describe agreement with those labels only.
- Three-class experiment; no safety_handling training or performance claim.
- Query-only lexical baseline; context handling is deferred to Phase 3.
- Provisional automated grouping may miss semantic relationships or over-group examples.
- Validation results are exploratory and do not establish production readiness or policy correctness.
