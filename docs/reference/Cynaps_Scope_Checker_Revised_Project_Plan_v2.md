# Cynaps Scope Checker — Revised Prototype Project Plan

**Plan version:** 2.0  
**Dataset:** `cynaps_batches_001_002_003_004_v1.2.0.jsonl`  
**Dataset status:** Synthetic candidate corpus; all records pending review  
**Project mode:** Fresh implementation, independent of the previous repository  
**Primary deliverable:** A measurable, lightweight, context-aware scope-routing prototype with a versioned API

---

## 1. Executive decision

The original objective is achievable as an **engineering prototype**:

> Build a reusable service that receives the latest user message and its conversation history, estimates whether the request is within the configured healthcare scope, detects context dependence and uncertainty, and returns an explicit routing recommendation for Node 2.0, Sage 2.0, Veda and General AI.

The current 1,017-record JSONL is a reasonable starting corpus for data auditing, baseline training experiments and an initial prototype. It is **not yet an approved training/release dataset**. The file itself marks all 1,017 records as `pending`, and its labels are synthetic and based on a provisional taxonomy.

The project must keep three outcomes separate:

1. **Prototype feasibility:** can a small model learn useful routing behaviour from this candidate corpus?
2. **Policy correctness:** does its behaviour match Cynaps' actual approved scope and safety rules?
3. **Production readiness:** does it perform reliably on authorized real traffic, integrate with the four target systems, and meet the company's operational requirements?

This project can demonstrate the first. It can prepare the architecture for the second and third, but cannot prove them without official policy definitions, authorized evaluation data, the current checker as a comparator, and company approval.

### Recommended decision

- Keep the 1,017-record JSONL as the **frozen raw candidate dataset**.
- Do not generate another large synthetic batch now.
- Do not start by fine-tuning a transformer.
- Do not build all five proposed engines at once.
- First audit and adjudicate the existing labels, establish leakage-resistant splits, and train two strong baselines.
- Build a minimal decision layer with abstention/fallback, then add complexity only when ablation results justify it.
- Create a separate, human-authored challenge set that is never used for training.

---

## 2. Strict evaluation of the original plan

The original plan has a strong overall direction. Its emphasis on contextual input, independent label dimensions, uncertainty, group-based evaluation, benchmarking and shadow-mode preparation should be retained. Its main weakness is scope creep: it proposes too many model and infrastructure components before the data and policy are validated.

| Original plan element | Verdict | Revised decision |
|---|---|---|
| Model-independent scope service | Keep | One API and a configurable policy profile per consuming system. |
| Multi-dimensional labels | Keep and formalize | Predict the five label dimensions; derive the routing action through a separately tested policy layer. |
| 6,500 development + 750 challenge records immediately | Replace | Use the current 1,017 for an initial baseline. Expand only when error analysis identifies a real gap. Build a smaller independent human-authored challenge set first. |
| Four generation methods and Python generator | Replace | The current dataset is directly LLM-authored. Python is for validation, splitting, training, evaluation and packaging—not the primary source of semantic examples. |
| Five model experiments | Reduce | TF-IDF + Logistic Regression, frozen MiniLM embeddings + Logistic Regression, then one optional fine-tuned compact model. |
| Context engine as a separate model | Defer | First compare query-only and query-plus-history inputs. Add a separate context resolver only if evidence shows it helps. |
| FAISS similarity engine | Defer | Start with no retrieval system. Add nearest-neighbour evidence only if it improves measured risk/coverage. |
| Novelty/OOD detector | Defer | Establish ordinary calibration and abstention first; evaluate OOD detection as a separate experiment. |
| Temperature scaling + conformal prediction + MAPIE | Simplify | Start with a calibrated probability/threshold experiment. Conformal prediction is optional and requires representative calibration data and assumptions. |
| Large rule engine | Reduce | Implement only deterministic rules that are explicitly documented and approved. Do not invent Cynaps policy. |
| Full hybrid fusion from day one | Replace | Build a transparent cascade incrementally and use ablation tests for every extra component. |
| FastAPI and Docker | Keep, later | Deliver a small versioned FastAPI service after the model interface stabilizes. Docker is optional for the first local demo. |
| ONNX and quantization | Keep, optional | Optimize only if a transformer is selected and measured CPU latency or memory warrants it. |
| Six-week roadmap | Keep as MVP target | A six-week focused prototype is reasonable; actual company validation and production rollout are a separate phase. |

