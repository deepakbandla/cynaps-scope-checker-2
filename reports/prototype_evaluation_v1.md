# Local prototype evaluation v1

**Final evaluation blocked.** No reviewed release, approved profile or independent challenge set exists. The locked test was excluded. This report covers engineering and exploratory validation only.

## Reproduction

On Windows with Python 3.11.9, seed 20261229, CPU and pinned cached MiniLM, reran Phase 2 then Phase 4 uncertainty and selective risk against the stored artifacts, then refit all Phase 3 v0.2 variants in an isolated copy. Validation CSVs matched the archives. Phase 3 classifier bytes matched. Both Phase 2 serialized artifacts differed despite matching validation predictions. Do not substitute new binaries based on equal metrics. Report metadata now includes split hashes and portable paths. See [audit](repository_audit_v1.md) for all six scores and [model card](../docs/model_card_v0.2.md) for artifact IDs.

On the same 138 rows the user-history model agreed with 117 labels. Of 73 allow labels, six went to fallback. Of 33 out-of-scope labels, one went to allow and one to fallback. Of 32 fallback labels, 13 went to allow. At the disabled .75/.45 setting 58 decisions remain, with two fallback → allow errors, 54 gate abstentions and 26 model fallbacks. No calibration, independent risk estimate or safety evaluation follows from this cohort.

## Local service measurements

Intel Core i5-1035G1, eight logical CPUs, four Torch threads, one process, cached 91,578,415-byte encoder snapshot and 5,945-byte classifier. Run python scripts/benchmark_api.py from an activated editable install with HF_HUB_OFFLINE=1. One process-cold import, startup and warmup to readiness took 31.046 s. Disk cache state uncontrolled. Four synthetic smoke requests then 100 per concurrency setting, four short inputs cycled equally. In-process TestClient includes validation, formatting, tokenization, inference and response serialization. No network or model download in these timings. Nearest-rank percentiles. CPU 100% means one logical core. RSS at end of each run and process high-water mark are decimal MB.

| Clients | p50 ms | p95 ms | requests/s | CPU | RSS MB | Peak MB |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 41.55 | 53.73 | 23.89 | 379.1% | 553.12 | 553.77 |
| 4 | 239.48 | 430.75 | 15.08 | 429.2% | 559.58 | 559.63 |

Concurrent requests queue on a lock. One run cannot isolate background load, test harness overhead or contention. No batch endpoint or deployment SLA. Repeat on target hardware before considering optimization.

## Known topic-switch failure

An additional live Uvicorn loopback check returned ready. For the synthetic query “Who won the football match?” the model predicted out_of_scope (.5349) without history and allow (.4858) after “Explain a clinic appointment.” and an assistant clarification. Both responses requested fallback. These are uncalibrated top scores. User-only history can still carry stale context. Keep this as a development regression case, separate from the challenge set. Compare relevance-aware context against both existing controls after human review, without tuning on this one example.
