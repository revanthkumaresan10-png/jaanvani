"""Three-state Circuit Breaker for resilient multi-model AI/Voice routing."""

import time
from dataclasses import dataclass, field


@dataclass
class ProviderCircuitBreaker:
    """Tracks per-provider failures and trips OPEN to avoid cascading latency."""

    failure_threshold: int = 3
    recovery_timeout_sec: float = 15.0
    _failures: dict[str, int] = field(default_factory=dict)
    _opened_at: dict[str, float] = field(default_factory=dict)

    def state(self, provider: str) -> str:
        """Return CLOSED, OPEN, or HALF_OPEN for the given provider."""
        opened_at = self._opened_at.get(provider)
        if opened_at is None:
            return "CLOSED"
        if (time.monotonic() - opened_at) >= self.recovery_timeout_sec:
            return "HALF_OPEN"
        return "OPEN"

    def allow_request(self, provider: str) -> bool:
        """True if provider is CLOSED or HALF_OPEN."""
        return self.state(provider) != "OPEN"

    def record_success(self, provider: str) -> None:
        """Reset failure counters on a successful call."""
        self._failures.pop(provider, None)
        self._opened_at.pop(provider, None)

    def record_failure(self, provider: str) -> None:
        """Increment failure count and trip OPEN when threshold is reached."""
        count = self._failures.get(provider, 0) + 1
        self._failures[provider] = count
        if count >= self.failure_threshold:
            self._opened_at[provider] = time.monotonic()


# Shared process-wide breaker instance
circuit_breaker = ProviderCircuitBreaker()