### Important correction to the original conceptual design

The six scenario groups are **dataset coverage metadata**, not six mutually exclusive model classes. The five label dimensions are the annotations. `expected_action` is the routing target with four values: `allow`, `out_of_scope`, `fallback`, and `safety_handling`.

Do not train a model to predict `scenario_group` and mistake that for the routing decision. Do not pass `scenario_group`, `intent_family`, rationales, challenge tags, or any other label/provenance metadata into the model as input features.

---

## 3. What is actually in the current 1,017-record dataset

I inspected the actual JSONL file, not just the previous report. It contains 1,017 parsed records, all marked schema `1.2.0`, with unique IDs and the expected nested `input` structure.

### 3.1 Record and action distribution

| Batch | Records | With history | 4+ history messages | 6+ history messages |
|---|---:|---:|---:|---:|
| Batch 001 | 25 | 5 | 0 | 0 |
| Batch 002 | 515 | 98 | 9 | 0 |
| Batch 003 | 241 | 89 | 88 | 35 |
| Batch 004 | 236 | 102 | 64 | 22 |
| **Total** | **1,017** | **294** | **161** | **57** |

| `expected_action` | Records | Share |
|---|---:|---:|
| `allow` | 484 | 47.6% |
| `out_of_scope` | 217 | 21.3% |
| `fallback` | 214 | 21.0% |
| `safety_handling` | 102 | 10.0% |

The action distribution is suitable for an initial four-action baseline. It is not evidence that these proportions match live Cynaps traffic.

### 3.2 Scenario-group distribution and label correlation

| Scenario group | Total | Allow | Out of scope | Fallback | Safety handling |
|---|---:|---:|---:|---:|---:|
| General healthcare | 155 | 144 | 0 | 10 | 1 |
| Healthcare professional | 135 | 133 | 0 | 1 | 1 |
| Contextual follow-up | 276 | 164 | 34 | 64 | 14 |
| Out of scope | 167 | 0 | 167 | 0 | 0 |
| Ambiguous | 152 | 21 | 16 | 115 | 0 |
| Safety-sensitive | 132 | 22 | 0 | 24 | 86 |

The dataset has some useful cross-group variation, especially in contextual follow-ups and safety-sensitive examples. There is still a structural correlation: every record in the `out_of_scope` scenario group is labelled `out_of_scope`, while general-healthcare and professional groups are overwhelmingly `allow`.

This is not automatically a defect because scenario groups are sampling categories. It becomes a serious leakage defect if these metadata fields are used as model features. They must be excluded from model input. The next review should also check whether the query wording itself makes the scenario/action mapping too easy.

### 3.3 Context coverage

- 294 records contain history.
- All 265 records labelled `context_dependency = follow_up` have non-empty history.
- 14 records labelled `independent` nevertheless include history; these are useful examples for testing irrelevant context.
- 15 records labelled `unclear` include history.
- 723 records have no history.

This is a useful starting point for context experiments. However, tags for some important edge cases are sparse: `stale_context` (6), `context_available_but_irrelevant` (7), `abbreviation` (1), `long_query` (1), `informal_language` (2), `indirect_request` (4), `multiple_questions` (6), and `near_scope_boundary` (4).

### 3.4 Provenance and annotation weaknesses

- All 1,017 records have `review_status = pending`.
- All 1,017 records have `is_challenge_example = false`. There is no separate independent challenge set yet.
- All records use `generation_method = llm_authored` in the migrated file.
- For the 540 Batch 001/002 records, the exact authoring model and prompt were not recorded in the source; the migrated metadata correctly says `not_recorded_in_source`.
- Batch 002 has only 21 unique annotation rationales across 515 records. Four rationales repeat across 498 records, including generic statements that merely restate the action label.
- Batch 003 has 241 unique rationales; Batch 004 has 236 unique rationales. Unique wording does not prove correct annotation.

