# Phase 4.2 — Confidence and Uncertainty Analysis

## Status

EXPERIMENTAL — unreviewed synthetic labels.

## Objective

Describe the behaviour of raw classifier scores and top-two
class margins on the existing validation partition.

The analysis supports later calibration and abstention experiments.
It does not select routing thresholds.

## Models

The three existing Phase 3 v0.2 MiniLM + Logistic Regression
artifacts are evaluated:

- query_only
- full_history
- user_history

No model is retrained or modified.

## Evaluation data

- Frozen dataset version: 1.2.0
- Eligible validation records: 138
- safety_handling excluded: 15
- Locked test: SEALED_NOT_USED

The group-aware Phase 3 validation assignments are reused.

Only input.query and input.conversation_history are passed
to the embedding formatter.

## Measurements

### Top-class score

The highest value returned by LogisticRegression.predict_proba
for the three eligible classes.

### Top-two margin

The difference between the highest and second-highest
class scores.

### Correctness comparison

Score and margin distributions are summarized separately for
predictions matching and not matching the synthetic label.

### Class-specific analysis

Results are grouped by actual class and predicted class.

These are descriptive summaries, not independent estimates
of production performance.

## Outputs

- reports/baselines/phase4_uncertainty_v0.1.json
- reports/baselines/phase4_validation_uncertainty_v0.1.csv

The CSV contains record identifiers, labels, predictions and
scores. It does not contain raw user queries or conversation text.

## Interpretation restrictions

- predict_proba values are uncalibrated probability estimates.
- A high score does not establish correctness.
- A large margin does not establish correctness.
- Synthetic-label agreement is not verified Cynaps policy correctness.
- The validation partition is small.
- No production confidence claim is made.
- No abstention threshold is selected.
- No routing policy is implemented here.
- safety_handling is not predicted.
- The locked test remains unused.

## Next dependency

Phase 4.3 will investigate whether probability calibration is
defensible with the available data and evaluation separation.