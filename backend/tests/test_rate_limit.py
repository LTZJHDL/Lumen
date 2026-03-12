import pytest

from app.utils.rate_limit import GlobalRateLimiter


@pytest.mark.asyncio
async def test_global_rate_limiter_spaces_requests() -> None:
    current_time = [0.0]
    sleep_calls: list[float] = []

    def clock() -> float:
        return current_time[0]

    async def sleep(seconds: float) -> None:
        sleep_calls.append(seconds)
        current_time[0] += seconds

    limiter = GlobalRateLimiter(60, clock=clock, sleep=sleep)

    await limiter.acquire()
    await limiter.acquire()
    await limiter.acquire()

    assert sleep_calls == [1.0, 1.0]


@pytest.mark.asyncio
async def test_global_rate_limiter_is_noop_when_disabled() -> None:
    sleep_calls: list[float] = []

    async def sleep(seconds: float) -> None:
        sleep_calls.append(seconds)

    limiter = GlobalRateLimiter(None, sleep=sleep)
    await limiter.acquire()

    assert sleep_calls == []
