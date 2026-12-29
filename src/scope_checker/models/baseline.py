"""Leakage-conscious exploratory baselines for the frozen synthetic corpus.

Only input.query is used in this Phase 2 lexical baseline. Conversation-history
experiments are reserved for Phase 3. All labels remain unreviewed synthetic
annotations; safety_handling records are excluded from fitting and evaluation.
"""
from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any

import sklearn
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.svm import LinearSVC
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)
from sklearn.pipeline import FeatureUnion, Pipeline

from scope_checker.data.grouping import EXPECTED_DATASET_SHA256, load_frozen_records

CLASS_LABELS = ("allow", "out_of_scope", "fallback")
EXPECTED_SPLITS = {"train", "validation", "locked_test"}


def _read_split_assignments(path: Path, expected_count: int) -> dict[str, dict[str, str]]:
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
        if row["split"] not in EXPECTED_SPLITS:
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


def _metrics(y_true: list[str], y_pred: list[str]) -> dict[str, Any]:
    report = classification_report(
        y_true, y_pred, labels=list(CLASS_LABELS), output_dict=True, zero_division=0
    )
    matrix = confusion_matrix(y_true, y_pred, labels=list(CLASS_LABELS))
    return {
        "record_count": len(y_true),
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "macro_f1": float(f1_score(y_true, y_pred, labels=list(CLASS_LABELS), average="macro", zero_division=0)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, y_pred)),
        "per_class": {
            label: {
                "precision": float(report[label]["precision"]),
                "recall": float(report[label]["recall"]),
                "f1": float(report[label]["f1-score"]),
                "support": int(report[label]["support"]),
            }
            for label in CLASS_LABELS
        },
        "confusion_matrix": {
            "labels_order": list(CLASS_LABELS),
            "rows_actual_columns_predicted": matrix.astype(int).tolist(),
        },
        "allow_boundary_errors": {
            "false_acceptance_out_of_scope_predicted_allow": sum(
                actual == "out_of_scope" and predicted == "allow"
                for actual, predicted in zip(y_true, y_pred)
            ),
            "false_rejection_allow_predicted_out_of_scope": sum(
                actual == "allow" and predicted == "out_of_scope"
                for actual, predicted in zip(y_true, y_pred)
            ),
            "note": "These count only direct allow/out_of_scope confusions; fallback confusions are reported in the full confusion matrix.",
        },
    }


def _error_type(actual: str, predicted: str) -> str:
    if actual == "out_of_scope" and predicted == "allow":
        return "false_acceptance_out_of_scope_as_allow"
    if actual == "allow" and predicted == "out_of_scope":
        return "false_rejection_allow_as_out_of_scope"
    return "other_class_confusion"


