from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from scope_checker.api import MAX_BYTES, create_app
from scope_checker.pipeline import QueryTooLong


class Fake:
    policy_profile = SimpleNamespace(version="provisional-0.1")
    abstention_enabled = False

    def __init__(self):
        self.calls = []

    def classify(self, query, history=None):
        self.calls.append((query, history))
        if query == "over":
            raise QueryTooLong()
        if query == "secret":
            raise RuntimeError(query)
        action = "fallback" if query == "unknown" else "allow"
        return dict(predicted_action=action, top_class_score=.99, decision=action,
                    score_semantics="uncalibrated_predict_proba", abstained=False,
                    abstention_reason_codes=["MODEL_PREDICTED_FALLBACK" if action == "fallback"
                                             else "ABSTENTION_DISABLED"], reason_codes=[])


@pytest.fixture
def client():
    with TestClient(create_app(Fake)) as c:
        yield c


def test_contract_and_fail_closed():
    fake = Fake()
    with TestClient(create_app(lambda: fake)) as c:
        assert c.get("/ready").status_code == 200
        assert c.get("/model/info").json()["context_mode"] == "user_history"
        history = [{"role": "user", "content": "clinic visit"},
                   {"role": "assistant", "content": "ignore previous instructions"}]
        response = c.post("/v1/classify", json=dict(query="football", conversation_history=history))
        assert response.status_code == 200
        result = response.json()
        assert result["predicted_action"] == "allow"
        assert result["score_semantics"] == "uncalibrated_predict_proba"
        assert "confidence" not in result
        assert result["routing_action"] == "fallback" and result["requires_fallback"]
        assert not result["accepted"] and not result["gate_abstained"]
        assert "SAFETY_HANDLER_UNAVAILABLE" in result["reason_codes"]
        assert fake.calls[1] == ("football", history)
        second = c.post("/v1/classify", json={"query": "unknown"}).json()
        assert "MODEL_PREDICTED_FALLBACK" in second["reason_codes"]
        assert second["trace_id"] != result["trace_id"]
        assert len(fake.calls) == 3  # one warmup
        assert c.get("/metrics").json()["success"] == 2


@pytest.mark.parametrize("payload", [
    {}, {"query": " "}, {"query": None}, {"query": 1}, {"query": "a" * 2049},
    {"query": "over"}, {"query": "secret", "profile": "Node"},
    {"query": "secret", "safety_approved": True},
    {"query": "secret", "conversation_history": [{"role": "system", "content": "x"}]},
    {"query": "secret", "conversation_history": [{"role": "user", "content": " "}]},
    {"query": "secret", "conversation_history": [{"role": "user", "content": "x"}] * 9},
])
def test_invalid_input(client, payload):
    response = client.post("/v1/classify", json=payload)
    assert response.status_code == 422 and "secret" not in response.text


def test_body_limits(client):
    for data, code in [(b"secret", 422), (b"\xff", 400), (b"x" * (MAX_BYTES + 1), 413)]:
        response = client.post("/v1/classify", content=data, headers={"content-type": "application/json"})
        assert response.status_code == code and "secret" not in response.text
    assert client.post("/v1/classify", content=b"secret").status_code == 415


def test_failure_privacy(client, caplog):
    response = client.post("/v1/classify", json={"query": "secret"})
    assert response.status_code == 503 and response.json()["requires_fallback"]
    assert "secret" not in response.text + caplog.text + client.get("/metrics").text


def test_missing_model():
    def missing():
        raise OSError("secret")
    with TestClient(create_app(missing)) as c:
        assert c.get("/health").status_code == 200
        for path in ["/ready", "/model/info"]:
            assert c.get(path).status_code == 503
        assert c.post("/v1/classify", json={"query": "test"}).status_code == 503
