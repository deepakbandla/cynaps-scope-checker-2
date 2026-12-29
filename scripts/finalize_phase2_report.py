from __future__ import annotations

import json
from pathlib import Path

REPORT_PATH = Path("reports/baselines/phase2_baseline_v0.2.json")
EXPECTED_DATASET_SHA256 = (
    "15519b39a1226f6013b3a6f15f605ea3af02df9189022bc734699decec213093"
)


def main() -> None:
    if not REPORT_PATH.is_file():
        raise SystemExit(f"Missing report: {REPORT_PATH}")

    report = json.loads(REPORT_PATH.read_text(encoding="utf-8"))

    if report.get("source_dataset_sha256") != EXPECTED_DATASET_SHA256:
        raise SystemExit("Dataset hash mismatch; refusing to modify report metadata.")

    if report.get("status") != "EXPLORATORY_BASELINES_ONLY_UNREVIEWED_SYNTHETIC_LABELS":
        raise SystemExit("Unexpected report status; refusing to modify report metadata.")

    if report.get("locked_test", {}).get("records_evaluated") != 0:
        raise SystemExit("Locked test is not sealed; refusing to finalize this report.")

    if report.get("task") != "Three-class expected_action classification; safety_handling excluded.":
        raise SystemExit("Unexpected task scope; refusing to modify report metadata.")

    report["report_version"] = "0.2.0"

    REPORT_PATH.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Updated report metadata: {REPORT_PATH}")
    print("report_version: 0.2.0")
    print("Dataset, status, task scope and locked-test safeguards verified.")


if __name__ == "__main__":
    main()
