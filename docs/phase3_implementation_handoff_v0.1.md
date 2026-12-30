# Phase 3 Handoff — Context and Semantic Experiments

**Status:** IMPLEMENTATION PACKAGE PREPARED; USER RUN REQUIRED

## Scope delivered

- Deterministic context formatter with explicit query/history allowlist.
- Query-only, full role-marked history, and prior-user-only input variants.
- Token-aware 256-token window with latest-query priority and chronological history.
- Frozen MiniLM encoder pinned to a specific Hugging Face commit.
- Three Logistic Regression classifiers trained on identical Phase 2 train/validation partitions.
- Evaluation-only context/topic slices and assistant-history inspection candidates.
- Locked-test and safety-handling exclusions.

## Preregistered dataset counts

| Partition | Total | Eligible for this experiment | Excluded safety_handling |
|---|---:|---:|---:|
| Train | 711 | 639 | 72 |
| Validation | 153 | 138 | 15 |
| Locked test | 153 | 0 evaluated | 15 |

The locked test must remain sealed. No result should be added here until the user has run the script and supplied the actual output.

## Required evidence before completion

- [ ] CPU PyTorch and pinned Sentence Transformers installed.
- [ ] Full test suite passes.
- [ ] Dataset integrity verification passes.
- [ ] Three ablation runs complete.
- [ ] Phase 2 LinearSVC comparison is included.
- [ ] Validation predictions and assistant-history review candidates inspected.
- [ ] JSON/Markdown reports checked for counts and locked-test safeguards.
- [ ] No raw source or Phase 2 split files changed.

## Interpretation restrictions

All labels remain unreviewed synthetic annotations. Metrics describe agreement with those labels only. No safety performance, policy correctness, real-world generalization, or production-readiness claim is permitted. Human semantic review remains deferred. The grouping map remains provisional.
