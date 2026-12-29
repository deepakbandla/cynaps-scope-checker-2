from __future__ import annotations

import argparse
from pathlib import Path

from scope_checker.data.review import prepare_review_artifacts

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Create blinded Phase 1 review packets and a separate review sidecar."
    )
    parser.add_argument(
        "--dataset",
        type=Path,
        default=ROOT / "data" / "raw" / "cynaps_batches_001_002_003_004_v1.2.0.jsonl",
    )
    parser.add_argument("--output-dir", type=Path, default=ROOT / "data" / "review")
    parser.add_argument(
        "--report-dir", type=Path, default=ROOT / "reports" / "data_audit"
    )
    parser.add_argument("--double-review-fraction", type=float, default=0.20)
    parser.add_argument("--seed", type=int, default=20261229)
    args = parser.parse_args()

    result = prepare_review_artifacts(
        dataset_path=args.dataset,
        output_dir=args.output_dir,
        report_dir=args.report_dir,
        double_review_fraction=args.double_review_fraction,
        seed=args.seed,
    )
    print("PHASE 1 REVIEW PLAN GENERATED")
    print(f"Source records: {result['record_count']}")
    print(f"First-pass assignments: {result['first_pass_assignments']}")
    print(f"Stratified second-pass target: {result['stratified_second_pass_target']}")
    print(f"Second-pass assignments including mandatory cases: {result['second_pass_assignments']}")
    print(f"Actual second-pass fraction: {result['second_pass_fraction']:.1%}")
    print(f"Joint strata: {result['joint_strata']}")
    print(f"Dataset SHA-256: {result['dataset_sha256']}")
    print("Outputs:")
    for key in (
        "sidecar_path", "assignments_path", "round1_packet_path",
        "round2_packet_path", "report_path",
    ):
        print(f"  {result[key]}")
    print("STATUS: PLAN GENERATED; NO HUMAN REVIEWS HAVE BEEN COMPLETED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
