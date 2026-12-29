# Cynaps Scope Checker

A lightweight, auditable prototype for context-aware healthcare-scope routing.

## Current phase

**Phase 0 — reproducible project foundation.** No model training, inference API, production integration, or policy enforcement is included in this phase.

## Important status

- The bundled 1,017-record JSONL is a frozen **synthetic candidate corpus**.
- Every record is marked `review_status: pending`.
- Its labels are provisional annotations, not approved Cynaps policy or ground truth.
- Structural validation does not establish semantic correctness, policy alignment, or safety.
- Raw JSONL and manifest files must remain byte-for-byte unchanged. Reviews, adjudications, group mappings, and splits belong in separate files when those phases are authorized.

## Environment

Use Python **3.11.x**. Do not rely on the system `python` command; on Windows use the Python launcher explicitly:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python --version
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

If PowerShell blocks activation, use this for the current terminal only:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## Verify the frozen dataset

```powershell
python scripts\verify_dataset.py
python -m pytest
```

Expected dataset snapshot:

- Records: `1017`
- Schema version: `1.2.0`
- Bytes: `1126353`
- SHA-256: `15519b39a1226f6013b3a6f15f605ea3af02df9189022bc734699decec213093`

## Project boundaries

The only permitted model-facing fields are `input.query` and `input.conversation_history`. Dataset identifiers, labels, scenario groups, rationales, tags, and provenance metadata are audit-only and must never become model features.

`allow` means scope-eligible under a provisional profile; it does **not** mean safe to answer. `fallback` means the configured fallback route, not automatically human review. `safety_handling` is a boundary to a separately approved safety mechanism; this prototype does not define that mechanism.

## Repository layout

```text
configs/                 Provisional taxonomy configuration
data/raw/                Frozen source dataset and manifest
 docs/                    Scope, label, dataset, and architecture docs
reports/data_audit/      Generated verification reports (not raw data)
scripts/                 Reproducible project scripts
src/scope_checker/       Project source package
tests/                   Foundational tests
```

See `docs/reference/` for the governing Constitution, Revised Project Plan, Master Prompt, and dataset audit summary used to establish this foundation.
