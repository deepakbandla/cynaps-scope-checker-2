# Project status

Implementation through d955f9d on audit/prototype-readiness, based on e6b1a29. See the [handoff](HANDOFF.md) for checks and the [evaluation](../reports/prototype_evaluation_v1.md) for latency and the observed topic-switch failure.

The next evidence milestone is a reviewed label release and reviewed group map. No company policy, human adjudications, approved safety integration, challenge set or authorized production traffic are available. See the [baseline audit](../reports/repository_audit_v1.md) for the inspected commit and validation limits.

| Phase | Evidence | Exit status |
|---|---|---|
| 0 | Frozen hashes, structural checks and Python package | Verified locally |
| 1 | Audit, sidecar, two blinded rounds prepared | Blocked on people and policy |
| 2 | Provisional split, dummy and lexical baselines | Exploratory under [deviation](phase1_review_deviation.md) |
| 3 | Frozen MiniLM context comparison | Same provisional cohort |
| 4 | Three-action inference, identity policy, disabled gate | Calibration and operating point deferred |
| 5 | Local API, live loopback smoke and CPU benchmark complete | No approved routing or performance target |
| 6 | Locked test and independent evaluation | Closed pending freeze |

The Constitution and revised plan in [reference](reference/) govern. Existing handoffs describe their respective commits. Phases 2–4 did not satisfy Phase 1 retroactively. Any local interface work tests mechanics only and cannot select a release model. All product-specific differences, risk budgets, upstream turn ordering guarantees and fallback destinations are UNKNOWN.
