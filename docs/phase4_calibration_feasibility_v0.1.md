# Phase 4.3 — Calibration Feasibility Assessment

**Version:** 0.1  
**Status:** EXPERIMENTAL  
**Phase:** 4.3 — Calibration Feasibility Investigation  
**Decision:** Calibration fitting deferred; current validation data is insufficient for a defensible calibration experiment.

## 1. Objective

Determine whether the existing validation data supports fitting and independently evaluating a probability calibration method for the Phase 3 classifier variants.

This investigation evaluates data suitability and separation constraints only.

It does not:
- Fit or apply a calibration method.
- Retrain or modify any classifier.
- Select confidence or abstention thresholds.
- Modify existing dataset or split artifacts.
- Access or evaluate the locked test set.

## 2. Data and split integrity

The investigation used the existing group-aware split assignments:

`data/splits/split_assignments_v0.1.csv`

Only records satisfying both conditions were included:
- `split == validation`
- `exploratory_baseline_eligible == true`

Observed validation population:

| Measure | Count |
|---|---:|
| Eligible validation records | 138 |
| Distinct validation groups | 33 |
| Singleton groups | 21 |
| Groups containing multiple records | 12 |
| Largest group | 12 records |

Class distribution:

| Expected action | Records |
|---|---:|
| allow | 73 |
| fallback | 32 |
| out_of_scope | 33 |
| **Total** | **138** |

The `safety_handling` class remains excluded from the existing exploratory classifier experiments.

The locked test partition remains sealed and unused.

## 3. Group-level class distribution

The 33 validation groups are highly uneven.

The group-level inspection found:

- 27 groups contain records from only one expected-action class.
- 6 groups contain records from more than one expected-action class.
- Three out-of-scope-only groups contain 29 records in total.
- Three allow-only groups contain 30 records in total.
- The largest group contains 12 records.

The 21 singleton groups each contain only one record. The remaining 12 groups contain between 2 and 12 records.

This structure means that the nominal 138-record validation population does not represent 138 independent examples for a group-preserving calibration evaluation.

Related records must remain together to avoid placing records from the same group in both calibration fitting and evaluation subsets.

## 4. Feasibility assessment

A group-preserving subdivision is technically possible. However, the existing group structure creates substantial limitations:

1. There are only 33 distinct groups.
2. Most groups are class-pure.
3. The out-of-scope class is concentrated in three groups containing 29 records.
4. The allow class also has substantial concentration in a small number of class-pure groups.
5. A group-preserving subdivision would have limited flexibility to distribute class representation across independent subsets.
6. The validation set has already been used for model comparison and uncertainty analysis. Subdividing it now does not create a previously untouched evaluation population.
7. The labels are synthetic and have not been independently verified against authoritative product policy.

Consequently, a calibration fit and evaluation performed on subdivisions of this validation set would risk producing unstable or misleading conclusions.

## 5. Calibration method decision

No calibration method will be fitted using the current validation population.

| Method | Decision | Reason |
|---|---|---|
| Sigmoid calibration | Deferred | Insufficient independent group-level evaluation evidence |
| Isotonic calibration | Deferred | Insufficient data to justify a flexible calibration mapping |
| Temperature scaling | Deferred | No defensible independent calibration/evaluation design established |

These decisions do not establish that the methods are unsuitable in general. They establish that the current data does not justify applying them.

## 6. Probability interpretation

The existing classifier outputs are generated through `predict_proba`.

These values must continue to be treated as **uncalibrated model probability estimates**.

They must not be described as:
- Validated confidence values.
- Calibrated probabilities.
- Reliable estimates of real-world correctness.
- Production-ready routing confidence.

The Phase 4.2 score and margin analysis remains descriptive. It does not establish a statistically validated calibration relationship or justify routing thresholds.

## 7. Locked test protection

The locked test partition was not accessed, materialized, evaluated, or modified during this investigation.

No existing split assignments were changed.

The original dataset and manifest remain immutable.

## 8. Decision and implications for subsequent work

**Phase 4.3 calibration feasibility investigation is closed with a decision to defer calibration fitting.**

This is a data-sufficiency decision, not a failed implementation.

The existing uncalibrated scores and margins may still be investigated for uncertainty and abstention behaviour, provided their limitations are explicitly documented.

Any subsequent threshold selection must:
- Use validation evidence rather than arbitrary constants.
- Avoid describing uncalibrated scores as calibrated probabilities.
- Document the limitations imposed by synthetic labels and group structure.
- Preserve the locked test partition.

## 9. Requirements for a future calibration investigation

A future calibration experiment should be considered only when an appropriate independently reviewed dataset and evaluation design are available.

At minimum, it should provide:

1. Independently reviewed labels aligned with the approved scope-routing policy.
2. Sufficient independent groups and class representation.
3. A group-aware calibration-fit and evaluation design.
4. Calibration data not used to train the base classifier.
5. An evaluation population not reused for model selection or calibration fitting.
6. Adequate sample sizes to report calibration metrics with meaningful uncertainty.
7. Explicit protection of any separately locked test population.

Potential future metrics include Brier score, expected calibration error and reliability diagrams, where sample size and class representation make their interpretation defensible.

## 10. Final status

| Item | Status |
|---|---|
| Validation population inspected | Complete |
| Group structure inspected | Complete |
| Class distribution across groups inspected | Complete |
| Calibration feasibility assessed | Complete |
| Calibration method fitted | Not performed |
| Calibration metrics generated | Not applicable |
| Thresholds selected | Not performed |
| Locked test accessed | No |
| Calibration conclusion documented | Complete |

**Final conclusion:** The current validation data does not provide a sufficiently defensible basis for fitting and independently evaluating a calibration method. Existing classifier outputs remain uncalibrated. Calibration is deferred until suitable independently reviewed data and a defensible evaluation design are available.