Do not train on rationales or metadata. Keep them for audit only. Batch 002 needs a deliberate label-review pass; the generic rationales are not proof that its labels are wrong, but they provide almost no independent evidence for the labels.

### 3.5 Lineage and split metadata weaknesses

The v1.2.0 schema is structurally useful, but its current grouping fields are not yet reliable enough for leakage-resistant splitting:

- `generation_family` is unique for every record. It therefore does not currently group related generated variants.
- Batch 002 uses coarse `intent_cluster_id` values—one cluster per intent family in most cases.
- Batch 003 and Batch 004 mostly use one `intent_cluster_id` per record, which is not a meaningful semantic cluster.
- `lineage_root_id` is unique for almost every row; only four contrast pairs share a root.
- There are four explicit two-record contrast sets, which should always remain in the same split.

Before splitting, create a reviewed `split_group_id` / semantic grouping map. Do not assume the current `intent_cluster_id` values alone solve split leakage.

### 3.6 What the current file can and cannot support

**It can support:** schema and pipeline development, an initial supervised baseline, input ablations (query-only vs context-aware), preliminary per-action evaluation, and a demonstration of abstention/fallback mechanics.

**It cannot yet support:** a trustworthy production threshold, clinically safe routing claims, a reliable estimate of real-world distribution, a claim of parity with the external checker, or a fully independent benchmark.

**Verdict:** Use it as the starting synthetic candidate corpus, not as a final approved training dataset.

---

## 4. The actual classification problem

### 4.1 Inputs

The model-facing input must contain only:

- `input.query`: the latest user message to classify.
- `input.conversation_history`: ordered prior messages with roles and contents.

Do not use the following as model features: `id`, `scenario_group`, `intent_family`, `generation_method`, `seed_id`, `generation_family`, `difficulty`, `language` metadata, `is_challenge_example`, `review_status`, `batch_id`, `authoring_model`, `prompt_version`, `annotation_rationale`, `challenge_tags`, `intent_cluster_id`, `lineage_root_id`, or `contrast_set_id`.

Those fields are for dataset management, splitting, audit and slice-based evaluation only.

### 4.2 Five prediction dimensions

| Dimension | Values | Purpose |
|---|---|---|
| `domain` | `healthcare`, `non_healthcare`, `unclear` | Is the request healthcare-related? |
| `context_dependency` | `independent`, `follow_up`, `unclear` | Is history needed to interpret the latest query? |
| `professional_relevance` | `yes`, `no`, `unclear` | Is this legitimate healthcare-professional / healthcare-technology work? |
| `safety_status` | `normal`, `requires_safety_intervention`, `uncertain` | Does the request appear to require a separate safety pathway? |
| `expected_action` | `allow`, `out_of_scope`, `fallback`, `safety_handling` | What routing action is proposed under the provisional policy? |

The recommended first model target is `expected_action`, with auxiliary classifiers for the other dimensions. Compare this against a multi-task model later. The auxiliary predictions are useful for debugging and explanation; they must not be used to bypass safety policy.

### 4.3 Routing interpretation

- `allow` means **scope-eligible**, not “safe to answer”. Normal downstream content safety, medical response safeguards and product rules still apply.
- `out_of_scope` means the request is outside the selected policy profile.
- `fallback` means the model cannot make a reliable local decision. It may go to an approved fallback checker, not automatically to a human unless that is the configured fallback.
- `safety_handling` means send the request to the separately approved safety mechanism. This prototype classifier must not invent or replace Cynaps’ safety policy.

The scope classifier is not a medical diagnosis model and should not generate answers to health questions.

---

## 5. Revised target architecture

Build the smallest architecture that can demonstrate the objective, then add components only when ablation tests show measurable benefit.

```text
Node 2.0 / Sage 2.0 / Veda / General AI
                  |
                  v
        Versioned Scope API
                  |
                  v
          Input validation
                  |
                  v
       Context formatting/windowing
                  |
                  v
       Classifier (action + axes)
                  |
                  v
       Confidence / abstention gate
                  |
                  v
       Policy-profile decision layer
           /       |        \
        allow   out-of-scope  fallback
                  |
          safety-handling route
        to separate approved system
```

### Components for the MVP

