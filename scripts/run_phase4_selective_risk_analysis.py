from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import yaml

from scope_checker.decision.risk_coverage import (
    evaluate_at_thresholds,
    evaluate_threshold_grid,
)

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PREDICTIONS = (
    ROOT / "reports/baselines/phase4_validation_uncertainty_v0.1.csv"
)
DEFAULT_CONFIG = ROOT / "configs/thresholds.yaml"
DEFAULT_JSON = ROOT / "reports/baselines/phase4_selective_risk_v0.1.json"
DEFAULT_MARKDOWN = ROOT / "reports/baselines/phase4_selective_risk_v0.1.md"

CONTEXT_MODES = ("query_only", "full_history", "user_history")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_predictions(path: Path) -> dict[str, list[dict[str, str]]]:
    grouped: dict[str, list[dict[str, str]]] = defaultdict(list)

    with path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        required = {
            "record_id",
            "context_mode",
            "actual",
            "predicted",
            "top_class_score",
            "top_two_margin",
        }
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Prediction CSV missing columns: {sorted(missing)}")

        for row in reader:
            mode = row["context_mode"]
            if mode not in CONTEXT_MODES:
                raise ValueError(f"Unsupported context mode: {mode}")
            grouped[mode].append(row)

    if set(grouped) != set(CONTEXT_MODES):
        raise ValueError("Prediction CSV must contain all three context modes")

    record_sets = {
        mode: {row["record_id"] for row in rows}
        for mode, rows in grouped.items()
    }
    if any(len(ids) != len(grouped[mode]) for mode, ids in record_sets.items()):
        raise ValueError("Duplicate record_id found within a context mode")

    expected_ids = record_sets[CONTEXT_MODES[0]]
    if any(ids != expected_ids for ids in record_sets.values()):
        raise ValueError("Context modes do not contain identical record cohorts")

    labels = [{row["record_id"]: row["actual"] for row in rows} for rows in grouped.values()]
    if any(values != labels[0] for values in labels[1:]):
        raise ValueError("Inconsistent actual labels across modes")
    return dict(grouped)


def load_candidate_thresholds(path: Path) -> dict[str, dict[str, float]]:
    config = yaml.safe_load(path.read_text(encoding="utf-8"))

    if config.get("score_semantics") != "uncalibrated_predict_proba":
        raise ValueError("Unexpected threshold score semantics")

    configured = config.get("thresholds_by_context_mode", {})
    result = {}

    for mode in CONTEXT_MODES:
        values = configured.get(mode)
        if not isinstance(values, dict):
            raise ValueError(f"Missing configured thresholds for {mode}")
        result[mode] = {
            "min_top_class_score": float(values["min_top_class_score"]),
            "min_top_two_margin": float(values["min_top_two_margin"]),
        }

    return result


def markdown_report(report: dict) -> str:
    lines = [
        "# Phase 4 Selective Risk and Coverage Analysis",
        "",
        f"- Report version: `{report['report_version']}`",
        f"- Source CSV SHA256: `{report['source_csv_sha256']}`",
        f"- Records per context mode: `{report['records_per_context_mode']}`",
        "- Status: exploratory validation analysis; no threshold selected.",
        "",
        "## Candidate configured thresholds",
        "",
        "| Context mode | Score threshold | Margin threshold | Coverage | Selective risk | "
        "Covered | Gate abstentions | Model fallbacks | Final-action accuracy |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]

    for mode, result in report["candidate_results"].items():
        risk = result["selective_risk"]
        risk_text = "N/A" if risk is None else f"{risk:.3f}"
        lines.append(
            f"| {mode} | {result['min_top_class_score']:.2f} "
            f"| {result['min_top_two_margin']:.2f} "
            f"| {result['coverage']:.3f} | {risk_text} "
            f"| {result['covered_records']} | {result['gate_abstentions']} "
            f"| {result['model_fallbacks']} "
            f"| {result['final_action_accuracy']:.3f} |"
        )

    lines += [
        "",
        "## Interpretation and limitations",
        "",
        "- Coverage is the fraction of records receiving a non-fallback decision.",
        "- Selective risk is the error rate among those covered records only.",
        "- Model fallbacks are predictions already labelled `fallback`; they are not gate abstentions.",
        "- Gate abstentions are non-fallback predictions redirected to `fallback` by the score/margin gate.",
        "- Final-action accuracy compares the post-gate action against the synthetic validation label. It is not a safety metric.",
        "- The three context modes use the same record cohort and must not be pooled as independent observations.",
        "- Scores are uncalibrated `predict_proba` outputs, not validated confidence estimates.",
        "- Labels are synthetic and pending review; they are not verified against authoritative Cynaps policy.",
        "- The configured thresholds were inspected on this already-used validation set. Results are exploratory, not independent evidence of generalization.",
        "- No threshold is selected by this report. The locked test set is not accessed.",
        "- `allow` means scope-eligible only; this evaluation does not assess clinical safety or answer quality.",
        "",
        "## Threshold grid",
        "",
        "The JSON report contains the complete deterministic threshold grid from 0.0 to 1.0 for each context mode.",
        "The grid is descriptive only and does not optimize or recommend a threshold.",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--predictions", type=Path, default=DEFAULT_PREDICTIONS)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--json-output", type=Path, default=DEFAULT_JSON)
    parser.add_argument("--markdown-output", type=Path, default=DEFAULT_MARKDOWN)
    args = parser.parse_args()

    grouped = load_predictions(args.predictions)
    candidates = load_candidate_thresholds(args.config)

    candidate_results = {}
    grid_results = {}

    grid_values = [i / 10 for i in range(11)]

    for mode in CONTEXT_MODES:
        rows = grouped[mode]
        candidate_results[mode] = evaluate_at_thresholds(
            rows,
            **candidates[mode],
        )
        grid_results[mode] = evaluate_threshold_grid(
            rows,
            threshold_values=grid_values,
        )

    counts = {len(rows) for rows in grouped.values()}
    if len(counts) != 1:
        raise ValueError("Context modes have different record counts")

    report = {
        "report_version": "0.1.0",
        "status": "exploratory_only_no_threshold_selected",
        "source_csv": args.predictions.resolve().relative_to(ROOT).as_posix(),
        "source_csv_sha256": sha256_file(args.predictions),
        "score_semantics": "uncalibrated_predict_proba",
        "records_per_context_mode": counts.pop(),
        "candidate_thresholds": candidates,
        "candidate_results": candidate_results,
        "threshold_grid": grid_results,
        "limitations": [
            "Synthetic validation labels are pending review.",
            "The validation cohort has already been used in prior model analysis.",
            "Context modes contain the same records and are not independent cohorts.",
            "Scores are uncalibrated predict_proba outputs.",
            "The locked test set was not accessed.",
            "No threshold was selected or recommended.",
            "Safety handling is not evaluated by this classifier.",
        ],
    }

    args.json_output.parent.mkdir(parents=True, exist_ok=True)
    args.markdown_output.parent.mkdir(parents=True, exist_ok=True)

    args.json_output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    args.markdown_output.write_text(
        markdown_report(report),
        encoding="utf-8",
    )

    print(f"Wrote {args.json_output}")
    print(f"Wrote {args.markdown_output}")
    for mode, result in candidate_results.items():
        print(
            f"{mode}: coverage={result['coverage']:.3f}, "
            f"selective_risk={result['selective_risk']}, "
            f"gate_abstentions={result['gate_abstentions']}"
        )


if __name__ == "__main__":
    main()