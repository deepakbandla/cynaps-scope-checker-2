"""Read only development partitions of the immutable exploratory release."""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path
from typing import Any

from scope_checker.data.grouping import EXPECTED_DATASET_SHA256, EXPECTED_RECORD_COUNT, sha256_bytes
from scope_checker.data.schema import validate_record

# The assignment digest covers the committed UTF-8 BOM and LF representation.
SPLIT_SHA256 = "0995c3f0bbcedc1353ce3bc511b4ce1df130990d6ec0c00424e52680ba766a72"
# Match only the fixed header of this byte-pinned JSONL, never search user text.
_HEADER = re.compile(rb'^\{"schema_version":"1\.2\.0","id":"([A-Za-z0-9_-]+)"')


def _read_assignments(data: bytes, *, validation_only: bool, train_only: bool = False) -> dict[str, dict[str, str]]:
    """The pinned CSV has one line per ID and three unquoted index columns."""
    if validation_only and train_only:
        raise ValueError("Conflicting partition filters")
    allowed = {"train", "validation"}
    if validation_only:
        allowed.remove("train")
    if train_only:
        allowed.remove("validation")
    header, *lines = data.splitlines()
    columns = header.decode("utf-8-sig").split(",")
    groups: dict[str, str] = {}
    by_id: dict[str, dict[str, str]] = {}
    for line in lines:
        record_id, group, split = (value.decode("ascii") for value in line.split(b",", 3)[:3])
        if record_id in by_id:
            raise ValueError("Duplicate assignment")
        if split not in {"train", "validation", "locked_test"}:
            raise ValueError("Unexpected split")
        if groups.setdefault(group, split) != split:
            raise ValueError("Group crosses split boundaries")
        if split not in allowed:
            by_id[record_id] = {"split": split}
            continue
        row = dict(zip(columns, next(csv.reader([line.decode("utf-8")])), strict=True))
        eligible = "false" if row["expected_action"] == "safety_handling" else "true"
        if row["exploratory_baseline_eligible"] != eligible:
            raise ValueError("Incorrect eligibility")
        by_id[record_id] = row
    return by_id


def load_experiment_records(
    dataset: Path, splits: Path, *, validation_only: bool = False, train_only: bool = False,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, str]]]:
    """Hash opaque bytes before selection. Decode JSON only for requested rows."""
    raw = dataset.read_bytes()
    if sha256_bytes(raw) != EXPECTED_DATASET_SHA256:
        raise ValueError("Frozen dataset hash mismatch")
    csv_bytes = splits.read_bytes().replace(b"\r\n", b"\n")
    if sha256_bytes(csv_bytes) != SPLIT_SHA256:
        raise ValueError("Frozen split hash mismatch")
    index = _read_assignments(csv_bytes, validation_only=validation_only, train_only=train_only)
    if len(index) != EXPECTED_RECORD_COUNT:
        raise ValueError("Unexpected assignment count")

    records = []
    selected = {}
    for line in raw.splitlines():
        match = _HEADER.match(line)
        if not match:
            raise ValueError("Invalid record header")
        record_id = match[1].decode("ascii")
        assignment = index.pop(record_id, None)
        if assignment is None:
            raise ValueError("Duplicate or unassigned record")
        if "expected_action" not in assignment:  # Only index columns were read
            continue
        record = json.loads(line)
        validate_record(record)
        if record["id"] != record_id or record["labels"]["expected_action"] != assignment["expected_action"]:
            raise ValueError("Assignment snapshot mismatch")
        selected[record_id] = assignment
        records.append(record)
    if index:
        raise ValueError("Missing source records")
    return records, selected
