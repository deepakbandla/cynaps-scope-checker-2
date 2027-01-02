"""Deterministic group-aware train/validation/locked-test assignment."""
from __future__ import annotations

import math
import random
from collections import Counter, defaultdict
from typing import Any

SPLIT_NAMES = ("train", "validation", "locked_test")
DEFAULT_RATIOS = {"train": 0.70, "validation": 0.15, "locked_test": 0.15}


def assign_group_splits(
    records: list[dict[str, Any]],
    group_rows: list[dict[str, str]],
    seed: int = 20261229,
    ratios: dict[str, float] | None = None,
) -> dict[str, str]:
    """Assign whole groups using deterministic greedy size/class balancing.

    The objective is approximate stratification. Group integrity is absolute;
    exact percentages and exact class balance are secondary.
    """
    ratios = DEFAULT_RATIOS if ratios is None else ratios
    if set(ratios) != set(SPLIT_NAMES) or any(
        isinstance(value, bool) or not isinstance(value, (int, float))
        or not math.isfinite(value) or value <= 0 for value in ratios.values()
    ):
        raise ValueError("ratios must define positive train, validation and locked_test values")
    total_ratio = sum(ratios.values())
    if not math.isfinite(total_ratio):
        raise ValueError("Invalid total ratio")
    ratios = {key: value / total_ratio for key, value in ratios.items()}

    record_to_group = {row["record_id"]: row["split_group_id"] for row in group_rows}
    if len(group_rows) != len(records) or any(
        not isinstance(group, str) or not group.strip() for group in record_to_group.values()
    ):
        raise ValueError("Expected one nonblank group per record")
    if len(set(record_to_group.values())) < len(SPLIT_NAMES):
        raise ValueError("At least three groups required")
    if len(record_to_group) != len(records) or set(record_to_group) != {r["id"] for r in records}:
        raise ValueError("Grouping map must cover the dataset exactly once")

    group_members: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        group_members[record_to_group[record["id"]]].append(record)

    classes = sorted({record["labels"]["expected_action"] for record in records})
    total_n = len(records)
    total_class = Counter(record["labels"]["expected_action"] for record in records)
    target_n = {name: total_n * ratios[name] for name in SPLIT_NAMES}
    target_class = {
        name: {label: total_class[label] * ratios[name] for label in classes}
        for name in SPLIT_NAMES
    }
    current_n = Counter()
    current_class = {name: Counter() for name in SPLIT_NAMES}
    assigned: dict[str, str] = {}

    rng = random.Random(seed)
    group_items = list(group_members.items())
    rng.shuffle(group_items)
    tie_order = {group_id: index for index, (group_id, _) in enumerate(group_items)}
    # Largest and most class-concentrated groups are assigned first; seeded
    # shuffled order resolves otherwise equal-priority groups reproducibly.
    group_items.sort(
        key=lambda item: (
            -len(item[1]),
            -max(Counter(r["labels"]["expected_action"] for r in item[1]).values()),
            tie_order[item[0]],
        )
    )

    def global_objective(candidate_split: str, members: list[dict[str, Any]]) -> float:
        """Score the whole three-way allocation after a hypothetical placement."""
        total_cost = 0.0
        incoming = Counter(r["labels"]["expected_action"] for r in members)
        for split_name in SPLIT_NAMES:
            proposed_n = current_n[split_name] + (len(members) if split_name == candidate_split else 0)
            size_cost = ((proposed_n - target_n[split_name]) / max(target_n[split_name], 1)) ** 2
            proposed_counts = current_class[split_name].copy()
            if split_name == candidate_split:
                proposed_counts.update(incoming)
            class_cost = sum(
                ((proposed_counts[label] - target_class[split_name][label]) /
                 max(target_class[split_name][label], 1)) ** 2
                for label in classes
            )
            total_cost += size_cost + class_cost
        return total_cost

    for group_id, members in group_items:
        candidates = sorted(SPLIT_NAMES, key=lambda name: (global_objective(name, members), name))
        chosen = candidates[0]
        assigned[group_id] = chosen
        current_n[chosen] += len(members)
        current_class[chosen].update(r["labels"]["expected_action"] for r in members)

    # Every partition must exist. If greedy allocation misses one, move the
    # smallest group from the largest partition, preserving group integrity.
    for missing in [name for name in SPLIT_NAMES if name not in assigned.values()]:
        counts = Counter(assigned.values())
        donor = max(SPLIT_NAMES, key=lambda name: counts[name])
        donor_groups = [gid for gid, split in assigned.items() if split == donor]
        if not donor_groups:
            raise ValueError("Unable to populate all split partitions")
        moved = min(donor_groups, key=lambda gid: (len(group_members[gid]), gid))
        assigned[moved] = missing

    return {record_id: assigned[group_id] for record_id, group_id in record_to_group.items()}


def build_split_rows(
    records: list[dict[str, Any]],
    group_rows: list[dict[str, str]],
    assignments: dict[str, str],
) -> list[dict[str, str]]:
    groups = {row["record_id"]: row for row in group_rows}
    rows: list[dict[str, str]] = []
    for record in sorted(records, key=lambda item: item["id"]):
        group = groups[record["id"]]
        action = record["labels"]["expected_action"]
        rows.append({
            "record_id": record["id"],
            "split_group_id": group["split_group_id"],
            "split": assignments[record["id"]],
            "expected_action": action,
            "exploratory_baseline_eligible": "false" if action == "safety_handling" else "true",
            "baseline_exclusion_reason": "unreviewed_safety_sensitive_label" if action == "safety_handling" else "",
            "scenario_group": record["metadata"]["scenario_group"],
        })
    return rows


def summarize_splits(rows: list[dict[str, str]]) -> dict[str, Any]:
    summary: dict[str, Any] = {}
    for split in SPLIT_NAMES:
        selected = [row for row in rows if row["split"] == split]
        actions = Counter(row["expected_action"] for row in selected)
        summary[split] = {
            "records": len(selected),
            "groups": len({row["split_group_id"] for row in selected}),
            "action_counts": dict(sorted(actions.items())),
            "exploratory_baseline_records": sum(row["exploratory_baseline_eligible"] == "true" for row in selected),
            "safety_handling_excluded": sum(row["expected_action"] == "safety_handling" for row in selected),
        }
    return summary
