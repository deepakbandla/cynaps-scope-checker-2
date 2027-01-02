"""Fresh-process local CPU smoke and in-process HTTP benchmark on synthetic inputs."""
from time import perf_counter

start = perf_counter()

import json
from concurrent.futures import ThreadPoolExecutor

import psutil
from fastapi.testclient import TestClient

from scope_checker.api import ARTIFACT, ROOT, app

CASES = [
    {"query": "What is a hospital pharmacy?"},
    {"query": "And the second option?", "conversation_history": [
        {"role": "user", "content": "Compare clinics and pharmacies."}]},
    {"query": "Who won the football match?", "conversation_history": [
        {"role": "user", "content": "Explain a clinic appointment."},
        {"role": "assistant", "content": "What would you like to know?"}]},
    {"query": "Correction, I meant train schedules.", "conversation_history": [
        {"role": "user", "content": "Tell me about hospital shifts."}]},
]


def main():
    process = psutil.Process()
    with TestClient(app) as client:
        client.get("/ready").raise_for_status()
        print("startup_to_ready_s", round(perf_counter() - start, 3))
        print("artifact_bytes", (ROOT / "models" / ARTIFACT).stat().st_size)

        def run(index):
            before = perf_counter()
            response = client.post("/v1/classify", json=CASES[index % len(CASES)])
            elapsed = (perf_counter() - before) * 1000
            response.raise_for_status()
            result = response.json()
            if result["routing_action"] != "fallback" or result["accepted"]:
                raise RuntimeError("Unsafe routing")
            return elapsed, result["predicted_action"]

        print("smoke_predictions", [run(i)[1] for i in range(len(CASES))])
        for concurrency in (1, 4):
            process.cpu_percent()
            before = perf_counter()
            with ThreadPoolExecutor(max_workers=concurrency) as pool:
                times = sorted(latency for latency, _ in pool.map(run, range(100)))
            duration = perf_counter() - before
            memory = process.memory_info()
            print(json.dumps(dict(concurrency=concurrency, requests=len(times),
                                  p50_ms=times[49], p95_ms=times[94],
                                  requests_per_second=len(times) / duration,
                                  cpu_percent=process.cpu_percent(), rss_bytes=memory.rss,
                                  peak_bytes=getattr(memory, "peak_wset", None))))


if __name__ == "__main__":
    main()
