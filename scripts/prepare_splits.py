from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scope_checker.data.grouping import build_semantic_group_map, load_frozen_records
from scope_checker.data.splitting import assign_group_splits, build_split_rows, summarize_splits


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        raise ValueError(f"Refusing to write empty CSV: {path}")
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, lineterminator="\n", fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build provisional semantic groups and group-aware splits.")
    parser.add_argument("--dataset", type=Path, default=ROOT / "data/raw/cynaps_batches_001_002_003_004_v1.2.0.jsonl")
    parser.add_argument("--output", type=Path, default=ROOT / "data/splits")
    parser.add_argument("--report", type=Path, default=ROOT / "reports/data_audit/phase2_split_report_v0.1.json")
    parser.add_argument("--seed", type=int, default=20261229)
    args = parser.parse_args()

    records, digest = load_frozen_records(args.dataset)
    group_rows = build_semantic_group_map(records)
    assignments = assign_group_splits(records, group_rows, seed=args.seed)
    split_rows = build_split_rows(records, group_rows, assignments)

    group_path = args.output / "semantic_group_map_v0.1.csv"
    split_path = args.output / "split_assignments_v0.1.csv"
    write_csv(group_path, group_rows)
    write_csv(split_path, split_rows)

    groups = Counter(row["split_group_id"] for row in group_rows)
    report = {
        "report_version": "0.1.0",
        "status": "PROVISIONAL_EXPLORATORY_SPLITS",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_dataset": str(args.dataset.relative_to(ROOT)) if args.dataset.is_relative_to(ROOT) else str(args.dataset),
        "source_sha256": digest,
        "source_record_count": len(records),
        "random_seed": args.seed,
        "target_split_ratios": {"train": 0.70, "validation": 0.15, "locked_test": 0.15},
        "grouping_method": {
            "hard_links": ["repeated intent_cluster_id", "repeated lineage_root_id", "repeated seed_id", "repeated generation_family", "repeated conversation_id", "contrast_set_id", "exact normalized query", "exact normalized query plus ordered role-marked history"],
            "excluded_broad_field": "intent_family",
            "caveat": "Existing intent_cluster_id is only one signal; grouping remains provisional and should be manually inspected. No embedding-based semantic review has been performed.",
        },
        "group_count": len(groups),
        "multi_record_group_count": sum(size > 1 for size in groups.values()),
        "largest_group_size": max(groups.values(), default=0),
        "split_summary": summarize_splits(split_rows),
        "label_status": "All labels remain unreviewed synthetic annotations.",
        "baseline_scope": {
            "eligible_actions": ["allow", "out_of_scope", "fallback"],
            "excluded_action": "safety_handling",
            "reason": "Do not train a safety-sensitive action head using unreviewed synthetic safety labels.",
            "auxiliary_dimensions": "Deferred because no labels have completed review.",
        },
        "locked_test_handling": "The locked_test partition must not be used for model selection, threshold tuning, or iterative development.",
        "artifacts": [
            path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else path.as_posix()
            for path in (group_path, split_path)
        ],
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Integrity assertions: no group crosses splits; every source record occurs once.
    group_splits: dict[str, set[str]] = {}
    for row in split_rows:
        group_splits.setdefault(row["split_group_id"], set()).add(row["split"])
    if any(len(values) != 1 for values in group_splits.values()):
        raise AssertionError("A semantic group crossed split boundaries")
    if len(split_rows) != len(records) or len({row["record_id"] for row in split_rows}) != len(records):
        raise AssertionError("Split assignment does not cover every source record exactly once")

    print("PHASE 2 GROUPING AND SPLITS GENERATED")
    print(f"Source records: {len(records)}")
    print(f"Semantic groups: {len(groups)}")
    print(f"Multi-record groups: {sum(size > 1 for size in groups.values())}")
    print(f"Largest group: {max(groups.values(), default=0)}")
    for name, values in report["split_summary"].items():
        print(f"{name}: {values['records']} records / {values['groups']} groups; safety excluded from baseline: {values['safety_handling_excluded']}")
    print(f"Dataset SHA-256: {digest}")
    print(f"Outputs: {group_path}, {split_path}, {args.report}")
    print("STATUS: PROVISIONAL GROUPING; SPLIT INTEGRITY CHECKS PASS; LABELS UNREVIEWED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
