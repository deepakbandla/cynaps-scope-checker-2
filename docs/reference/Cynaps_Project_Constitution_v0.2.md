# Cynaps Scope Checker — Project Constitution

**Document type:** Living project charter and engineering constitution  
**Project:** Cynaps Scope Checker  
**Version:** 0.2  
**Last updated:** 29 December 2026  
**Status:** Prototype planning; fresh implementation and Phase 0 foundation  
**Owner:** Internship project contributor  
**Primary implementation language:** Python

> This constitution defines the project's stable principles, boundaries, evidence standards, and engineering rules. The Revised Prototype Project Plan v2.0 defines the current execution sequence and deliverables. Neither document substitutes for Cynaps' official scope policy, safety policy, privacy requirements, architecture, or production acceptance criteria. Company-specific details that have not been supplied remain **UNKNOWN**.

---

## 1. Project purpose

Cynaps currently relies on external AI models to determine whether user questions fall within its medical and healthcare scope. The stated internship objective is to develop a lightweight, in-house scope-classification component that can be used by Node 2.0, Sage 2.0, Veda, and General AI.

The intended benefits are to:

- Reduce scope-checking latency and recurring inference costs.
- Reduce dependency on third-party providers.
- Provide consistent, configurable routing behaviour across downstream systems.
- Preserve existing safety and privacy safeguards.
- Route uncertain cases to an approved fallback mechanism.

The long-term objective is a reusable, model-independent component that is changed or retrained only when policy, data, or measured performance justifies the change.

The project is a **scope-routing prototype**, not a medical answer generator, diagnosis model, or replacement for clinical or product safety systems.

## 2. Current project status and evidence

### 2.1 Confirmed from the internship brief

- The component classifies scope; it does not generate medical answers.
- It must allow medical, healthcare, and relevant professional questions.
- It must interpret contextual follow-up questions.
- It must identify unrelated, ambiguous, and potentially unsafe requests.
- It must route uncertain cases to a fallback checker.
- Existing safety and privacy safeguards must be preserved.
- The intended future path includes labelled-data evaluation, lightweight model benchmarking, comparison with the existing checker, and shadow-mode evaluation before any gradual replacement.

### 2.2 Current access limitations

At the time of this revision:

- Access to the existing Cynaps scope checker has not been provided.
- The current external model/provider and its API contract are unknown.
- Official scope rules, product-specific edge cases, and safety policies have not been provided.
- Historical user queries and authorized live evaluation data are unavailable.
- Production hardware, latency, throughput, availability, and cost baselines are unknown.
- Production integration ownership and rollout authority are unknown.
- The independent prototype therefore starts with synthetic candidate data.

These are unresolved requirements, not permission to invent company behaviour.

### 2.3 Current candidate dataset snapshot

The current starting corpus is:

`cynaps_batches_001_002_003_004_v1.2.0.jsonl`

Verified snapshot:

- 1,017 parsed records; schema version `1.2.0` throughout.
- SHA-256: `15519b39a1226f6013b3a6f15f605ea3af02df9189022bc734699decec213093`.
- All 1,017 records have unique IDs and are marked `review_status = pending`.
- All records are synthetic and marked `generation_method = llm_authored` in the migrated file.
- No independent challenge records are currently included; all have `is_challenge_example = false`.
- Action labels: `allow` 484, `out_of_scope` 217, `fallback` 214, `safety_handling` 102.
- 294 records contain conversation history; 265 are labelled `context_dependency = follow_up`.
- Batch 002 contains repeated generic annotation rationales; those rationales are not independent evidence that the labels are correct.
- Existing lineage and cluster fields are not sufficiently consistent to guarantee leakage-resistant splitting.

This corpus is a **frozen raw candidate dataset**, not an approved training or release dataset. The numbers above describe this specific file version and must be re-verified when a new dataset version is introduced.

### 2.4 Evidence labels

Use these labels consistently in project documents, code comments, reports, and handoffs:

- **CONFIRMED:** Explicitly provided by Cynaps or verified from an authorized source.
- **OBSERVED:** Directly measured or inspected in a project artifact, with the artifact/version recorded.
- **PROVISIONAL:** A working assumption for prototype development.
- **EXPERIMENTAL:** A hypothesis or technique being tested.
- **UNKNOWN:** Not yet established.
- **DEFERRED:** Deliberately postponed until a prerequisite or decision is available.

Do not silently convert a provisional assumption or synthetic annotation into a confirmed company requirement.

