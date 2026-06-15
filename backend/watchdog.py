"""Access point watchdog helpers."""
from __future__ import annotations

import time

import config
from backend.models import AccessPointStatus


def build_ap_status(ap_stats: dict[str, dict], online_after_sec: float = 15.0) -> list[AccessPointStatus]:
    now = time.time()
    aps = config.get_access_points()
    result: list[AccessPointStatus] = []
    for mac, ap in aps.items():
        stats = ap_stats.get(mac, {})
        last_seen = stats.get("last_seen")
        result.append(AccessPointStatus(
            mac=mac,
            x=ap.x,
            y=ap.y,
            mode=ap.mode,
            last_seen=last_seen,
            samples=int(stats.get("samples") or 0),
            online=bool(last_seen and now - float(last_seen) <= online_after_sec),
        ))
    return result
