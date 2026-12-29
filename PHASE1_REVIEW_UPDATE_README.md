# Cynaps Phase 1 — Human Review Plan Update

Overlay the new files into the existing repository root. This update adds the review-plan generator and tests; it does not replace existing audit files or frozen raw data.

## Files added

- `src/scope_checker/data/review.py`
- `scripts/prepare_review.py`
- `tests/test_review_plan.py`
- `docs/phase1_human_review_protocol.md`

## Run

```powershell
python -m pytest -v
python scripts\prepare_review.py
```

The script verifies the exact frozen dataset SHA-256 and record count before producing any artifacts. It does not modify the JSONL or manifest.

## Output

- `data/review/phase1_review_sidecar_v0.1.json`
- `data/review/phase1_review_assignments_v0.1.csv`
- `data/review/packets/phase1_blind_review_round1_v0.1.csv`
- `data/review/packets/phase1_blind_review_round2_v0.1.csv`
- `reports/data_audit/phase1_review_plan_v0.1.md`

The assignment register is coordinator-only. Distribute only the blinded packet(s) to reviewers. Reviewer IDs are deliberately blank; assign real, distinct reviewers before review. No review is marked complete by this script.
