# Wi-Fi RTLS

FastAPI + MQTT based Wi-Fi RSSI positioning prototype. It consumes RSSI measurements from APs, aggregates recent samples, estimates client coordinates with weighted least squares, smooths positions, stores history in SQLite, and streams live updates to the browser.

## Run

```bash
pip install -r requirements.txt
mosquitto -c mqtt_broker/mosquitto.conf
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
python tools/synthetic.py
```

Open http://localhost:8000

## MQTT payloads

JSON is preferred: `{ "ap_id":"AP1", "device_mac":"aa:bb", "rssi":-61 }`. The collector also accepts common text formats and should be adapted after real payload capture.
