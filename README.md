# Cynaps Scope Checker

A local CPU prototype for healthcare-scope classification. **Synthetic inputs only.** The three-class model predicts scope. The API always requests fallback because no approved safety handler is connected. No fallback provider is invoked.

The [status](docs/PROJECT_STATUS.md) and [audit](reports/repository_audit_v1.md) explain why the 1,017 pending synthetic examples support exploratory comparisons only. Phase 1 human review and semantic grouping remain open. The locked test remains sealed.

## Set up on Windows

From the repository root, use a Python 3.11.x executable. Replace the first command with the absolute path to Python 3.11 if the launcher is unavailable.

```powershell
py -3.11 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py --version
& $py -m pip install --upgrade pip
& $py -m pip install torch==2.16.0+cpu --index-url https://download.pytorch.org/whl/cpu
& $py -m pip install -r requirements-win311.txt -e ".[dev]"
& $py -m pip check
& $py scripts/verify_dataset.py
& $py scripts/review_status.py
& $py -m pytest -v
```

## Local demo

Use a trusted Hugging Face cache. The first command fetches the pinned encoder if missing. Skip it when the [model](docs/model_card_v0.2.md) is cached. Run from this checkout so configs and artifacts are available.

```powershell
& $py -c "from scope_checker.models.embedding import load_frozen_minilm; load_frozen_minilm()"
$env:HF_HUB_OFFLINE = "1"
& $py -m uvicorn scope_checker.api:app --host 127.0.0.1 --port 8000 --no-access-log
```

From a second PowerShell terminal run

```powershell
$base = "http://127.0.0.1:8000"
Invoke-RestMethod "$base/ready"
$body = @{query="And pharmacies?"; profile="default"; conversation_history=@(
  @{role="user"; content="What is a clinic?"}
)} | ConvertTo-Json -Depth 4
Invoke-RestMethod -Method Post -Uri "$base/v1/classify" -ContentType "application/json" -Body $body
```

Inspect `predicted_action`, `scope_decision` and `routing_action` separately. Expect `routing_action="fallback"`, `accepted=false`, `requires_fallback=true` and `safety_status="unavailable"` even for a high scope score. Never route on a raw prediction. See [API contracts](docs/architecture.md) and the generated schema at `/openapi.json`. Stop with Ctrl+C.

## Evidence and next steps

Try the [new MiniLM and BGE classifiers](reports/context_v1/README.md) in the offline demo. These experimental heads run separately from the HTTP service.

- [Review and adjudication](docs/data_review_and_adjudication.md) and [evaluation protocol](docs/evaluation_protocol.md)
- [Reproduction, performance and handoff](docs/HANDOFF.md)
- [Phase 2](reports/baselines/phase2_baseline_v0.2.md), [context](reports/baselines/phase3_context_semantic_v0.2.md), [uncertainty](reports/baselines/phase4_uncertainty_v0.1.json) and [selective risk](reports/baselines/phase4_selective_risk_v0.1.md)
- [Governing documents](docs/reference/) and [decision records](docs/architecture.md#decision-records)

Keep data/raw immutable and private review returns outside Git. Do not run legacy training scripts in the evidence checkout. They reuse historical filenames.