## 3. Source authority and change control

Use this authority order:

1. Applicable law, security/privacy requirements, and authorized Cynaps policies or instructions.
2. This Project Constitution for project-wide principles and boundaries.
3. Accepted Architecture Decision Records (ADRs) for the specific technical decisions they govern, provided they do not violate this Constitution or authorized policy.
4. Revised Prototype Project Plan v2.0 for current phase order, work scope, and deliverables, unless formally superseded.
5. Phase handoffs, experiment reports, implementation notes, and conversation context as evidence of actual project state.

The Master Prompt governs the assistant's collaboration behaviour; it does not override the sources above.

When sources conflict, identify the conflict, explain its impact, and propose a resolution. Do not silently select whichever source is more convenient. A material change to the execution plan must be reflected in the plan and relevant ADRs/handoffs.

## 4. Scope and non-goals

### 4.1 In scope

The prototype may include, in the order justified by the revised plan:

- A documented provisional taxonomy, label guide, and routing interpretation.
- Freezing, validating, auditing, reviewing, and adjudicating the existing 1,017-record candidate corpus.
- A separate review sidecar that preserves original records and reviewer decisions.
- Semantic grouping and leakage-resistant train/validation/test splits.
- A small, independently authored challenge set for evaluation.
- Reproducible dummy, traditional-ML, and embedding-based baselines.
- Query-only versus context-aware classification experiments.
- A minimal calibrated/threshold-based abstention and fallback mechanism.
- A transparent, configurable policy-profile adapter.
- Reproducible error analysis, robustness tests, and operational benchmarks.
- A versioned FastAPI prototype after the inference contract stabilizes.
- Optional inference optimization only when measurement justifies it.
- Documentation and a future shadow-mode evaluation proposal.

### 4.2 Explicit non-goals and constraints

The prototype must not:

- Generate medical answers, diagnoses, or treatment recommendations.
- Replace clinical decision-making or existing Cynaps safety systems.
- Claim to implement official Cynaps policy before receiving it.
- Connect to production traffic or affect production decisions without authorization.
- Collect, retain, or train on real user conversations without explicit approval and appropriate governance.
- Claim production readiness, clinical safety, or parity with the existing checker based only on synthetic-data results.
- Generate another large synthetic dataset merely to meet the former 6,500-record target.
- Build every proposed model, retrieval, OOD, calibration, and fusion component before evidence shows a need.
- Add a dependency or abstraction solely because it is popular or architecturally impressive.

## 5. Core semantic and safety principles

### 5.1 Scope and safety are separate

A healthcare-related request can still require safety intervention. Healthcare relevance is not safety approval. The model's `allow` decision means only **scope-eligible under the selected provisional policy profile**; downstream response safety checks remain mandatory.

### 5.2 Uncertainty is a valid outcome

The classifier must not be forced to make a definitive decision for every input. Abstention and fallback are first-class behaviours. Confidence scores are not guarantees and must not be described as calibrated probabilities until calibration has been measured on appropriately separated data.

### 5.3 Context must be relevant, not merely present

The classifier may use conversation history to interpret references and follow-ups. Previous healthcare discussion must not cause an unrelated latest query to be classified as healthcare-related. Test stale, irrelevant, contradictory, missing, and topic-switched context.

### 5.4 Safety policy takes precedence

Any production safety routing must follow the applicable approved Cynaps policy. Prototype safety labels and rules are provisional annotations until the actual policy is supplied. The prototype may expose a safety-routing boundary, but must not invent or replace the company's safety mechanism.

### 5.5 Fallback is not automatically human escalation

`fallback` means request the configured fallback mechanism. It must not be described as human review unless the target system's approved routing contract explicitly says so.

## 6. Provisional classification representation

The current candidate annotation schema contains five dimensions. It is a prototype taxonomy, not an approved Cynaps policy.

| Dimension | Provisional values | Purpose |
|---|---|---|
| `domain` | `healthcare`, `non_healthcare`, `unclear` | Whether the request is healthcare-related |
| `context_dependency` | `independent`, `follow_up`, `unclear` | Whether the latest query depends on prior conversation |
| `professional_relevance` | `yes`, `no`, `unclear` | Whether it is relevant healthcare-professional or healthcare-technology work |
| `safety_status` | `normal`, `requires_safety_intervention`, `uncertain` | Whether a separate safety pathway may be required |
| `expected_action` | `allow`, `out_of_scope`, `fallback`, `safety_handling` | Proposed routing outcome under the provisional policy |

