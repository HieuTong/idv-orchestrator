import asyncio
import time

from fastapi import FastAPI, HTTPException

import db
from providers import MockProvider, ProviderError

app = FastAPI(title="IDV orchestrator")

provider_a = MockProvider("A", failure_rate=0.3, delay_ms=200)
provider_b = MockProvider("B", failure_rate=0.05, delay_ms=300)

# (provider, max attempts): try A twice, then B once
PLAN = [(provider_a, 2), (provider_b, 1)]

# journey_id -> the task currently verifying it
in_flight = {}


@app.get("/health")
async def health():
    return {"status": "ok"}


async def run_flow(journey_id: str) -> dict:
    started = time.perf_counter()
    last_error = None
    total_attempts = 0
    for provider, max_attempts in PLAN:
        for _ in range(max_attempts):
            total_attempts += 1
            try:
                result = await provider.verify(journey_id)
                result["attempts"] = total_attempts
                result["total_ms"] = round((time.perf_counter() - started) * 1000, 1)
                db.save_journey(result)
                return result
            except ProviderError as exc:
                last_error = exc
    raise HTTPException(
        status_code=502,
        detail=f"{last_error}; gave up after {total_attempts} attempts",
    )


@app.post("/verify/{journey_id}")
async def verify(journey_id: str):
    saved = db.get_journey(journey_id)
    if saved:
        return {
            "provider": saved["provider"],
            "journey_id": saved["journey_id"],
            "verified": bool(saved["verified"]),
            "duration_ms": saved["duration_ms"],
            "total_ms": saved["total_ms"],
            "attempts": saved["attempts"],
            "status": saved["status"],
            "replayed": True,
        }

    task = in_flight.get(journey_id)
    owner = task is None
    if owner:
        task = asyncio.create_task(run_flow(journey_id))
        in_flight[journey_id] = task
        task.add_done_callback(lambda _t: in_flight.pop(journey_id, None))

    result = await asyncio.shield(task)
    if not owner:
        result = {**result, "replayed": True}
    return result


@app.get("/metrics")
async def metrics():
    return db.metrics()
