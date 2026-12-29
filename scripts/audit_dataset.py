"""Run the read-only Phase 1 audit against the frozen candidate dataset."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from scope_checker.data.audit import audit_dataset, write_audit_outputs  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset",
        type=Path,
        default=ROOT / "data" / "raw" / "cynaps_batches_001_002_003_004_v1.2.0.jsonl",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=ROOT / "data" / "raw" / "cynaps_batches_001_002_003_004_manifest.json",
    )
    parser.add_argument("--output-dir", type=Path, default=ROOT / "reports" / "data_audit")
    args = parser.parse_args()

    if not args.dataset.is_file():
        parser.error(f"Dataset not found: {args.dataset}")
    if not args.manifest.is_file():
        parser.error(f"Manifest not found: {args.manifest}")
    report = audit_dataset(args.dataset, args.manifest)
    outputs = write_audit_outputs(report, args.output_dir)

    print("PHASE 1 DATA AUDIT COMPLETE")
    print(f"Parsed records: {report['dataset']['parsed_records']}")
    print(f"Dataset SHA-256: {report['dataset']['sha256']}")
    print(f"Hash matches frozen snapshot: {report['dataset']['hash_matches_frozen_snapshot']}")
    print(f"Manifest SHA-256: {report['manifest']['sha256'] if report['manifest'] else 'MISSING'}")
    print(f"Manifest hash matches frozen snapshot: {report['manifest'].get('hash_matches_frozen_snapshot') if report['manifest'] else False}")
    print(f"JSON parse errors: {report['validation']['json_parse_error_count']}")
    print(f"Schema errors: {report['validation']['schema_error_count']}")
    print(f"Duplicate IDs: {report['validation']['duplicate_id_count']}")
    print(f"Exact query duplicate groups: {report['duplicates']['exact_normalised_query_duplicate_group_count']}")
    print(f"Exact query+history duplicate groups: {report['duplicates']['exact_normalised_query_and_history_duplicate_group_count']}")
    print(f"Near-duplicate candidates: {report['duplicates']['lexical_near_duplicate_candidate_count']}")
    print(f"Review queue records: {report['review_queue']['record_count']}")
    print(f"Review priorities: {report['review_queue']['priority_counts']}")
    print("Outputs:")
    for output in outputs:
        print(f"  {output.relative_to(ROOT) if output.is_relative_to(ROOT) else output}")

    integrity_ok = (
        report["dataset"]["hash_matches_frozen_snapshot"]
        and report["dataset"]["record_count_matches_frozen_snapshot"]
        and report["manifest"] is not None
        and report["manifest"].get("hash_matches_frozen_snapshot") is True
        and report["manifest"].get("record_count_matches_dataset") is True
        and report["validation"]["json_parse_error_count"] == 0
        and report["validation"]["schema_error_count"] == 0
        and report["validation"]["duplicate_id_count"] == 0
    )
    if not integrity_ok:
        print("AUDIT STATUS: REVIEW REQUIRED — integrity/schema checks did not all pass")
        return 1
    print("AUDIT STATUS: STRUCTURAL CHECKS PASS; SEMANTIC REVIEW STILL REQUIRED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
