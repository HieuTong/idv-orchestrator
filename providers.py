import asyncio
import random
import time


class ProviderError(Exception):
    """The provider itself broke (outage, timeout). Not the same as 'not verified'."""


class MockProvider:
    def __init__(self, name, failure_rate=0.0, reject_rate=0.0, delay_ms=100, seed=None):
        self.name = name
        self.failure_rate = failure_rate  # chance the provider breaks
        self.reject_rate = reject_rate    # chance it answers "not verified"
        self.delay_ms = delay_ms
        self._rng = random.Random(seed)   # a seed makes tests repeatable

    async def verify(self, journey_id: str) -> dict:
        started = time.perf_counter()
        await asyncio.sleep(self.delay_ms / 1000)
        if self._rng.random() < self.failure_rate:
            raise ProviderError(f"provider {self.name} failed")
        verified = self._rng.random() >= self.reject_rate
        return {
            "provider": self.name,
            "journey_id": journey_id,
            "verified": verified,
            "duration_ms": round((time.perf_counter() - started) * 1000, 1),
        }
