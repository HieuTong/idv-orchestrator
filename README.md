
## Multi-stage journeys

`POST /journey/{journey_id}` runs three stages in order: DOC_CHECK, LIVENESS, REGISTRY. Each stage has its own simulated providers, retries, fallback and circuit breaker.

- Each finished stage is saved in SQLite under `(journey_id, stage)`. A stage that already passed is skipped on later calls, so a provider is never called twice for the same stage.
- If every provider of a stage fails, the endpoint returns 502 naming the stage. Earlier stages stay saved, and calling the endpoint again resumes at the failed stage.
- A stage that answers "not verified" ends the journey as REJECTED.
- `GET /journey/{journey_id}` returns `status`, `completed`, `next_stage` and `running` without running anything.

Measured with `resume_test.py`: with both LIVENESS providers forced to fail, the journey stopped at LIVENESS with DOC_CHECK saved. After the providers recovered, the next call skipped DOC_CHECK and finished the journey. A journey where nothing failed took about 750 ms (200 + 400 + 150 ms of simulated provider delay).

Limits: the stages run server-side in one call, whereas a real app would need user input (photo, selfie) between stages. The `/admin/...` endpoints are unauthenticated.

## Multi-stage journeys

`POST /journey/{journey_id}` runs three stages in order: DOC_CHECK, LIVENESS, REGISTRY. Each stage has its own simulated providers, retries, fallback and circuit breaker.

- Each finished stage is saved in SQLite under `(journey_id, stage)`. A stage that already passed is skipped on later calls, so a provider is never called twice for the same stage.
- If every provider of a stage fails, the endpoint returns 502 naming the stage. Earlier stages stay saved, and calling the endpoint again resumes at the failed stage.
- A stage that answers "not verified" ends the journey as REJECTED.
- `GET /journey/{journey_id}` returns `status`, `completed`, `next_stage` and `running` without running anything.

Measured with `resume_test.py`: with both LIVENESS providers forced to fail, the journey stopped at LIVENESS with DOC_CHECK saved. After the providers recovered, the next call skipped DOC_CHECK and finished the journey. A journey where nothing failed took about 750 ms (200 + 400 + 150 ms of simulated provider delay).

Limits: the stages run server-side in one call, whereas a real app would need user input (photo, selfie) between stages. The `/admin/...` endpoints are unauthenticated.
# idv-orchestrator
# idv-orchestrator
# idv-orchestrator
# idv-orchestrator
