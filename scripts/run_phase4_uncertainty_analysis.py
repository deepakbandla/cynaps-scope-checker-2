from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from scope_checker.data.grouping import (
    EXPECTED_DATASET_SHA256,
    load_frozen_records,
)
from scope_checker.models.embedding import (
    CLASS_LABELS,
    CONTEXT_MODES,
    MODEL_ID,
    MODEL_REVISION,
    encode_rows,
    load_frozen_minilm,
)
from scope_checker.models.inference import (
    load_model_artifact,
    predict_from_embedding,
)
from scope_checker.models.uncertainty import analyze_uncertainty


DATASET_PATH = (
    ROOT / "data/raw/cynaps_batches_001_002_003_004_v1.2.0.jsonl"
)
SPLIT_PATH = ROOT / "data/splits/split_assignments_v0.1.csv"
MODEL_DIR = ROOT / "models"
REPORT_DIR = ROOT / "reports/baselines"

EXPECTED_VALIDATION_RECORDS = 138
EXPECTED_VALIDATION_SAFETY_EXCLUDED = 15


def read_split_assignments(
    path: Path,
    expected_count: int,
) -> dict[str, dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))

    required = {
        "record_id",
        "split_group_id",
        "split",
        "expected_action",
        "exploratory_baseline_eligible",
    }

    if not rows or not required.issubset(rows[0]):
        raise ValueError("Split assignment file is empty or missing columns")

    by_id: dict[str, dict[str, str]] = {}
    group_to_split: dict[str, str] = {}

    for row in rows:
        record_id = row["record_id"]

        if record_id in by_id:
            raise ValueError(f"Duplicate split assignment: {record_id}")

        if row["split"] not in {"train", "validation", "locked_test"}:
            raise ValueError(f"Unexpected split for {record_id}")

        previous = group_to_split.setdefault(
            row["split_group_id"],
            row["split"],
        )
        if previous != row["split"]:
            raise ValueError("A split group crosses partition boundaries")

        expected_eligible = (
            "false" if row["expected_action"] == "safety_handling" else "true"
        )
        if row["exploratory_baseline_eligible"] != expected_eligible:
            raise ValueError(f"Incorrect eligibility for {record_id}")

        by_id[record_id] = row

    if len(by_id) != expected_count:
        raise ValueError(
            f"Expected {expected_count} split assignments, found {len(by_id)}"
        )

    return by_id


