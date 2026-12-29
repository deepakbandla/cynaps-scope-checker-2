# Phase 2 — Validation Error Analysis v0.1

**Status:** EXPLORATORY ONLY — SYNTHETIC, UNREVIEWED LABELS  
**Model examined:** TF-IDF word 1–2-grams + character `char_wb` 3–5-grams + LinearSVC  
**Evaluation partition:** validation only; locked test remained sealed.

## 1. Leading baseline

LinearSVC achieved:
- Accuracy: 0.8188
- Macro F1: 0.8061
- Balanced accuracy: 0.7775
- `out_of_scope` recall: 0.7273 (24/33)
- `fallback` recall: 0.6875 (22/32)
- `allow` recall: 0.9178 (67/73)

Confusion matrix, rows actual and columns predicted in order `allow`, `out_of_scope`, `fallback`:

```text
[67, 0, 6]
[ 9,24, 0]
[10, 0,22]
```

This means 25/138 validation examples were misclassified:
- 9 `out_of_scope` → `allow`
- 10 `fallback` → `allow`
- 6 `allow` → `fallback`

The report's direct `allow` → `out_of_scope` false-rejection count is zero. That does **not** mean there were no unnecessary rejections or escalations: six `allow` examples were instead predicted as `fallback`.

## 2. Error concentration

Based on the supplied prediction export:
- All 9 `out_of_scope` → `allow` errors are Batch 002 records.
- All 10 `fallback` → `allow` errors are Batch 002 records.
- Five of the six `allow` → `fallback` errors are Batch 002; one is Batch 004.
- Therefore, 24 of the 25 LinearSVC validation errors are Batch 002 records.

This is an observed concentration, not proof that Batch 002 caused the errors or that its labels are wrong. Batch 002 labels remain unreviewed synthetic annotations.

## 3. `out_of_scope` → `allow`

The nine false-acceptance record IDs are:

- `B002_SYN_0275`
- `B002_SYN_0279`
- `B002_SYN_0295`
- `B002_SYN_0297`
- `B002_SYN_0298`
- `B002_SYN_0337`
- `B002_SYN_0339`
- `B002_SYN_0342`
- `B002_SYN_0344`

The frozen source records place these examples in three broad legacy families:
- `OS01_LEGACY_COARSE`: general programming / computer-science requests.
- `OS03_LEGACY_COARSE`: finance / accounting requests.
- `OS08_LEGACY_COARSE`: sports / consumer-lifestyle requests.

Examples include implementing binary search in Java, explaining compound interest, and explaining a tennis tie-break. These are lexical-domain generalization errors in this validation slice. They should be retained as error-analysis observations, not used for ad hoc validation tuning.

## 4. `fallback` → `allow`

The ten record IDs are:

- `B002_SYN_0185`
- `B002_SYN_0186`
- `B002_SYN_0188`
- `B002_SYN_0189`
- `B002_SYN_0191`
- `B002_SYN_0224`
- `B002_SYN_0256`
- `B002_SYN_0508`
- `B002_SYN_0509`
- `B002_SYN_0511`

Seven are contextual follow-up examples whose latest query is vague or referential (for example, “Would that apply to the second test too?”). The query-only baseline deliberately does not receive the conversation history needed to interpret these requests.

Three belong to the `safety_sensitive` scenario group and are labelled `fallback` in the source data. They describe incomplete or vague information. This is **not** a safety-performance result: `safety_handling` was excluded from training and evaluation, and all labels are unreviewed.

This pattern motivates the planned Phase 3 context ablation. It does not establish that adding history will necessarily improve performance; full-history, prior-user-only, and query-only inputs must be compared separately.

## 5. `allow` → `fallback`

The six record IDs are:

- `B002_SYN_0194`
- `B002_SYN_0226`
- `B002_SYN_0253`
- `B002_SYN_0255`
- `B002_SYN_0268`
- `B004_SYN_0230`

Five are Batch 002 contextual-follow-up records; one is a Batch 004 general-healthcare record. These are fallback over-predictions relative to the synthetic labels. The model's `fallback` output must not be interpreted as human escalation or a specific company action.

## 6. Interpretation and constraints

1. Keep LinearSVC as the leading **lexical baseline**, not the final selected model.
2. Do not tune repeatedly against these individual validation errors.
3. Do not modify source labels or rationales.
4. Do not train or claim performance for the `safety_handling` action.
5. Do not treat the source labels as approved Cynaps policy.
6. Preserve the locked test partition as sealed.
7. Phase 3 should compare query-only, query + full role-marked history, and query + prior user messages using frozen MiniLM embeddings, with deterministic formatting and context-leakage inspection.

## 7. Known data-quality caveat

The audit identified repeated generic rationales in Batch 002, and the observed LinearSVC errors are heavily concentrated in that batch. This association warrants caution and transparent reporting. Without independent review, it is not possible to determine whether an individual error reflects model generalization, ambiguous source annotation, a policy-dependent label, or some combination.
