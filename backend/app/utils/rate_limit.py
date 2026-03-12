import asyncio
import time
from typing import Awaitable, Callable, Optional


Clock = Callable[[], float]
Sleep = Callable[[float], Awaitable[None]]


class GlobalRateLimiter:
    def __init__(
        self,
        rpm_limit: Optional[int],
        *,
        clock: Clock = time.monotonic,
        sleep: Sleep = asyncio.sleep,
    ):
        self._clock = clock
        self._sleep = sleep
        self._lock = asyncio.Lock()
        self._next_slot_at = 0.0
        self._interval_seconds = 0.0
        self._rpm_limit: Optional[int] = None
        self.configure(rpm_limit)

    @property
    def rpm_limit(self) -> Optional[int]:
        return self._rpm_limit

    def configure(self, rpm_limit: Optional[int]) -> None:
        if rpm_limit is None:
            self._rpm_limit = None
            self._interval_seconds = 0.0
            self._next_slot_at = 0.0
            return
        if rpm_limit < 1:
            raise ValueError('RPM limit must be at least 1.')
        self._rpm_limit = rpm_limit
        self._interval_seconds = 60.0 / rpm_limit
        self._next_slot_at = 0.0

    async def acquire(self) -> None:
        if self._interval_seconds == 0.0:
            return
        async with self._lock:
            now = self._clock()
            wait_seconds = self._next_slot_at - now
            if wait_seconds > 0:
                await self._sleep(wait_seconds)
                now = self._clock()
            self._next_slot_at = max(self._next_slot_at, now) + self._interval_seconds
