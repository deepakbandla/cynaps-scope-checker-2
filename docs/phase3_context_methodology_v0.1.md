# Phase 3 Context and Semantic Methodology v0.1

**Status:** PROVISIONAL EXPERIMENTAL METHOD — LABELS UNREVIEWED

## Objective

Measure whether frozen sentence embeddings and conversation history improve agreement with the current synthetic `expected_action` labels over the Phase 2 lexical baseline. This is not a policy-validation or safety-evaluation exercise.

## Frozen encoder

- Repository: `sentence-transformers/all-MiniLM-L6-v2`
- Hugging Face revision: `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`
- Sentence Transformers package: `6.2.0`
- Output dimension: 384
- Maximum sequence length: 256 tokens
- Device: CPU
- Embeddings: normalized
- Encoder weights: frozen; no fine-tuning

The selected model card describes a 384-dimensional sentence embedding model and a 256-wordpiece default input limit. The model repository declares Apache-2.0 licensing. The exact commit is pinned in code/config so subsequent runs do not silently follow a moving branch.

## Model input allowlist

Only the following are accepted by the context formatter:
- `input.query`
- `input.conversation_history` message roles and contents

Labels, IDs, batch/scenario/intent metadata, rationales, tags, lineage/group IDs, and split fields are not passed into the formatter or classifier. A small subset of metadata is retained separately for evaluation slicing only.

## Context variants

1. `query_only`: latest query only.
2. `full_history`: latest query plus up to eight most recent prior user/assistant messages.
3. `user_history`: latest query plus up to eight most recent prior user messages.

History is assumed to arrive oldest-to-newest. It is role-marked and retained in that order. The latest query is placed in its own labelled section and receives token-budget priority. The tokenizer-aware window is 256 tokens including special tokens. The formatter adds the newest complete eligible history messages while they fit; if the next message does not fit, older messages are not skipped in favour of even older context. System messages are excluded. The formatter cannot inspect future turns because its contract receives prior history only.

The model card's maximum sequence length means a long latest query may itself be truncated. That is a documented encoder limitation, not silent unlimited context support.

## Assistant-message leakage

Synthetic assistant messages may contain conclusions or safety language that correlate with the source action. Full-history results are therefore compared with user-only-history results. The script exports validation examples where full history predicts the synthetic label correctly while user-only history does not, together with assistant messages for manual inspection.

This is only a candidate list. A performance difference does not prove leakage. The source data does not distinguish ordinary assistant replies from classifier-generated content, so the pipeline cannot reliably identify the latter. It does not append its own predictions to future input.

## Training/evaluation

- Target: three-class `expected_action` (`allow`, `out_of_scope`, `fallback`).
- `safety_handling`: excluded from training and validation evaluation.
- Classifier: scikit-learn Logistic Regression, `C=1.0`, `max_iter=2000`, `lbfgs`, fixed random seed.
- Training partition: same Phase 2 group-aware train split.
- Validation partition: same Phase 2 group-aware validation split.
- Locked test: sealed, not evaluated, not materialized for modelling.
- Reference: Phase 2 TF-IDF word/character n-gram + LinearSVC validation result.

No threshold tuning, calibration, SetFit, transformer fine-tuning, retrieval, OOD detector, or safety model is included in Phase 3.

## Evaluation slices

Evaluation-only metadata slices include history presence, `context_dependency`, relevant challenge tags, and two provisional intent-family proxies:
- Healthcare technology proxy: `HP02`, `HP03`, `HP04`, `HP06`, `HP07`, `HP08`.
- Generic programming proxy: `OS01`.

These are not independently reviewed labels or a challenge set. They are used to inspect differences and must not be model features.

## Limitations

All labels remain unreviewed synthetic annotations. The split grouping is provisional and has not had human semantic review. No safety-handling model is trained or evaluated. The locked test remains sealed. Results measure agreement with synthetic labels only and do not establish policy correctness, real-world generalization, safety performance, or production readiness.

## References

- Model card: https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2
- Sentence Transformers API: https://sbert.net/docs/package_reference/base/model.html
- Sentence Transformers 6.2.0 release: https://github.com/huggingface/sentence-transformers/releases
