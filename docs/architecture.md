# Local architecture

```text
POST /v1/classify → bounded JSON → strict Pydantic input
  → ScopeCheckerPipeline → format recent user history → frozen MiniLM (CPU)
  → logistic prediction → disabled score gate → provisional identity profile
  → diagnostic scope result → unavailable safety handler → fallback requested
```

The API imports the pipeline. The pipeline knows nothing about HTTP. Its internal decision is scope-only. No answer generation, safety detection, policy approval, network dispatch, request persistence, batch interface or auxiliary classifiers are implemented.

## Contract v1

Use application/json, UTF-8, up to 32,768 bytes including chunked transfers. Required query and each message content must be nonblank and at most 2,048 characters after trimming. At most eight prior user or assistant messages, oldest first. Omit history for independent queries. The only profile is default, provisional-0.1. Unknown fields, roles and profiles fail validation. No future turns. The caller must enforce chronology, which cannot be verified from roles alone.

The marked latest query including special tokens must fit 256 tokens. Runtime rejects overflow to preserve late corrections. Historical training uses deterministic query truncation. User-history mode filters assistant messages, keeps a contiguous suffix of complete prior user messages within budget and restores chronological order. Text and role markers remain untrusted model input. No IDs, labels or metadata enter features.

| Route | Meaning |
|---|---|
| GET /health | Process alive after startup |
| GET /ready | Warmup succeeded or HTTP 503 |
| GET /model/info | Artifact digest, encoder revision, context, gate and policy metadata or 503 |
| GET /metrics | In-memory successful, unavailable and failed inference counters per process |
| GET /openapi.json | Generated request and result schema |
| POST /v1/classify | Diagnostic prediction and explicit fallback request |

A fresh random trace ID identifies each successful response. Model fallback has MODEL_PREDICTED_FALLBACK. Threshold abstention would set gate_abstained and ABSTAINED_TO_FALLBACK. SAFETY_HANDLER_UNAVAILABLE always governs the external action. Errors include requires_fallback and a short error code. Invalid encoding returns 400, oversized body 413, media type 415, malformed JSON/schema or token overflow 422 and missing model/inference failure 503. No successful route on errors. Treat any transport failure as unavailable.

Startup checks hard-coded classifier hashes before joblib deserialization, validates the model and YAML settings, loads once and performs a synthetic warmup. Correct the trusted files or cache and restart after a 503. One lock serializes inference and counter access. Bind only to loopback with access logs off. No authentication, TLS, upstream rate limiting or production monitoring. Do not send private data or include content in URLs.

## Decision records

**ADR 001 — exploratory split retained.** Keep v0.1 groups intact for reproduction under the [Phase 1 deviation](phase1_review_deviation.md). Pin input and split bytes and decode requested records only. Audit and reviewer tools separately validate the entire corpus. A reviewed replacement needs a new release and evaluation freeze.

**ADR 002 — demonstration artifact.** Use the existing user-history v0.2 classifier because it exercises contextual inference and led exploratory macro F1. Fallback errors, validation reuse and batch concentration preclude final selection. Keep the lexical comparator. No new model, quantization or retrieval is justified.

**ADR 003 — scores and policy.** Raw predict_proba maxima are uncalibrated. With 33 examined eligible groups, defer calibration and keep configs/thresholds.yaml disabled. Only the default profile exists. Policy mappings cannot reverse fallback. Phase 4.6 supersedes the earlier coverage calculation.

**ADR 004 — local service boundary.** Exercise the stable Phase 4 contract without depending on reviewed accuracy. Since the classifier has no safety head, every request could require safety routing. Return the diagnostic scope result separately and request fallback on every successful call. No client safety override. An approved safety contract, failure semantics and independently evaluated operating objective are prerequisites for changing this behavior.
