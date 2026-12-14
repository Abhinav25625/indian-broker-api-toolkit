"""Thread-safe token-bucket rate limiter that works with any broker SDK.

Self-contained, standard library only.

    from toolkit.rate_limiter import RateLimiter

    limiter = RateLimiter(10, per=1)                      # 10 calls per second
    limiter = RateLimiter(10, per=1, also=[(400, 60)])    # ... and 400 per minute

    with limiter:
        kite.place_order(...)

    @limiter
    def place(...): ...

Each window is a bucket holding up to ``rate`` tokens that refills continuously at
``rate / per`` tokens per second, so a full bucket allows a burst of ``rate`` calls. A call
waits until every window has a token. This limits the client side only; the broker's own
accounting may differ, so keep some headroom.
"""

from __future__ import annotations

import argparse
import functools
import threading
import time
from collections.abc import Callable, Iterable
from typing import Any

_EPS = 1e-9


class _Bucket:
    def __init__(self, rate: float, per: float, now: float) -> None:
        if rate <= 0 or per <= 0:
            raise ValueError("rate and per must be positive")
        self.capacity = float(rate)
        self.refill = rate / per  # tokens per second
        self.tokens = float(rate)
        self.stamp = now

    def update(self, now: float) -> None:
        elapsed = max(0.0, now - self.stamp)
        self.tokens = min(self.capacity, self.tokens + elapsed * self.refill)
        self.stamp = now

    def wait_needed(self) -> float:
        if self.tokens >= 1.0 - _EPS:  # tolerate float rounding so a wait always makes progress
            return 0.0
        return (1.0 - self.tokens) / self.refill


class RateLimiter:
    def __init__(
        self,
        rate: float,
        per: float = 1.0,
        *,
        also: Iterable[tuple[float, float]] = (),
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._clock = clock
        self._sleep = sleep
        self._lock = threading.Lock()
        now = clock()
        self._buckets = [_Bucket(rate, per, now)] + [_Bucket(r, p, now) for r, p in also]

    def acquire(self, timeout: float | None = None) -> bool:
        """Take one token, waiting if needed. Returns False if ``timeout`` would be exceeded."""
        deadline = None if timeout is None else self._clock() + timeout
        while True:
            with self._lock:
                now = self._clock()
                for b in self._buckets:
                    b.update(now)
                wait = max(b.wait_needed() for b in self._buckets)
                if wait == 0.0:
                    for b in self._buckets:
                        b.tokens -= 1.0
                    return True
                if deadline is not None and now + wait > deadline:
                    return False
            self._sleep(wait)

    def try_acquire(self) -> bool:
        """Take a token only if one is available right now."""
        return self.acquire(timeout=0)

    def __enter__(self) -> RateLimiter:
        self.acquire()
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def __call__(self, func: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            self.acquire()
            return func(*args, **kwargs)

        return wrapper


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="python -m toolkit.rate_limiter",
        description="Demo: fire N calls through a limiter and print when each one is let through.",
    )
    p.add_argument("--rate", type=float, default=5, help="calls per window (default 5)")
    p.add_argument("--per", type=float, default=1.0, help="window in seconds (default 1)")
    p.add_argument("--calls", type=int, default=12, help="number of calls (default 12)")
    args = p.parse_args(argv)
    limiter = RateLimiter(args.rate, per=args.per)
    start = time.monotonic()
    for i in range(1, args.calls + 1):
        with limiter:
            print(f"call {i:3d} at +{time.monotonic() - start:6.2f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
