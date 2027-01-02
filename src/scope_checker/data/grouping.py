"""Provisional semantic grouping for the frozen Cynaps candidate dataset.

Grouping metadata is derived into sidecar artifacts. The raw JSONL is never edited.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Any

from scope_checker.data.schema import validate_record

EXPECTED_DATASET_SHA256 = "15519b39a1226f6013b3a6f15f605ea3af02df9189022bc734699decec213093"
EXPECTED_RECORD_COUNT = 1017


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_frozen_records(dataset_path: Path) -> tuple[list[dict[str, Any]], str]:
    raw = dataset_path.read_bytes()
    digest = sha256_bytes(raw)
    if digest != EXPECTED_DATASET_SHA256:
        raise ValueError(f"Frozen dataset hash mismatch: expected {EXPECTED_DATASET_SHA256}, got {digest}")
    records: list[dict[str, Any]] = []
    seen: set[str] = set()
    for line_no, line in enumerate(raw.decode("utf-8").splitlines(), 1):
        if not line.strip():
            raise ValueError(f"Blank JSONL line at {line_no}")
        record = json.loads(line)
        validate_record(record)
        if record["id"] in seen:
            raise ValueError(f"Duplicate record id: {record['id']}")
        seen.add(record["id"])
        records.append(record)
    if len(records) != EXPECTED_RECORD_COUNT:
        raise ValueError(f"Expected {EXPECTED_RECORD_COUNT} records, found {len(records)}")
    return records, digest


def normalize_text(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).casefold()
    value = re.sub(r"[^\w\s]", " ", value, flags=re.UNICODE)
    return " ".join(value.split())


class _UnionFind:
    def __init__(self, ids: list[str]) -> None:
        self.parent = {item: item for item in ids}
        self.rank = {item: 0 for item in ids}

    def find(self, item: str) -> str:
        parent = self.parent[item]
        if parent != item:
            self.parent[item] = self.find(parent)
        return self.parent[item]

    def union(self, left: str, right: str) -> None:
        a, b = self.find(left), self.find(right)
        if a == b:
            return
        if self.rank[a] < self.rank[b]:
            a, b = b, a
        self.parent[b] = a
        if self.rank[a] == self.rank[b]:
            self.rank[a] += 1


def build_semantic_group_map(records: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Build connected components from multiple provenance/text relationships.

    Repeated intent_cluster_id is treated as a candidate semantic relationship,
    not as unquestioned truth. The output records every grouping basis so that
    clusters can be inspected or overridden later. Broad intent_family is
    deliberately not used because it is too coarse for leakage grouping.
    """
    ids = [record["id"] for record in records]
    uf = _UnionFind(ids)
    by_id = {record["id"]: record for record in records}
    evidence: dict[str, set[str]] = defaultdict(set)

    fields = (
        ("intent_cluster_id", lambda r: r.get("intent_cluster_id")),
        ("lineage_root_id", lambda r: r.get("lineage_root_id")),
        ("seed_id", lambda r: r["metadata"].get("seed_id")),
        ("generation_family", lambda r: r["metadata"].get("generation_family")),
        ("conversation_id", lambda r: r["metadata"].get("conversation_id")),
        ("contrast_set_id", lambda r: r.get("contrast_set_id")),
    )
    for basis, getter in fields:
        buckets: dict[str, list[str]] = defaultdict(list)
        for record in records:
            value = getter(record)
            if value is not None and str(value).strip():
                buckets[str(value)].append(record["id"])
        for value, members in buckets.items():
            if len(members) > 1:
                for member in members[1:]:
                    uf.union(members[0], member)
                for member in members:
                    evidence[member].add(basis)

    # Exact normalized latest-query duplicates are grouped across batches.
    query_buckets: dict[str, list[str]] = defaultdict(list)
    for record in records:
        query_buckets[normalize_text(record["input"]["query"])].append(record["id"])
    for normalized, members in query_buckets.items():
        if normalized and len(members) > 1:
            for member in members[1:]:
                uf.union(members[0], member)
            for member in members:
                evidence[member].add("normalized_query_exact_match")

    # A query + ordered role-marked history fingerprint catches exact repeated
    # conversational examples without using history as a model feature here.
    context_buckets: dict[str, list[str]] = defaultdict(list)
    for record in records:
        payload = {
            "query": normalize_text(record["input"]["query"]),
            "history": [
                {"role": item["role"], "content": normalize_text(item["content"])}
                for item in record["input"]["conversation_history"]
            ],
        }
        fingerprint = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        context_buckets[fingerprint].append(record["id"])
    for fingerprint, members in context_buckets.items():
        if len(members) > 1:
            for member in members[1:]:
                uf.union(members[0], member)
            for member in members:
                evidence[member].add("normalized_query_and_history_exact_match")

    components: dict[str, list[str]] = defaultdict(list)
    for record_id in ids:
        components[uf.find(record_id)].append(record_id)

    rows: list[dict[str, str]] = []
    for members in components.values():
        members = sorted(members)
        group_hash = hashlib.sha256("\n".join(members).encode("utf-8")).hexdigest()[:12]
        group_id = f"SG_{group_hash}"
        combined_basis = sorted({basis for member in members for basis in evidence[member]})
        for member in members:
            rows.append({
                "record_id": member,
                "split_group_id": group_id,
                "group_size": str(len(members)),
                "grouping_basis": ";".join(combined_basis) if combined_basis else "singleton_no_link_found",
                "record_grouping_evidence": ";".join(sorted(evidence[member])) or "none",
            })
    rows.sort(key=lambda row: row["record_id"])
    if len(rows) != len(by_id) or len({row["record_id"] for row in rows}) != len(rows):
        raise AssertionError("Grouping map must contain every source record exactly once")
    return rows