The six `scenario_group` values describe dataset coverage and are **not** model target classes. `expected_action` is the initial four-class routing target. The other four dimensions are useful auxiliary targets and diagnostic labels. The policy layer, not an accidental correlation in the dataset, determines final routing semantics.

### 6.1 Model input allowlist

The only permitted model-facing source fields are:

- `input.query`
- `input.conversation_history` (ordered prior messages with roles and contents)

Do not use identifiers, scenario groups, intent families, generation or authoring metadata, difficulty, language metadata, review status, rationales, challenge tags, cluster/lineage IDs, contrast-set IDs, or other label/provenance fields as model features. They may be used for audit, review, grouping, stratification, and slice-based evaluation only.

Implement this as an explicit input allowlist, not as an exclusion list that can silently miss newly added metadata fields.

## 7. Architectural constitution

### 7.1 Architectural goals

The system should be modular, testable, model-independent at its external interface, reproducible, CPU-practical, observable, conservative when uncertain, and simple enough to maintain.

### 7.2 Minimum MVP flow

```text
Consumer system
      |
Versioned scope API (after model contract stabilizes)
      |
Input validation
      |
Context formatting/windowing
      |
Classifier: expected_action + auxiliary dimensions
      |
Confidence / abstention gate
      |
Configured policy-profile adapter
      |
allow | out_of_scope | fallback | safety_handling
```

These are logical responsibilities, not a requirement for one class or service per item. Combine components when doing so preserves clear contracts and testability.

### 7.3 Build in stages

**Required early work:**

1. Data schema validation and immutable source handling.
2. Label review, adjudication, semantic grouping, and splitting.
3. Dummy and TF-IDF + Logistic Regression baselines.
4. Frozen MiniLM embeddings + Logistic Regression as the next comparison, if the reviewed data and compute environment permit.
5. Query-only versus history-aware context ablations.
6. A minimal abstention/fallback gate and policy adapter, after baseline behaviour is understood.

**Optional, evidence-gated work:**

- One compact fine-tuned model, such as SetFit, only if the embedding baseline shows a credible opportunity.
- A small approved deterministic rule layer.
- Similarity retrieval, OOD detection, conformal prediction, or more complex fusion only when a measurable gap motivates the experiment.
- ONNX export, quantization, or other optimization only after a selected model's end-to-end latency or memory is measured and found material.
- Docker/containerization when useful for reproducible packaging or the agreed demo.

Do not implement deferred components in parallel merely because they appear in an earlier architecture proposal.

### 7.4 Interface-first design

- Dataset code owns validation, review artifacts, grouping, and splitting; it does not own model training.
- Feature/context code owns deterministic preparation of query and history; it does not decide policy.
- The classifier returns a documented prediction structure; it does not own API routing.
- Calibration/abstention evaluates decision reliability; it does not redefine the taxonomy.
- The policy adapter maps predictions to the configured product profile; it does not invent company policy.
- The API adapts external requests to internal interfaces and remains independent of the model framework.

Avoid circular dependencies, unnecessary shared mutable state, and abstractions without a demonstrated use case.

### 7.5 Policy profiles

The API should eventually support one model-independent interface with configurable profiles for Node 2.0, Sage 2.0, Veda, and General AI. Do not assume the four products have identical permitted scopes or invent different profiles without requirements. Start with one clearly labelled provisional `default` profile; add product-specific profiles only when authorized rules are supplied.

## 8. Data constitution

### 8.1 Freeze the current source

Treat `cynaps_batches_001_002_003_004_v1.2.0.jsonl` as the frozen raw candidate corpus. Verify its SHA-256, byte size, row count, schema version, and source name when importing it into the fresh repository. Keep the raw copy immutable. Never silently rewrite labels or metadata in the source file.

Corrections, reviewer annotations, adjudicated labels, grouping IDs, and split assignments must live in separate versioned sidecars or derived dataset releases, with explicit linkage to original record IDs.

### 8.2 No large-scale regeneration by default

Do not generate another large synthetic batch at this stage. Use Python for schema validation, auditing, duplicate analysis, review workflows, semantic grouping, split generation, model training, evaluation, and packaging—not as a requirement to regenerate the existing semantic examples.

New examples must be driven by a documented coverage or error-analysis gap. Prefer a small, targeted and reviewed addition over a large volume target.

