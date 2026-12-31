# Exploratory model card v0.2

Local demonstration of expected_action on synthetic candidate v1.2.0. All labels pending. No auxiliary heads or safety prediction. See [audit and validation results](../reports/repository_audit_v1.md), [per-class metrics](../reports/baselines/phase3_context_semantic_v0.2.json) and [exact training settings](../configs/phase3_embedding.yaml).

Python 3.11.9, scikit-learn 1.9.1, sentence-transformers 6.2.0, torch 2.16.0+cpu. Seed 20261229. Frozen sentence-transformers/all-MiniLM-L6-v2 revision 1110a243fdf4706b3f48f1d95db1a4f5529b4d41, 384 normalized features, 256 tokens. Logistic regression C=1, lbfgs, 2,000 iterations maximum, no class weights. Training implementation in scripts/run_phase3_experiments_v0_2.py. Files introduced by 3e765c8. Phase 2 introduced by b825cf9, scripts/run_baselines.py uses query-only word 1–2 and char_wb 3–5 n-grams, logistic regression or LinearSVC, C=1. Exact original build commits and full historical dependency locks unknown.

| File under models/ or input | SHA-256 |
|---|---|
| raw JSONL | 15519b39a1226f6013b3a6f15f605ea3af02df9189022bc734699decec213093 |
| semantic_group_map_v0.1.csv | 2d78aae2337ff78a29869c9d232e84bea7d861e9d47985a3c7b70444d43207a8 |
| split_assignments_v0.1.csv | 0995c3f0bbcedc1353ce3bc511b4ce1df130990d6ec0c00424e52680ba766a72 |
| phase2_tfidf_v0.1.joblib | a3efb995c128e28af56aa85fa57bb5232ab6a2a3f119195b23c1fe4ac610a9e4 |
| phase2_tfidf_linear_svc_v0.1.joblib | a97ee048a7ce2035014a5c7c3725d26eccfaf5ca568a0acc809352196ca34ebd |
| phase3_minilm_query_only_v0.2.joblib | cadad98c08e8e9c9171d61476f59382e6a1dc8639049a666e5cf8d1ba3101fc8 |
| phase3_minilm_full_history_v0.2.joblib | 89bebc1bfffad9c836732e3cb3bd8f853e3099ebf503d1304869570052f30556 |
| phase3_minilm_user_history_v0.2.joblib | a27afe88a0e1b5abb0d884ff42f0681b77115e759ec327c82669769241a4eb4e |
| cached model.safetensors | 53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db |

Phase 3 v0.1 shares each corresponding digest. Serve only trusted code and cache. Hash checks protect against changed joblib bytes relative to this checkout. They cannot authenticate the repository or a compromised cache. No production selection. Input contract and failure semantics are in [architecture](architecture.md).
