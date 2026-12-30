# Phase 4.1 — Classifier Inference Contract v0.1

## Status

PROVISIONAL — exploratory classifier inference contract.

## Purpose

Provide a stable, validated interface for obtaining predictions and
raw classifier scores from existing Phase 3 model artifacts.

This module does not make routing or safety decisions.

## Input

One finite, one-dimensional MiniLM embedding containing 384 values.

The embedding must be generated using the appropriate Phase 3 model
and context-formatting configuration.

## Output

- predicted_action
- class_scores
- score_semantics
- top_class_score
- top_two_margin
- model metadata
- label_status

## Eligible classes

- allow
- out_of_scope
- fallback

The safety_handling class is excluded.

## Score interpretation

The classifier uses scikit-learn LogisticRegression.predict_proba.

The returned scores are uncalibrated classifier probability estimates.

They must not be represented as calibrated probabilities or
production confidence.

The top-two margin is the difference between the highest and
second-highest raw classifier scores.

Neither score nor margin independently establishes that a request
should be allowed.

## Model validation

The inference interface validates:

- Required artifact metadata.
- Embedding model identity and revision.
- Context mode.
- Embedding dimension.
- Classifier class labels.
- Classifier input dimension.
- Prediction and score validity.

The classifier's own classes_ ordering is used when mapping scores
to labels.

## Explicit exclusions

This phase does not implement:

- Text-to-embedding conversion.
- Context formatting.
- Probability calibration.
- Threshold selection.
- Abstention or fallback policy.
- Product-specific routing profiles.
- Safety classification or safety policy.
- API endpoints.
- Production deployment.

These remain separate Phase 4 or later responsibilities.

## Limitations

The underlying classifier was trained using synthetic, unreviewed
labels. Its scores and predictions are exploratory and do not
establish production readiness.