# RUNBOOK: Wi-Fi RTLS first run and diagnostics

Project path: `/home/user/wifi-positioning-system`.

## 1. Normal test run

### Check MQTT broker

```bash
sudo ss -ltnp | grep 1883
```

If Mosquitto is already listening on `1883`, do not start another broker.
If it is not listening:

```bash
cd /home/user/wifi-positioning-system
mosquitto -c mqtt_broker/mosquitto.conf
```

### Start backend

```bash
cd /home/user/wifi-positioning-system
source .venv/bin/activate
PYTHONPATH=. uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

### Start synthetic data generator

```bash
cd /home/user/wifi-positioning-system
source .venv/bin/activate
PYTHONPATH=. python3 tools/synthetic.py
```

### Open UI

Open:

```text
http://localhost:8000
```

## 2. Health checks

```bash
curl http://localhost:8000/api/status
curl http://localhost:8000/api/positions
```

Expected after synthetic runs for a few seconds:

```text
broker_connected = true
clients_tracked >= 1
positions_cached >= 1
```

## 3. MQTT checks

Read 5 incoming RTLS messages:

```bash
mosquitto_sub -h localhost -p 1883 -t qtracker_input_mqtt -C 5
```

Publish a manual measurement:

```bash
mosquitto_pub -h localhost -p 1883 -t qtracker_input_mqtt -m '{"ap_id":"ap1","device_mac":"aa:bb:cc:dd:ee:ff","rssi":-55}'
```

## 4. Capture real AP payloads

```bash
cd /home/user/wifi-positioning-system
source .venv/bin/activate
PYTHONPATH=. python3 tools/capture.py -o data/real_mqtt_capture.ndjson
```

In another terminal:

```bash
mosquitto_sub -h localhost -p 1883 -t qtracker_input_mqtt -C 10
```

## 5. Common problems

### Port 1883 is busy

This means a broker is already running. Check it:

```bash
sudo ss -ltnp | grep 1883
```

If you need to run the project-local config instead of the system service:

```bash
sudo systemctl stop mosquitto
cd /home/user/wifi-positioning-system
mosquitto -c mqtt_broker/mosquitto.conf
```

### `ModuleNotFoundError: No module named 'config'`

Run commands from project root and set `PYTHONPATH=.`:

```bash
cd /home/user/wifi-positioning-system
PYTHONPATH=. python3 tools/synthetic.py
```

### UI opens but no blue point

Check pipeline in this order:

```bash
mosquitto_sub -h localhost -p 1883 -t qtracker_input_mqtt -C 5
curl http://localhost:8000/api/status
curl http://localhost:8000/api/positions
```

If MQTT has messages but `clients_tracked` is 0, the collector parser does not recognize the AP payload format. Save samples with `tools/capture.py` and update `backend/collector.py`.
