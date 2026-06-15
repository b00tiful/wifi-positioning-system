"""Central configuration for the Wi-Fi RTLS system."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
LOG_DIR = BASE_DIR / "logs"

# MQTT broker settings
MQTT_HOST = "127.0.0.1"
MQTT_PORT = 1883
MQTT_TOPIC = "qtracker_input_mqtt"
MQTT_CLIENT_ID = "rtls-backend"
MQTT_KEEPALIVE = 60
MQTT_USERNAME = "rtls_user"
MQTT_PASSWORD = "rtls_password"

# Wi-Fi scanning defaults. Primary target is 2.4 GHz, with full 5 GHz support.
WIFI_PRIMARY_BAND = "2.4GHz"
WIFI_SUPPORTED_BANDS = ("2.4GHz", "5GHz")
WIFI_SCAN_INTERFACE_24G = "wlan_2g"
WIFI_SCAN_INTERFACE_5G = "wlan_5g"
WIFI_SCAN_CHANNELS_24G = (1, 6, 11)
WIFI_SCAN_CHANNELS_5G = (36, 40, 44, 48)
WIFI_SCAN_MIN_SIGNAL_DBM = -81
RADAR_SEND_INTERVAL_SEC = 1

# Room coordinate system, meters
ROOM_WIDTH_M = 18.10
ROOM_HEIGHT_M = 11.74

# Replace AP MACs and coordinates after site survey.
# Current names are development aliases accepted by synthetic.py.
AP_COORDS = {
    "ap1": (3.0, 1.5),
    "ap2": (16.5, 1.5),
    "ap3": (16.5, 10.0),
    "ap4": (2.0, 10.0),
    "ap5": (9.0, 6.5),
}
AP_MODES = {
    "ap1": "active",
    "ap2": "active",
    "ap3": "active",
    "ap4": "active",
    "ap5": "passive",
}
AP_ALIASES = {
    # Fill real BSSID or locator MACs here, for example:
    # "68:13:e2:1d:1d:61": "ap1",
}

# Propagation model. Tune with tools/calibrate.py and field checks.
TX_POWER_DBM = -42.0  # RSSI expected at 1 meter
PATH_LOSS_N = 2.2
MIN_RSSI_DBM = -100
MAX_RSSI_DBM = -20

# Aggregation and positioning
RSSI_WINDOW_SEC = 5.0
STALE_CLIENT_SEC = 20.0
PROCESS_INTERVAL_SEC = 1.0
MIN_APS_FOR_POSITION = 3
MAX_DISTANCE_M = 60.0
EMA_ALPHA = 0.35

# UI geometry
COLUMNS = [
    {"x": 5.5, "y": 5.7, "r": 0.35},
    {"x": 11.7, "y": 5.7, "r": 0.35},
]
STAIRS = {"x": 0.0, "y": 5.7, "w": 3.0, "h": 6.0}

# Server
HOST = "0.0.0.0"
PORT = 8080
DATABASE_PATH = DATA_DIR / "rtls.sqlite3"
FLOORPLAN_URL = "/static/floorplan.jpg"

@dataclass(frozen=True)
class AccessPoint:
    mac: str
    x: float
    y: float
    mode: str = "active"


def normalize_mac(value: str | None) -> str | None:
    if not value:
        return None
    v = str(value).strip().lower().replace("-", ":")
    if v in AP_ALIASES:
        return AP_ALIASES[v]
    return v


def get_access_points() -> dict[str, AccessPoint]:
    return {
        mac: AccessPoint(mac=mac, x=float(x), y=float(y), mode=AP_MODES.get(mac, "active"))
        for mac, (x, y) in AP_COORDS.items()
    }


def ensure_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
