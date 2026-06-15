"""Exponential moving average smoother for positions."""
from __future__ import annotations

import time
import config
from backend.models import Position


class PositionSmoother:
    def __init__(self, alpha: float = config.EMA_ALPHA, stale_sec: float = config.STALE_CLIENT_SEC):
        self.alpha = max(0.01, min(1.0, alpha))
        self.stale_sec = stale_sec
        self._state: dict[str, tuple[float, float, float]] = {}

    def apply(self, position: Position) -> Position:
        prev = self._state.get(position.client_mac)
        if prev is None or position.ts - prev[2] > self.stale_sec:
            x, y = position.x, position.y
        else:
            x = self.alpha * position.x + (1 - self.alpha) * prev[0]
            y = self.alpha * position.y + (1 - self.alpha) * prev[1]
        self._state[position.client_mac] = (x, y, position.ts)
        return position.model_copy(update={"x": x, "y": y})

    def cleanup(self) -> None:
        now = time.time()
        self._state = {k: v for k, v in self._state.items() if now - v[2] <= self.stale_sec}