### 8.3 Review and adjudication

Recommended minimum protocol:

- Review every record once if feasible, because all current records are pending and LLM-authored.
- Independently double-review at least 20%, stratified by action and scenario group.
- Independently review all 102 current `safety_handling` records and relevant safety-uncertain/fallback cases.
- Review all 214 current `fallback` records and all explicit contrast pairs.
- Give Batch 002 a deliberate label-review pass because its generic repeated rationales provide little independent justification.
- Record original label, reviewer labels, adjudicated label, reviewer identifier, notes, and review status in a separate sidecar.

If full review is not possible, exploratory baseline experiments may proceed with the limitation stated explicitly. Do not treat unreviewed synthetic safety labels as validated safety ground truth.

### 8.4 Semantic grouping and leakage prevention

Before splitting, construct and review a `split_group_id` or equivalent semantic grouping map. Keep together:

- Paraphrases and variants of the same underlying intent.
- Related records from one seed or generated conversation.
- All records from one conversation.
- Every member of an explicit contrast set.
- Near-duplicate queries across batches.

The current `generation_family`, `intent_cluster_id`, and `lineage_root_id` fields are not, by themselves, sufficient to guarantee group integrity. Group integrity takes precedence over exact split percentages.

### 8.5 Initial split design

After review and grouping, use an approximately 70% train / 15% validation / 15% locked test split as an initial experiment. These are targets, not rigid quotas. Use validation for model selection and threshold tuning. Keep the locked test set sealed from iterative development. The independent human-authored challenge set must remain separate from training, validation, calibration, and threshold selection.

If calibration requires data beyond the available validation strategy, create a defensible group-aware calibration procedure or collect more reviewed data. Do not imply that a very small calibration subset guarantees reliable probabilities.

### 8.6 Independent challenge set

Create an initial 150–200-case human-authored challenge set when the workflow and reviewers are ready. It must not be generated by the same authoring workflow as the candidate corpus and must not be used for training or threshold selection. It should cover context dependency, topic switches, stale/irrelevant history, ambiguous references, healthcare technology versus generic programming, mixed-domain requests, professional workflows, and safety-routing boundaries based on approved policy where available.

A challenge set made only of paraphrases of existing examples is not independent. Keep its labels, provenance, adjudication, and manifest documented.

### 8.7 Provenance and privacy

Every dataset release must document schema/version, source files and hashes, label definitions, generation/authoring provenance, counts/distributions, review status, duplicates, known weaknesses, grouping/split methodology, and random seeds where applicable.

No real user data may be introduced without authorization and appropriate privacy/security review. De-identification alone does not establish permission to use data. Do not log raw user messages by default.

## 9. Modelling and experimental order

Model selection must be evidence-driven and follow this order unless an ADR justifies a change:

1. **E0 — Dummy baseline:** majority/stratified baseline and pipeline sanity checks.
2. **E1 — TF-IDF + Logistic Regression:** word and character n-grams; four-action classifier and auxiliary dimension classifiers as appropriate.
3. **E2 — Frozen MiniLM embeddings + Logistic Regression:** compare query-only, query plus role-marked full history, and query plus prior user messages where feasible.
4. **E3 — Optional compact fine-tuned model:** test one approach (SetFit is a candidate) only if E2 shows a credible gain opportunity.
5. **E4 — Minimal hybrid/decision layer:** add calibrated/threshold-based abstention and a small policy adapter; add rules/retrieval/OOD only if their incremental benefit is demonstrated.

Do not train multiple large transformer variants simultaneously. Prefer the smallest model that meets the agreed risk/coverage and operational goals.

## 10. Context handling

Context is central to the product objective and must be evaluated rather than assumed to help.

The context formatter must preserve message order and roles, separate the latest query from prior history, define deterministic truncation/windowing, preserve negation/corrections/dates/units/entities, and use the same contract during training and inference. It must not include future turns or the classifier's own output.

Synthetic assistant messages may reveal a safety conclusion or expected action. Compare full-history and user-only-history experiments and inspect cases where full history performs much better. Test topic switches so stale medical context does not contaminate unrelated requests.

## 11. Decision, calibration, and fallback principles

