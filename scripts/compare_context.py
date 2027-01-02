"""Compare CPU classifiers using train-only group folds and exploratory validation."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
from sklearn.model_selection import StratifiedGroupKFold
from threadpoolctl import threadpool_limits

from scope_checker.data.experiments import load_experiment_records, SPLIT_SHA256, EXPECTED_DATASET_SHA256
from scope_checker.models.context_candidate import (
    Candidate, ENCODERS, classifier, encode_pairs, encoder_for, features, texts,
)
from scope_checker.models.embedding import collect_experiment_rows, RANDOM_SEED
from scope_checker.models.evaluation import metrics

ROOT = Path(__file__).resolve().parents[1]
PROBES = [
    ("Who won the football match?", []),
    ("Who won the football match?", [{"role": "user", "content": "Explain a clinic appointment."}]),
    ("What about the second one?", [{"role": "user", "content": "Compare clinics and pharmacies."}]),
]


def rows():
    data, index = load_experiment_records(
        ROOT / "data/raw/cynaps_batches_001_002_003_004_v1.2.0.jsonl",
        ROOT / "data/splits/split_assignments_v0.1.csv",
    )
    train, valid, _ = collect_experiment_rows(data, index)
    if (len(train), len(valid)) != (639, 138):
        raise ValueError("Unexpected cohort")
    return train, valid


def folds(train):
    if any(r["split"] != "train" for r in train):
        raise ValueError("Only training data permitted")
    groups = [r["split_group_id"] for r in train]
    y = [r["label"] for r in train]
    cv = StratifiedGroupKFold(5, shuffle=True, random_state=RANDOM_SEED)
    return list(cv.split(train, y, groups))


def compare(name, train, valid, vectors, output, model):
    splits = folds(train)
    n = len(train)
    y = np.array([r["label"] for r in train])
    truth = [r["label"] for r in valid]
    predictions = [{"record_id": r["record_id"], "group": r["split_group_id"],
                    "actual": r["label"]} for r in valid]
    results = {}
    fitted = {}
    with threadpool_limits(limits=1, user_api="blas"):
        for view in ("query", "context", "dual"):
            x = features(vectors, view)
            for head in ("reference", "balanced", "rbf"):
                key = view + "_" + head
                oof = np.empty_like(y)
                for fit, test in splits:
                    estimator = classifier(head).fit(x[fit], y[fit])
                    oof[test] = estimator.predict(x[test])
                fitted[key] = (view, classifier(head).fit(x[:n], y))
                results[key] = {"train_oof": metrics(y.tolist(), oof.tolist())}
        selected = max(results, key=lambda k: results[k]["train_oof"]["macro_f1"])
        for key, (view, estimator) in fitted.items():
            x = features(vectors, view)
            pred = estimator.predict(x[n:n + len(valid)]).tolist()
            for row, label in zip(predictions, pred):
                row[key] = label
            results[key]["validation"] = metrics(truth, pred)
            follow = [i for i, r in enumerate(valid) if r["context_dependency"] == "follow_up"]
            results[key]["follow_up"] = metrics([truth[i] for i in follow], [pred[i] for i in follow])
            results[key]["probe_predictions"] = estimator.predict(x[-len(PROBES):]).tolist()
            print(key, round(results[key]["train_oof"]["macro_f1"], 4),
                  round(results[key]["validation"]["macro_f1"], 4),
                  results[key]["validation"]["confusion_matrix"]["rows_actual_columns_predicted"],
                  results[key]["probe_predictions"])
    print("Selected", selected)
    view, estimator = fitted[selected]
    candidate = Candidate(model, ENCODERS[name][2], view, estimator)
    live = [candidate.predict_scope(*p) for p in PROBES]
    if live != results[selected]["probe_predictions"]:
        raise ValueError("Single-request smoke mismatch")
    output.mkdir(parents=True, exist_ok=True)
    report = dict(encoder=ENCODERS[name], dataset=EXPECTED_DATASET_SHA256, split=SPLIT_SHA256,
                  seed=RANDOM_SEED, selected=selected, results=results,
                  status="exploratory_unreviewed_no_safety")
    with (output / (name + ".json")).open("x", encoding="utf8", newline="") as f:
        json.dump(report, f, indent=2, allow_nan=False)
        f.write("\n")
    with (output / (name + ".csv")).open("x", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(predictions[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(predictions)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("encoder", choices=ENCODERS)
    parser.add_argument("--output", type=Path, default=ROOT / "scratch/comparison")
    args = parser.parse_args()
    train, valid = rows()
    name = args.encoder
    model = encoder_for(name)
    dim = ENCODERS[name][2]
    pairs = [texts(model.tokenizer, r["query"], r["conversation_history"]) for r in train + valid]
    vectors = encode_pairs(model, pairs + [texts(model.tokenizer, *p) for p in PROBES], dim)
    compare(name, train, valid, vectors, args.output, model)


if __name__ == "__main__":
    main()
