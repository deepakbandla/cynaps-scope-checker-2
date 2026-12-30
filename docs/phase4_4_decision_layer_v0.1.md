# Phase 4.4 - Experimental Abstention Gate and Policy Adapter

**Version:** 0.1  
**Status:** EXPERIMENTAL / PROVISIONAL  
**Calibration:** Deferred  
**Locked test:** Untouched

## 1. Scope

This increment adds two small, model-independent components:

1. A score/margin abstention gate. When enabled, it changes a model action to `fallback` if either the top-class score or top-two margin is below its configured threshold.
2. A versioned policy-profile adapter. It maps the final model action through a selected profile. Only one provisional `default` profile is supplied.

The gate is disabled by default. This is deliberate: the available synthetic validation set does not support a production routing threshold, and no mentor-approved risk/coverage objective or authorized product policy has been supplied.

## 2. Candidate threshold evidence

The candidate pair `top_class_score >= 0.75` and `top_two_margin >= 0.45` was inspected separately for each context mode on the already-used validation set (138 records per mode):

| Context mode | Accepted coverage | Accuracy among accepted | Incorrect `allow` among accepted |
|---|---:|---:|---:|
| `query_only` | 35.5% | 100.0% | 0 |
| `full_history` | 43.5% | 91.7% | 5 |
| `user_history` | 43.5% | 96.7% | 2 |

These figures are descriptive and exploratory only. They are not independent evaluation results.

**Supersession note:** The accepted-coverage figures in this earlier report
use an earlier calculation and should not be treated as the definitive
selective-risk/coverage measurements. Phase 4.6 provides the reproducible
evaluation with explicitly defined coverage, selective risk, model fallbacks,
and gate abstentions. Refer to Phase 4.6 for the consistent measurements. The modes contain predictions for the same records and must not be pooled as independent observations. The synthetic labels are pending review and are not authoritative policy truth.

The results also show that the same candidate thresholds behave differently by context mode. In particular, accepted incorrect `allow` predictions remain in `full_history` and `user_history`. Therefore, the candidate values are configuration examples, not a claim that the gate reliably detects incorrect predictions.

## 3. Runtime semantics

- `enabled: false`: preserve the classifier action; report `ABSTENTION_DISABLED`.
- `enabled: true`: for non-fallback predictions, send to `fallback` if the score is below its threshold OR the margin is below its threshold.
- A classifier prediction of `fallback` remains fallback and is not counted as a gate-triggered abstention.
- Score fields retain the `uncalibrated_predict_proba` semantics. They must not be called calibrated confidence or probability of correctness.
- `allow` means scope-eligible under the selected provisional profile only. It is not safety approval.

## 4. Policy adapter boundary

The `default` profile uses identity mappings for `allow`, `out_of_scope`, and `fallback`. It is versioned `provisional-0.1`.

No Node 2.0, Sage 2.0, Veda, or General AI differences are invented. Additional profiles may be added only after authorized requirements are provided. `safety_handling` is deliberately not a classifier action or an allowed mapping target in this adapter; it remains a separate integration boundary governed by approved safety policy.

## 5. Reason codes

Abstention gate:
- `ABSTENTION_DISABLED`
- `MODEL_PREDICTED_FALLBACK`
- `TOP_CLASS_SCORE_BELOW_THRESHOLD`
- `TOP_TWO_MARGIN_BELOW_THRESHOLD`
- `ABSTAINED_TO_FALLBACK`
- `ABSTENTION_GATE_ACCEPTED`

Policy adapter:
- `SCOPE_ELIGIBLE_UNDER_PROVISIONAL_PROFILE`
- `OUTSIDE_PROVISIONAL_PROFILE_SCOPE`
- `FALLBACK_REQUESTED`

## 6. Limitations and next evidence required

This implementation does not fit a calibrator, establish production thresholds, implement safety handling, or claim policy correctness. Before enabling the gate in a live integration, obtain reviewed labels and an explicit risk/coverage objective from the policy owner, then evaluate thresholds with the required separation. Keep the locked test and independent challenge set out of threshold selection.

The components are unit-testable and do not require changes to the Phase 3 classifier artifact or the Phase 4 inference contract.
