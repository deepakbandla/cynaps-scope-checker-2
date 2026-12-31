"""Paired validation uncertainty for training-selected classifiers."""
import csv
import json
from pathlib import Path

import numpy as np

from scope_checker.models.embedding import CLASS_LABELS, RANDOM_SEED

ROOT = Path(__file__).resolve().parents[1] / "reports/context_v1"


def predictions(name):
    report = json.loads((ROOT / f"{name}.json").read_text(encoding="utf8"))
    with (ROOT / f"{name}.csv").open(encoding="utf8") as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != 138 or len({row["record_id"] for row in rows}) != len(rows):
        raise ValueError("Unexpected validation records")
    return report["selected"], sorted(rows, key=lambda row: row["record_id"])


def paired(reference, candidate, key):
    groups = sorted({r["group"] for r in reference})
    counts = np.zeros((len(groups), 2, 3, 3), dtype=int)
    for a, b in zip(reference, candidate, strict=True):
        if any(a[k] != b[k] for k in ("group", "record_id", "actual")):
            raise ValueError("Cohorts differ")
        for j, prediction in enumerate((a["context_reference"], b[key])):
            counts[groups.index(a["group"]), j, CLASS_LABELS.index(a["actual"]),
                   CLASS_LABELS.index(prediction)] += 1
    rng = np.random.default_rng(RANDOM_SEED)
    draws = rng.integers(len(groups), size=(10000, len(groups)))
    matrices = counts[draws].sum(axis=1)
    support = matrices.sum(axis=-1)
    valid = (support > 0).all(axis=(1, 2))
    matrices = matrices[valid]
    f1 = (2 * matrices.diagonal(axis1=-2, axis2=-1) /
          (matrices.sum(axis=-1) + matrices.sum(axis=-2))).mean(axis=-1)
    return {"groups": len(groups), "invalid": int((~valid).sum()),
            "delta_macro_f1_95pct": np.quantile(f1[:, 1] - f1[:, 0], [.025, .975]).tolist()}


if __name__ == "__main__":
    _, reference = predictions("mini")
    for encoder in ("mini", "bge"):
        key, candidate = predictions(encoder)
        print(encoder, key, paired(reference, candidate, key))