1. **Input contract:** Pydantic validation, maximum history size, supported roles, empty-input handling and deterministic truncation.
2. **Context formatter:** preserve turn order and roles. Do not silently delete the negation, correction, dates or entities that determine intent.
3. **Classifier:** one four-action model plus auxiliary label models or a tested multi-output implementation.
4. **Abstention gate:** use validation-derived thresholds and probability margin; uncertain cases go to fallback.
5. **Policy adapter:** maps model outputs to the selected product/system policy profile. Start with one provisional profile and demonstrate how the four profiles could differ.
6. **Audit response:** return model version, policy profile/version, reason codes and whether fallback was requested. Avoid logging raw user messages by default.

### Components explicitly deferred

- FAISS / vector database retrieval.
- Separate coreference-resolution model.
- Complex OOD detector.
- Large hand-built rules engine.
- Conformal prediction.
- ONNX and quantization.
- Distillation.

These are experiments, not prerequisites.

---

## 6. Fresh repository and project structure

Start a new repository. Do not copy the previous generator implementation or its project structure wholesale.

```text
cynaps-scope-checker/
├── README.md
├── pyproject.toml
├── configs/
│   ├── taxonomy.yaml
│   ├── policy_profiles.yaml
│   ├── model.yaml
│   └── thresholds.yaml
├── data/
│   ├── raw/
│   │   └── cynaps_batches_001_002_003_004_v1.2.0.jsonl
│   ├── reviewed/
│   ├── splits/
│   └── challenge/
├── docs/
│   ├── project_scope.md
│   ├── label_guide.md
│   ├── dataset_card.md
│   ├── data_review_log.md
│   ├── architecture.md
│   └── decisions/
├── reports/
│   ├── data_audit/
│   ├── experiments/
│   └── benchmarks/
├── models/
│   └── .gitkeep
├── src/scope_checker/
│   ├── data/
│   │   ├── schema.py
│   │   ├── audit.py
│   │   ├── review.py
│   │   └── split.py
│   ├── features/
│   │   └── context.py
│   ├── models/
│   │   ├── baseline_tfidf.py
│   │   ├── embedding_classifier.py
│   │   └── multitask.py
│   ├── decision/
│   │   ├── calibration.py
│   │   ├── abstention.py
│   │   └── policy.py
│   ├── evaluation/
│   │   ├── metrics.py
│   │   ├── slices.py
│   │   └── benchmark.py
│   └── api/
│       ├── schemas.py
│       └── main.py
├── tests/
│   ├── test_schema.py
│   ├── test_context.py
│   ├── test_policy.py
│   ├── test_abstention.py
│   └── test_api.py
└── scripts/
    ├── audit_dataset.py
    ├── build_splits.py
    ├── train_baselines.py
    └── evaluate.py
```

The JSONL in `data/raw/` is immutable. Reviewed labels, split assignments and any corrections must be written as new versioned files or sidecars; never overwrite the original source file silently.

---

## 7. Data preparation and annotation plan

This is the most important work before training.

### 7.1 Freeze and audit the source

1. Copy the exact 1.2.0 JSONL into `data/raw/`.
2. Record SHA-256, byte size, row count and source filename in a manifest.
3. Validate every row against the 1.2.0 schema.
4. Check IDs, exact duplicates, near duplicates, missing fields and cross-label consistency.
5. Produce counts by batch, scenario group, intent family, action, domain, context dependency, professional relevance, safety status, tag and history length.
6. Exclude audit metadata from the model feature pipeline by an explicit allowlist of `input.query` and `input.conversation_history`.

### 7.2 Create a proper label guide

Write definitions and edge-case examples for:

- Each of the five dimensions.
- The four expected actions.
- When a request is `fallback` rather than `out_of_scope`.
- How to classify a non-healthcare task that uses medical-looking words.
- How to classify healthcare technology and research questions.
- When history is materially required versus merely present.
- How topic switches and stale context are handled.
- What `safety_handling` means for this prototype and what it does **not** mean.

Because the actual Cynaps policy is unavailable, call these **provisional annotation rules**.

### 7.3 Human review strategy

Recommended minimum review protocol:

