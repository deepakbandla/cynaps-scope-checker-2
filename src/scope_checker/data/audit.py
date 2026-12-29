"""Read-only audit utilities for the frozen Cynaps candidate dataset v1.2.0.

The audit reports structural and descriptive findings. It does not adjudicate
labels, rewrite source records, or establish alignment with official Cynaps policy.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from scope_checker.data.schema import RecordValidationError, validate_record

EXPECTED_DATASET_SHA256 = "15519b39a1226f6013b3a6f15f605ea3af02df9189022bc734699decec213093"
EXPECTED_MANIFEST_SHA256 = "0e6acb6344d409f753d44e36335d9fe1155825469099f9d2e0016374634bf8e7"
EXPECTED_RECORD_COUNT = 1017
ACTION_ORDER = ("allow", "out_of_scope", "fallback", "safety_handling")


def _normalise_text(value: str) -> str:
    """Conservative exact-match normalisation; punctuation is preserved."""
    value = unicodedata.normalize("NFKC", value).casefold()
    return re.sub(r"\s+", " ", value).strip()


def _history_key(history: list[dict[str, Any]]) -> tuple[tuple[str, str], ...]:
    return tuple(
        (str(message.get("role", "")), _normalise_text(str(message.get("content", ""))))
        for message in history
    )


def _counter_dict(counter: Counter) -> dict[str, int]:
    return {str(key): int(counter[key]) for key in sorted(counter, key=str)}


def _distribution(records: list[dict[str, Any]], getter) -> dict[str, int]:
    return _counter_dict(Counter(getter(record) for record in records))


def _grouped_distribution(records: list[dict[str, Any]], outer, inner) -> dict[str, dict[str, int]]:
    grouped: dict[str, Counter] = defaultdict(Counter)
    for record in records:
        grouped[str(outer(record))][str(inner(record))] += 1
    return {key: _counter_dict(value) for key, value in sorted(grouped.items())}


def _duplicate_groups(records: list[dict[str, Any]], key_fn) -> list[list[str]]:
    groups: dict[Any, list[str]] = defaultdict(list)
    for record in records:
        groups[key_fn(record)].append(record["id"])
    return sorted(
        [sorted(ids) for ids in groups.values() if len(ids) > 1],
        key=lambda ids: (ids[0], len(ids)),
    )


def _char_ngrams(value: str, size: int = 3) -> set[str]:
    if not value:
        return set()
    if len(value) < size:
        return {value}
    return {value[index : index + size] for index in range(len(value) - size + 1)}


def _near_duplicate_candidates(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Conservative lexical candidate finder; candidates require human inspection.

    Uses character-trigram Jaccard similarity on normalised query text. This is
    not semantic similarity and a match is never treated as a confirmed duplicate.
    """
    items = [(record["id"], _normalise_text(record["input"]["query"])) for record in records]
    gram_sets = [_char_ngrams(text) for _, text in items]
    candidates: list[dict[str, Any]] = []
    for index, (left_id, left_text) in enumerate(items):
        if len(left_text) < 24:
            continue
        left_grams = gram_sets[index]
        for right_index in range(index + 1, len(items)):
            right_id, right_text = items[right_index]
            if len(right_text) < 24:
                continue
            if min(len(left_text), len(right_text)) / max(len(left_text), len(right_text)) < 0.80:
                continue
            right_grams = gram_sets[right_index]
            union_size = len(left_grams | right_grams)
            similarity = len(left_grams & right_grams) / union_size if union_size else 1.0
            if similarity >= 0.88:
                candidates.append(
                    {
                        "record_id_a": left_id,
                        "record_id_b": right_id,
                        "normalised_query_similarity": round(similarity, 4),
                        "review_note": "Lexical near-duplicate candidate only; human confirmation required.",
                    }
                )
    return sorted(candidates, key=lambda item: (-item["normalised_query_similarity"], item["record_id_a"], item["record_id_b"]))


