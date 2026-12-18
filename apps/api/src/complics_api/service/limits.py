"""Per-IP token bucket and a global daily LLM budget."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import UTC, datetime


@dataclass
class TokenBucket:
    rate_per_min: float
    burst: int
    buckets: dict[str, tuple[float, float]] = field(default_factory=dict[str, tuple[float, float]])

    def allow(self, key: str, now: float | None = None) -> tuple[bool, float]:
        """(allowed, seconds until the next token)."""
        now = time.monotonic() if now is None else now
        tokens, last = self.buckets.get(key, (float(self.burst), now))
        tokens = min(self.burst, tokens + (now - last) * self.rate_per_min / 60)
        if tokens >= 1:
            self.buckets[key] = (tokens - 1, now)
            return True, 0.0
        self.buckets[key] = (tokens, now)
        return False, (1 - tokens) * 60 / self.rate_per_min
        # Old keys are dropped by prune(); the map stays small at portfolio traffic.

    def prune(self, now: float | None = None, idle: float = 3600) -> None:
        now = time.monotonic() if now is None else now
        for key in [k for k, (_, last) in self.buckets.items() if now - last > idle]:
            del self.buckets[key]


@dataclass
class DailyBudget:
    """LLM calls per UTC day, across all users. Protects the providers' free quotas."""

    limit: int
    day: str = ""
    used: int = 0

    def _roll(self) -> None:
        today = datetime.now(UTC).date().isoformat()
        if today != self.day:
            self.day, self.used = today, 0

    def take(self) -> bool:
        self._roll()
        if self.used >= self.limit:
            return False
        self.used += 1
        return True

    def remaining(self) -> int:
        self._roll()
        return max(0, self.limit - self.used)