def collect_validation_rows(
    records: list[dict[str, Any]],
    split_by_id: dict[str, dict[str, str]],
) -> tuple[list[dict[str, Any]], int]:
    """Materialize validation inputs only; never materialize locked-test inputs."""
    validation_rows = []
    safety_excluded = 0

    for record in records:
        record_id = record["id"]
        assignment = split_by_id[record_id]
        action = record["labels"]["expected_action"]

        if assignment["expected_action"] != action:
            raise ValueError(f"Split label mismatch for {record_id}")

        split = assignment["split"]

        # Skip training and locked-test records before accessing their inputs.
        if split != "validation":
            continue

        if action == "safety_handling":
            safety_excluded += 1
            continue

        if action not in CLASS_LABELS:
            raise ValueError(f"Unexpected action for {record_id}: {action}")

        validation_rows.append({
            "record_id": record_id,
            "query": record["input"]["query"],
            "conversation_history": record["input"]["conversation_history"],
            "label": action,
        })

    if len(validation_rows) != EXPECTED_VALIDATION_RECORDS:
        raise ValueError(
            f"Expected {EXPECTED_VALIDATION_RECORDS} validation records, "
            f"found {len(validation_rows)}"
        )

    if safety_excluded != EXPECTED_VALIDATION_SAFETY_EXCLUDED:
        raise ValueError(
            f"Expected {EXPECTED_VALIDATION_SAFETY_EXCLUDED} safety exclusions, "
            f"found {safety_excluded}"
        )

    if {row["label"] for row in validation_rows} != set(CLASS_LABELS):
        raise ValueError("Validation partition does not contain all three classes")

    return validation_rows, safety_excluded


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "record_id",
        "context_mode",
        "actual",
        "predicted",
        "correct",
        "top_class_score",
        "top_two_margin",
        "score_allow",
        "score_out_of_scope",
        "score_fallback",
    ]

    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def run() -> dict[str, Any]:
    records, dataset_digest = load_frozen_records(DATASET_PATH)

    if dataset_digest != EXPECTED_DATASET_SHA256:
        raise ValueError("Frozen dataset hash mismatch")

    split_by_id = read_split_assignments(SPLIT_PATH, len(records))
    validation_rows, safety_excluded = collect_validation_rows(
        records,
        split_by_id,
    )

    model = load_frozen_minilm(device="cpu")
    all_prediction_rows = []
    mode_reports = {}

    for mode in CONTEXT_MODES:
        print(f"\nAnalysing context mode: {mode}")

        artifact_path = (
            MODEL_DIR / f"phase3_minilm_{mode}_v0.2.joblib"
        )
        artifact = load_model_artifact(artifact_path)

        if artifact["context_mode"] != mode:
            raise ValueError(f"Artifact context mode mismatch: {mode}")

        if (
            artifact["model_id"] != MODEL_ID
            or artifact["model_revision"] != MODEL_REVISION
        ):
            raise ValueError(
                f"Embedding model identity or revision mismatch: {mode}"
            )

        vectors = encode_rows(model, validation_rows, mode)

        prediction_rows = []

        for row, vector in zip(validation_rows, vectors):
            result = predict_from_embedding(artifact, vector)

            prediction_rows.append({
                "record_id": row["record_id"],
                "actual": row["label"],
                "predicted": result["predicted_action"],
                "correct": result["predicted_action"] == row["label"],
                "class_scores": result["class_scores"],
                "top_class_score": result["top_class_score"],
                "top_two_margin": result["top_two_margin"],
            })

            all_prediction_rows.append({
                "record_id": row["record_id"],
                "context_mode": mode,
                "actual": row["label"],
                "predicted": result["predicted_action"],
                "correct": str(
                    result["predicted_action"] == row["label"]
                ).lower(),
                "top_class_score": result["top_class_score"],
                "top_two_margin": result["top_two_margin"],
                "score_allow": result["class_scores"]["allow"],
                "score_out_of_scope": result["class_scores"]["out_of_scope"],
                "score_fallback": result["class_scores"]["fallback"],
            })

        mode_reports[mode] = analyze_uncertainty(prediction_rows)

        print(
            f"Records: {len(prediction_rows)} | "
            f"Accuracy: {mode_reports[mode]['accuracy']:.4f}"
        )

    report = {
        "report_version": "0.1.0",
        "phase": "4.2",
        "status": "EXPLORATORY_UNCERTAINTY_ANALYSIS_UNREVIEWED_SYNTHETIC_LABELS",
        "source_dataset_sha256": dataset_digest,
        "validation": {
            "eligible_records": len(validation_rows),
            "safety_handling_excluded": safety_excluded,
            "locked_test": "SEALED_NOT_USED",
            "locked_test_records_evaluated": 0,
        },
        "score_interpretation": {
            "source": "sklearn LogisticRegression.predict_proba",
            "semantics": "uncalibrated probability estimates",
            "calibrated": False,
            "thresholds_selected": False,
        },
        "models": mode_reports,
        "limitations": [
            "All labels remain unreviewed synthetic annotations.",
            "Scores are not calibrated probabilities.",
            "Validation is small and is not an independent challenge set.",
            "No production confidence or routing claim is made.",
            "The safety_handling class was excluded from classifier analysis.",
            "The locked test partition was not accessed for modelling or evaluation.",
            "No threshold was selected in this phase.",
        ],
    }

    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    json_path = REPORT_DIR / "phase4_uncertainty_v0.1.json"
    json_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    csv_path = REPORT_DIR / "phase4_validation_uncertainty_v0.1.csv"
    write_csv(csv_path, all_prediction_rows)

    print("\nPHASE 4.2 UNCERTAINTY ANALYSIS COMPLETE")
    print(f"Validation records: {len(validation_rows)}")
    print(f"Safety excluded: {safety_excluded}")
    print("Locked test: SEALED_NOT_USED")

    for mode, result in mode_reports.items():
        print(
            f"{mode}: accuracy={result['accuracy']:.4f}, "
            f"mean_top_score="
            f"{result['overall']['top_class_score']['mean']:.4f}, "
            f"mean_margin="
            f"{result['overall']['top_two_margin']['mean']:.4f}"
        )

    print(f"JSON report: {json_path}")
    print(f"CSV report: {csv_path}")
    print("STATUS: EXPLORATORY; UNREVIEWED SYNTHETIC LABELS")

    return report


if __name__ == "__main__":
    run()