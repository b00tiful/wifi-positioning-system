# Hardware setup guide: Eltex WEP-30L for Wi-Fi RTLS

This guide describes how to move the current RTLS prototype from synthetic data to real Eltex WEP-30L access points.

The current software side is already tested with synthetic messages through this pipeline:

```text
WEP-30L or synthetic.py -> MQTT topic qtracker_input_mqtt -> backend collector -> positioning engine -> UI
```

## 1. Documentation sources

The project-local `reference.md` contains these Eltex documentation pages:

- `https://docs.eltex-co.ru/pages/viewpage.action?pageId=422707337`, system positioning scheme.
- `https://docs.eltex-co.ru/pages/viewpage.action?pageId=422707336`, Eltex AP setup for positioning service.
- `https://docs.eltex-co.ru/pages/viewpage.action?pageId=422707317`, positioning reports.
- `https://docs.eltex-co.ru/pages/viewpage.action?pageId=422707260`, positioning quickstart.

The Eltex documentation tree also lists related pages for the positioning system, including quickstart, online monitoring, reports, AP setup, WLC setup, and placement guidelines. The browser extract confirms these pages are under `Оборудование беспроводного доступа -> Полезные статьи -> Система позиционирования`.

Note: the user stated the model as WEP-30L. In the pasted `reference.md` the last line is written as `WEP-3OL`, with letter `O`. Treat this as WEP-30L unless the device label says otherwise.

## 2. Target topology

Recommended first hardware test topology:

```text
Phone/client device
        |
     Wi-Fi air
        |
5 x Eltex WEP-30L
        |
PoE switch / LAN
        |
RTLS server 192.168.X.Y
        |
Mosquitto :1883 + FastAPI :8000
```

Server services:

- MQTT broker: `192.168.X.Y:1883`.
- MQTT topic expected by our backend: `qtracker_input_mqtt`.
- UI/API: `http://192.168.X.Y:8000`.

## 3. Prepare the RTLS server

### 3.1 Find server IP

On the RTLS server:

```bash
ip -br addr
hostname -I
```

Pick the LAN IP reachable from the WEP-30L devices, for example:

```text
192.168.1.50
```

Use this IP as `RTLS_SERVER_IP` below.

### 3.2 Make sure Mosquitto listens on LAN

Check:

```bash
sudo ss -ltnp | grep 1883
```

If it shows `127.0.0.1:1883` only, external APs will not connect. Configure Mosquitto to listen on all interfaces or on the LAN IP.

Project config example, `mqtt_broker/mosquitto.conf`:

```conf
listener 1883 0.0.0.0
allow_anonymous true
persistence true
persistence_location /tmp/mosquitto/
```

For a controlled lab this is acceptable. For production, add username/password and firewall rules.

If using system Mosquitto, create or edit:

```bash
sudo nano /etc/mosquitto/conf.d/rtls.conf
```

Minimal lab config:

```conf
listener 1883 0.0.0.0
allow_anonymous true
```

Restart:

```bash
sudo systemctl restart mosquitto
sudo ss -ltnp | grep 1883
```

### 3.3 Firewall

Allow MQTT and web UI from the AP/client LAN:

```bash
sudo ufw allow 1883/tcp
sudo ufw allow 8000/tcp
sudo ufw status
```

If `ufw` is not used, check your host firewall or router ACLs.

### 3.4 Verify from another LAN machine

From another host in the same LAN:

```bash
mosquitto_pub -h RTLS_SERVER_IP -p 1883 -t qtracker_input_mqtt -m '{"ap_id":"ap1","device_mac":"aa:bb:cc:dd:ee:ff","rssi":-55}'
```

On server:

```bash
mosquitto_sub -h 127.0.0.1 -p 1883 -t qtracker_input_mqtt -C 1
```

## 4. Physical placement of WEP-30L

For RTLS you need geometry, not only coverage.

Recommended starting layout for a rectangular room 18.10 m x 11.74 m:

| Logical AP | Role | Approx coordinate | Placement idea |
|---|---|---:|---|
| `ap1` | active scanner | `x=3.0, y=1.5` | near one corner |
| `ap2` | active scanner | `x=16.5, y=1.5` | opposite long-side corner |
| `ap3` | active scanner | `x=16.5, y=10.0` | far corner |
| `ap4` | active scanner | `x=2.0, y=10.0` | fourth corner |
| `ap5` | passive/client AP | `x=9.0, y=6.5` | central or practical service location |

Rules:

- Put at least 4 locator APs around the perimeter, not all on one line.
- Avoid hiding APs behind metal racks, thick walls, elevator shafts, or large equipment.
- Keep mounting height consistent where possible.
- Measure final AP coordinates in meters and update `config.py`.
- Use the same coordinate origin as the floorplan. Current software assumes `x=0,y=0` at the top-left of the displayed plan, `x` to the right, `y` downward.

## 5. Configure WEP-30L network basics

For each WEP-30L:

1. Connect AP to PoE switch.
2. Ensure AP receives IP address via DHCP or configure static IP.
3. Confirm the AP can reach the RTLS server:
   - from AP diagnostics if available, ping `RTLS_SERVER_IP`;
   - from server, ping the AP IP.
4. Synchronize time if possible:
   - set NTP server;
   - ensure AP clock is not wildly wrong.

Suggested inventory table to fill:

| Logical AP | Device label | Management IP | Ethernet MAC | Radio MAC/BSSID | Installed coordinate |
|---|---|---|---|---|---|
| ap1 |  |  |  |  |  |
| ap2 |  |  |  |  |  |
| ap3 |  |  |  |  |  |
| ap4 |  |  |  |  |  |
| ap5 |  |  |  |  |  |