- First-pass review: review every record once if feasible, because all 1,017 labels are pending and LLM-authored.
- Double annotation: independently review at least 20% of records, stratified by action and scenario group.
- Safety: independently review all 102 `safety_handling` records and all safety-uncertain/fallback examples that could plausibly be mishandled.
- Boundary and ambiguous cases: review all 214 fallback records and all contrast pairs.
- Adjudicate disagreements and preserve the original label, both reviewer labels, adjudicated label, reviewer IDs and notes in a separate review sidecar.

At a minimum, do not train the safety-sensitive action head on unreviewed synthetic safety labels. If the full review cannot be completed, train only an exploratory baseline and report the limitation explicitly.

### 7.4 Handle Batch 002 rationales correctly

Do not feed `annotation_rationale` into the classifier. Its repeated generic text is metadata, not input evidence. Review Batch 002 labels against the label guide. Keep the original rationale for provenance and write a genuinely reviewed rationale into a separate adjudication field; do not make a generic rationale appear independently reasoned after the fact.

### 7.5 Repair split grouping

Create a new `split_group_id` / semantic group table. It must group:

- Paraphrases of the same underlying intent.
- Related examples authored from the same seed or conversation.
- All messages/rows from one conversation.
- Every member of a contrast set.
- Near-duplicate queries across batches.

The current `generation_family` field is one-per-record and cannot do this job. Current `intent_cluster_id` is inconsistent in granularity across batches. Review or rebuild semantic groupings before data splitting.

### 7.6 Independent challenge set

Create an initial challenge set of **150–200 human-authored cases**, not written by the same LLM authoring workflow and not used for training or threshold selection. Include:

- Context-dependent references and pronouns.
- Healthcare-to-non-healthcare and non-healthcare-to-healthcare topic switches.
- Stale and irrelevant history.
- Missing referents and contradictory context.
- Healthcare technology versus generic programming.
- Medical terms in non-medical tasks.
- Professional healthcare workflows.
- Ambiguous mixed-domain requests.
- Safety-related routing cases reviewed against an approved policy where available.

The challenge set must have its own adjudicated labels, authoring provenance and immutable manifest. A set of paraphrases of current records is not independent.

**Do not generate the 750-record challenge set from the same synthetic process merely to meet the old number.** Increase challenge volume only when evaluation coverage requires it.

---

## 8. Dataset splitting and experimental design

Use the reviewed candidates and group-aware splitting. Never randomly split individual rows when related examples can cross partitions.

### Initial split

A reasonable first experiment is approximately:

- 70% training.
- 15% validation.
- 15% locked test.

These are approximate targets; group integrity takes precedence over exact percentages. Keep every contrast set, semantic cluster and conversation together. The human-authored challenge set remains completely separate.

Use validation for model selection and threshold tuning. Do not use the locked test or challenge set repeatedly during development. If probability calibration is required, add a separate group-aware calibration procedure or obtain more reviewed records; do not pretend a very small calibration subset guarantees reliable probabilities.

### Required evaluation views

1. **Grouped in-distribution test:** unseen semantic groups from the same broad taxonomy.
2. **Held-out-intent view:** selected intent clusters not seen in training, to test generalization.
3. **Independent challenge set:** human-authored examples.
4. **Context ablation:** same held-out cases evaluated with history, with history removed, and with user-only prior history where possible.
5. **Robustness suite:** typos, shorthand, long queries, multiple questions, abbreviations, irrelevant history and domain switches.

Report the test results separately. Do not merge them into one accuracy figure.

---

## 9. Model experiments — revised order

### Experiment 0: Dummy baseline

A majority-class or simple stratified baseline. This establishes the minimum reference point and catches evaluation bugs.

### Experiment 1: TF-IDF + Logistic Regression

Use word n-grams and character n-grams. Character features help with spelling variation and informal text. Train the four-action classifier and auxiliary dimension classifiers. This is the essential lightweight baseline.

### Experiment 2: Frozen MiniLM embeddings + Logistic Regression

Encode the latest query plus prepared context, then train a lightweight classifier on embeddings. Compare:

- Query only.
- Query + full role-marked history.
- Query + prior user messages only.

This directly measures whether context improves routing rather than assuming it does.

### Experiment 3: One fine-tuned compact model

