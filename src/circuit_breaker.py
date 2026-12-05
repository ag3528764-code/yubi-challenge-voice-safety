from __future__ import annotations

from collections import deque
from enum import Enum
import threading


class BreakerState(str, Enum):
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


class SafetyCircuitBreaker:
    """Sliding-window circuit breaker enforcing fail-closed protection under SLA/attack spikes."""

    def __init__(
        self,
        window_size: int = 100,
        failure_threshold_ratio: float = 0.25,
        recovery_probes: int = 10,
    ) -> None:
        self._lock = threading.Lock()
        self._window: deque[bool] = deque(maxlen=window_size)
        self._threshold = failure_threshold_ratio
        self._recovery_probes = recovery_probes
        self._consecutive_successes = 0
        self.state: BreakerState = BreakerState.CLOSED

    def record_outcome(self, healthy: bool) -> BreakerState:
        with self._lock:
            self._window.append(healthy)
            if self.state == BreakerState.CLOSED:
                if len(self._window) >= self._window.maxlen // 2:
                    unhealthy_ratio = 1.0 - (sum(self._window) / len(self._window))
                    if unhealthy_ratio >= self._threshold:
                        self.state = BreakerState.OPEN
                        self._consecutive_successes = 0
            elif self.state == BreakerState.OPEN:
                if healthy:
                    self._consecutive_successes += 1
                    if self._consecutive_successes >= self._recovery_probes:
                        self.state = BreakerState.HALF_OPEN
                else:
                    self._consecutive_successes = 0
            elif self.state == BreakerState.HALF_OPEN:
                if healthy:
                    self._consecutive_successes += 1
                    if self._consecutive_successes >= self._recovery_probes * 2:
                        self.state = BreakerState.CLOSED
                else:
                    self.state = BreakerState.OPEN
                    self._consecutive_successes = 0
            return self.state