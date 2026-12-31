"""Cross-check archived validation evidence independently of report writers."""
import csv
import json
from pathlib import Path

import pytest
from sklearn.metrics import f1_score

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports/baselines"


def read(name):
    with (REPORTS / name).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def test_validation_alignment_and_scores():
    eligible = set()
    for line in (ROOT / "data/splits/split_assignments_v0.1.csv").read_bytes().splitlines()[1:]:
        rid, _, split, tail = line.split(b",", 3)
        if split == b"validation":
            label, use, _ = tail.split(b",", 2)
            if use == b"true":
                eligible.add((rid.decode(), label.decode()))
    assert len(eligible) == 138
    for file, scores in [
        ("phase2_validation_predictions_v0.1.csv",
         {"dummy": .2306, "tfidf_logistic": .7201, "tfidf_linear_svm": .8061}),
        ("phase3_validation_predictions_v0.2.csv",
         {"query_only": .7788, "full_history": .8177, "user_history": .8314}),
    ]:
        rows = read(file)
        assert len(rows) == len(eligible)
        assert {(r["record_id"], r["actual"]) for r in rows} == eligible
        for model, score in scores.items():
            actual = [r["actual"] for r in rows]
            predicted = [r[model + "_predicted"] for r in rows]
            assert f1_score(actual, predicted, average="macro") == pytest.approx(score, abs=.00005)


def test_selective_risk_grid_reproduces():
    rows = read("phase4_validation_uncertainty_v0.1.csv")
    report = json.loads((REPORTS / "phase4_selective_risk_v0.1.json").read_text(encoding="utf8"))
    for mode, candidate in report["candidate_results"].items():
        cohort = [r for r in rows if r["context_mode"] == mode]
        assert len(cohort) == len({r["record_id"] for r in cohort}) == 138
        grid = report["threshold_grid"][mode]
        assert len(grid) == 121
        for point in [candidate, *grid]:
            accepted = [r for r in cohort if r["predicted"] != "fallback"
                        and float(r["top_class_score"]) >= point["min_top_class_score"]
                        and float(r["top_two_margin"]) >= point["min_top_two_margin"]]
            errors = sum(r["predicted"] != r["actual"] for r in accepted)
            assert len(accepted) == point["covered_records"]
            assert errors == point["selective_errors"]
            assert point["selective_risk"] == (errors / len(accepted) if accepted else None)