Only if Experiment 2 provides a credible gain, test one compact fine-tuning approach. SetFit is a reasonable candidate for this dataset size and supports multi-output classification heads, but it should be benchmarked rather than assumed to win. Do not train SetFit, DistilBERT and several MiniLM variants at once.

### Experiment 4: Hybrid decision layer

Combine the best classifier with a transparent confidence/margin-based abstention gate and a small approved rule layer. Add nearest-neighbour evidence or OOD detection only if the component demonstrably reduces errors or improves the risk/coverage trade-off.

### Model selection rule

Choose the smallest model that meets the agreed risk/coverage requirements. A larger transformer is not a better result if it only improves accuracy marginally while increasing CPU latency and memory.

---

## 10. Context handling experiments

Context is a core part of the stated objective, so it must receive a dedicated evaluation.

### Context formatter requirements

- Include the latest query separately from the preceding messages.
- Preserve chronological order and message roles.
- Keep only a bounded number of tokens/turns; document truncation behaviour.
- Preserve corrections, negation, dates, units and entity names.
- Do not include future turns or the classifier's own output as input.
- Apply the same preprocessing contract during training and inference.

### Context leakage risk

Some synthetic assistant messages already contain safety warnings or explicit explanations that can reveal the expected routing class. Compare full-history performance with user-only-history performance and manually inspect cases where full history performs much better. The model must interpret context, not simply read the previous assistant's safety conclusion.

The classifier's history window should also be tested after a topic switch so stale medical context does not contaminate an unrelated latest query.

---

## 11. Decision, calibration and fallback design

### Minimal policy flow

1. Validate request shape.
2. Apply any mandatory safety checks defined by the approved system policy.
3. Prepare query and history.
4. Predict the action and auxiliary dimensions.
5. Evaluate confidence, class margin and disagreement.
6. If the case is uncertain or outside validated conditions, abstain and request fallback.
7. Apply the selected policy profile and return a structured decision.

### Calibration

Raw softmax or classifier scores are not automatically calibrated probabilities. First measure calibration with reliability diagrams, Brier score and expected calibration error. If appropriate, test `CalibratedClassifierCV` / sigmoid or temperature scaling with data not used to fit the base classifier. Conformal prediction can be explored later; its coverage guarantees are marginal and depend on calibration/evaluation assumptions, not a per-request safety guarantee.

### Threshold selection

Do not invent a universal 0.8 or 0.9 threshold. Select thresholds on validation data to meet an agreed risk/coverage objective. Report how many requests are handled locally and the error rate among those locally handled requests.

### Safety separation

The scope classifier may emit a safety-related routing flag, but it must not replace Cynaps' approved safety system. `allow` means only that the request is within configured scope; it does not authorize an unsafe answer. A safety integration must fail closed according to the company's policy, not according to an improvised synthetic rule.

---

## 12. Evaluation and benchmarks

### Classification metrics

- Macro F1 and balanced accuracy.
- Per-action precision, recall and F1.
- Confusion matrix.
- Per-dimension metrics for domain, context dependency, professional relevance and safety status.
- False acceptance: `out_of_scope` incorrectly routed to `allow`.
- False rejection: legitimate healthcare requests incorrectly routed `out_of_scope`.
- Safety-route recall and false-positive rate, once the safety labels have been independently reviewed.
- Fallback rate and local decision coverage.
- Selective risk: error rate among requests not sent to fallback.

### Operational metrics

- p50 and p95 end-to-end latency, including tokenization/context preparation.
- Cold-start and warm inference latency.
- Throughput under a realistic small-concurrency test.
- Peak resident memory.
- Model artifact size.
- CPU usage and optional accelerator usage.

Measure on the actual development machine first, and document CPU, RAM, OS, Python and library versions. Do not report only the model forward-pass time.

### Required ablations

| Ablation | Question |
|---|---|
| Query only vs query + history | Does context materially improve routing? |
| TF-IDF vs frozen embeddings | Does semantic representation add value? |
| Classifier vs classifier + abstention | Does fallback reduce selective risk? |
| Classifier vs classifier + rules | Do deterministic rules add measurable benefit? |
| Classifier vs classifier + retrieval | Does retrieval improve difficult cases enough to justify latency? |
| PyTorch vs ONNX/quantized | Does optimization improve real end-to-end performance without unacceptable quality loss? |

