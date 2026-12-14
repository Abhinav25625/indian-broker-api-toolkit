import threading

import pytest

from toolkit.rate_limiter import RateLimiter


class FakeTime:
    def __init__(self):
        self.now = 0.0
        self.sleeps = []

    def clock(self):
        return self.now

    def sleep(self, s):
        self.sleeps.append(s)
        self.now += s


def make(rate, per=1.0, **kw):
    t = FakeTime()
    return RateLimiter(rate, per, clock=t.clock, sleep=t.sleep, **kw), t


def test_burst_then_throttle():
    lim, t = make(10, 1)
    for _ in range(10):
        lim.acquire()
    assert t.now == 0 and t.sleeps == []
    lim.acquire()
    assert t.now == pytest.approx(0.1)


def test_sustained_rate():
    lim, t = make(5, 1)
    for _ in range(25):
        lim.acquire()
    # 5 free, then 20 more at 5/s = 4 s
    assert t.now == pytest.approx(4.0)


def test_refill_over_time():
    lim, t = make(2, 1)
    lim.acquire()
    lim.acquire()
    t.now += 1.0
    assert lim.try_acquire() and lim.try_acquire()
    assert not lim.try_acquire()


def test_capacity_does_not_exceed_rate_after_idle():
    lim, t = make(3, 1)
    t.now += 100
    assert [lim.try_acquire() for _ in range(4)] == [True, True, True, False]


def test_multiple_windows_minute_cap_binds():
    lim, t = make(10, 1, also=[(20, 60)])
    for _ in range(20):
        lim.acquire()
    # 21st must wait for the per-minute bucket (20/60 tokens/s -> 3 s per token)
    lim.acquire()
    assert t.now >= 3.0 - 1e-9
    # and the burst never exceeded 10 in the first second
    lim2, t2 = make(10, 1, also=[(20, 60)])
    assert sum(lim2.try_acquire() for _ in range(15)) == 10


def test_timeout():
    lim, t = make(1, 10)
    lim.acquire()
    assert lim.acquire(timeout=1) is False
    assert t.now == 0
    assert lim.acquire(timeout=11) is True


def test_context_manager_and_decorator():
    lim, t = make(1, 1)
    with lim:
        pass
    with lim:
        pass
    assert t.now == pytest.approx(1.0)

    @lim
    def f(x, y=1):
        """doc"""
        return x + y

    assert f(1, y=2) == 3 and f.__name__ == "f" and f.__doc__ == "doc"
    assert t.now == pytest.approx(2.0)


def test_invalid_args():
    with pytest.raises(ValueError):
        RateLimiter(0)
    with pytest.raises(ValueError):
        RateLimiter(1, per=-1)


def test_thread_safety_never_exceeds_burst():
    lim = RateLimiter(50, per=3600)  # no meaningful refill during the test
    got = []

    def worker():
        got.append(sum(lim.try_acquire() for _ in range(20)))

    threads = [threading.Thread(target=worker) for _ in range(10)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    assert sum(got) == 50