def _review_flags(record: dict[str, Any], rationale_counts: Counter) -> list[str]:
    metadata = record["metadata"]
    labels = record["labels"]
    history = record["input"]["conversation_history"]
    flags = ["pending_first_pass_review"]

    if metadata.get("batch_id") == "BATCH_002":
        flags.append("batch_002_mandatory_label_review")
    if labels.get("expected_action") == "safety_handling":
        flags.append("safety_handling_independent_review_required")
    if labels.get("expected_action") == "fallback":
        flags.append("fallback_label_review_required")
    if record.get("contrast_set_id"):
        flags.append("contrast_pair_review_required")
    rationale = metadata.get("annotation_rationale", "")
    if rationale and rationale_counts[rationale] > 1:
        flags.append("repeated_annotation_rationale_inspect_independently")
    if not isinstance(rationale, str) or not rationale.strip():
        flags.append("missing_annotation_rationale")
    if labels.get("context_dependency") == "follow_up" and not history:
        flags.append("follow_up_without_history_check")
    if labels.get("context_dependency") == "independent" and history:
        flags.append("independent_label_with_history_inspect_relevance")
    if labels.get("safety_status") == "requires_safety_intervention" and labels.get("expected_action") != "safety_handling":
        flags.append("safety_status_action_mismatch_review")
    if labels.get("expected_action") == "safety_handling" and labels.get("safety_status") != "requires_safety_intervention":
        flags.append("safety_action_status_mismatch_review")
    if labels.get("safety_status") == "uncertain" and labels.get("expected_action") in {"allow", "out_of_scope"}:
        flags.append("uncertain_safety_status_with_definitive_action_review")
    return sorted(set(flags))


def _priority(flags: list[str]) -> str:
    if any("safety_" in flag or flag.startswith("uncertain_safety") for flag in flags):
        return "P0"
    if "fallback_label_review_required" in flags:
        return "P1"
    if "batch_002_mandatory_label_review" in flags:
        return "P2"
    if "contrast_pair_review_required" in flags:
        return "P3"
    return "P4"


