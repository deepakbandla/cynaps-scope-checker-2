# Phase 4.5 - Local Decision Pipeline Integration

Status: implementation verified; full repository test suite and real-model smoke test passed.

## Integrated flow

`query/history -> context formatter -> frozen MiniLM -> Phase 4 inference contract -> abstention gate -> provisional policy adapter`

The selected classifier artifact determines the context mode. The pipeline does not choose a context mode independently.

## Configuration

- `configs/thresholds.yaml` controls the experimental abstention gate.
- The gate remains disabled by default.
- When disabled, model predictions pass through unchanged.
- Thresholds are uncalibrated-score heuristics, not calibrated confidence.
- `configs/policy_profiles.yaml` supplies the single provisional `default` profile.

## Safety and policy boundary

The classifier predicts only `allow`, `out_of_scope`, or `fallback`. It does not predict `safety_handling`. The result explicitly states that safety handling was not evaluated by this classifier. `allow` is scope eligibility only and is not permission to provide a safe answer. `fallback` does not imply human escalation.

## Model compatibility

The pipeline accepts only the frozen MiniLM model ID/revision and sequence length already recorded by Phase 3 artifacts. It does not retrain or modify model artifacts.

## Dependency

PyYAML is added as a direct dependency because the pipeline reads the existing YAML configuration files. No API framework or new serving infrastructure is introduced.

## Limitations

- The model artifacts are trained on unreviewed synthetic annotations.
- The policy profile is provisional and is not an authorized Cynaps policy.
- The abstention gate is disabled by default.
- This integration is a local prototype only; it is not production-ready.
- The locked test set is not accessed.
