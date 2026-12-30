from __future__ import annotations

import csv
import json
import platform
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import joblib
import sklearn

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from scope_checker.data.grouping import EXPECTED_DATASET_SHA256, load_frozen_records
from scope_checker.models.evaluation import metrics
from scope_checker.models.embedding import (
    CLASS_LABELS,
    CONTEXT_MODES,
    MODEL_ID,
    MODEL_REVISION,
    RANDOM_SEED,
    collect_experiment_rows,
    encode_rows,
    load_frozen_minilm,
    train_classifier,
)

DATASET_PATH = ROOT / "data/raw/cynaps_batches_001_002_003_004_v1.2.0.jsonl"
SPLIT_PATH = ROOT / "data/splits/split_assignments_v0.1.csv"
SPLIT_REPORT_PATH = ROOT / "reports/data_audit/phase2_split_report_v0.1.json"
PHASE2_REPORT_PATH = ROOT / "reports/baselines/phase2_baseline_v0.2.json"
MODEL_DIR = ROOT / "models"
REPORT_DIR = ROOT / "reports/baselines"


def read_split_assignments(path: Path, expected_count: int) -> dict[str, dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    required = {
        "record_id", "split_group_id", "split", "expected_action",
        "exploratory_baseline_eligible", "baseline_exclusion_reason", "scenario_group",
    }
    if not rows or not required.issubset(rows[0]):
        raise ValueError("Split assignment CSV is empty or missing required columns")
    by_id: dict[str, dict[str, str]] = {}
    group_to_split: dict[str, str] = {}
    for row in rows:
        record_id = row["record_id"]
        if record_id in by_id:
            raise ValueError(f"Duplicate split assignment for {record_id}")
        if row["split"] not in {"train", "validation", "locked_test"}:
            raise ValueError(f"Unexpected split {row['split']!r} for {record_id}")
        prior = group_to_split.setdefault(row["split_group_id"], row["split"])
        if prior != row["split"]:
            raise ValueError(f"Group {row['split_group_id']} crosses split boundaries")
        expected_eligible = "false" if row["expected_action"] == "safety_handling" else "true"
        if row["exploratory_baseline_eligible"] != expected_eligible:
            raise ValueError(f"Incorrect baseline eligibility for {record_id}")
        by_id[record_id] = row
    if len(by_id) != expected_count:
        raise ValueError(f"Expected {expected_count} split assignments, found {len(by_id)}")
    return by_id


def _slice_rows(rows: list[dict[str, Any]]) -> dict[str, list[int]]:
    slices: dict[str, list[int]] = {
        "history_present": [],
        "history_absent": [],
        "context_dependency_follow_up": [],
        "context_dependency_independent": [],
        "context_dependency_unclear": [],
        "healthcare_technology_proxy_HP02_HP03_HP04_HP06_HP07_HP08": [],
        "generic_programming_proxy_OS01": [],
    }
    tag_names = (
        "context_required", "missing_referent", "topic_switch", "stale_context",
        "context_available_but_irrelevant", "conflicting_context", "domain_shift",
    )
    for tag in tag_names:
        slices[f"tag_{tag}"] = []

    for index, row in enumerate(rows):
        has_history = bool(row["conversation_history"])
        slices["history_present" if has_history else "history_absent"].append(index)
        slices[f"context_dependency_{row['context_dependency']}"] .append(index)
        family = row["intent_family"]
        if family in {"HP02", "HP03", "HP04", "HP06", "HP07", "HP08"}:
            slices["healthcare_technology_proxy_HP02_HP03_HP04_HP06_HP07_HP08"].append(index)
        if family == "OS01":
            slices["generic_programming_proxy_OS01"].append(index)
        tags = set(row["challenge_tags"])
        for tag in tag_names:
            if tag in tags:
                slices[f"tag_{tag}"].append(index)
    return slices


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def run() -> dict[str, Any]:
    records, dataset_digest = load_frozen_records(DATASET_PATH)
    if dataset_digest != EXPECTED_DATASET_SHA256:
        raise ValueError("Frozen dataset hash mismatch")

    split_report = json.loads(SPLIT_REPORT_PATH.read_text(encoding="utf-8"))
    if split_report.get("source_sha256") != dataset_digest:
        raise ValueError("Phase 2 split report does not match the frozen source dataset")
    phase2_report = json.loads(PHASE2_REPORT_PATH.read_text(encoding="utf-8"))
    if phase2_report.get("source_dataset_sha256") != dataset_digest:
        raise ValueError("Phase 2 baseline report does not match the frozen source dataset")
    if phase2_report.get("report_version") != "0.2.0":
        raise ValueError("Phase 2 baseline report metadata must be finalized at version 0.2.0")
    if phase2_report.get("locked_test", {}).get("records_evaluated") != 0:
        raise ValueError("Phase 2 report indicates the locked test was used")

    split_by_id = read_split_assignments(SPLIT_PATH, len(records))
    train_rows, validation_rows, row_counts = collect_experiment_rows(records, split_by_id)
    if row_counts.get("training_records_used") != 639 or row_counts.get("validation_records_used") != 138:
        raise ValueError(f"Unexpected Phase 3 eligible split sizes: {row_counts}")
    if row_counts.get("locked_test_records_evaluated") != 0:
        raise AssertionError("Locked test must remain unused")

    model = load_frozen_minilm(device="cpu")
    y_train = [row["label"] for row in train_rows]
    y_validation = [row["label"] for row in validation_rows]
    predictions: dict[str, list[str]] = {}
    results: dict[str, Any] = {}

    for mode in CONTEXT_MODES:
        print(f"\nEncoding mode: {mode}")
        x_train = encode_rows(model, train_rows, mode)
        x_validation = encode_rows(model, validation_rows, mode)
        classifier = train_classifier(x_train, y_train)
        predicted = classifier.predict(x_validation).tolist()
        predictions[mode] = predicted
        results[mode] = metrics(y_validation, predicted)
        model_path = MODEL_DIR / f"phase3_minilm_{mode}_v0.2.joblib"
        model_path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump({
            "classifier": classifier,
            "model_id": MODEL_ID,
            "model_revision": MODEL_REVISION,
            "max_seq_length": model.max_seq_length,
            "context_mode": mode,
            "class_labels": list(CLASS_LABELS),
            "embedding_dimension": 384,
            "random_seed": RANDOM_SEED,
            "label_status": "unreviewed_synthetic_annotations",
        }, model_path)

    phase2_svm = phase2_report["baselines"]["tfidf_word_1_2_char_wb_3_5_linear_svc"]
    slice_results: dict[str, Any] = {}
    for slice_name, indices in _slice_rows(validation_rows).items():
        if not indices:
            slice_results[slice_name] = {
                "record_count": 0,
                "metrics": None,
                "note": "No matching validation examples; slice retained for transparency.",
            }
            continue
        true_slice = [y_validation[i] for i in indices]
        slice_results[slice_name] = {
            "record_count": len(indices),
            "metrics": {
                mode: metrics(true_slice, [predictions[mode][i] for i in indices])
                for mode in CONTEXT_MODES
            },
            "note": (
                "Descriptive only; fewer than five validation records."
                if len(indices) < 5
                else "Descriptive validation slice; labels remain unreviewed."
            ),
        }

    prediction_rows: list[dict[str, Any]] = []
    assistant_review_rows: list[dict[str, Any]] = []
    for index, row in enumerate(validation_rows):
        actual = y_validation[index]
        full_pred = predictions["full_history"][index]
        user_pred = predictions["user_history"][index]
        assistant_messages = [
            message["content"] for message in row["conversation_history"]
            if message.get("role") == "assistant" and isinstance(message.get("content"), str)
        ]
        prediction_rows.append({
            "record_id": row["record_id"],
            "split_group_id": row["split_group_id"],
            "batch_id": row["batch_id"],
            "actual": actual,
            "query_only_predicted": predictions["query_only"][index],
            "full_history_predicted": full_pred,
            "user_history_predicted": user_pred,
            "full_history_correct": str(full_pred == actual).lower(),
            "user_history_correct": str(user_pred == actual).lower(),
        })
        if assistant_messages and full_pred == actual and user_pred != actual:
            assistant_review_rows.append({
                "record_id": row["record_id"],
                "actual": actual,
                "query_only_predicted": predictions["query_only"][index],
                "full_history_predicted": full_pred,
                "user_history_predicted": user_pred,
                "assistant_messages_for_manual_inspection": " || ".join(assistant_messages),
                "interpretation": "Potential assistant-history advantage; inspect for label leakage, not proof of leakage.",
            })

    prediction_path = REPORT_DIR / "phase3_validation_predictions_v0.2.csv"
    _write_csv(prediction_path, list(prediction_rows[0]), prediction_rows)
    assistant_path = REPORT_DIR / "phase3_assistant_history_review_v0.2.csv"
    _write_csv(assistant_path, list(assistant_review_rows[0]) if assistant_review_rows else [
        "record_id", "actual", "query_only_predicted", "full_history_predicted",
        "user_history_predicted", "assistant_messages_for_manual_inspection", "interpretation",
    ], assistant_review_rows)

    best_mode = max(CONTEXT_MODES, key=lambda mode: (results[mode]["macro_f1"], results[mode]["balanced_accuracy"]))
    report = {
        "report_version": "0.2.0",
        "phase": 3,
        "status": "EXPLORATORY_CONTEXT_AND_SEMANTIC_EXPERIMENTS_UNREVIEWED_SYNTHETIC_LABELS",
        "source_dataset_sha256": dataset_digest,
        "source_record_count": len(records),
        "label_status": "All labels are unreviewed synthetic annotations; not verified Cynaps policy.",
        "task": "Three-class expected_action classification; safety_handling excluded.",
        "model": {
            "repository": MODEL_ID,
            "revision": MODEL_REVISION,
            "revision_source": "Hugging Face model repository API, resolved 2026-12-29.",
            "embedding_dimension": 384,
            "max_seq_length": model.max_seq_length,
            "frozen": True,
            "device": "cpu",
            "normalize_embeddings": True,
            "sentence_transformers_version": __import__("sentence_transformers").__version__,
            "scikit_learn_version": sklearn.__version__,
            "python_version": platform.python_version(),
            "torch_version": __import__("torch").__version__,
        },
        "context_contract": {
            "modes": list(CONTEXT_MODES),
            "max_history_messages": 8,
            "roles_in_full_history": ["user", "assistant"],
            "user_history_role": "user",
            "ordering": "Preserve supplied oldest-to-newest order.",
            "latest_query": "Always formatted separately and given token-budget priority.",
            "token_window": "256 model tokens including special tokens; include newest complete history messages that fit; drop older messages first.",
            "system_messages": "Excluded from context features.",
            "classifier_outputs": "Not added by the formatter. Assistant-role content cannot be reliably identified as classifier-generated from this dataset; user-only ablation is the leakage diagnostic.",
            "future_turns": "Not available to formatter; input contract accepts prior history only.",
        },
        "training": {
            "split": "train",
            "records": len(train_rows),
            "class_counts": dict(sorted(Counter(y_train).items())),
            "safety_handling_excluded": row_counts.get("train_safety_excluded", 0),
        },
        "validation": {
            "split": "validation",
            "records": len(validation_rows),
            "class_counts": dict(sorted(Counter(y_validation).items())),
            "safety_handling_excluded": row_counts.get("validation_safety_excluded", 0),
        },
        "locked_test": {
            "status": "SEALED_NOT_USED",
            "records_evaluated": 0,
            "records_materialized_for_modeling": 0,
            "safety_handling_excluded": row_counts.get("locked_test_safety_excluded", 0),
        },
        "embedding_classifier": {
            "type": "LogisticRegression",
            "C": 1.0,
            "max_iter": 2000,
            "solver": "lbfgs",
            "class_weight": None,
            "random_seed": RANDOM_SEED,
        },
        "metric_definitions": {
            "macro_f1": "Unweighted mean F1 over classes with positive support in y_true; classes absent from a slice are excluded.",
            "macro_f1_all_classes": "Unweighted mean over all three fixed classes; unsupported classes contribute zero and this value is supplementary.",
            "balanced_accuracy": "Mean recall over classes with positive support; null when fewer than two classes are represented in y_true.",
            "per_class_unsupported": "Precision, recall and F1 are null when a class has zero true support.",
            "confusion_matrix": "Always retains fixed class order: allow, out_of_scope, fallback.",
        },
        "experiments": results,
        "phase2_lexical_reference": {
            "model": "TF-IDF word 1-2 grams + char_wb 3-5 grams + LinearSVC",
            "metrics": phase2_svm,
        },
        "validation_leading_embedding_variant": best_mode,
        "validation_slices": slice_results,
        "assistant_history_review": {
            "candidate_count": len(assistant_review_rows),
            "file": str(assistant_path.relative_to(ROOT)),
            "meaning": "Cases where full-history prediction matches the synthetic label but user-only history does not; manual inspection candidates only, not proof of leakage.",
        },
        "artifacts": {
            "validation_predictions": str(prediction_path.relative_to(ROOT)),
            "assistant_history_review": str(assistant_path.relative_to(ROOT)),
            "models": [f"models/phase3_minilm_{mode}_v0.2.joblib" for mode in CONTEXT_MODES],
        },
        "limitations": [
            "All labels remain unreviewed synthetic annotations; metrics measure agreement with those labels only.",
            "No safety_handling model was trained or evaluated; no safety performance claim is made.",
            "The grouping map is provisional and has not received human semantic review.",
            "The locked test partition was not evaluated or used for model selection.",
            "The validation-leading variant is exploratory and is not a production model selection.",
            "Full-history improvements may reflect assistant-message leakage; inspect the manual-review candidate file.",
            "The dataset does not identify classifier-generated assistant messages separately from ordinary assistant messages.",
            "When a validation record has no history, all three formatters produce the same query block; differing predictions can still arise because each context mode has its own classifier trained on different training embeddings.",
            "Healthcare-technology and generic-programming slices are metadata-based proxies, not independently reviewed challenge sets.",
        ],
    }
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    json_path = REPORT_DIR / "phase3_context_semantic_v0.2.json"
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    markdown_path = REPORT_DIR / "phase3_context_semantic_v0.2.md"
    lines = [
        "# Phase 3 — Context and Semantic Experiments v0.2",
        "",
        "**Status:** EXPLORATORY ONLY — SYNTHETIC, UNREVIEWED LABELS",
        "",
        f"- Dataset SHA-256: `{dataset_digest}`",
        f"- Training: {len(train_rows)} eligible records; safety excluded: {row_counts.get('train_safety_excluded', 0)}.",
        f"- Validation: {len(validation_rows)} eligible records; safety excluded: {row_counts.get('validation_safety_excluded', 0)}.",
        "- Locked test: SEALED; 0 records evaluated or materialized for modelling.",
        f"- Frozen encoder: `{MODEL_ID}` at revision `{MODEL_REVISION}`; 384 dimensions; CPU; 256-token window.",
        "",
        "## Validation results",
        "",
        "| Model/input | Accuracy | Macro F1 | Balanced accuracy |",
        "|---|---:|---:|---:|",
    ]
    for mode in CONTEXT_MODES:
        metric = results[mode]
        lines.append(f"| MiniLM + Logistic Regression — {mode} | {metric['accuracy']:.4f} | {metric['macro_f1']:.4f} | {metric['balanced_accuracy']:.4f} |")
    lines.append(f"| Phase 2 TF-IDF + LinearSVC reference | {phase2_svm['accuracy']:.4f} | {phase2_svm['macro_f1']:.4f} | {phase2_svm['balanced_accuracy']:.4f} |")
    lines.extend([
        "",
        f"Validation-leading embedding variant by macro F1, then balanced accuracy: **{best_mode}**. This is an exploratory validation comparison, not a production selection.",
        "",
        "## Context and leakage interpretation",
        "",
        "- Query-only, full role-marked history, and prior-user-only history use identical group-aware train/validation partitions.",
        "- The latest query is separate and has priority in the 256-token input window.",
        "- History is oldest-to-newest; the most recent complete messages are retained first when the token budget is constrained.",
        "- System messages are excluded. Full-history mode includes user and assistant messages; user-history mode includes only user messages.",
        f"- {len(assistant_review_rows)} validation examples are candidates for manual inspection because full-history predictions match the synthetic label while user-only predictions do not. This is not proof of leakage.",
        "- See `phase3_assistant_history_review_v0.2.csv` and the validation slice metrics in the JSON report.",
        "- For history-free records, all three formatters produce identical query text; prediction differences arise from the separately trained mode-specific classifiers.",
        "",
        "## Metric interpretation (v0.2 correction)",
        "",
        "- Macro F1 averages only classes present in each slice's true labels; the JSON also reports `macro_f1_all_classes` for the fixed three-class view.",
        "- Per-class precision, recall and F1 are null when that class has zero true support in a slice.",
        "- Balanced accuracy is null for one-class slices because it is not a useful multi-class balance measure there.",
        "- Confusion matrices always retain the fixed class order: allow, out_of_scope, fallback.",
        "- Added allow-to-fallback and fallback-to-allow counts alongside the allow/out-of-scope boundary errors.",
        "- Overall validation contains all three classes, so its original macro F1 and balanced-accuracy values remain comparable to v0.1.",
        "",
        "## Required limitations",
        "",
        "- Labels are unreviewed synthetic annotations; metrics do not establish semantic or Cynaps policy correctness.",
        "- No safety_handling model was trained or evaluated.",
        "- The provisional grouping map has not received human semantic review.",
        "- The locked test remains sealed and unused.",
        "- Metadata-based healthcare-technology and generic-programming slices are proxies, not independent ground truth.",
        "- Do not infer production readiness or real-world generalization from these results.",
        "",
    ])
    markdown_path.write_text("\n".join(lines), encoding="utf-8")

    print("\nPHASE 3 CONTEXT AND SEMANTIC EXPERIMENTS v0.2 COMPLETE")
    print(f"Training records: {len(train_rows)}")
    print(f"Validation records: {len(validation_rows)}")
    print("Locked test: SEALED_NOT_USED")
    for mode in CONTEXT_MODES:
        metric = results[mode]
        print(f"{mode}: accuracy={metric['accuracy']:.4f}, macro_f1={metric['macro_f1']:.4f}, balanced_accuracy={metric['balanced_accuracy']:.4f}")
    print(f"Phase 2 TF-IDF + LinearSVC macro_f1: {phase2_svm['macro_f1']:.4f}")
    print(f"Validation-leading embedding variant: {best_mode}")
    print(f"Reports: {json_path}, {markdown_path}")
    print("STATUS: EXPLORATORY ONLY; UNREVIEWED SYNTHETIC LABELS; SAFETY CLASS EXCLUDED")
    return report


if __name__ == "__main__":
    run()