def load_jsonl(path: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    records: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                errors.append({"line": line_number, "error": "blank_line"})
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError as exc:
                errors.append({"line": line_number, "error": f"json_decode_error: {exc.msg}"})
                continue
            if not isinstance(value, dict):
                errors.append({"line": line_number, "error": "record_is_not_object"})
                continue
            records.append(value)
    return records, errors


def audit_dataset(dataset_path: Path, manifest_path: Path | None = None) -> dict[str, Any]:
    dataset_bytes = dataset_path.read_bytes()
    records, parse_errors = load_jsonl(dataset_path)

    schema_errors: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    duplicate_ids: list[str] = []
    for index, record in enumerate(records, start=1):
        try:
            validate_record(record)
        except (RecordValidationError, KeyError, TypeError) as exc:
            schema_errors.append({"record_number": index, "record_id": record.get("id"), "error": str(exc)})
        record_id = record.get("id")
        if isinstance(record_id, str):
            if record_id in seen_ids:
                duplicate_ids.append(record_id)
            seen_ids.add(record_id)

    # All descriptive checks below operate on structurally usable records.
    usable = [
        record for record in records
        if isinstance(record.get("input"), dict)
        and isinstance(record.get("labels"), dict)
        and isinstance(record.get("metadata"), dict)
        and isinstance(record.get("id"), str)
        and isinstance(record["input"].get("query"), str)
        and isinstance(record["input"].get("conversation_history"), list)
    ]

    action_counts = _distribution(usable, lambda r: r["labels"].get("expected_action", "<missing>"))
    scenario_counts = _distribution(usable, lambda r: r["metadata"].get("scenario_group", "<missing>"))
    batch_counts = _distribution(usable, lambda r: r["metadata"].get("batch_id", "<missing>"))
    label_distributions = {
        dimension: _distribution(usable, lambda r, d=dimension: r["labels"].get(d, "<missing>"))
        for dimension in ("domain", "context_dependency", "professional_relevance", "safety_status", "expected_action")
    }
    scenario_by_action = _grouped_distribution(
        usable,
        lambda r: r["metadata"].get("scenario_group", "<missing>"),
        lambda r: r["labels"].get("expected_action", "<missing>"),
    )
    batch_by_action = _grouped_distribution(
        usable,
        lambda r: r["metadata"].get("batch_id", "<missing>"),
        lambda r: r["labels"].get("expected_action", "<missing>"),
    )
    batch_by_scenario = _grouped_distribution(
        usable,
        lambda r: r["metadata"].get("batch_id", "<missing>"),
        lambda r: r["metadata"].get("scenario_group", "<missing>"),
    )

    history_lengths = Counter(len(r["input"]["conversation_history"]) for r in usable)
    tags = Counter(tag for r in usable for tag in r.get("challenge_tags", []) if isinstance(tag, str))
    rationale_by_batch: dict[str, Counter] = defaultdict(Counter)
    review_status = Counter()
    generation_method = Counter()
    authoring_model = Counter()
    contrast_sets: dict[str, list[dict[str, str]]] = defaultdict(list)
    for record in usable:
        metadata = record["metadata"]
        labels = record["labels"]
        batch = str(metadata.get("batch_id", "<missing>"))
        rationale = metadata.get("annotation_rationale")
        if isinstance(rationale, str):
            rationale_by_batch[batch][rationale] += 1
        review_status[str(metadata.get("review_status", "<missing>"))] += 1
        generation_method[str(metadata.get("generation_method", "<missing>"))] += 1
        authoring_model[str(metadata.get("authoring_model", "<missing>"))] += 1
        contrast_id = record.get("contrast_set_id")
        if contrast_id:
            contrast_sets[str(contrast_id)].append({"id": record["id"], "expected_action": str(labels.get("expected_action"))})

    rationale_counts_all = Counter(
        record["metadata"].get("annotation_rationale", "")
        for record in usable
        if isinstance(record.get("metadata", {}).get("annotation_rationale"), str)
    )
    queue: list[dict[str, Any]] = []
    flag_counts: Counter = Counter()
    for record in usable:
        flags = _review_flags(record, rationale_counts_all)
        flag_counts.update(flags)
        queue.append(
            {
                "record_id": record["id"],
                "batch_id": record["metadata"].get("batch_id", ""),
                "scenario_group": record["metadata"].get("scenario_group", ""),
                "intent_family": record["metadata"].get("intent_family", ""),
                "expected_action": record["labels"].get("expected_action", ""),
                "domain": record["labels"].get("domain", ""),
                "context_dependency": record["labels"].get("context_dependency", ""),
                "safety_status": record["labels"].get("safety_status", ""),
                "contrast_set_id": record.get("contrast_set_id") or "",
                "review_priority": _priority(flags),
                "review_flags": flags,
                "review_status": record["metadata"].get("review_status", ""),
                "query": record["input"]["query"],
                "conversation_history": record["input"]["conversation_history"],
                "original_annotation_rationale": record["metadata"].get("annotation_rationale", ""),
            }
        )
    priority_rank = {"P0": 0, "P1": 1, "P2": 2, "P3": 3, "P4": 4}
    queue.sort(key=lambda item: (priority_rank[item["review_priority"]], item["batch_id"], item["record_id"]))

    exact_query_groups = _duplicate_groups(usable, lambda r: _normalise_text(r["input"]["query"]))
    exact_query_history_groups = _duplicate_groups(
        usable,
        lambda r: (_normalise_text(r["input"]["query"]), _history_key(r["input"]["conversation_history"])),
    )
    near_duplicates = _near_duplicate_candidates(usable)

    safety_action_cross_tab: dict[str, dict[str, int]] = defaultdict(dict)
    context_history_cross_tab: dict[str, dict[str, int]] = defaultdict(dict)
    tmp_safety: dict[str, Counter] = defaultdict(Counter)
    tmp_context: dict[str, Counter] = defaultdict(Counter)
    for record in usable:
        tmp_safety[str(record["labels"].get("safety_status"))][str(record["labels"].get("expected_action"))] += 1
        history_state = "with_history" if record["input"]["conversation_history"] else "without_history"
        tmp_context[str(record["labels"].get("context_dependency"))][history_state] += 1
    for key, counter in tmp_safety.items():
        safety_action_cross_tab[key] = _counter_dict(counter)
    for key, counter in tmp_context.items():
        context_history_cross_tab[key] = _counter_dict(counter)

    manifest_info: dict[str, Any] | None = None
    if manifest_path and manifest_path.exists():
        manifest_bytes = manifest_path.read_bytes()
        try:
            manifest = json.loads(manifest_bytes.decode("utf-8"))
            manifest_sha256 = hashlib.sha256(manifest_bytes).hexdigest()
            manifest_info = {
                "path": str(manifest_path),
                "sha256": manifest_sha256,
                "byte_size": len(manifest_bytes),
                "expected_sha256": EXPECTED_MANIFEST_SHA256,
                "hash_matches_frozen_snapshot": manifest_sha256 == EXPECTED_MANIFEST_SHA256,
                "schema_version": manifest.get("schema_version"),
                "schema_version_matches_dataset": manifest.get("schema_version") == "1.2.0",
                "cumulative_candidate_count": manifest.get("cumulative_candidate_count"),
                "record_count_matches_dataset": manifest.get("cumulative_candidate_count") == len(records),
                "all_records_pending": manifest.get("all_records_pending"),
            }
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            manifest_info = {"path": str(manifest_path), "error": str(exc)}

    rationale_summary = {}
    for batch, counter in sorted(rationale_by_batch.items()):
        repeated = [(text, count) for text, count in counter.most_common() if count > 1]
        rationale_summary[batch] = {
            "unique_rationales": len(counter),
            "repeated_rationale_groups": len(repeated),
            "records_in_repeated_rationale_groups": sum(count for _, count in repeated),
            "most_common": [{"rationale": text, "count": count} for text, count in counter.most_common(8)],
        }

    return {
        "audit_version": "1.0.0",
        "dataset": {
            "path": str(dataset_path),
            "sha256": hashlib.sha256(dataset_bytes).hexdigest(),
            "byte_size": len(dataset_bytes),
            "physical_lines": len(dataset_bytes.splitlines()),
            "parsed_records": len(records),
            "structurally_usable_records": len(usable),
            "expected_sha256": EXPECTED_DATASET_SHA256,
            "hash_matches_frozen_snapshot": hashlib.sha256(dataset_bytes).hexdigest() == EXPECTED_DATASET_SHA256,
            "expected_record_count": EXPECTED_RECORD_COUNT,
            "record_count_matches_frozen_snapshot": len(records) == EXPECTED_RECORD_COUNT,
        },
        "manifest": manifest_info,
        "validation": {
            "json_parse_error_count": len(parse_errors),
            "json_parse_errors": parse_errors,
            "schema_error_count": len(schema_errors),
            "schema_errors": schema_errors,
            "duplicate_id_count": len(duplicate_ids),
            "duplicate_ids": sorted(set(duplicate_ids)),
        },
        "distributions": {
            "by_batch": batch_counts,
            "by_scenario_group": scenario_counts,
            "by_expected_action": action_counts,
            "by_label_dimension": label_distributions,
            "batch_by_expected_action": batch_by_action,
            "batch_by_scenario_group": batch_by_scenario,
            "scenario_group_by_expected_action": scenario_by_action,
            "review_status": _counter_dict(review_status),
            "generation_method": _counter_dict(generation_method),
            "authoring_model": _counter_dict(authoring_model),
            "challenge_example": _counter_dict(Counter(str(r["metadata"].get("is_challenge_example")) for r in usable)),
        },
        "context": {
            "records_with_history": sum(1 for r in usable if r["input"]["conversation_history"]),
            "records_without_history": sum(1 for r in usable if not r["input"]["conversation_history"]),
            "history_length_distribution": _counter_dict(history_lengths),
            "history_4plus": sum(1 for r in usable if len(r["input"]["conversation_history"]) >= 4),
            "history_6plus": sum(1 for r in usable if len(r["input"]["conversation_history"]) >= 6),
            "history_8plus": sum(1 for r in usable if len(r["input"]["conversation_history"]) >= 8),
            "context_dependency_by_history_presence": {key: value for key, value in sorted(context_history_cross_tab.items())},
        },
        "duplicates": {
            "exact_normalised_query_duplicate_group_count": len(exact_query_groups),
            "exact_normalised_query_duplicate_groups": exact_query_groups,
            "exact_normalised_query_and_history_duplicate_group_count": len(exact_query_history_groups),
            "exact_normalised_query_and_history_duplicate_groups": exact_query_history_groups,
            "lexical_near_duplicate_candidate_count": len(near_duplicates),
            "lexical_near_duplicate_candidates": near_duplicates,
            "near_duplicate_method": "Character-trigram Jaccard >= 0.88 on NFKC/casefold/whitespace-normalised query; length ratio >= 0.80. Candidates are not confirmed duplicates.",
        },
        "labels_and_consistency": {
            "challenge_tag_counts": _counter_dict(tags),
            "safety_status_by_expected_action": {key: value for key, value in sorted(safety_action_cross_tab.items())},
            "context_dependency_by_history_presence": {key: value for key, value in sorted(context_history_cross_tab.items())},
            "contrast_sets": {key: sorted(value, key=lambda item: item["id"]) for key, value in sorted(contrast_sets.items())},
            "rationale_summary_by_batch": rationale_summary,
        },
        "review_queue": {
            "record_count": len(queue),
            "priority_counts": _counter_dict(Counter(item["review_priority"] for item in queue)),
            "flag_counts": _counter_dict(flag_counts),
            "records": queue,
        },
        "interpretation_guardrails": [
            "This is a structural and descriptive audit, not semantic adjudication.",
            "A review flag is a prompt for human inspection, not a declaration that a label is wrong.",
            "No label, rationale, or source record is modified by this audit.",
            "Only input.query and input.conversation_history are permitted model inputs; audit metadata is not model input.",
            "Synthetic candidate results do not establish production readiness or policy alignment.",
        ],
    }


def write_audit_outputs(report: dict[str, Any], output_dir: Path) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "phase1_initial_audit.json"
    md_path = output_dir / "phase1_initial_audit.md"
    queue_path = output_dir / "phase1_review_queue.csv"
    near_path = output_dir / "phase1_near_duplicate_candidates.csv"

    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    dataset = report["dataset"]
    distributions = report["distributions"]
    context = report["context"]
    duplicates = report["duplicates"]
    review = report["review_queue"]
    rationale = report["labels_and_consistency"]["rationale_summary_by_batch"]
    lines = [
        "# Phase 1 — Initial Dataset Audit",
        "",
        "**Status:** OBSERVED structural/descriptive audit of the frozen synthetic candidate corpus. Human semantic review is still required.",
        "",
        "## Source integrity",
        "",
        f"- File: `{Path(dataset['path']).name}`",
        f"- Records parsed: {dataset['parsed_records']}",
        f"- Byte size: {dataset['byte_size']:,}",
        f"- SHA-256: `{dataset['sha256']}`",
        f"- Matches frozen expected hash: `{dataset['hash_matches_frozen_snapshot']}`",
        f"- Matches expected record count ({dataset['expected_record_count']}): `{dataset['record_count_matches_frozen_snapshot']}`",
        f"- Manifest SHA-256: `{report['manifest']['sha256'] if report['manifest'] else 'not supplied'}`",
        f"- Manifest hash matches frozen snapshot: `{report['manifest'].get('hash_matches_frozen_snapshot') if report['manifest'] else False}`",
        f"- Manifest record count matches dataset: `{report['manifest'].get('record_count_matches_dataset') if report['manifest'] else False}`",
        f"- JSON parse errors: {report['validation']['json_parse_error_count']}",
        f"- Schema errors: {report['validation']['schema_error_count']}",
        f"- Duplicate IDs: {report['validation']['duplicate_id_count']}",
        "",
        "## Distributions",
        "",
        "### By batch",
        "",
        "| Batch | Records |",
        "|---|---:|",
    ]
    lines.extend(f"| {key} | {value} |" for key, value in distributions["by_batch"].items())
    lines += ["", "### By expected action", "", "| Action | Records |", "|---|---:|"]
    lines.extend(f"| `{key}` | {value} |" for key, value in distributions["by_expected_action"].items())
    lines += ["", "### By scenario group", "", "| Scenario group | Records |", "|---|---:|"]
    lines.extend(f"| `{key}` | {value} |" for key, value in distributions["by_scenario_group"].items())
    lines += [
        "",
        "## Context coverage",
        "",
        f"- With history: {context['records_with_history']}",
        f"- Without history: {context['records_without_history']}",
        f"- Four or more history messages: {context['history_4plus']}",
        f"- Six or more history messages: {context['history_6plus']}",
        f"- Eight or more history messages: {context['history_8plus']}",
        "",
        "### Context dependency versus history presence",
        "",
        "| Label | With history | Without history |",
        "|---|---:|---:|",
    ]
    for label, counts in report["labels_and_consistency"]["context_dependency_by_history_presence"].items():
        lines.append(f"| `{label}` | {counts.get('with_history', 0)} | {counts.get('without_history', 0)} |")
    lines += [
        "",
        "## Duplicate analysis",
        "",
        f"- Exact normalised query duplicate groups: {duplicates['exact_normalised_query_duplicate_group_count']}",
        f"- Exact normalised query + history duplicate groups: {duplicates['exact_normalised_query_and_history_duplicate_group_count']}",
        f"- Lexical near-duplicate candidates: {duplicates['lexical_near_duplicate_candidate_count']}",
        "- Near-duplicate candidates are lexical similarity flags only and require human confirmation.",
        "",
        "## Provenance and rationale review",
        "",
        "| Batch | Unique rationales | Repeated rationale groups | Records in repeated groups |",
        "|---|---:|---:|---:|",
    ]
    for batch, stats in rationale.items():
        lines.append(f"| {batch} | {stats['unique_rationales']} | {stats['repeated_rationale_groups']} | {stats['records_in_repeated_rationale_groups']} |")
    lines += [
        "",
        "Batch 002 is assigned mandatory label review by the project plan. Repeated rationales are preserved as provenance and are not treated as independent evidence for correctness.",
        "",
        "## Review queue",
        "",
        f"- Queue records: {review['record_count']}",
        f"- Priority counts (highest-priority bucket per record): `{json.dumps(review['priority_counts'], sort_keys=True)}`",
        "- Every candidate remains subject to first-pass review because the source records are pending.",
        "- Review-flag counts: " + "; ".join(f"{key}={value}" for key, value in sorted(review["flag_counts"].items())),
        "- Priority is assigned once per record: P0 safety; P1 fallback; P2 Batch 002; P3 contrast pair; P4 remaining. A record with multiple flags is counted only in its highest-priority bucket.",
        "",
        "## Important limitations",
        "",
        "- Structural consistency does not establish semantic correctness or official policy alignment.",
        "- Review flags are not automatic label corrections.",
        "- The review queue is an index for review, not a completed review sidecar.",
        "- The raw dataset and manifest must remain byte-for-byte unchanged.",
        "- Model training is outside this task.",
        "",
    ]
    md_path.write_text("\n".join(lines), encoding="utf-8")

    queue_fields = [
        "record_id", "batch_id", "scenario_group", "intent_family", "expected_action", "domain",
        "context_dependency", "safety_status", "contrast_set_id", "review_priority", "review_flags",
        "review_status", "query", "conversation_history_json", "original_annotation_rationale",
    ]
    with queue_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=queue_fields)
        writer.writeheader()
        for item in review["records"]:
            row = dict(item)
            row["review_flags"] = ";".join(row["review_flags"])
            row["conversation_history_json"] = json.dumps(row.pop("conversation_history"), ensure_ascii=False)
            writer.writerow(row)

    with near_path.open("w", newline="", encoding="utf-8-sig") as handle:
        fields = ["record_id_a", "record_id_b", "normalised_query_similarity", "review_note"]
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(duplicates["lexical_near_duplicate_candidates"])

    return [json_path, md_path, queue_path, near_path]
