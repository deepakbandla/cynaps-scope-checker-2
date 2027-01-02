"""Experiments must select rows before parsing any JSON record."""
import json
from pathlib import Path

import pytest

from scope_checker.data import experiments
from scripts import run_phase3_experiments, run_phase3_experiments_v0_2, run_phase4_uncertainty_analysis

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/cynaps_batches_001_002_003_004_v1.2.0.jsonl"
SPLITS = ROOT / "data/splits/split_assignments_v0.1.csv"


@pytest.mark.parametrize("validation_only,expected", [(False, 864), (True, 153)])
def test_row_selection_precedes_json_decode(monkeypatch, validation_only, expected):
    # Identify permitted rows independently via the index columns only.
    permitted = set()
    for line in SPLITS.read_bytes().splitlines()[1:]:
        record_id, _, split, _ = line.split(b",", 3)
        if split == b"validation" or (not validation_only and split == b"train"):
            permitted.add(record_id)
    seen = set()
    decode = json.loads

    def guarded(line):
        record_id = line.split(b'"id":"', 1)[1].split(b'"', 1)[0]
        if record_id not in permitted:
            pytest.fail("An unrequested row reached JSON decoding")
        seen.add(record_id)
        return decode(line)

    monkeypatch.setattr(experiments.json, "loads", guarded)
    records, assignments = experiments.load_experiment_records(RAW, SPLITS, validation_only=validation_only)
    assert len(records) == len(assignments) == len(seen) == expected
    assert seen == permitted


@pytest.mark.parametrize("source", [RAW, SPLITS])
def test_changed_release_fails_before_decode(monkeypatch, tmp_path, source):
    changed = tmp_path / source.name
    changed.write_bytes(source.read_bytes() + b" ")
    monkeypatch.setattr(experiments.json, "loads", lambda _: pytest.fail("Unverified data decoded"))
    with pytest.raises(ValueError, match="hash mismatch"):
        experiments.load_experiment_records(
            changed if source == RAW else RAW, changed if source == SPLITS else SPLITS,
        )


@pytest.mark.parametrize("runner", [
    run_phase3_experiments, run_phase3_experiments_v0_2, run_phase4_uncertainty_analysis,
])
def test_runners_verify_split_before_loading_encoder(monkeypatch, tmp_path, runner):
    bad_split = tmp_path / "splits.csv"
    bad_split.write_bytes(SPLITS.read_bytes().replace(b",locked_test,", b",train,", 1))
    monkeypatch.setattr(runner, "SPLIT_PATH", bad_split)
    monkeypatch.setattr(runner, "load_frozen_minilm", lambda **kwargs: pytest.fail("Encoder requested"))
    with pytest.raises(ValueError, match="split hash mismatch"):
        runner.run()
