"""Optional demo limits for a shared, hosted demo (off by default).

DEMO_MAX_DAILY    global questions per UTC day (0 or unset = no limit)
DEMO_MAX_PER_IP   questions per client per hour (0 or unset = no limit)
Counters live in memory, so they reset when the host restarts. They bound one
running instance; the model provider's own free quota remains the hard stop."""
from __future__ import annotations

import os
import time
from collections import defaultdict, deque
from datetime import datetime, timezone


class DemoLimits:
    def __init__(self, daily: int = 0, per_ip_hour: int = 0, clock=time.time):
        self.daily, self.per_ip_hour, self.clock = daily, per_ip_hour, clock
        self._day = None
        self._count = 0
        self._ip: dict[str, deque] = defaultdict(deque)

    @classmethod
    def from_env(cls) -> "DemoLimits":
        def num(name):
            try:
                return max(0, int(os.environ.get(name, "0")))
            except ValueError:
                return 0
        return cls(num("DEMO_MAX_DAILY"), num("DEMO_MAX_PER_IP"))

    def check(self, client: str = "") -> str | None:
        """Return a Hebrew refusal message, or None and count the question."""
        now = self.clock()
        day = datetime.fromtimestamp(now, timezone.utc).date()
        if day != self._day:
            self._day, self._count = day, 0
        if self.daily and self._count >= self.daily:
            return "הדמו הגיע למכסת השאלות היומית שלו. נסו שוב מחר."
        if self.per_ip_hour:
            q = self._ip[client or "?"]
            while q and now - q[0] > 3600:
                q.popleft()
            if len(q) >= self.per_ip_hour:
                return "הגעתם למספר השאלות המותר לשעה. נסו שוב מאוחר יותר."
            q.append(now)
        self._count += 1
        return None
