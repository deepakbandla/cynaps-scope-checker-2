"""Offline synthetic demo. Fit once per session and read JSON requests from stdin."""
import argparse
import json
import sys

from pydantic import ValidationError
from scripts.context_evidence import ROOT
from scope_checker.data.experiments import load_experiment_records, SPLIT_SHA256, EXPECTED_DATASET_SHA256
from scope_checker.models.embedding import CLASS_LABELS, RANDOM_SEED

from scope_checker.api import Input, MAX_BYTES
from scope_checker.models.context_candidate import (
    Candidate, ENCODERS, classifier, encode_pairs, encoder_for, features, texts,
)


def training_rows():
    root = ROOT.parents[1] / "data"
    records, _ = load_experiment_records(
        root / "raw/cynaps_batches_001_002_003_004_v1.2.0.jsonl",
        root / "splits/split_assignments_v0.1.csv", train_only=True,
    )
    train = [dict(**r["input"], label=r["labels"]["expected_action"], split="train")
             for r in records if r["labels"]["expected_action"] in CLASS_LABELS]
    if len(train) != 639:
        raise ValueError("Unexpected training cohort")
    return train


def selected_head(name, report):
    expected = dict(encoder=list(ENCODERS[name]), dataset=EXPECTED_DATASET_SHA256,
                    split=SPLIT_SHA256, seed=RANDOM_SEED, status="exploratory_unreviewed_no_safety")
    if any(report.get(k) != v for k, v in expected.items()):
        raise ValueError("Incompatible experiment metadata")
    results = report["results"]
    winner = max(results, key=lambda k: results[k]["train_oof"]["macro_f1"])
    if report["selected"] != winner:
        raise ValueError("Selection disagrees with training scores")
    return winner


def bounded_lines(stream):
    """Drain oversized input without treating any suffix as a new request."""
    while chunk := stream.readline(MAX_BYTES + 2):
        if len(chunk.rstrip(b"\r\n")) > MAX_BYTES:
            while chunk and not chunk.endswith(b"\n"):
                chunk = stream.readline(MAX_BYTES + 2)
            yield b""
        else:
            yield chunk.rstrip(b"\r\n")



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
    key = selected_head(name, json.loads((ROOT / f"{name}.json").read_text(encoding="utf8")))
    train = training_rows()
    candidate = fit_candidate(name, key, encoder_for(name), train)
    print(f"Ready: {name} {key}", file=sys.stderr)
    for line in bounded_lines(sys.stdin.buffer):
        print(json.dumps(classify_line(candidate, line)), flush=True)
