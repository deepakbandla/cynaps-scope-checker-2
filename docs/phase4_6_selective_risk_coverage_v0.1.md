# Phase 4.6 - Selective Risk and Coverage Analysis

## Status

Exploratory evaluation implemented and verified.
No production threshold selected.

## Objective

Measure the relationship between selective risk and coverage when the
existing score/margin abstention gate is applied to saved validation
predictions.

This evaluation does not retrain the classifier or access the locked test set.

## Data

- Source: `reports/baselines/phase4_validation_uncertainty_v0.1.csv`
- Records: 138 per context mode.
- Context modes: query_only, full_history, user_history.
- Total prediction rows: 414.
- The same validation records are represented in all three context modes.
- Labels are synthetic and pending review.

## Candidate Threshold Results

Candidate thresholds: top-class score = 0.75, top-two margin = 0.45.

| Context mode | Coverage | Selective risk | Selective errors | Gate abstentions | Model fallbacks |
|---|---:|---:|---:|---:|---:|
| query_only | 32.61% | 0.00% | 0 | 56 | 37 |
| full_history | 42.03% | 8.62% | 5 | 57 | 23 |
| user_history | 42.03% | 3.45% | 2 | 54 | 26 |

## Zero-Threshold Baseline

With both thresholds set to zero, no non-fallback prediction is redirected
by the gate.

| Context mode | Coverage | Selective risk | Model fallbacks | Gate abstentions |
|---|---:|---:|---:|---:|
| query_only | 73.19% | 12.87% | 37 | 0 |
| full_history | 83.33% | 13.91% | 23 | 0 |
| user_history | 81.16% | 12.50% | 26 | 0 |

## Interpretation

The candidate thresholds reduce observed selective risk while substantially
reducing coverage.

The query_only candidate has zero observed errors among 45 covered records.
This does not establish zero real-world risk or reliable performance.

The user_history candidate has the lowest observed selective risk among
the two history-based modes, with 58 covered records.

These results are descriptive. The validation cohort has already been used
for earlier model analysis and threshold inspection. The three context
modes use the same records and are not independent cohorts.

## Evaluation Implementation

- `src/scope_checker/decision/risk_coverage.py`
- `scripts/run_phase4_selective_risk_analysis.py`
- `tests/test_selective_risk.py`
- `reports/baselines/phase4_selective_risk_v0.1.json`
- `reports/baselines/phase4_selective_risk_v0.1.md`

The script evaluates a deterministic 11 x 11 threshold grid independently
for each context mode. It does not select or recommend thresholds.

## Limitations

- Scores are uncalibrated predict_proba outputs.
- Synthetic labels are pending review and are not verified against
  authoritative Cynaps policy.
- The candidate thresholds are exploratory and not independently validated.
- Fallback is an abstention/routing action, not a claim of human escalation.
- `allow` means scope-eligible only, not safe to answer.
- Safety handling is not evaluated by this classifier.
- No production policy differences between Cynaps products are assumed.
- The locked test set remains untouched.

## Conclusion

The selective risk and coverage evaluation is implemented and its tests pass.
The results provide an empirical description of the current candidate gate
on the existing validation cohort.

No production threshold or deployment recommendation is made.