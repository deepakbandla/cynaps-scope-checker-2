# Context classifier comparison v1

For a CPU prototype, try **MiniLM dual RBF** first. It correctly classified seven more validation cases than the existing model using the same encoder weights. **BGE dual balanced** is worth testing when mistaken approvals are especially costly. It caught more fallbacks at the cost of additional false rejections and larger weights. Neither has independent policy or safety validation. The existing HTTP API remains unchanged.

| Classifier | Training OOF macro F1 | Validation correct /138 | Macro F1 | Fallback correct /32 | Fallback → allow | Outside → allow | Allow → outside | Allow → fallback | Follow-ups correct /54 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Existing MiniLM context LR | .8014 | 117 | .8314 | 19 | 13 | 1 | 0 | 6 | 38 |
| MiniLM dual RBF | .8561 | 124 | .8907 | 23 | 9 | 1 | 0 | 4 | 41 |
| BGE dual balanced LR | .8969 | 123 | .8857 | 27 | 4 | 0 | 1 | 8 | 40 |

## Design and limits

Use 639 eligible training examples and 138 validation examples from the provisional split. Exclude safety_handling. The locked rows are skipped before JSON decoding. All labels are synthetic and pending. Only the latest query and ordered user history enter features. Compare a plain query against the historical marked user-history format and their equally weighted concatenation. The marked format includes the current query. Thus dual representations retain a standalone view when history is distracting. Plain query differs from the historical marked query-only experiment.

Each frozen encoder uses normalized vectors, 256 tokens, four CPU threads, no fine-tuning. Compare default logistic regression, balanced logistic regression at C=10 and a balanced Gaussian-kernel SVM at C=10 with gamma=scale. The balanced LR contrast changes both regularization and weighting. Fit five stratified group folds on training only, seed 20261229. Within each encoder select the largest pooled out-of-fold macro F1, then evaluate the refitted heads. All 18 configurations appear in the JSON files with per-class scores, matrices and follow-up results. CSVs contain stable validation IDs and predictions. The query-only BGE SVM scored highest on validation (.9244 macro F1, 128/138 correct) but scored .8849 in training folds and ignores prior turns. It was not selected.

Paired bootstrap over 33 validation groups, 10,000 draws with that seed, omitted one draw lacking a class. Approximate 95% intervals for the macro F1 change versus existing MiniLM were [+0.002, +0.111] for MiniLM dual RBF and [−0.014, +0.108] for BGE dual balanced. Reused validation, automated groups and 116 Batch 002 cases limit interpretation. These intervals omit training and selection uncertainty.

The three synthetic probes in scripts/compare_context.py are development diagnostics. The football question after clinic history changed from allow to fallback for both candidates. MiniLM still distinguishes it from the standalone question, which gets out_of_scope. BGE returned fallback for all three probes. Both candidates returned fallback on the clinic/pharmacy follow-up. Neither solves context relevance. Collect reviewed contrast pairs before promotion. No calibrated scores, operating thresholds or safety handling inferred.

## Demo safeguards

The demo checks the recorded encoder revision, dataset, split, seed, label status and training-fold winner before loading the model. These consistency checks assume a trusted checkout. It skips validation and locked examples before JSON decoding. Of 711 training rows, 639 are eligible after safety exclusions. Each input line is limited to 32,768 bytes excluding the line ending. Oversized requests return one error and the next line can still be processed.

## Reproduce

Use the editable Python 3.11 environment in the [README](../../README.md). The [BGE model card](https://huggingface.co/BAAI/bge-base-en-v1.5) documents the larger encoder. The pinned BGE safetensors file was verified locally against SHA-256 c7c1988aae201f80cf91a5dbbd5866409503b89dcaba877ca6dba7dd0a5167d7 (438 MB vs MiniLM 91 MB). Use a trusted cache. Each JSON records the encoder revision and data and split digests. No weights are uploaded. The Phase 4 latency measurements do not cover these new classifiers.

From the branch root with the virtual environment activated, run the following. The first call can download missing model files. Set HF_HUB_OFFLINE=1 after caching. Choose fresh output folders for reruns.

```powershell
python -m scripts.compare_context mini --output scratch/run1
python -m scripts.compare_context bge --output scratch/run1
python -m scripts.context_evidence
python -m pytest -q
```

The evidence command reads the committed CSVs. For the local JSON-lines demo choose mini or bge. It rebuilds the selected head once on startup from training vectors, avoiding deserialization of new classifier binaries. This requires the source checkout. Use synthetic data only. Inspect predicted_action. The outer routing action always requests fallback because safety handling is absent.

```powershell
'{"query":"Who won the football match?","conversation_history":[{"role":"user","content":"Explain a clinic appointment."}]}' | python -m scripts.demo_context mini
```
