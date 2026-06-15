"""RSSI to distance conversion and weighted trilateration engine."""
from __future__ import annotations

import math
import time
from typing import Mapping

import numpy as np

try:
    from scipy.optimize import least_squares
except Exception:  # pragma: no cover, fallback for minimal installs
    least_squares = None

import config
from backend.models import APReading, Position


def rssi_to_distance(rssi: float, tx_power: float = config.TX_POWER_DBM, n: float = config.PATH_LOSS_N) -> float:
    """Convert RSSI to distance using the log-distance path loss model."""
    rssi = max(config.MIN_RSSI_DBM, min(config.MAX_RSSI_DBM, float(rssi)))
    n = max(0.5, float(n))
    distance = 10 ** ((tx_power - rssi) / (10 * n))
    return max(0.1, min(config.MAX_DISTANCE_M, distance))


def _initial_guess(points: np.ndarray, distances: np.ndarray, weights: np.ndarray) -> np.ndarray:
    inv = 1.0 / np.maximum(distances, 0.2)
    w = weights * inv
    if np.sum(w) <= 0:
        return np.mean(points, axis=0)
    return np.average(points, axis=0, weights=w)


def _clip_room(xy: np.ndarray) -> tuple[float, float]:
    return (
        float(np.clip(xy[0], 0.0, config.ROOM_WIDTH_M)),
        float(np.clip(xy[1], 0.0, config.ROOM_HEIGHT_M)),
    )


def estimate_position(client_mac: str, aggregated: Mapping[str, dict], now: float | None = None) -> Position | None:
    """Estimate a client position from aggregated RSSI per AP.

    aggregated format: {ap_mac: {"rssi": float, "samples": int, "last_seen": float}}
    """
    now = now or time.time()
    aps = config.get_access_points()
    rows: list[tuple[str, float, float, float, int, float]] = []
    readings: list[APReading] = []

    for ap_mac, item in aggregated.items():
        ap_id = config.normalize_mac(ap_mac) or ap_mac
        ap = aps.get(ap_id)
        if not ap:
            continue
        rssi = float(item["rssi"])
        distance = rssi_to_distance(rssi)
        samples = int(item.get("samples", 1))
        age = max(0.0, now - float(item.get("last_seen", now)))
        rows.append((ap_id, ap.x, ap.y, distance, samples, age))
        readings.append(APReading(ap_mac=ap_id, rssi=rssi, distance_m=distance, samples=samples, age_sec=age))

    if len(rows) < config.MIN_APS_FOR_POSITION:
        return None

    points = np.array([[r[1], r[2]] for r in rows], dtype=float)
    distances = np.array([r[3] for r in rows], dtype=float)
    samples = np.array([r[4] for r in rows], dtype=float)
    ages = np.array([r[5] for r in rows], dtype=float)
    weights = np.sqrt(np.maximum(samples, 1.0)) / np.maximum(distances, 0.5)
    weights *= np.exp(-ages / max(config.RSSI_WINDOW_SEC, 1.0))

    guess = _initial_guess(points, distances, weights)

    if least_squares is not None:
        def residual(xy: np.ndarray) -> np.ndarray:
            return (np.linalg.norm(points - xy, axis=1) - distances) * weights

        result = least_squares(
            residual,
            guess,
            bounds=([0.0, 0.0], [config.ROOM_WIDTH_M, config.ROOM_HEIGHT_M]),
            max_nfev=200,
        )
        xy = result.x
        residuals = residual(xy)
    else:
        xy = guess.copy()
        lr = 0.03
        for _ in range(250):
            diff = xy - points
            norms = np.maximum(np.linalg.norm(diff, axis=1), 1e-6)
            grad = np.sum(((norms - distances) * weights)[:, None] * diff / norms[:, None], axis=0)
            xy -= lr * grad
            xy[0], xy[1] = _clip_room(xy)
        residuals = (np.linalg.norm(points - xy, axis=1) - distances) * weights

    x, y = _clip_room(xy)
    rmse = math.sqrt(float(np.mean(np.square(residuals)))) if len(residuals) else 99.0
    geometry_bonus = min(1.0, len(rows) / 5.0)
    confidence = geometry_bonus * (1.0 / (1.0 + rmse))
    confidence = float(np.clip(confidence, 0.0, 1.0))

    return Position(
        client_mac=client_mac,
        x=x,
        y=y,
        confidence=confidence,
        ts=now,
        readings=readings,
    )
