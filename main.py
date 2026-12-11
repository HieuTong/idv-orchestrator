import asyncio
import time

from fastapi import FastAPI, HTTPException

import db
from breaker import CircuitBreaker
from providers import MockProvider, ProviderError

app = FastAPI(title="IDV orchestrator")

provider_a = MockProvider("A", failure_rate=0.3, delay_ms=200)
provider_b = MockProvider("B", failure_rate=0.05, delay_ms=300)

PROVIDERS = {"A": provider_a, "B": provider_b}
# (provider, max attempts): try A twice, then B once
PLAN = [(provider_a, 2), (provider_b, 1)]

breakers = {"A": CircuitBreaker(), "B": CircuitBreaker()}
settings = {"breaker_enabled": True}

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
        breaker = breakers[provider.name]
        for _ in range(max_attempts):
            if settings["breaker_enabled"] and not breaker.allow():
                break
            total_attempts += 1
            try:
                result = await provider.verify(journey_id)
                breaker.record_success()
                result["attempts"] = total_attempts
                result["total_ms"] = round((time.perf_counter() - started) * 1000, 1)
                db.save_journey(result)
                return result
            except ProviderError as exc:
                breaker.record_failure()
                last_error = exc
    reason = str(last_error) if last_error else "all providers unavailable (circuits open)"
    raise HTTPException(
        status_code=502,
        detail=f"{reason}; gave up after {total_attempts} attempts",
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


@app.post("/admin/provider/{name}")
async def configure_provider(
    name: str, failure_rate: float | None = None, delay_ms: int | None = None
):
    provider = PROVIDERS.get(name)
    if provider is None:
        raise HTTPException(status_code=404, detail=f"no provider {name}")
    if failure_rate is not None:
        provider.failure_rate = failure_rate
    if delay_ms is not None:
        provider.delay_ms = delay_ms
    return {"provider": name, "failure_rate": provider.failure_rate, "delay_ms": provider.delay_ms}


@app.post("/admin/breaker")
async def configure_breaker(enabled: bool):
    settings["breaker_enabled"] = enabled
    for b in breakers.values():
        b.reset()
    return {"breaker_enabled": enabled}


@app.get("/admin/state")
async def state():
    return {
        "breaker_enabled": settings["breaker_enabled"],
        "breakers": {n: b.state for n, b in breakers.items()},
        "providers": {
            n: {"failure_rate": p.failure_rate, "delay_ms": p.delay_ms}
            for n, p in PROVIDERS.items()
        },
    }


from pathlib import Path

from fastapi.responses import FileResponse


@app.get("/")
async def index():
    return FileResponse(Path(__file__).parent / "index.html")


from journey import router as journey_router

app.include_router(journey_router)
