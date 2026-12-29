from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scope_checker.models.baseline import run_exploratory_baselines


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Phase 2 dummy, TF-IDF/logistic and TF-IDF/LinearSVC baselines.")
    parser.add_argument("--dataset", type=Path, default=ROOT / "data/raw/cynaps_batches_001_002_003_004_v1.2.0.jsonl")
    parser.add_argument("--splits", type=Path, default=ROOT / "data/splits/split_assignments_v0.1.csv")
    parser.add_argument("--split-report", type=Path, default=ROOT / "reports/data_audit/phase2_split_report_v0.1.json")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "reports/baselines")
    parser.add_argument("--model", type=Path, default=ROOT / "models/phase2_tfidf_v0.1.joblib")
    parser.add_argument("--svm-model", type=Path, default=ROOT / "models/phase2_tfidf_linear_svc_v0.1.joblib")
    parser.add_argument("--seed", type=int, default=20261229)
    args = parser.parse_args()

    result = run_exploratory_baselines(
        dataset_path=args.dataset,
        split_assignments_path=args.splits,
        split_report_path=args.split_report,
        output_dir=args.output_dir,
        model_path=args.model,
        svm_model_path=args.svm_model,
        random_seed=args.seed,
    )
    print("PHASE 2 EXPLORATORY BASELINES COMPLETE")
    print(f"Training records: {result['training']['records']}")
    print(f"Validation records: {result['validation']['records']}")
    print(f"Locked test: {result['locked_test']['status']}")
    print("\nValidation metrics:")
    for name, metrics in result["baselines"].items():
        print(
            f"{name}: accuracy={metrics['accuracy']:.4f}, "
            f"macro_f1={metrics['macro_f1']:.4f}, "
            f"balanced_accuracy={metrics['balanced_accuracy']:.4f}"
        )
    print(f"Reports: {args.output_dir}")
    print(f"TF-IDF + Logistic Regression model: {args.model}")
    print(f"TF-IDF + LinearSVC model: {args.svm_model}")
    print("STATUS: EXPLORATORY ONLY; UNREVIEWED SYNTHETIC LABELS; SAFETY CLASS EXCLUDED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
