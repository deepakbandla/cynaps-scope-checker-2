# Phase 3.1 update — corrected evaluation metrics

Copy the files in this archive into the repository root, preserving paths.

This update:
- Adds slice-safe evaluation metrics.
- Corrects one-class/absent-class slice reporting and removes the corresponding sklearn warnings.
- Adds allow↔fallback boundary-error counts.
- Keeps Phase 3 v0.1 outputs untouched by writing v0.2 reports, predictions and models.
- Documents why predictions may differ for history-free records despite identical formatted query text.

Run:

```powershell
python -m pytest -v
python scripts\run_phase3_experiments_v0_2.py
python scripts\verify_dataset.py
```

Expected run scope: 639 training records, 138 validation records, locked test sealed and unused, safety_handling excluded. The full MiniLM experiments are rerun deterministically; this does not change the model architecture or input contract.

Do not stage raw data, manifest changes, or unrelated local files.
