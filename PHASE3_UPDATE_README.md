# Phase 3 — Context and Semantic Model Update

This is an additive update for the existing Cynaps Scope Checker repository. Extract it into the repository root and preserve the folder structure. It does not replace the raw dataset, split assignments, Phase 2 reports, or Phase 2 models.

## Scope

- Frozen `sentence-transformers/all-MiniLM-L6-v2` embeddings + Logistic Regression.
- Three input ablations: query only, query + full role-marked history, and query + prior user messages only.
- Same Phase 2 group-aware train/validation partitions.
- `safety_handling` excluded from fitting and evaluation.
- Locked test remains sealed and is not materialized for modelling.
- Assistant-history leakage review candidates and metadata-only evaluation slices.

All labels remain unreviewed synthetic annotations. This phase cannot establish policy correctness, safety performance, or production readiness.

## 1. Install CPU dependencies

Run from the repository root in PowerShell, with the project's Python 3.11 virtual environment activated:

```powershell
python -m pip install --upgrade pip
python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
python -m pip install -e ".[dev]"
```

The PyTorch CPU wheel is installed first to avoid selecting a CUDA build on this CPU-only experiment. `sentence-transformers` is pinned to 6.2.0. The model weights are downloaded from Hugging Face on first execution and cached locally.

## 2. Verify installation and tests

```powershell
python -c "import torch, sentence_transformers; print('torch', torch.__version__); print('sentence-transformers', sentence_transformers.__version__); print('CUDA available:', torch.cuda.is_available())"
python -m pytest -v
python scripts\verify_dataset.py
```

CUDA availability should be `False` for this CPU run; this is expected.

## 3. Run Phase 3

```powershell
python scripts\run_phase3_experiments.py
```

First run downloads the pinned model revision. The script encodes train and validation examples for each of the three input modes, trains one Logistic Regression per mode, and evaluates only on validation.

Expected partition counts:
- Training: 639 eligible records; 72 `safety_handling` records excluded.
- Validation: 138 eligible records; 15 `safety_handling` records excluded.
- Locked test: 153 records remain sealed; 0 evaluated or materialized for modelling.

## 4. Expected outputs

- `models/phase3_minilm_query_only_v0.1.joblib`
- `models/phase3_minilm_full_history_v0.1.joblib`
- `models/phase3_minilm_user_history_v0.1.joblib`
- `reports/baselines/phase3_context_semantic_v0.1.json`
- `reports/baselines/phase3_context_semantic_v0.1.md`
- `reports/baselines/phase3_validation_predictions_v0.1.csv`
- `reports/baselines/phase3_assistant_history_review_v0.1.csv`

## 5. Final verification

```powershell
python -m pytest -v
python scripts\verify_dataset.py
git status --short
```

Do not commit generated model/report artifacts until the run output and report have been inspected. Send the complete experiment summary and test output for review first.

## Notes

- `configs/phase3_embedding.yaml` records the experiment settings.
- The model revision is pinned to a 40-character Hugging Face commit SHA; it does not follow a moving `main` branch.
- Context is formatted with the latest query first, then up to eight prior messages in chronological order. The tokenizer-aware formatter prioritizes the latest query and retains the newest complete history messages that fit within 256 tokens.
- Full-history mode includes user and assistant messages. User-history mode includes only prior user messages. System messages are excluded.
- The dataset does not identify classifier-generated assistant messages separately. The full-vs-user-only comparison is a diagnostic, not proof that leakage is present or absent.
