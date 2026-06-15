"""Pydantic models shared by API, collector and UI."""
from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field, field_validator


class RSSIMeasurement(BaseModel):
    client_mac: str = Field(..., description="Observed device MAC address")
    ap_mac: str = Field(..., description="Locator/AP identifier")
    rssi: float = Field(..., ge=-110, le=0)
    ts: float = Field(..., description="Unix timestamp seconds")
    channel: int | None = None
    ssid: str | None = None
    raw: dict[str, Any] | None = None

    @field_validator("client_mac", "ap_mac")
    @classmethod
    def mac_lower(cls, value: str) -> str:
        return value.strip().lower().replace("-", ":")


class APReading(BaseModel):
    ap_mac: str
    rssi: float
    distance_m: float
    samples: int
    age_sec: float


class Position(BaseModel):
    client_mac: str
    x: float
    y: float
    confidence: float
    ts: float
    readings: list[APReading]
    method: str = "weighted_lsq"


class AccessPointStatus(BaseModel):
    mac: str
    x: float
    y: float
    mode: str
    last_seen: float | None = None
    samples: int = 0
    online: bool = False


class SystemStatus(BaseModel):
    broker_connected: bool
    mqtt_host: str
    mqtt_port: int
    mqtt_topic: str
    active_aps: list[AccessPointStatus]
    clients_tracked: int
    positions_cached: int
    uptime_sec: float
