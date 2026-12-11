from app.ratelimit import RateLimiter


def test_limiter_blocks_after_limit_and_recovers():
    now = [0.0]
    limiter = RateLimiter(limit=3, window_seconds=60, clock=lambda: now[0])
    assert [limiter.allow("ip") for _ in range(3)] == [True, True, True]
    assert limiter.allow("ip") is False
    assert limiter.allow("other") is True

    now[0] = 61.0
    assert limiter.allow("ip") is True