## 6. Configure positioning/MQTT on WEP-30L

Use the Eltex web UI or controller/WLC, depending on your deployment mode. The referenced Eltex documentation includes a dedicated page called `Настройка ТД Eltex для работы с сервисом позиционирования` and a separate WLC setup page in the positioning documentation tree.

The required end state is:

```text
Positioning service: enabled
Server / host: RTLS_SERVER_IP
Port: 1883
Protocol: MQTT, if selectable
Topic: qtracker_input_mqtt, if selectable
Authentication: disabled for lab, or configured to match Mosquitto credentials
Scanning/monitoring: enabled on locator APs
Client-serving SSID: enabled on the AP intended for client association, often ap5
```

Important practical notes:

- Some Eltex firmware may send positioning data to a fixed topic or a vendor-specific topic. If the topic cannot be changed, subscribe to `#` temporarily and discover it:

```bash
mosquitto_sub -h 127.0.0.1 -p 1883 -t '#' -v
```

- If the AP supports server address but not topic selection, set our backend `MQTT_TOPIC` in `config.py` to the real topic, or bridge/copy messages into `qtracker_input_mqtt`.
- If authentication is enabled on APs, configure Mosquitto users and update `config.py` / collector connection code accordingly.

## 7. Discover the real payload format

Before changing algorithms, capture raw messages.

On RTLS server:

```bash
cd /home/user/wifi-positioning-system
source .venv/bin/activate
PYTHONPATH=. python3 tools/capture.py -o data/wep30l_capture.ndjson
```

In another terminal, subscribe to all topics for discovery:

```bash
mosquitto_sub -h 127.0.0.1 -p 1883 -t '#' -v
```

Walk around with a phone connected to the test SSID. Generate activity:

- unlock screen;
- turn Wi-Fi off/on;
- ping gateway if possible;
- browse a page;
- walk to known points.

Collect at least 2-5 minutes of data.

## 8. Map real AP identifiers to software identifiers

Our current `config.py` contains logical IDs like `ap1`, `ap2`, `ap3`, `ap4`, `ap5`.

Real WEP-30L payloads may identify APs by:

- Ethernet MAC;
- radio MAC/BSSID;
- serial number;
- IP address;
- hostname;
- WLC object ID.

After capture, inspect messages:

```bash
head -20 data/wep30l_capture.ndjson
```

Then update `config.py` so `AP_COORDS` keys match the actual AP IDs seen by the collector, for example:

```python
AP_COORDS = {
    "68:13:e2:1d:33:02": AccessPointConfig(x=3.0, y=1.5, mode="active"),
    "68:13:e2:1d:1d:61": AccessPointConfig(x=16.5, y=1.5, mode="active"),
    "68:13:e2:1d:32:41": AccessPointConfig(x=16.5, y=10.0, mode="active"),
    "68:13:e2:20:a0:c1": AccessPointConfig(x=2.0, y=10.0, mode="active"),
    "68:13:e2:20:9f:02": AccessPointConfig(x=9.0, y=6.5, mode="passive"),
}
```

Restart backend after changing `config.py`.

## 9. Validate real data ingestion

Start backend:

```bash
cd /home/user/wifi-positioning-system
source .venv/bin/activate
PYTHONPATH=. uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

Check status:

```bash
curl http://localhost:8000/api/status
```

Expected:

```text
broker_connected = true
clients_tracked > 0
active_aps[].online = true for APs sending data
```

Check positions:

```bash
curl http://localhost:8000/api/positions
```

If `clients_tracked > 0` but `positions_cached = 0`, likely fewer than the configured minimum APs see the same client within the RSSI window. Check:

- all locator APs are enabled;
- all AP identifiers in `config.py` match payload identifiers;
- the phone is generating Wi-Fi traffic/probes;
- `MIN_APS_FOR_POSITION` is not too high for the first test.

## 10. Calibration walk

Do not expect 3 m accuracy before calibration.

Recommended calibration procedure:

1. Mark 6-10 known points on the floorplan.
2. At each point, stand for 30-60 seconds.
3. Capture MQTT data:

```bash
PYTHONPATH=. python3 tools/capture.py -o data/calibration_point_01.ndjson
```

4. Record actual coordinate for the point:

```text
point_01: x=2.0, y=2.0
point_02: x=9.0, y=2.0
...
```

5. Estimate RSSI model parameters:
   - `TX_POWER_DBM`, RSSI at 1 meter;
   - `PATH_LOSS_N`, path loss exponent.

6. Update `config.py` and retest.

Typical indoor `PATH_LOSS_N` starts around `2.0-3.5`. Higher values mean signal decays faster with distance.

## 11. Production hardening checklist

Before leaving the system running unattended:

- Configure Mosquitto authentication.
- Restrict MQTT port to AP management subnet.
- Run backend as a systemd service.
- Run behind nginx or bind FastAPI to trusted interface only.
- Back up `data/rtls.sqlite3`.
- Save final AP coordinates and installation photos.
- Document AP firmware versions.
- Export a sample of real MQTT payloads into `data/` for future parser debugging.

## 12. systemd example for backend

Create:

```bash
sudo nano /etc/systemd/system/rtls-backend.service
```

Content:

```ini
[Unit]
Description=Wi-Fi RTLS backend
After=network-online.target mosquitto.service
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=/home/user/wifi-positioning-system
Environment=PYTHONPATH=.
ExecStart=/home/user/wifi-positioning-system/.venv/bin/uvicorn backend.main:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=3
User=user

[Install]
WantedBy=multi-user.target
```

Enable:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now rtls-backend
sudo systemctl status rtls-backend
```

Logs:

```bash
journalctl -u rtls-backend -f
```
