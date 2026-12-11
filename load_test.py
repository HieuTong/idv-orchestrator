import sys
import time
import uuid

import httpx

BASE = "http://127.0.0.1:8000"


def pct(values, p):
    return values[round(p / 100 * (len(values) - 1))]


def main(mode):
    httpx.post(f"{BASE}/admin/breaker", params={"enabled": mode == "on"})
    httpx.post(f"{BASE}/admin/provider/A", params={"failure_rate": 1.0})
    times = []
    failed = 0
    try:
        for _ in range(60):
            started = time.perf_counter()
            r = httpx.post(f"{BASE}/verify/{uuid.uuid4().hex}", timeout=30)
            times.append((time.perf_counter() - started) * 1000)
            failed += r.status_code != 200
    finally:
        httpx.post(f"{BASE}/admin/provider/A", params={"failure_rate": 0.3})
    times.sort()
    print(f"breaker {mode}: p50={pct(times, 50):.0f} ms  p95={pct(times, 95):.0f} ms  failed={failed}/60")


main(sys.argv[1])
