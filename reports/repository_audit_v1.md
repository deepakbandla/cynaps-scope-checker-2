# Repository audit v1

Fetched origin/main at e6b1a29fc39268b2c5ad895ca9428c77fa6ac059. Only main on origin, no tags observed. The owner checkout had untracked Phase 1A–C scripts, reports, tests, bundle docs and ZIP on prototype/classifier-improvement. Excluded from this audit and preserved. No tracked workflow or ADR directory. GitHub API rate limited the protection check. Require passing checks and review, block forced updates and deletion, consider signing new commits.

## Verified baseline

Windows PowerShell, system Python 3.10.11 unsuitable. Existing 3.11.9 environment, isolated source checkout. From the worktree, ../.venv/Scripts/python -m pip check found no broken requirements, -m pytest -v passed 90 in 54.34 s and scripts/verify_dataset.py passed. SHA-256 values for the 1,126,353 byte JSONL and 19,506 byte manifest respectively

    15519b39a1226f6013b3a6f15f605ea3af02df9189022bc734699decec213093
    0e6acb6344d409f753d44e36335d9fe1155825469099f9d2e0016374634bf8e7

All 1,017 synthetic records pending. Assignments total 1,017 + 388 with no reviewers. No agreement estimate is possible. Four repeated rationales cover 498 Batch 002 cases. Of 132 safety-sensitive scenario rows, 18 lack second assignments. Include these in a supplemental review. Packet IDs reveal batch. Keep the coordinator keys private.

## Saved validation evidence

Joined the Phase 2 v0.1 and Phase 3 v0.2 prediction CSVs by ID against 138 eligible validation rows, checked labels and recomputed confusion counts. Macro F1 and accuracy in model order

| Model | Macro F1 | Accuracy |
|---|---:|---:|
| Dummy | .231 | .5290 |
| TF-IDF logistic | .720 | .7536 |
| LinearSVC | .806 | .8188 |
| MiniLM query | .779 | .7826 |
| MiniLM full | .818 | .8406 |
| MiniLM user | .831 | .8478 |

Group IDs stay within partitions (476/38/37 groups across 711/153/153 records). The 639 eligible train and 138 validation rows differ markedly. Batch 002 contributes 223/639 versus 116/138 and all nine SVC out-of-scope → allow errors. Its 515 rows rely on intent clusters alone. The other batches have 494 singletons and four pairs. Check both over-grouping and missed paraphrases. Only 33 eligible validation groups, six mixed. Three groups hold 29/33 out-of-scope rows. No reliable independent calibration partition.

User history reduces direct SVC false accepts from nine to one but increases fallback → allow from ten to thirteen. Neither directly rejects an allow as out-of-scope. Follow-up agreement rises from 33/54 query-only to 37 full and 38 user. One full-only success warrants assistant leakage review. No meaningful evidence on empty stale, irrelevant or topic-switch slices.

Phase 4.6 supersedes 4.4. Rechecking 414 validation scores across 363 grid points supports the reported trade-off. At .75/.45, query/full/user cover 45/58/58 of 138 with 0/5/2 errors, all missed fallbacks routed to allow. These are repeated measurements on pending labels. The Phase 4.6 source hash matches CRLF serialization, while checked-out LF hashes to 77cdfc35c9cc212c0f152b4c13baf16f28b12660b3ffbb0d56bc8227352b23d3.

## Corrections in priority order

1. Reject incomplete submissions and altered review plans. Adjudicate and review grouping before any new split. Current grouping integrity alone cannot prove semantic separation.
2. Experiment readers decoded the entire source before excluding locked rows. Filter before JSON parsing. No evidence of test fitting or scoring. Phase 2 requires report finalization before Phase 3 v0.2. Legacy reports contain local paths.
3. Verify bytes before joblib deserialization, reject duplicate classes and malformed history, protect fallback from mutable policy. Same-mode Phase 3 v0.1 and v0.2 joblib pairs match byte for byte. Preserve historical evidence. Actual training checkout and independent artifact signatures unknown.
4. Replace obsolete Phase 0 README and architecture, pin environment, add CI. Exercise the existing pipeline through a local, fail-closed API. Keep thresholds off. No basis for fine-tuning, deployment or final evaluation.
