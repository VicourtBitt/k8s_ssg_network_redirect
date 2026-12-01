"""Fault injection: decides whether a request should fail with HTTP 500.

Modes:
  none       never fail (unless forced through the admin API)
  random     fail each request with probability FAULT_RATE
  scheduled  cycle: healthy for FAULT_HEALTHY_SECONDS, then failing for
             FAULT_FAILING_SECONDS, repeat
  manual     only fail while forced through POST /admin/fault
"""
import random
import threading
import time

VALID_MODES = ("none", "random", "scheduled", "manual")


class FaultInjector:
    def __init__(self, mode="none", rate=0.2, healthy_seconds=60.0,
                 failing_seconds=30.0, clock=time.monotonic, rng=random.random):
        if mode not in VALID_MODES:
            raise ValueError(f"unknown fault mode {mode!r}, expected one of {VALID_MODES}")
        self._mode = mode
        self._rate = rate
        self._healthy_seconds = healthy_seconds
        self._failing_seconds = failing_seconds
        self._clock = clock
        self._rng = rng
        self._started_at = clock()
        self._forced_reason = None
        self._lock = threading.Lock()

    def force(self, reason="forced outage"):
        with self._lock:
            self._forced_reason = reason

    def clear(self):
        with self._lock:
            self._forced_reason = None

    def failure_reason(self):
        """Return a reason string if the current request must fail, else None."""
        with self._lock:
            if self._forced_reason:
                return self._forced_reason
        if self._mode == "random" and self._rng() < self._rate:
            return "random fault (simulated overload)"
        if self._mode == "scheduled" and self._in_failing_window():
            return "scheduled fault window (simulated crash)"
        return None

    def status(self):
        return {
            "mode": self._mode,
            "rate": self._rate,
            "healthy_seconds": self._healthy_seconds,
            "failing_seconds": self._failing_seconds,
            "forced": self._forced_reason,
            "failing_now": self.failure_reason() is not None,
        }

    def _in_failing_window(self):
        cycle = self._healthy_seconds + self._failing_seconds
        if cycle <= 0:
            return False
        elapsed = (self._clock() - self._started_at) % cycle
        return elapsed >= self._healthy_seconds
