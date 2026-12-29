"""Verify immutable v1.2.0 candidate dataset and manifest snapshots."""

from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
DATASET = RAW_DIR / "cynaps_batches_001_002_003_004_v1.2.0.jsonl"
MANIFEST = RAW_DIR / "cynaps_batches_001_002_003_004_manifest.json"

EXPECTED_DATASET_SHA256 = "15519b39a1226f6013b3a6f15f605ea3af02df9189022bc734699decec213093"
EXPECTED_DATASET_BYTES = 1_126_353
EXPECTED_RECORDS = 1_017
EXPECTED_MANIFEST_SHA256 = "0e6acb6344d409f753d44e36335d9fe1155825469099f9d2e0016374634bf8e7"
EXPECTED_MANIFEST_BYTES = 19506

sys.path.insert(0, str(ROOT / "src"))
from scope_checker.data.schema import validate_records  # noqa: E402


def verify_file(path: Path, expected_sha256: str, expected_bytes: int) -> bytes:
    if not path.is_file():
        raise ValueError(f"required file not found: {path}")
    raw = path.read_bytes()
    actual_hash = hashlib.sha256(raw).hexdigest()
    if len(raw) != expected_bytes:
        raise ValueError(
            f"byte-size mismatch for {path.name}: expected {expected_bytes}, got {len(raw)}"
        )
    if actual_hash != expected_sha256:
        raise ValueError(
            f"SHA-256 mismatch for {path.name}: expected {expected_sha256}, got {actual_hash}"
        )
    return raw


def main() -> int:
    try:
        manifest_bytes = verify_file(
            MANIFEST, EXPECTED_MANIFEST_SHA256, EXPECTED_MANIFEST_BYTES
        )
        manifest = json.loads(manifest_bytes.decode("utf-8"))
        if manifest.get("schema_version") != "1.2.0":
            raise ValueError("manifest schema_version must be '1.2.0'")
        if manifest.get("cumulative_candidate_count") != EXPECTED_RECORDS:
            raise ValueError("manifest cumulative_candidate_count mismatch")
        if manifest.get("all_records_pending") is not True:
            raise ValueError("manifest must declare all_records_pending=true")

        dataset_bytes = verify_file(
            DATASET, EXPECTED_DATASET_SHA256, EXPECTED_DATASET_BYTES
        )
        records = []
        actions: Counter[str] = Counter()
        for line_number, line in enumerate(
            dataset_bytes.decode("utf-8").splitlines(), start=1
        ):
            if not line.strip():
                raise ValueError(f"blank JSONL line at {line_number}")
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid JSON on line {line_number}: {exc}") from exc
            records.append(record)
            if isinstance(record, dict) and isinstance(record.get("labels"), dict):
                actions[str(record["labels"].get("expected_action"))] += 1

        validated = validate_records(records)
        if validated != EXPECTED_RECORDS:
            raise ValueError(
                f"expected {EXPECTED_RECORDS} records, found {validated}"
            )

        expected_actions = {
            "allow": 484,
            "out_of_scope": 217,
            "fallback": 214,
            "safety_handling": 102,
        }
        if dict(actions) != expected_actions:
            raise ValueError(
                f"expected-action distribution mismatch: {dict(actions)}"
            )

    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        print(f"DATASET INTEGRITY: FAIL\nERROR: {exc}", file=sys.stderr)
        return 1

    print("DATASET INTEGRITY: PASS")
    print(f"Dataset: {DATASET.relative_to(ROOT)}")
    print(f"Dataset SHA-256: {EXPECTED_DATASET_SHA256}")
    print(f"Dataset bytes: {EXPECTED_DATASET_BYTES}")
    print(f"Validated records: {validated}")
    print(f"Manifest: {MANIFEST.relative_to(ROOT)}")
    print(f"Manifest SHA-256: {EXPECTED_MANIFEST_SHA256}")
    print(f"Manifest bytes: {EXPECTED_MANIFEST_BYTES}")
    print("Expected-action counts:")
    for action, count in expected_actions.items():
        print(f"  {action}: {count}")
    print("NOTE: structural validity does not establish semantic or policy correctness.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