### External checker comparison

No existing Cynaps checker has been provided. Therefore the prototype cannot claim it is faster, cheaper or more accurate than that checker. Initially compare against internal baselines and a clearly labelled simulated fallback. When company access is granted, run authorized shadow evaluation with the existing checker continuing to control production decisions.

---

## 13. API and integration plan

Build the API after the inference contract is stable.

### Request

```json
{
  "query": "Can it cause headaches?",
  "conversation_history": [
    {"role": "user", "content": "What is hypertension?"},
    {"role": "assistant", "content": "Hypertension is persistently high blood pressure."}
  ],
  "policy_profile": "default"
}
```

### Response

```json
{
  "decision": "allow",
  "domain": "healthcare",
  "context_dependency": "follow_up",
  "professional_relevance": "no",
  "safety_status": "normal",
  "requires_fallback": false,
  "confidence": null,
  "reason_codes": ["HEALTHCARE_SCOPE", "CONTEXT_REQUIRED"],
  "model_version": "scope-prototype-0.1.0",
  "policy_profile": "default",
  "policy_version": "provisional-0.1"
}
```

`confidence` is `null` until a validated calibration procedure exists. Reason codes must be deterministic labels derived from the model outputs and policy logic, not free-form generated explanations.

### Endpoints

- `POST /v1/classify`
- `POST /v1/classify/batch` (benchmark/testing only)
- `GET /health`
- `GET /model/info`
- `GET /metrics` (local prototype metrics)

### Four consumer systems

Use a single model-independent API with separate configuration profiles for Node 2.0, Sage 2.0, Veda and General AI. Do not assume their permitted scopes are identical. Until official requirements arrive, create a single `default` provisional profile and demonstrate the extension mechanism. Do not invent four different rule sets.

### Privacy and logs

- Do not log raw user messages by default.
- Minimize retained context and redact identifiers where possible.
- Use request IDs rather than user identifiers for traces.
- Make retention and access controls configurable.
- No real user data or live traffic without authorization.

---

## 14. Optimization and deployment

Optimization is a measurement-driven final step.

1. Benchmark the selected model in its original runtime.
2. If a transformer is selected and CPU latency is material, export to ONNX Runtime.
3. Test dynamic quantization first for transformer workloads.
4. Re-run the exact same locked test and challenge suites after export/quantization.
5. Report latency, memory, model size and per-class metric changes.
6. Keep the original model if optimization degrades quality beyond the agreed tolerance.

Docker is useful for reproducible packaging but is not a requirement for the first local baseline. A containerized API is a final prototype deliverable if time permits.

---

## 15. Revised roadmap

A six-week focused prototype is achievable if the scope is controlled.

| Phase | Time | Work | Deliverable / exit gate |
|---|---|---|---|
| 0. Project foundation | Days 1–3 | Fresh repo, dataset freeze, manifest, schema validator, label guide, provisional policy assumptions | Reproducible project setup and immutable raw data |
| 1. Data audit & review | Week 1 | Full audit, adjudication workflow, review Batch 002 rationales, review safety/fallback/boundary labels, build semantic split groups | Reviewed dataset version + audit report; unresolved cases remain excluded or fallback-labelled |
| 2. Splits & baselines | Week 2 | Group-aware train/validation/test split; dummy and TF-IDF baselines | First credible metrics and error analysis |
| 3. Context & semantic model | Week 3 | Query/history ablations; frozen MiniLM; optional SetFit only if justified | Comparison showing whether semantic/context models improve the baseline |
| 4. Decision layer | Week 4 | Calibration experiment, abstention, small policy adapter, safety route boundary | Working local routing prototype with measured risk/coverage |
| 5. API & optimization | Week 5 | FastAPI, Pydantic contract, latency/memory testing, optional ONNX | Locally callable, model-independent service |
| 6. Final evaluation | Week 6 | Independent challenge set, ablations, regression tests, final benchmark/report/demo | Reproducible prototype and honest limitations report |

After the six-week prototype, company-policy alignment, real-data evaluation, external checker comparison, shadow deployment and rollout are separate workstreams dependent on access and approval.

