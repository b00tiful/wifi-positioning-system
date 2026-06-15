"""MQTT collector and in-memory RSSI aggregation store."""
from __future__ import annotations

import json
import logging
import re
import threading
import time
from collections import defaultdict, deque
from typing import Any, Iterable

try:
    import paho.mqtt.client as mqtt
except Exception:  # pragma: no cover
    mqtt = None

import config
from backend.models import RSSIMeasurement

log = logging.getLogger(__name__)
MAC_RE = re.compile(r"(?:[0-9a-fA-F]{2}[:-]){5}[0-9a-fA-F]{2}")
RSSI_RE = re.compile(r"(?:rssi|signal|level)[^\-\d]*(-?\d+(?:\.\d+)?)", re.I)


class RSSIStore:
    def __init__(self, window_sec: float = config.RSSI_WINDOW_SEC):
        self.window_sec = window_sec
        self._lock = threading.RLock()
        self._data: dict[str, dict[str, deque[tuple[float, float]]]] = defaultdict(lambda: defaultdict(deque))
        self._ap_last_seen: dict[str, float] = {}
        self._ap_samples: dict[str, int] = defaultdict(int)

    def add(self, measurement: RSSIMeasurement) -> None:
        with self._lock:
            q = self._data[measurement.client_mac][measurement.ap_mac]
            q.append((measurement.ts, float(measurement.rssi)))
            self._ap_last_seen[measurement.ap_mac] = measurement.ts
            self._ap_samples[measurement.ap_mac] += 1
            self._cleanup_locked(time.time())

    def _cleanup_locked(self, now: float) -> None:
        cutoff = now - self.window_sec
        stale_cutoff = now - config.STALE_CLIENT_SEC
        for client in list(self._data.keys()):
            for ap in list(self._data[client].keys()):
                q = self._data[client][ap]
                while q and q[0][0] < cutoff:
                    q.popleft()
                if not q:
                    del self._data[client][ap]
            if not self._data[client]:
                self._data.pop(client, None)
                continue
            last = max((q[-1][0] for q in self._data[client].values() if q), default=0)
            if last < stale_cutoff:
                self._data.pop(client, None)

    def aggregated(self) -> dict[str, dict[str, dict[str, float | int]]]:
        now = time.time()
        with self._lock:
            self._cleanup_locked(now)
            result: dict[str, dict[str, dict[str, float | int]]] = {}
            for client, aps in self._data.items():
                result[client] = {}
                for ap, samples in aps.items():
                    if not samples:
                        continue
                    values = [rssi for _, rssi in samples]
                    weights = [i + 1 for i in range(len(values))]
                    avg = sum(v * w for v, w in zip(values, weights)) / sum(weights)
                    result[client][ap] = {"rssi": avg, "samples": len(values), "last_seen": samples[-1][0]}
            return result

    def ap_stats(self) -> dict[str, dict[str, float | int | None]]:
        with self._lock:
            return {
                ap: {"last_seen": self._ap_last_seen.get(ap), "samples": self._ap_samples.get(ap, 0)}
                for ap in set(config.AP_COORDS) | set(self._ap_last_seen)
            }

    def client_count(self) -> int:
        with self._lock:
            return len(self._data)


class MQTTCollector:
    def __init__(self, store: RSSIStore):
        self.store = store
        self.connected = False
        self.client = None
        self._on_sample = None

    def set_sample_callback(self, callback):
        self._on_sample = callback

    def start(self) -> None:
        if mqtt is None:
            log.warning("paho-mqtt is not installed; MQTT collector disabled")
            return
        self.client = mqtt.Client(client_id=config.MQTT_CLIENT_ID, callback_api_version=mqtt.CallbackAPIVersion.VERSION2)
        if config.MQTT_USERNAME:
            self.client.username_pw_set(config.MQTT_USERNAME, config.MQTT_PASSWORD)
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message
        self.client.connect_async(config.MQTT_HOST, config.MQTT_PORT, config.MQTT_KEEPALIVE)
        self.client.loop_start()
        log.info("MQTT collector connecting to %s:%s topic=%s", config.MQTT_HOST, config.MQTT_PORT, config.MQTT_TOPIC)

    def stop(self) -> None:
        if self.client:
            self.client.loop_stop()
            self.client.disconnect()

    def _on_connect(self, client, userdata, flags, reason_code, properties=None):
        self.connected = True
        client.subscribe(config.MQTT_TOPIC)
        log.info("MQTT connected: %s", reason_code)

    def _on_disconnect(self, client, userdata, flags, reason_code, properties=None):
        self.connected = False
        log.warning("MQTT disconnected: %s", reason_code)

    def _on_message(self, client, userdata, msg):
        payload = msg.payload.decode("utf-8", errors="replace")
        samples = parse_payload(payload, time.time())
        if not samples:
            log.debug("Unparsed MQTT payload: %s", payload[:500])
        for sample in samples:
            self.store.add(sample)
            if self._on_sample:
                self._on_sample(sample)


def _pick(obj: dict[str, Any], *names: str) -> Any:
    for name in names:
        if name in obj and obj[name] is not None:
            return obj[name]
    return None


def parse_payload(payload: str, now: float | None = None) -> list[RSSIMeasurement]:
    now = now or time.time()
    payload = payload.strip()
    if not payload:
        return []
    try:
        data = json.loads(payload)
        return list(_parse_json(data, now))
    except Exception:
        return list(_parse_text(payload, now))


def _parse_json(data: Any, now: float) -> Iterable[RSSIMeasurement]:
    if isinstance(data, list):
        for item in data:
            yield from _parse_json(item, now)
        return
    if not isinstance(data, dict):
        return

    for key in ("measurements", "samples", "devices", "data", "clients"):
        if isinstance(data.get(key), list):
            parent_ap = _pick(data, "ap_mac", "ap_id", "ap", "locator", "bssid", "radio_mac", "sensor_mac")
            for item in data[key]:
                if isinstance(item, dict) and parent_ap and not _pick(item, "ap_mac", "ap_id", "ap", "locator", "bssid", "radio_mac", "sensor_mac"):
                    item = {**item, "ap_mac": parent_ap}
                yield from _parse_json(item, now)
            return

    client_mac = _pick(data, "client_mac", "device_mac", "client", "station", "sta", "mac")
    ap_mac = _pick(data, "ap_mac", "ap_id", "ap", "locator", "bssid", "radio_mac", "sensor_mac")
    rssi = _pick(data, "rssi", "signal", "signal_dbm", "level")
    if client_mac and ap_mac and rssi is not None:
        try:
            yield RSSIMeasurement(
                client_mac=str(client_mac),
                ap_mac=config.normalize_mac(str(ap_mac)) or str(ap_mac),
                rssi=float(rssi),
                ts=float(_pick(data, "ts", "timestamp", "time") or now),
                channel=_pick(data, "channel", "chan"),
                ssid=_pick(data, "ssid", "essid"),
                raw=data,
            )
        except Exception as exc:
            log.debug("Invalid RSSI sample skipped: %s data=%r", exc, data)


def _parse_text(payload: str, now: float) -> Iterable[RSSIMeasurement]:
    macs = MAC_RE.findall(payload)
    rssi_match = RSSI_RE.search(payload)
    if len(macs) >= 2 and rssi_match:
        yield RSSIMeasurement(
            client_mac=macs[0],
            ap_mac=config.normalize_mac(macs[1]) or macs[1],
            rssi=float(rssi_match.group(1)),
            ts=now,
            raw={"payload": payload},
        )
