# Initial Architecture Notes

## Intended logical flow (future MVP)

```text
Consumer system
    -> versioned scope interface
    -> input validation
    -> context formatting/windowing
    -> classifier (routing + auxiliary dimensions)
    -> confidence / abstention gate
    -> configured policy-profile adapter
    -> allow | out_of_scope | fallback | safety_handling
```

These are logical responsibilities, not a requirement for one class or service per step.

## Phase 0 implementation

Only the dataset boundary exists: frozen JSONL -> structural validator -> integrity verification -> tests. No model or inference components are implemented.

## Design constraints

- Model-independent external contract.
- Explicit input allowlist: latest query and conversation history only.
- Raw candidate data is immutable.
- Uncertainty and fallback remain first-class in later phases.
- Scope eligibility is distinct from safety approval.
- Safety handling must defer to a separately approved Cynaps mechanism.
- Keep the architecture minimal; add components only when the plan and measured evidence justify them.

## Unknowns / deferred decisions

Official scope policy per consuming system, official safety policy and routing contract, existing checker behaviour, authorized real traffic, latency/throughput targets, deployment constraints, and integration contracts are not available in Phase 0. No assumptions are made about them.