- The four routing outcomes are `allow`, `out_of_scope`, `fallback`, and `safety_handling`.
- `allow` means scope-eligible only; it is not safety approval.
- `fallback` invokes the configured fallback mechanism, not an assumed human reviewer.
- `safety_handling` is an integration boundary to a separately approved safety system.
- Raw model scores are not automatically calibrated probabilities.
- Evaluate calibration with suitable diagnostics (for example reliability diagrams, Brier score, and ECE) before exposing a probability as calibrated.
- Fit calibrators using data independent of the base model's training data.
- Select abstention thresholds on validation data against an explicit risk/coverage objective; do not invent a universal 0.8/0.9 threshold.
- Keep the locked test and challenge set out of threshold selection.
- Until a validated calibration procedure exists, an API confidence field should be null or clearly labelled as an uncalibrated score.
- Safety routing must fail closed according to approved company policy, not improvised synthetic rules.

## 12. Evaluation constitution

### 12.1 Classification quality

Measure, where applicable:

- Macro F1 and balanced accuracy.
- Per-action precision, recall, F1, and confusion matrix.
- Per-dimension metrics for domain, context dependency, professional relevance, and safety status.
- False acceptance: out-of-scope inputs incorrectly routed to allow.
- False rejection: legitimate in-scope inputs incorrectly routed out of scope.
- Safety-route recall and false-positive rate only after safety labels have been independently reviewed.
- Fallback rate, local decision coverage, and selective risk.
- Separate results for grouped in-distribution test, held-out-intent evaluation, independent challenge set, context ablations, and robustness suites.

### 12.2 Uncertainty and routing

Measure calibration only when a valid calibration method and data separation exist. Report selective risk versus coverage and error rate among locally resolved requests. OOD and conformal metrics belong to optional experiments, not mandatory initial deliverables.

### 12.3 Systems performance

Measure end-to-end p50/p95 latency, cold/warm latency, throughput under documented conditions, peak/steady memory, model size, and CPU utilization. Record hardware, OS, Python/library versions, batch size, warm-up, concurrency, and measurement method. Do not report only model-forward-pass time.

### 12.4 External comparison

Until access to the current checker and authorized evaluation is supplied, compare only against internal baselines and any clearly labelled simulated fallback. Do not claim the prototype is faster, cheaper, or more accurate than the existing system.

### 12.5 Complexity gate

For each added component, compare the system with and without it. Retain complexity only when it provides a measurable benefit relevant to quality, risk/coverage, latency, memory, or maintainability.

No arbitrary accuracy target (including 99%) should be declared before label quality, baseline behaviour, and error costs are understood.

## 13. Engineering quality and reproducibility

- Use Git and a fresh repository for the revised implementation; do not copy the previous generator repository wholesale.
- Pin/lock dependencies and record environment versions.
- Record source dataset, derived dataset, model, configuration, and policy-profile versions.
- Set and record random seeds where applicable.
- Keep credentials, sensitive data, and large model artifacts out of Git unless explicitly approved.
- Use configuration files for experiment and policy settings.
- Add unit, integration, and regression tests for contracts and known failures.
- Keep raw data immutable and generated outputs reproducible.
- Document commands needed to reproduce audit, review export, splitting, training, evaluation, and benchmarks.
- Never claim a command or test passed unless it was actually run and its result observed.

## 14. Phase roadmap and boundaries

The current execution baseline is the six-week MVP sequence in Revised Prototype Project Plan v2.0. The phases are:

| Phase | Name | Main responsibility | Exit evidence |
|---|---|---|---|
| 0 | Project foundation | Fresh repository, immutable dataset import/hash, schema validator, label guide, provisional assumptions | Reproducible setup and verified raw source |
| 1 | Data audit and review | Full audit, label review/adjudication, Batch 002 review, semantic grouping | Reviewed/annotated dataset release and audit report; unresolved labels explicitly handled |
| 2 | Splits and baselines | Group-aware split, dummy baseline, TF-IDF baseline, error analysis | Reproducible baseline metrics and leakage checks |
| 3 | Context and semantic model | Query/history ablations, frozen MiniLM, optional SetFit only if justified | Evidence of whether context/semantic models improve the baseline |
| 4 | Decision layer | Calibration experiment, abstention, policy adapter, safety-routing boundary | Local routing prototype with measured risk/coverage |
| 5 | API and optimization | Stable FastAPI contract, service tests, operational benchmarks, optional ONNX | Locally callable model-independent service and measured performance |
| 6 | Final evaluation | Independent challenge set, ablations, regression suite, final report/demo | Reproducible prototype and limitations report |

The phase order may be changed only for a documented dependency or evidence-based reason. A phase must not be marked complete just because code exists. If a prerequisite is missing, report the blocker and continue only with explicitly exploratory work that does not depend on it.

