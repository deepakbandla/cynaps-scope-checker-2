"""All mutations are in-memory fixtures. No generated output is review evidence."""
import json
from pathlib import Path
import subprocess
import sys

import pytest

from scope_checker.data.review import _read_dataset, review_summary, validate_review_sidecar

ROOT = Path(__file__).resolve().parents[1]
SIDECAR = ROOT / "data/review/phase1_review_sidecar_v0.1.json"
ROSTER = {"fixture-a", "fixture-b"}
TIME = "2026-12-30T09:00:00Z"


@pytest.fixture(scope="module")
def source():
    return _read_dataset(ROOT / "data/raw/cynaps_batches_001_002_003_004_v1.2.0.jsonl")[0]


@pytest.fixture
def packet():
    data = json.loads(SIDECAR.read_bytes())
    return data, next(e for e in data["records"] if e["second_pass_required"])


def fill(entry):
    for key, reviewer in zip(("first_pass", "second_pass"), sorted(ROSTER)):
        entry[key].update(status="submitted", reviewer_id=reviewer, reviewed_at_utc=TIME,
                          reviewed_rationale="Test only", labels=entry["original_labels"].copy())


def test_agreement_never_auto_adjudicates(packet, source):
    data, row = packet
    fill(row)
    result = review_summary(data, source, ROSTER)
    assert result["submitted_pairs"] == result["exact_agreements"] == 1
    assert result["remaining_without_final_labels"] == 1017
    row["second_pass"]["labels"]["domain"] = (
        "healthcare" if row["original_labels"]["domain"] != "healthcare" else "unclear"
    )
    row["adjudication"].update(status="adjudicated", reviewer_id="fixture-a",
                               adjudicated_at_utc=TIME, labels=row["original_labels"].copy(),
                               reviewed_rationale="Test only")
    result = review_summary(data, source, ROSTER)
    assert result["exact_agreements"] == 0
    assert result["disagreements_by_dimension"]["domain"] == 1
    assert result["remaining_without_final_labels"] == 1016


def test_policy_question_and_review_order(packet, source):
    data, row = packet
    row["adjudication"].update(status="unresolved", reviewer_id="fixture-a",
                               adjudicated_at_utc=TIME, reviewed_rationale="Test only",
                               notes="Private question")
    with pytest.raises(ValueError, match="precedes"):
        review_summary(data, source, ROSTER)
    fill(row)
    row["second_pass"].update(status="needs_adjudication", notes="Private question")
    row["second_pass"]["labels"]["expected_action"] = None
    result = review_summary(data, source, ROSTER)
    assert result["remaining_without_final_labels"] == 1017
    assert result["open_questions"] == 1
    assert result["submitted_pairs"] == 0
    assert "Private question" not in json.dumps(result)
    row["adjudication"]["adjudicated_at_utc"] = "2026-12-29T18:00:00Z"
    with pytest.raises(ValueError, match="precedes"):
        review_summary(data, source, ROSTER)


@pytest.mark.parametrize("case", ["missing", "seed", "reasons", "slot", "timestamp", "labels",
                                  "roster", "rationale", "unknown", "same", "pending"])
def test_reject_invalid_evidence(packet, source, case):
    data, row = packet
    fill(row)
    first = row["first_pass"]
    if case == "missing":
        row.update(second_pass=None, second_pass_required=False)
    elif case == "seed":
        data["review_plan"]["stratified_random_seed"] += 1
    elif case == "reasons":
        row["second_pass_reasons"] = []
    elif case == "slot":
        first["assignment_id"] = row["second_pass"]["assignment_id"]
    elif case == "timestamp":
        first["reviewed_at_utc"] = "2026-12-30T09:00:00"
    elif case == "labels":
        first["labels"]["domain"] = None
    elif case == "roster":
        first["reviewer_id"] = "not-in-roster"
    elif case == "rationale":
        first["reviewed_rationale"] = " "
    elif case == "unknown":
        row["adjudication"]["status"] = "bad"
    elif case == "same":
        first["reviewer_id"] = row["second_pass"]["reviewer_id"]
    elif case == "pending":
        first["status"] = "pending"
    with pytest.raises(ValueError):
        validate_review_sidecar(data, source, reviewer_ids=ROSTER)


def test_cli_reports_counts_only(tmp_path):
    cmd = [sys.executable, str(ROOT / "scripts/review_status.py")]
    run = subprocess.run(cmd, check=True, capture_output=True, text=True)
    result = json.loads(run.stdout)
    assert result["status_counts"]["second_pass"] == {"pending": 388}
    assert result["submitted_pairs"] == 0
    private = tmp_path / "bad.json"
    private.write_text("confidential")
    run = subprocess.run([*cmd, "--sidecar", str(private)], capture_output=True, text=True)
    assert run.returncode != 0
    assert "confidential" not in run.stdout + run.stderr
