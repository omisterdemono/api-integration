import asyncio
import time
from enum import Enum

class State(Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"

class CircuitBreaker:
    def __init__(self, fail_max: int = 5, reset_timeout: float = 30.0, half_open_success_threshold: int = 1):
        self.fail_max = fail_max
        self.reset_timeout = reset_timeout
        self.half_open_success_threshold = half_open_success_threshold
        self._fail_count = 0
        self._state = State.CLOSED
        self._opened_at = None
        self._lock = asyncio.Lock()
        self._half_open_successes = 0

    async def call(self, func, *args, **kwargs):
        async with self._lock:
            if self._state == State.OPEN:
                # check reset timeout
                if self._opened_at is not None and time.time() - self._opened_at >= self.reset_timeout:
                    self._state = State.HALF_OPEN
                    self._half_open_successes = 0
                else:
                    raise RuntimeError("Circuit is open")

        try:
            result = await func(*args, **kwargs)
        except Exception as e:
            await self._record_failure()
            raise
        else:
            await self._record_success()
            return result

    async def _record_failure(self):
        async with self._lock:
            self._fail_count += 1
            if self._state == State.HALF_OPEN:
                # on first failure -> open
                self._state = State.OPEN
                self._opened_at = time.time()
                self._fail_count = 0
            elif self._fail_count >= self.fail_max:
                self._state = State.OPEN
                self._opened_at = time.time()
                self._fail_count = 0

    async def _record_success(self):
        async with self._lock:
            if self._state == State.HALF_OPEN:
                self._half_open_successes += 1
                if self._half_open_successes >= self.half_open_success_threshold:
                    self._state = State.CLOSED
                    self._fail_count = 0
            else:
                # normal success in CLOSED resets fail count
                self._fail_count = 0

    @property
    def state(self):
        return self._state.value
