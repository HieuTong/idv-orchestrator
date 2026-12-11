import time


class CircuitBreaker:
    def __init__(self, failure_threshold=5, reset_after_s=10):
        self.failure_threshold = failure_threshold
        self.reset_after_s = reset_after_s
        self.consecutive_failures = 0
        self.opened_at = None

    def allow(self) -> bool:
        if self.opened_at is None:
            return True
        if time.monotonic() - self.opened_at >= self.reset_after_s:
            # half-open: let one test call through, restart the timer for the rest
            self.opened_at = time.monotonic()
            return True
        return False

    def record_success(self):
        self.consecutive_failures = 0
        self.opened_at = None

    def record_failure(self):
        self.consecutive_failures += 1
        if self.consecutive_failures >= self.failure_threshold:
            self.opened_at = time.monotonic()

    def reset(self):
        self.consecutive_failures = 0
        self.opened_at = None

    @property
    def state(self) -> str:
        return "open" if self.opened_at is not None else "closed"