def run_exploratory_baselines(
    dataset_path: Path,
    split_assignments_path: Path,
    split_report_path: Path,
    output_dir: Path,
    model_path: Path,
    svm_model_path: Path | None = None,
    random_seed: int = 20261229,
) -> dict[str, Any]:
    """Fit dummy, TF-IDF/logistic and TF-IDF/LinearSVC; evaluate on validation only."""
    records, dataset_digest = load_frozen_records(dataset_path)
    if dataset_digest != EXPECTED_DATASET_SHA256:
        raise ValueError("Frozen dataset hash mismatch")

    split_report = json.loads(split_report_path.read_text(encoding="utf-8"))
    if split_report.get("source_sha256") != dataset_digest:
        raise ValueError("Split report does not match the frozen source dataset")
    split_by_id = _read_split_assignments(split_assignments_path, len(records))

    train_rows: list[dict[str, Any]] = []
    validation_rows: list[dict[str, Any]] = []
    excluded_safety = Counter()
    for record in records:
        assignment = split_by_id[record["id"]]
        if assignment["expected_action"] != record["labels"]["expected_action"]:
            raise ValueError(f"Split label snapshot mismatch for {record['id']}")
        split = assignment["split"]
        action = record["labels"]["expected_action"]
        if action == "safety_handling":
            excluded_safety[split] += 1
            continue
        if split == "train":
            train_rows.append({
                "record_id": record["id"],
                "query": record["input"]["query"],
                "label": action,
            })
        elif split == "validation":
            validation_rows.append({
                "record_id": record["id"],
                "query": record["input"]["query"],
                "label": action,
            })
        # locked_test query text and labels are not materialized for modelling.

    if not train_rows or not validation_rows:
        raise ValueError("Training and validation partitions must both contain eligible records")
    train_labels = {row["label"] for row in train_rows}
    validation_labels = {row["label"] for row in validation_rows}
    if train_labels != set(CLASS_LABELS):
        raise ValueError(f"Training partition must contain all eligible classes; found {sorted(train_labels)}")
    if validation_labels != set(CLASS_LABELS):
        raise ValueError(f"Validation partition must contain all eligible classes; found {sorted(validation_labels)}")

    x_train = [row["query"] for row in train_rows]
    y_train = [row["label"] for row in train_rows]
    x_validation = [row["query"] for row in validation_rows]
    y_validation = [row["label"] for row in validation_rows]

    dummy = DummyClassifier(strategy="most_frequent")
    dummy.fit(x_train, y_train)
    dummy_predictions = dummy.predict(x_validation).tolist()

    def make_tfidf_features() -> FeatureUnion:
        return FeatureUnion([
            ("word", TfidfVectorizer(
                analyzer="word", ngram_range=(1, 2), min_df=1,
                lowercase=True, strip_accents="unicode", sublinear_tf=True,
            )),
            ("char", TfidfVectorizer(
                analyzer="char_wb", ngram_range=(3, 5), min_df=1,
                lowercase=True, strip_accents="unicode", sublinear_tf=True,
            )),
        ])

    tfidf_logistic = Pipeline([
        ("features", make_tfidf_features()),
        ("classifier", LogisticRegression(
            C=1.0, max_iter=2000, class_weight=None,
            random_state=random_seed, solver="lbfgs",
        )),
    ])
    tfidf_logistic.fit(x_train, y_train)
    logistic_predictions = tfidf_logistic.predict(x_validation).tolist()

    tfidf_svm = Pipeline([
        ("features", make_tfidf_features()),
        ("classifier", LinearSVC(
            C=1.0, class_weight=None, random_state=random_seed,
            dual="auto", max_iter=5000,
        )),
    ])
    tfidf_svm.fit(x_train, y_train)
    svm_predictions = tfidf_svm.predict(x_validation).tolist()

    output_dir.mkdir(parents=True, exist_ok=True)
    model_path.parent.mkdir(parents=True, exist_ok=True)
    svm_model_path = svm_model_path or model_path.with_name("phase2_tfidf_linear_svc_v0.1.joblib")
    svm_model_path.parent.mkdir(parents=True, exist_ok=True)
    import joblib
    joblib.dump(tfidf_logistic, model_path)
    joblib.dump(tfidf_svm, svm_model_path)

    prediction_path = output_dir / "phase2_validation_predictions_v0.1.csv"
    with prediction_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=[
            "record_id", "actual", "dummy_predicted",
            "tfidf_logistic_predicted", "tfidf_logistic_error_type",
            "tfidf_linear_svm_predicted", "tfidf_linear_svm_error_type",
        ])
        writer.writeheader()
        for row, dummy_pred, logistic_pred, svm_pred in zip(
            validation_rows, dummy_predictions, logistic_predictions, svm_predictions
        ):
            writer.writerow({
                "record_id": row["record_id"],
                "actual": row["label"],
                "dummy_predicted": dummy_pred,
                "tfidf_logistic_predicted": logistic_pred,
                "tfidf_logistic_error_type": "correct" if logistic_pred == row["label"] else _error_type(row["label"], logistic_pred),
                "tfidf_linear_svm_predicted": svm_pred,
                "tfidf_linear_svm_error_type": "correct" if svm_pred == row["label"] else _error_type(row["label"], svm_pred),
            })

    result = {
        "report_version": "0.1.0",
        "status": "EXPLORATORY_BASELINES_ONLY_UNREVIEWED_SYNTHETIC_LABELS",
        "source_dataset_sha256": dataset_digest,
        "random_seed": random_seed,
        "scikit_learn_version": sklearn.__version__,
        "label_status": "All labels are unreviewed synthetic annotations; not verified Cynaps policy.",
        "task": "Three-class expected_action classification; safety_handling excluded.",
        "model_input": "input.query only. Conversation history is reserved for Phase 3 context experiments.",
        "training": {
            "split": "train", "records": len(train_rows),
            "class_counts": dict(sorted(Counter(y_train).items())),
            "safety_handling_excluded": excluded_safety["train"],
        },
        "validation": {
            "split": "validation", "records": len(validation_rows),
            "class_counts": dict(sorted(Counter(y_validation).items())),
            "safety_handling_excluded": excluded_safety["validation"],
        },
        "locked_test": {
            "status": "SEALED_NOT_USED", "records_evaluated": 0,
            "safety_handling_excluded_from_any_baseline": excluded_safety["locked_test"],
        },
        "class_order": list(CLASS_LABELS),
        "baselines": {
            "dummy_most_frequent": _metrics(y_validation, dummy_predictions),
            "tfidf_word_1_2_char_wb_3_5_logistic_regression": _metrics(y_validation, logistic_predictions),
            "tfidf_word_1_2_char_wb_3_5_linear_svc": _metrics(y_validation, svm_predictions),
        },
        "feature_configuration": {
            "word_ngrams": [1, 2], "character_analyzer": "char_wb",
            "character_ngrams": [3, 5], "sublinear_tf": True,
            "lowercase": True, "strip_accents": "unicode",
        },
        "classifier_configuration": {
            "logistic_regression": {"C": 1.0, "max_iter": 2000, "class_weight": None, "solver": "lbfgs"},
            "linear_svc": {"C": 1.0, "max_iter": 5000, "class_weight": None, "dual": "auto"},
        },
        "artifacts": {
            "tfidf_logistic_model": str(model_path),
            "tfidf_linear_svc_model": str(svm_model_path),
            "validation_predictions": str(prediction_path),
        },
        "limitations": [
            "Synthetic and unreviewed labels; metrics describe agreement with those labels only.",
            "Three-class experiment; no safety_handling training or performance claim.",
            "Query-only lexical baseline; context handling is deferred to Phase 3.",
            "Provisional automated grouping may miss semantic relationships or over-group examples.",
            "Validation results are exploratory and do not establish production readiness or policy correctness.",
        ],
    }
    report_json = output_dir / "phase2_baseline_v0.2.json"
    report_json.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    report_md = output_dir / "phase2_baseline_v0.2.md"
    report_md.write_text(_render_markdown(result), encoding="utf-8")
    return result


