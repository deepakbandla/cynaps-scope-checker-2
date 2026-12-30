# Phase 4 Selective Risk and Coverage Analysis

- Report version: `0.1.0`
- Source CSV SHA256: `3c4cbb7fb8236edd6d6793453dea5b89813c5697b4767e649e878930f267d51a`
- Records per context mode: `138`
- Status: exploratory validation analysis; no threshold selected.

## Candidate configured thresholds

| Context mode | Score threshold | Margin threshold | Coverage | Selective risk | Covered | Gate abstentions | Model fallbacks | Final-action accuracy |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| query_only | 0.75 | 0.45 | 0.326 | 0.000 | 45 | 56 | 37 | 0.558 |
| full_history | 0.75 | 0.45 | 0.420 | 0.086 | 58 | 57 | 23 | 0.580 |
| user_history | 0.75 | 0.45 | 0.420 | 0.034 | 58 | 54 | 26 | 0.623 |

## Interpretation and limitations

- Coverage is the fraction of records receiving a non-fallback decision.
- Selective risk is the error rate among those covered records only.
- Model fallbacks are predictions already labelled `fallback`; they are not gate abstentions.
- Gate abstentions are non-fallback predictions redirected to `fallback` by the score/margin gate.
- Final-action accuracy compares the post-gate action against the synthetic validation label. It is not a safety metric.
- The three context modes use the same record cohort and must not be pooled as independent observations.
- Scores are uncalibrated `predict_proba` outputs, not validated confidence estimates.
- Labels are synthetic and pending review; they are not verified against authoritative Cynaps policy.
- The configured thresholds were inspected on this already-used validation set. Results are exploratory, not independent evidence of generalization.
- No threshold is selected by this report. The locked test set is not accessed.
- `allow` means scope-eligible only; this evaluation does not assess clinical safety or answer quality.

## Threshold grid

The JSON report contains the complete deterministic threshold grid from 0.0 to 1.0 for each context mode.
The grid is descriptive only and does not optimize or recommend a threshold.
