import asyncio
import time

from fastapi import APIRouter, HTTPException

import db
from breaker import CircuitBreaker
from providers import MockProvider, ProviderError

router = APIRouter()

STAGE_ORDER = ["DOC_CHECK", "LIVENESS", "REGISTRY"]

# per stage: (provider, max attempts), tried in order
STAGE_PLANS = {
    "DOC_CHECK": [
        (MockProvider("doc-A", failure_rate=0.2, reject_rate=0.05, delay_ms=200), 2),
        (MockProvider("doc-B", failure_rate=0.05, reject_rate=0.05, delay_ms=300), 1),
    ],
    "LIVENESS": [
        (MockProvider("live-A", failure_rate=0.2, reject_rate=0.05, delay_ms=400), 2),
        (MockProvider("live-B", failure_rate=0.05, reject_rate=0.05, delay_ms=600), 1),
    ],
    "REGISTRY": [
        (MockProvider("reg-A", failure_rate=0.1, reject_rate=0.05, delay_ms=150), 2),
    ],
}

BREAKERS = {
    provider.name: CircuitBreaker()
    for plan in STAGE_PLANS.values()
    for provider, _ in plan
}

# journey_id -> the task currently running it
in_flight = {}


async def run_stage(journey_id: str, stage: str) -> dict:
    started = time.perf_counter()
    attempts = 0
    last_error = None
    for provider, max_attempts in STAGE_PLANS[stage]:
        breaker = BREAKERS[provider.name]
        for _ in range(max_attempts):
            if not breaker.allow():
                break
            attempts += 1
            try:
                result = await provider.verify(journey_id)
                breaker.record_success()
                result["attempts"] = attempts
                result["total_ms"] = round((time.perf_counter() - started) * 1000, 1)
                return result
            except ProviderError as exc:
                breaker.record_failure()
                last_error = exc
    reason = str(last_error) if last_error else "all providers unavailable (circuits open)"
    raise HTTPException(
        status_code=502,
        detail=f"{stage}: {reason}; gave up after {attempts} attempts",
    )


async def run_journey_flow(journey_id: str) -> dict:
    saved = db.get_stages(journey_id)
    report = []
    status = "VERIFIED"
    for stage in STAGE_ORDER:
        if stage in saved:
            row = saved[stage]
            verified = bool(row["verified"])
            report.append(
                {
                    "stage": stage,
                    "provider": row["provider"],
                    "verified": verified,
                    "attempts": row["attempts"],
                    "total_ms": row["total_ms"],
                    "skipped": True,
                }
            )
        else:
            result = await run_stage(journey_id, stage)
            db.save_stage(journey_id, stage, result)
            verified = result["verified"]
            report.append(
                {
                    "stage": stage,
                    "provider": result["provider"],
                    "verified": verified,
                    "attempts": result["attempts"],
                    "total_ms": result["total_ms"],
                    "skipped": False,
                }
            )
        if not verified:
            status = "REJECTED"
            break
    return {"journey_id": journey_id, "status": status, "stages": report}


@router.post("/journey/{journey_id}")
async def run_journey(journey_id: str):
    task = in_flight.get(journey_id)
    owner = task is None
    if owner:
        task = asyncio.create_task(run_journey_flow(journey_id))
        in_flight[journey_id] = task
        task.add_done_callback(lambda _t: in_flight.pop(journey_id, None))
    result = await asyncio.shield(task)
    if not owner:
        result = {**result, "replayed": True}
    return result


@router.get("/journey/{journey_id}")
async def journey_status(journey_id: str):
    saved = db.get_stages(journey_id)
    completed = []
    status = "VERIFIED"
    next_stage = None
    for stage in STAGE_ORDER:
        row = saved.get(stage)
        if row is None:
            status = "IN_PROGRESS" if saved else "NOT_STARTED"
            next_stage = stage
            break
        completed.append(
            {"stage": stage, "verified": bool(row["verified"]), "provider": row["provider"]}
        )
        if not row["verified"]:
            status = "REJECTED"
            break
    return {
        "journey_id": journey_id,
        "status": status,
        "completed": completed,
        "next_stage": next_stage,
        "running": journey_id in in_flight,
    }


@router.post("/admin/stage-provider/{name}")
async def configure_stage_provider(
    name: str, failure_rate: float | None = None, delay_ms: int | None = None
):
    for plan in STAGE_PLANS.values():
        for provider, _ in plan:
            if provider.name == name:
                if failure_rate is not None:
                    provider.failure_rate = failure_rate
                if delay_ms is not None:
                    provider.delay_ms = delay_ms
                return {
                    "provider": name,
                    "failure_rate": provider.failure_rate,
                    "delay_ms": provider.delay_ms,
                }
    raise HTTPException(status_code=404, detail=f"no provider {name}")
