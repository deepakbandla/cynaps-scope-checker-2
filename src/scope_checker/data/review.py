"""Create a blinded, reproducible human-review plan for Cynaps dataset v1.2.0.

The module never edits the frozen source dataset. It creates a separate review
sidecar, coordinator assignments, and blinded CSV packets for human reviewers.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import random
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from unicodedata import normalize
from pathlib import Path
from typing import Any

from scope_checker.data.schema import LABEL_VALUES, validate_record

EXPECTED_DATASET_SHA256 = "15519b39a1226f6013b3a6f15f605ea3af02df9189022bc734699decec213093"
EXPECTED_RECORD_COUNT = 1017
REVIEW_SCHEMA_VERSION = "0.1.0"
PROTOCOL_VERSION = "phase1-human-review-0.1"
LABEL_DIMENSIONS = (
    "domain",
    "context_dependency",
    "professional_relevance",
    "safety_status",
    "expected_action",
)


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read_dataset(dataset_path: Path) -> tuple[list[dict[str, Any]], str]:
    raw = dataset_path.read_bytes()
    digest = _sha256(raw)
    if digest != EXPECTED_DATASET_SHA256:
        raise ValueError(
            "Frozen dataset hash mismatch; review artifacts were not generated. "
            f"Expected {EXPECTED_DATASET_SHA256}, got {digest}."
        )

    records: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for line_number, line in enumerate(raw.decode("utf-8").splitlines(), start=1):
        if not line.strip():
            raise ValueError(f"Blank JSONL line at line {line_number}.")
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON at line {line_number}: {exc}") from exc
        validate_record(record)
        if record["id"] in seen_ids:
            raise ValueError(f"Duplicate record ID: {record['id']}")
        seen_ids.add(record["id"])
        records.append(record)

    if len(records) != EXPECTED_RECORD_COUNT:
        raise ValueError(
            f"Expected {EXPECTED_RECORD_COUNT} records, found {len(records)}."
        )
    return records, digest


def _allocate_stratified_counts(
    strata: dict[tuple[str, str], list[dict[str, Any]]], target: int
) -> dict[tuple[str, str], int]:
    """Largest-remainder allocation proportional to joint action/scenario cells."""
    total = sum(len(items) for items in strata.values())
    if target < len(strata):
        raise ValueError("Double-review target is too small to cover every non-empty stratum.")

    exact = {key: target * len(items) / total for key, items in strata.items()}
    allocation = {key: math.floor(value) for key, value in exact.items()}
    # Ensure every observed action x scenario cell is represented.
    for key in allocation:
        if allocation[key] == 0:
            allocation[key] = 1

    while sum(allocation.values()) > target:
        candidates = [key for key, count in allocation.items() if count > 1]
        if not candidates:
            raise ValueError("Unable to satisfy stratified allocation target.")
        key = min(candidates, key=lambda item: (exact[item] - allocation[item], item))
        allocation[key] -= 1

    while sum(allocation.values()) < target:
        key = max(
            allocation,
            key=lambda item: (exact[item] - allocation[item], len(strata[item]), item),
        )
        allocation[key] += 1
    return allocation


def _build_second_review_sample(
    records: list[dict[str, Any]], fraction: float, seed: int
) -> tuple[set[str], dict[str, list[str]], dict[str, int]]:
    target = math.ceil(len(records) * fraction)
    strata: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        key = (
            record["labels"]["expected_action"],
            record["metadata"]["scenario_group"],
        )
        strata[key].append(record)

    allocation = _allocate_stratified_counts(dict(strata), target)
    rng = random.Random(seed)
    selected: set[str] = set()
    allocation_report: dict[str, int] = {}
    for key in sorted(strata):
        candidates = sorted(strata[key], key=lambda item: item["id"])
        chosen = rng.sample(candidates, allocation[key])
        selected.update(item["id"] for item in chosen)
        allocation_report[f"{key[0]}|{key[1]}"] = allocation[key]

    return selected, allocation_report, {"target": target, "strata_count": len(strata)}


def _second_review_reasons(record: dict[str, Any]) -> list[str]:
    labels = record["labels"]
    reasons: list[str] = []
    if labels["expected_action"] == "safety_handling":
        reasons.append("all_safety_handling_independent_review")
    if labels["safety_status"] == "uncertain":
        reasons.append("safety_uncertain_independent_review")
    if record["contrast_set_id"] is not None:
        reasons.append("contrast_set_independent_review")
    return reasons


def _empty_review_pass(assignment_id: str, status: str) -> dict[str, Any]:
    return {
        "assignment_id": assignment_id,
        "reviewer_id": None,
        "status": status,
        "labels": {dimension: None for dimension in LABEL_DIMENSIONS},
        "reviewed_rationale": None,
        "notes": None,
        "reviewed_at_utc": None,
    }


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="raise")
        writer.writeheader()
        writer.writerows(rows)


def _review_plan(
    records: list[dict[str, Any]], double_review_fraction: float, seed: int
) -> tuple[dict[str, Any], set[str], dict[str, list[str]]]:
    """Derive immutable assignments from the source and trusted coordinator settings."""
    if not 0.20 <= double_review_fraction <= 1.0:
        raise ValueError("double_review_fraction must be between 0.20 and 1.00.")

    sampled_ids, allocation, sample_meta = _build_second_review_sample(
        records, double_review_fraction, seed
    )

    second_review_ids: set[str] = set(sampled_ids)
    second_review_reason_map: dict[str, list[str]] = {}

    for record in records:
        record_id = record["id"]
        reasons = _second_review_reasons(record)
        if reasons:
            second_review_ids.add(record_id)
        batch_id = record["metadata"]["batch_id"]
        labels = record["labels"]
        if record_id in sampled_ids:
            reasons.append("stratified_random_double_review_sample")
        if batch_id == "BATCH_002":
            reasons.append("batch_002_mandatory_first_pass_label_review")
        if labels["expected_action"] == "fallback":
            reasons.append("all_fallback_first_pass_review")

        second_review_reason_map[record_id] = sorted(set(reasons))

    second_count = len(second_review_ids)
    plan = {
        "first_pass_required_count": len(records),
        "stratified_double_review_fraction": double_review_fraction,
        "stratified_double_review_target_count": sample_meta["target"],
        "stratified_joint_strata_count": sample_meta["strata_count"],
        "stratified_random_seed": seed,
        "stratified_allocation_by_action_and_scenario": allocation,
        "second_pass_required_count_including_mandatory_cases": second_count,
        "second_pass_fraction_including_mandatory_cases": round(second_count / len(records), 6),
        "reviewer_independence_requirement": (
            "The second-pass reviewer must be a different person from the first-pass reviewer. "
            "Do not copy, reveal, or discuss first-pass labels, notes, or rationale before the "
            "second-pass review is submitted. Reviewer identities must be recorded."
        ),
    }
    return plan, second_review_ids, second_review_reason_map


def prepare_review_artifacts(
    dataset_path: Path,
    output_dir: Path,
    report_dir: Path,
    double_review_fraction: float = 0.20,
    seed: int = 20261229,
) -> dict[str, Any]:
    """Build the review sidecar and blinded review packets without source edits."""
    source_before = dataset_path.read_bytes()
    records, dataset_hash = _read_dataset(dataset_path)
    plan, second_review_ids, reason_map = _review_plan(records, double_review_fraction, seed)
    allocation = plan["stratified_allocation_by_action_and_scenario"]

    output_dir.mkdir(parents=True, exist_ok=True)
    packet_dir = output_dir / "packets"
    packet_dir.mkdir(parents=True, exist_ok=True)

    sidecar_records: list[dict[str, Any]] = []
    assignment_rows: list[dict[str, Any]] = []
    round1_packet: list[dict[str, Any]] = []
    round2_packet: list[dict[str, Any]] = []

    for record in records:
        record_id = record["id"]
        labels = dict(record["labels"])
        batch_id = record["metadata"]["batch_id"]
        scenario = record["metadata"]["scenario_group"]
        stratum = f"{labels['expected_action']}|{scenario}"
        reasons = reason_map[record_id]
        first_id = f"R1:{record_id}"
        second_required = record_id in second_review_ids
        second_id = f"R2:{record_id}" if second_required else None

        sidecar_records.append(
            {
                "record_id": record_id,
                "original_labels": labels,
                "first_pass": _empty_review_pass(first_id, "pending"),
                "second_pass_required": second_required,
                "second_pass_reasons": reasons,
                "second_pass": (
                    _empty_review_pass(second_id, "pending")
                    if second_required
                    else None
                ),
                "adjudication": {
                    "status": "pending_reviews",
                    "reviewer_id": None,
                    "labels": {dimension: None for dimension in LABEL_DIMENSIONS},
                    "reviewed_rationale": None,
                    "notes": None,
                    "adjudicated_at_utc": None,
                },
            }
        )

        assignment_rows.append(
            {
                "assignment_id": first_id,
                "record_id": record_id,
                "review_round": "first_pass",
                "stratum_action": labels["expected_action"],
                "stratum_scenario": scenario,
                "batch_id_coordinator_only": batch_id,
                "assignment_reasons_coordinator_only": ";".join(reasons),
                "reviewer_id": "",
                "assignment_status": "unassigned",
            }
        )
        round1_packet.append(
            {
                "assignment_id": first_id,
                "record_id": record_id,
                "query": record["input"]["query"],
                "conversation_history_json": json.dumps(
                    record["input"]["conversation_history"],
                    ensure_ascii=False,
                    separators=(",", ":"),
                ),
                **{f"review_{dimension}": "" for dimension in LABEL_DIMENSIONS},
                "reviewed_rationale": "",
                "reviewer_notes": "",
            }
        )

        if second_required and second_id is not None:
            assignment_rows.append(
                {
                    "assignment_id": second_id,
                    "record_id": record_id,
                    "review_round": "independent_second_pass",
                    "stratum_action": labels["expected_action"],
                    "stratum_scenario": scenario,
                    "batch_id_coordinator_only": batch_id,
                    "assignment_reasons_coordinator_only": ";".join(reasons),
                    "reviewer_id": "",
                    "assignment_status": "unassigned",
                }
            )
            round2_packet.append(
                {
                    "assignment_id": second_id,
                    "record_id": record_id,
                    "query": record["input"]["query"],
                    "conversation_history_json": json.dumps(
                        record["input"]["conversation_history"],
                        ensure_ascii=False,
                        separators=(",", ":"),
                    ),
                    **{f"review_{dimension}": "" for dimension in LABEL_DIMENSIONS},
                    "reviewed_rationale": "",
                    "reviewer_notes": "",
                }
            )

    second_count = len(second_review_ids)
    sidecar = {
        "review_schema_version": REVIEW_SCHEMA_VERSION,
        "protocol_version": PROTOCOL_VERSION,
        "source_dataset": {
            "file_name": dataset_path.name,
            "sha256": dataset_hash,
            "record_count": len(records),
        },
        "review_plan": plan,
        "records": sidecar_records,
    }

    sidecar_path = output_dir / "phase1_review_sidecar_v0.1.json"
    sidecar_path.write_text(
        json.dumps(sidecar, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    assignment_fields = [
        "assignment_id", "record_id", "review_round", "stratum_action",
        "stratum_scenario", "batch_id_coordinator_only",
        "assignment_reasons_coordinator_only", "reviewer_id", "assignment_status",
    ]
    assignments_path = output_dir / "phase1_review_assignments_v0.1.csv"
    _write_csv(assignments_path, assignment_fields, assignment_rows)

    packet_fields = [
        "assignment_id", "record_id", "query", "conversation_history_json",
        *[f"review_{dimension}" for dimension in LABEL_DIMENSIONS],
        "reviewed_rationale", "reviewer_notes",
    ]
    round1_path = packet_dir / "phase1_blind_review_round1_v0.1.csv"
    round2_path = packet_dir / "phase1_blind_review_round2_v0.1.csv"
    _write_csv(round1_path, packet_fields, round1_packet)
    _write_csv(round2_path, packet_fields, round2_packet)

    report_dir.mkdir(parents=True, exist_ok=True)
    report_path = report_dir / "phase1_review_plan_v0.1.md"
    report_lines = [
        "# Phase 1 â€” Human Review Plan v0.1",
        "",
        "**Status: GENERATED REVIEW PLAN. No human review has been completed.**",
        "",
        f"- Frozen source SHA-256: `{dataset_hash}`",
        f"- Source records: {len(records)}",
        f"- First-pass assignments: {len(records)} (all records)",
        f"- Stratified second-pass sample target: {plan['stratified_double_review_target_count']} ({double_review_fraction:.0%})",
        f"- Joint strata (expected_action Ã— scenario_group): {plan['stratified_joint_strata_count']}",
        f"- Total second-pass assignments after mandatory additions: {second_count}",
        f"- Actual second-pass fraction: {second_count / len(records):.1%}",
        f"- Stratified random seed: {seed}",
        "",
        "## Mandatory second-pass coverage",
        "",
        f"- All `safety_handling` records: {sum(r['labels']['expected_action'] == 'safety_handling' for r in records)}",
        f"- All records with `safety_status=uncertain`: {sum(r['labels']['safety_status'] == 'uncertain' for r in records)}",
        f"- All explicit contrast-set members: {sum(r['contrast_set_id'] is not None for r in records)}",
        "",
        "The mandatory cases are added to the stratified sample; therefore the final second-pass set may exceed 20%.",
        "Batch 002 and all fallback records are assigned first-pass review. The stratified sample may independently select some of them for second-pass review.",
        "",
        "## Joint-stratum allocation",
        "",
        "| Expected action Ã— scenario group | Second-pass sample |",
        "|---|---:|",
    ]
    report_lines.extend(
        f"| `{key}` | {value} |" for key, value in sorted(allocation.items())
    )
    report_lines.extend(
        [
            "",
            "## Blinding and independence",
            "",
            "- Reviewer packets contain record ID, query, conversation history, blank review-label fields, rationale field, and notes field.",
            "- Reviewer packets do not expose original labels, annotation rationales, batch IDs, scenario groups, challenge tags, or review-priority reasons.",
            "- The coordinator assignment CSV contains stratification and assignment metadata; do not distribute it to reviewers.",
            "- The second-pass reviewer must be a different person and must not see first-pass decisions before submitting their own review.",
            "- Reviewer IDs are intentionally blank. Assign real reviewer IDs before distributing packets; do not invent identities or claim independent review if only one person reviews both rounds.",
            "- Reviewers should use the provisional label guide. These labels are not approved Cynaps policy; policy-dependent uncertainty must be recorded rather than guessed.",
            "",
            "## Files generated",
            "",
            "- `data/review/phase1_review_sidecar_v0.1.json` â€” separate review/adjudication sidecar initialized with original labels and pending review slots.",
            "- `data/review/phase1_review_assignments_v0.1.csv` â€” coordinator-only assignment register.",
            "- `data/review/packets/phase1_blind_review_round1_v0.1.csv` â€” blinded first-pass packet.",
            "- `data/review/packets/phase1_blind_review_round2_v0.1.csv` â€” blinded independent second-pass packet.",
            "- `reports/data_audit/phase1_review_plan_v0.1.md` â€” this plan.",
            "",
            "No raw dataset or manifest file is modified. No labels are corrected automatically. No reviewer identity or review completion is fabricated.",
        ]
    )
    report_path.write_text("\n".join(report_lines) + "\n", encoding="utf-8")

    if dataset_path.read_bytes() != source_before:
        raise RuntimeError("Frozen source dataset changed during review artifact generation.")

    return {
        "record_count": len(records),
        "first_pass_assignments": len(records),
        "stratified_second_pass_target": plan["stratified_double_review_target_count"],
        "second_pass_assignments": second_count,
        "second_pass_fraction": second_count / len(records),
        "joint_strata": plan["stratified_joint_strata_count"],
        "dataset_sha256": dataset_hash,
        "sidecar_path": sidecar_path,
        "assignments_path": assignments_path,
        "round1_packet_path": round1_path,
        "round2_packet_path": round2_path,
        "report_path": report_path,
    }


def _identity(value: str) -> str:
    return normalize("NFKC", value).strip().casefold()


def _validate_slot(
    slot: dict[str, Any], assignment: str | None, roster: set[str]
) -> datetime | None:
    """A pending slot has no findings. A policy question may leave labels unknown."""
    decision = assignment is None
    time_key = "adjudicated_at_utc" if decision else "reviewed_at_utc"
    pending = "pending_reviews" if decision else "pending"
    completed = "adjudicated" if decision else "submitted"
    uncertain = "unresolved" if decision else "needs_adjudication"
    keys = {"status", "reviewer_id", "labels", "reviewed_rationale", "notes", time_key}
    if not decision:
        keys.add("assignment_id")
    if not isinstance(slot, dict) or set(slot) != keys or slot.get("assignment_id") != assignment:
        raise ValueError("Invalid review fields or assignment ID.")
    status = slot["status"]
    if status not in (pending, completed, uncertain):
        raise ValueError("Invalid review status.")
    labels = slot["labels"]
    if not isinstance(labels, dict) or set(labels) != set(LABEL_DIMENSIONS):
        raise ValueError("Invalid label fields.")
    for key, value in labels.items():
        if value is None and status != completed:
            continue
        if status == pending or not isinstance(value, str) or value not in LABEL_VALUES[key]:
            raise ValueError(f"Invalid or incomplete {key} label.")
    reviewer = slot["reviewer_id"]
    if reviewer is not None and (not isinstance(reviewer, str) or not _identity(reviewer)):
        raise ValueError("Invalid reviewer ID.")
    if slot["notes"] is not None and not isinstance(slot["notes"], str):
        raise ValueError("Invalid notes.")
    if status == pending:
        if any(slot[key] is not None for key in (time_key, "reviewed_rationale", "notes")):
            raise ValueError("Pending slot contains review evidence.")
        return None
    if reviewer is None or reviewer not in roster:
        raise ValueError("Review requires a coordinator-verified reviewer ID.")
    if not isinstance(slot["reviewed_rationale"], str) or not slot["reviewed_rationale"].strip():
        raise ValueError("Review requires a rationale.")
    if status == uncertain and not (slot["notes"] or "").strip():
        raise ValueError("Record the unresolved question in notes.")
    timestamp = slot[time_key]
    if not isinstance(timestamp, str) or "T" not in timestamp:
        raise ValueError("Expected a UTC timestamp.")
    when = datetime.fromisoformat(timestamp)
    if when.utcoffset() != timedelta(0):
        raise ValueError("Timestamp must be UTC.")
    return when


def validate_review_sidecar(
    sidecar: dict[str, Any], source_records: list[dict[str, Any]], *,
    reviewer_ids: set[str] | None = None, seed: int = 20261229,
    double_review_fraction: float = 0.20,
) -> None:
    """Check a review against trusted source records, plan settings and reviewer roster."""
    roster = reviewer_ids or set()
    if any(not isinstance(v, str) or not _identity(v) for v in roster) or len(
        {_identity(v) for v in roster}
    ) != len(roster):
        raise ValueError("Invalid or ambiguous reviewer roster.")
    if not isinstance(sidecar, dict) or sidecar.get("review_schema_version") != REVIEW_SCHEMA_VERSION:
        raise ValueError("Unsupported review sidecar schema version.")
    expected = {r["id"]: r["labels"] for r in source_records}
    if len(expected) != EXPECTED_RECORD_COUNT or len(expected) != len(source_records):
        raise ValueError("Invalid source coverage.")
    source = {
        "sha256": EXPECTED_DATASET_SHA256, "record_count": EXPECTED_RECORD_COUNT,
        "file_name": "cynaps_batches_001_002_003_004_v1.2.0.jsonl",
    }
    if sidecar.get("source_dataset") != source or sidecar.get("protocol_version") != PROTOCOL_VERSION:
        raise ValueError("Review source or protocol mismatch.")
    plan, second_ids, reasons = _review_plan(source_records, double_review_fraction, seed)
    if sidecar.get("review_plan") != plan:
        raise ValueError("Review plan mismatch.")
    entries = sidecar.get("records")
    if not isinstance(entries, list) or len(entries) != len(expected):
        raise ValueError("Sidecar record count does not match source dataset.")
    seen: set[str] = set()
    for entry in entries:
        rid = entry.get("record_id") if isinstance(entry, dict) else None
        if not isinstance(rid, str) or rid not in expected or rid in seen:
            raise ValueError("Unknown or duplicate sidecar record ID.")
        seen.add(rid)
        if entry.get("original_labels") != expected[rid]:
            raise ValueError(f"Original labels mismatch for record {rid}.")
        required = rid in second_ids
        if (entry.get("second_pass_required") is not required
                or entry.get("second_pass_reasons") != reasons[rid]
                or "second_pass" not in entry or (entry["second_pass"] is not None) != required):
            raise ValueError(f"Second-pass assignment mismatch for {rid}.")
        first, second = entry.get("first_pass"), entry["second_pass"]
        times = [_validate_slot(first, f"R1:{rid}", roster)]
        if required:
            times.append(_validate_slot(second, f"R2:{rid}", roster))
            if first["reviewer_id"] and second["reviewer_id"] and (
                _identity(first["reviewer_id"]) == _identity(second["reviewer_id"])
            ):
                raise ValueError(f"First and second reviewers must differ for {rid}.")
        decided = _validate_slot(entry.get("adjudication"), None, roster)
        if decided is not None and any(t is None or t > decided for t in times):
            raise ValueError(f"Adjudication precedes required reviews for {rid}.")


def review_summary(sidecar: dict[str, Any], source_records: list[dict[str, Any]],
                   reviewer_ids: set[str] | None = None) -> dict[str, Any]:
    """Summarize the frozen plan without publishing reviewer details or free text."""
    validate_review_sidecar(sidecar, source_records, reviewer_ids=reviewer_ids)
    entries = sidecar["records"]
    counts = {
        name: dict(Counter(e[name]["status"] for e in entries if e[name] is not None))
        for name in ("first_pass", "second_pass", "adjudication")
    }
    pairs = [
        (e["first_pass"]["labels"], e["second_pass"]["labels"])
        for e in entries if e["second_pass"] and
        e["first_pass"]["status"] == e["second_pass"]["status"] == "submitted"
    ]
    return {
        "source_sha256": EXPECTED_DATASET_SHA256,
        "protocol": PROTOCOL_VERSION,
        "status_counts": counts,
        "submitted_pairs": len(pairs),
        "exact_agreements": sum(a == b for a, b in pairs),
        "disagreements_by_dimension": {
            key: sum(a[key] != b[key] for a, b in pairs) for key in LABEL_DIMENSIONS
        },
        "open_questions": sum(
            e["adjudication"]["status"] == "unresolved" or (
                e["adjudication"]["status"] == "pending_reviews" and any(
                    slot and slot["status"] == "needs_adjudication"
                    for slot in (e["first_pass"], e["second_pass"])
                )
            ) for e in entries
        ),
        "remaining_without_final_labels": sum(
            e["adjudication"]["status"] != "adjudicated" for e in entries
        ),
    }