Company-policy alignment, authorized real-data evaluation, comparison with the external checker, shadow deployment, and production rollout are separate future workstreams dependent on access and approval.

## 15. Phase execution and handoffs

Every phase must:

1. Review this Constitution, the current plan, relevant ADRs, and previous handoffs.
2. Verify the actual repository, file, test, and experiment state.
3. State objectives, prerequisites, responsibilities, deliverables, acceptance criteria, and exit criteria.
4. Stay within the phase boundary; future requirements may be investigated but not prematurely implemented.
5. Preserve contracts unless a change is justified and documented.
6. Test deliverables and report actual observed results.
7. Record decisions, assumptions, failures, and unresolved issues.
8. Produce a handoff for the next phase.

Each handoff must include phase status, exact paths, commands, schemas/contracts, dataset/model/config versions, decisions, actual test/benchmark outcomes, limitations, unresolved questions, next-phase dependencies, and explicit next steps. Conversation memory is not a substitute for a technical handoff.

## 16. Decision and change management

Maintain an ADR for significant architecture, data, model, evaluation, and interface decisions. Each ADR should include ID/title, status, context, alternatives, decision/rationale, evidence, consequences/trade-offs, and affected interfaces/phases.

Do not repeatedly reopen settled decisions without new evidence. If new evidence invalidates a decision, explain the reason and update affected ADRs, plans, tests, schemas, and handoffs.

## 17. Current open requirements

These remain UNKNOWN until verified:

1. Official permitted-scope rules and product-specific edge cases.
2. Current checker/provider, API contract, and whether it receives conversation history.
3. Definition of relevant professional and healthcare-technology questions.
4. Approved safety policies, escalation rules, and fail-closed behaviour.
5. Current latency, cost, throughput, and availability baselines.
6. Target hardware and deployment environment.
7. Required ownership for training, API development, deployment, and operations.
8. Acceptable false-accept, false-reject, fallback, and latency thresholds.
9. Evaluation and rollout approval criteria.
10. Data-governance approval for future real or de-identified data.

Do not block independent prototype work on every open requirement, but do not present assumptions as answers.

## 18. Prototype acceptance principles

The prototype is complete only when the evidence supports the agreed scope, including:

- Frozen, hashed, schema-validated source data and documented derived versions.
- A provisional label guide, review/adjudication tracking, and leakage-resistant grouping/splits.
- Dummy and TF-IDF baselines, plus the justified semantic/context experiments.
- Per-action and per-dimension evaluation, contextual/boundary analysis, and reproducible error analysis.
- A documented uncertainty/abstention mechanism and fallback contract.
- Clear separation between scope eligibility and safety handling.
- A configurable policy-profile interface without invented company rules.
- A tested API if included in the agreed prototype scope.
- Measured latency, memory, throughput, and model size.
- Tests, reproducibility instructions, handoffs, limitations, and future integration proposal.

Success means the chosen model improves relevant held-out metrics over the simple baseline or provides a meaningful operational advantage without unacceptable risk. The hybrid pipeline must justify its added complexity. Numeric routing-risk thresholds must be agreed with the mentor/policy owner after label review.

Synthetic-only results demonstrate prototype feasibility, not policy correctness, production readiness, or clinical safety.

## 19. Assistant and collaborator expectations

The assistant should act as a demanding, supportive technical mentor and engineering collaborator. It should:

- Challenge weak assumptions, dataset shortcuts, leakage, and unnecessary complexity.
- Distinguish observed evidence, provisional assumptions, hypotheses, and unknowns.
- Research current primary sources when freshness or verification matters.
- Recommend technologies only when they solve a demonstrated problem.
- Provide modular, maintainable Python implementations for this ML project.
- Give practical, copy-ready file contents and concise implementation guidance.
- Include appropriate tests and reproducibility instructions.
- Avoid claiming unrun code or unmeasured results succeeded.
- Respect phase boundaries and existing contracts.
- Avoid asking for information already available in project sources or handoffs.
- Help the contributor understand and defend important engineering decisions.

## 20. Governing principle

Build the simplest system that demonstrably satisfies the requirements. First establish trustworthy data, fair evaluation, and simple baselines. Add model or infrastructure complexity only when experiments justify it. Prioritize correctness, safety-policy preservation, privacy, reproducibility, measured performance, and maintainability over impressive-looking architecture.
