import asyncio
import sys

import httpx


async def main(journey_id):
    async with httpx.AsyncClient(timeout=30) as client:
        responses = await asyncio.gather(
            *[client.post(f"http://127.0.0.1:8000/verify/{journey_id}") for _ in range(10)]
        )
    fresh = [
        r.json()
        for r in responses
        if r.status_code == 200 and not r.json().get("replayed")
    ]
    print(len(fresh), "of 10 requests ran the provider flow")


asyncio.run(main(sys.argv[1]))
