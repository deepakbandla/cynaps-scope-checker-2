import json

import numpy as np
import pytest

from scripts.compare_context import folds, rows
from scripts.context_evidence import predictions, paired, ROOT
from scripts.demo_context import classify_line, fit_candidate
from scope_checker.models.context_candidate import texts, features, encode_pairs
from scope_checker.models.evaluation import metrics


class Tokenizer:
    def encode(self, value, **kwargs):
        return value.split()


def test_query_kept_separate_and_assistant_excluded():
    history = [{"role": "user", "content": "clinic", "label": "SECRET"},
               {"role": "assistant", "content": "SECRET"}]
    q, c = texts(Tokenizer(), "football", history)
    assert q == "football" and "clinic" in c and "SECRET" not in c
    with pytest.raises(ValueError):
        texts(Tokenizer(), "word " * 300, [])
    with pytest.raises(ValueError):
        texts(Tokenizer(), "query", [{"role": "system", "content": "bad"}])


def test_embedding_order_and_dual_norm():
    class Fake:
        def encode(self, unique, **kwargs):
            assert unique == ["a", "b"]
            return np.eye(2)
    pairs = encode_pairs(Fake(), [("a", "b"), ("b", "b")], 2)
    assert np.array_equal(features(pairs, "query"), np.eye(2))
    assert np.allclose(np.linalg.norm(features(pairs, "dual"), axis=1), 1)
    with pytest.raises(ValueError):
        encode_pairs(Fake(), [("a", "b")], 3)


def test_folds_and_training_boundary():
    train, valid = rows()
    groups = np.array([r["split_group_id"] for r in train])
    seen = []
    for fit, test in folds(train):
        assert set(groups[fit]).isdisjoint(groups[test])
        seen.extend(test)
    assert sorted(seen) == list(range(len(train)))
    with pytest.raises(ValueError):
        folds(train + valid)
    with pytest.raises(ValueError):
        fit_candidate("mini", "dual_rbf", None, valid)


@pytest.mark.parametrize("name", ["mini", "bge"])
def test_archived_results(name):
    selected, cohort = predictions(name)
    report = json.loads((ROOT / f"{name}.json").read_text(encoding="utf8"))
    assert selected == max(report["results"], key=lambda k: report["results"][k]["train_oof"]["macro_f1"])
    _, valid = rows()
    assert {(r["record_id"], r["group"], r["actual"]) for r in cohort} == {
        (r["record_id"], r["split_group_id"], r["label"]) for r in valid}
    for key, result in report["results"].items():
        assert metrics([r["actual"] for r in cohort], [r[key] for r in cohort]) == result["validation"]
    with pytest.raises(ValueError):
        paired(cohort, cohort[::-1], selected)


def test_demo_never_authorizes_allow():
    class AlwaysAllow:
        def predict_scope(self, query, history):
            return "allow"
    response = classify_line(AlwaysAllow(), b'{"query":"test"}')
    assert response["predicted_action"] == "allow"
    assert response["routing_action"] == "fallback" and not response["accepted"]
    invalid = classify_line(AlwaysAllow(), b'{"query":"secret","label":"allow"}')
    assert invalid["error"] == "invalid_input" and "secret" not in str(invalid)


def test_demo_uses_only_the_training_cohort(monkeypatch):
    from scripts.demo_context import training_rows
    train, _ = rows()
    expected = {r["record_id"] for r in train}
    decode = json.loads

    def guard(line):
        row = decode(line)
        assert row["id"] in expected or row["labels"]["expected_action"] == "safety_handling"
        return row

    monkeypatch.setattr(json, "loads", guard)
    assert [r["query"] for r in training_rows()] == [r["query"] for r in train]


def test_demo_rejects_metadata_and_selection_drift():
    from scripts.demo_context import selected_head
    report = json.loads((ROOT / "mini.json").read_text(encoding="utf8"))
    assert selected_head("mini", report) == "dual_rbf"
    for change in (dict(split="wrong"), dict(selected="query_reference"), dict(encoder=[])):
        with pytest.raises(ValueError):
            selected_head("mini", report | change)


def test_demo_recovers_after_oversized_line():
    from io import BytesIO
    from scripts.demo_context import bounded_lines, MAX_BYTES
    valid = b'{"query":"ok"}'
    stream = BytesIO(b"x" * (3 * MAX_BYTES) + valid + b"\n" + valid + b"\r\n")
    assert list(bounded_lines(stream)) == [b"", valid]
