# Prototype handoff

Branch audit/prototype-readiness from e6b1a29fc39268b2c5ad895ca9428c77fa6ac059. To identify the current documentation tip run git rev-parse HEAD. No merge authorized.

| Commit | Change |
|---|---|
| be841c2 | Repository audit and phase status |
| f4ba977 | Reviewer roster, assignment and adjudication validation |
| 904b9d9 | Data and group checks |
| f1c382f | Experiment row isolation |
| dbd97d7 | Digest, fallback and input checks |
| 15c7df4 | Local v1 API and benchmark |
| 436b5df | CI, dependency pins and validation cross-checks |
| eda99ff | Model card, protocol and evaluation |
| d955f9d | Relative split paths and byte reproduction |

## Verification

Use the [setup and demo](../README.md) with Python 3.11.9. Local system python resolved to 3.10.11, so the isolated environment was created with the existing 3.11.9 interpreter. CPU torch was installed first, then the editable project and dev dependencies. Reinstalled against requirements-win311.txt. pip check found no conflicts. The initial exploratory install also contained unused httpx, httpcore and certifi. The pinned test client uses httpx2.

On a fresh local checkout at d955f9d with that 3.11 environment, PYTHONPATH=src and HF_HUB_OFFLINE=1, scripts/verify_dataset.py passed and python -m pytest -v passed **172 tests in 29.57 s**. The original baseline had 90 tests. CI execution on GitHub is separate. No raw, historical model, split or baseline report changes.

## Isolated reproduction

Training commands reuse fixed paths. From an activated editable installation, run in a new disposable clone. This sequence keeps historical files in the original checkout intact. The two Phase 4 scripts use the stored classifier bytes before the Phase 3 refit. The source and split digests in [the model card](model_card_v0.2.md) identify this release.

```powershell
$py = (Resolve-Path .venv/Scripts/python.exe).Path
$run = Join-Path $env:TEMP ("scope-" + [guid]::NewGuid())
git clone --no-hardlinks --single-branch --branch audit/prototype-readiness . $run
Push-Location $run
$env:HF_HUB_OFFLINE = "1"
$env:PYTHONUTF8 = "1"
$env:PYTHONPATH = "src"
try {
  foreach ($task in "verify_dataset","review_status","run_baselines","run_phase4_uncertainty_analysis","run_phase4_selective_risk_analysis","run_phase3_experiments_v0_2") {
    & $py "scripts/$task.py"
    if ($LASTEXITCODE) { throw $task }
  }
  git diff --stat -- reports models
  & $py -m pytest tests/test_validation_evidence.py -q
} finally { Pop-Location }
```

Coordinator-only regeneration in a fresh scratch directory

```powershell
& $py scripts/audit_dataset.py --output-dir scratch/audit
& $py scripts/prepare_review.py --output-dir scratch/review --report-dir scratch/reports
& $py scripts/prepare_splits.py --output scratch/splits --report scratch/reports/split.json
& $py scripts/benchmark_api.py
```

The [evaluation report](../reports/prototype_evaluation_v1.md) records reproduced metrics, CPU timing and a live stale-history failure. The [review procedure](data_review_and_adjudication.md) identifies coordinator actions. Assign real reviewers, adjudicate disagreements, review semantic links and obtain scope and safety policy before promotion. Preserve the sealed test. The [protocol](evaluation_protocol.md) covers new splits, the independent challenge and future shadow comparison.