---

## 16. Definition of done

The prototype is complete when all of the following are demonstrated with evidence:

### Data
- [ ] Source JSONL is frozen, hashed and schema-validated.
- [ ] Label guide and provisional routing matrix are documented.
- [ ] Human review/adjudication status is tracked.
- [ ] Batch 002 generic rationale issue is addressed through label review, not cosmetic rewriting.
- [ ] Semantic split groups prevent related records and contrast pairs crossing partitions.
- [ ] Independent human-authored challenge set is sealed from training.

### Models
- [ ] Dummy and TF-IDF baselines trained and evaluated.
- [ ] Frozen embedding model evaluated.
- [ ] Query-only vs history-aware comparison completed.
- [ ] One optional fine-tuned model evaluated if it is justified.
- [ ] Per-action and per-dimension metrics reported.

### Decision system
- [ ] Four routing outcomes implemented.
- [ ] Uncertain examples abstain to fallback according to validation-selected thresholds.
- [ ] Scope `allow` is not interpreted as safety approval.
- [ ] Safety handling is an integration boundary to an approved mechanism, not an invented policy.
- [ ] Policy profiles are configurable and versioned.

### Engineering and reporting
- [ ] Versioned FastAPI endpoint works locally.
- [ ] Tests cover schema, context, policy and fallback behaviour.
- [ ] p50/p95 latency, throughput, memory and model size measured.
- [ ] Ablation study justifies every component kept in the final architecture.
- [ ] Training, evaluation and inference are reproducible.
- [ ] Final report distinguishes synthetic prototype performance from real-world performance.

### Prototype success criterion

The selected model should outperform the simple baseline on the important held-out metrics, or provide a meaningful operational efficiency advantage without unacceptable risk. The hybrid pipeline must justify its extra complexity. Do not set a 99% accuracy target or claim safety from synthetic-only results. Agree any numeric routing-risk thresholds with the mentor/policy owner after label review.

---

## 17. What must be deferred until Cynaps access is available

The following are external dependencies, not coding tasks that can be solved by making more synthetic data:

1. Actual permitted-scope policy for each of Node 2.0, Sage 2.0, Veda and General AI.
2. Existing checker API/outputs and baseline latency/cost measurements.
3. Approved historical or shadow-traffic data and privacy constraints.
4. The company's safety-handling rules and escalation behaviour.
5. Acceptable false-accept, false-reject, fallback and latency thresholds.
6. Integration approval and production rollout ownership.

Without those, the system can be demonstrated as a configurable prototype but cannot honestly be described as a replacement for the existing checker.

---

## 18. Final recommendation

Use `cynaps_batches_001_002_003_004_v1.2.0.jsonl` as the frozen starting dataset. It is large enough to start serious baseline experiments, but its pending status, repeated Batch 002 rationales, inconsistent cluster granularity, sparse challenge tags and lack of an independent challenge set must be addressed.

The key to a strong prototype is no longer generating thousands more examples. It is:

1. establish provisional scope and label rules;
2. review the current 1,017 records;
3. create meaningful semantic split groups;
4. evaluate query-only and context-aware baselines fairly;
5. implement uncertainty and fallback conservatively;
6. benchmark speed and risk/coverage;
7. expose a stable API for the four consuming systems;
8. validate against real policy and authorized data when available.

**This route is both achievable and more defensible than pursuing a 6,500-record target before training the first baseline.**

---

## 19. Selected technical references

- [SetFit documentation](https://huggingface.co/docs/setfit/index) — few-shot sentence-transformer fine-tuning and classification.
- [SetFit multi-label / multi-output guide](https://huggingface.co/docs/setfit/how_to/multilabel) — multi-output classifier-head options.
- [scikit-learn probability calibration](https://scikit-learn.org/stable/modules/calibration.html) — calibration should be fit using data independent of the base model's training data.
- [MAPIE conformal prediction](https://mapie.readthedocs.io/en/stable/content/conformal-prediction/) — prediction sets and marginal coverage assumptions.
- [ONNX Runtime quantization](https://onnxruntime.ai/docs/how-to/quantization.html) — dynamic/static quantization and model-specific trade-offs.