def _render_markdown(result: dict[str, Any]) -> str:
    lines = [
        "# Phase 2 — Exploratory Baseline Report v0.2", "",
        f"**Status:** {result['status']}", "",
        f"**Dataset SHA-256:** `{result['source_dataset_sha256']}`", "",
        "## Scope and safeguards", "",
        f"- Task: {result['task']}", f"- Model input: {result['model_input']}",
        f"- Training records: {result['training']['records']} — `{result['training']['class_counts']}`",
        f"- Validation records: {result['validation']['records']} — `{result['validation']['class_counts']}`",
        f"- Locked test: {result['locked_test']['status']}",
        "- All labels are unreviewed synthetic annotations.",
        "- The safety_handling class is excluded from fitting and evaluation.", "",
        "## Validation metrics", "",
        "| Model | Accuracy | Macro F1 | Balanced accuracy |", "|---|---:|---:|---:|",
    ]
    for name, metrics in result["baselines"].items():
        lines.append(f"| {name} | {metrics['accuracy']:.4f} | {metrics['macro_f1']:.4f} | {metrics['balanced_accuracy']:.4f} |")
    for name, metrics in result["baselines"].items():
        lines.extend(["", f"### {name}", "", "| Class | Precision | Recall | F1 | Support |", "|---|---:|---:|---:|---:|"])
        for label in CLASS_LABELS:
            values = metrics["per_class"][label]
            lines.append(f"| {label} | {values['precision']:.4f} | {values['recall']:.4f} | {values['f1']:.4f} | {values['support']} |")
        lines.extend(["", "Confusion matrix (rows = actual, columns = predicted; order: allow, out_of_scope, fallback):", "", "```text"])
        lines.extend([str(row) for row in metrics["confusion_matrix"]["rows_actual_columns_predicted"]])
        lines.append("```")
        boundary = metrics["allow_boundary_errors"]
        lines.extend(["", f"- False acceptance (out_of_scope → allow): {boundary['false_acceptance_out_of_scope_predicted_allow']}", f"- False rejection (allow → out_of_scope): {boundary['false_rejection_allow_predicted_out_of_scope']}"])
    lines.extend(["", "## Limitations", ""])
    lines.extend(f"- {item}" for item in result["limitations"])
    lines.append("")
    return "\n".join(lines)
