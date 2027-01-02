"""Exploratory two-view classifier. No production routing or safety decisions."""
from dataclasses import dataclass

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.svm import SVC

from scope_checker.features.context import fit_context_to_token_window
from scope_checker.models.embedding import MODEL_ID, MODEL_REVISION, RANDOM_SEED

ENCODERS = {
    "mini": (MODEL_ID, MODEL_REVISION, 384),
    "bge": ("BAAI/bge-base-en-v1.5", "a5beb1e3e68b9ab74eb54cfd186867f64f240e1a", 768),
}


def encoder_for(name):
    import torch
    from sentence_transformers import SentenceTransformer

    torch.set_num_threads(4)
    model_id, revision, _ = ENCODERS[name]
    model = SentenceTransformer(model_id, revision=revision, device="cpu",
                                model_kwargs={"use_safetensors": True})
    model.max_seq_length = 256
    return model.eval()


def texts(tokenizer, query, history):
    if not isinstance(query, str) or not query.strip():
        raise ValueError("Empty query")
    if len(tokenizer.encode("LATEST_USER_QUERY:\n" + query.strip(), add_special_tokens=True)) > 256:
        raise ValueError("Query exceeds token budget")
    if not isinstance(history, (list, tuple)) or len(history) > 8:
        raise ValueError("Invalid history")
    for item in history:
        if (not isinstance(item, dict) or item.get("role") not in ("assistant", "user")
                or not isinstance(item.get("content"), str) or not item["content"].strip()):
            raise ValueError("Invalid history")
    marked = fit_context_to_token_window(query, history, "user_history", tokenizer)
    return query.strip(), marked


def encode_pairs(model, pairs, dimension):
    """Deduplicate repeated strings without changing sample order."""
    unique = list(dict.fromkeys(text for pair in pairs for text in pair))
    vectors = model.encode(unique, batch_size=32, normalize_embeddings=True,
                           convert_to_numpy=True, show_progress_bar=False)
    if vectors.shape != (len(unique), dimension) or not np.isfinite(vectors).all():
        raise ValueError("Invalid encoder output")
    lookup = dict(zip(unique, vectors))
    return np.stack([[lookup[q], lookup[c]] for q, c in pairs])


def features(pairs, view):
    if view == "dual":
        return np.concatenate([pairs[:, 0], pairs[:, 1]], axis=1) / np.sqrt(2.0)
    return pairs[:, {"query": 0, "context": 1}[view]]


def classifier(head):
    if head == "reference":
        return LogisticRegression(max_iter=2000, random_state=RANDOM_SEED)
    if head == "balanced":
        return LogisticRegression(C=10, class_weight="balanced", max_iter=2000,
                                  random_state=RANDOM_SEED)
    if head == "rbf":
        return SVC(C=10, kernel="rbf", gamma="scale", class_weight="balanced")
    raise ValueError("Unknown head")


@dataclass
class Candidate:
    encoder: object
    dimension: int
    view: str
    estimator: object

    def predict_scope(self, query, history=()):
        pair = texts(self.encoder.tokenizer, query, history)
        vectors = encode_pairs(self.encoder, [pair], self.dimension)
        return str(self.estimator.predict(features(vectors, self.view))[0])
