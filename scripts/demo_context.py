"""Offline synthetic demo. Fit once per session and read JSON requests from stdin."""
import argparse
import json
import sys

from pydantic import ValidationError

from scope_checker.api import Input, MAX_BYTES
from scope_checker.models.context_candidate import (
    Candidate, ENCODERS, classifier, encode_pairs, encoder_for, features, texts,
)
from scripts.compare_context import rows


def fit_candidate(name, key, model, train):
    if not train or any(r["split"] != "train" for r in train):
        raise ValueError("Expected training rows only")
    view, head = key.split("_")
    dim = ENCODERS[name][2]
    pairs = [texts(model.tokenizer, row["query"], row["conversation_history"]) for row in train]
    vectors = encode_pairs(model, pairs, dim)
    estimator = classifier(head).fit(features(vectors, view), [r["label"] for r in train])
    return Candidate(model, dim, view, estimator)


def classify_line(candidate, line):
    response = {"routing_action": "fallback", "safety_status": "unavailable",
                "accepted": False, "score_semantics": "unavailable"}
    try:
        if len(line) > MAX_BYTES:
            raise ValueError()
        payload = Input.model_validate_json(line)
        history = [message.model_dump() for message in payload.conversation_history]
        response["predicted_action"] = candidate.predict_scope(payload.query, history)
    except (ValidationError, ValueError):
        response["error"] = "invalid_input"
    except Exception:
        response["error"] = "inference_failed"
    return response


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("encoder", choices=ENCODERS)
    name = parser.parse_args().encoder
    from scripts.context_evidence import ROOT
    key = json.loads((ROOT / f"{name}.json").read_text(encoding="utf8"))["selected"]
    train, _ = rows()
    candidate = fit_candidate(name, key, encoder_for(name), train)
    print(f"Ready: {name} {key}", file=sys.stderr)
    for line in sys.stdin.buffer:
        print(json.dumps(classify_line(candidate, line)), flush=True)
