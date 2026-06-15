# Handoff

Implemented project skeleton and working RTLS prototype files under `/home/user/wifi-positioning-system`.

Created backend FastAPI service, MQTT collector, positioning engine, smoother, SQLite storage, AP watchdog, frontend live map, Mosquitto config, and tools for synthetic publishing, capture, replay, and basic calibration.

Next steps: install dependencies, run syntax/tests, verify with `tools/synthetic.py`, then capture real Eltex MQTT payloads and refine parser/AP identifiers and coordinates.

## 2026-06-15 update

Synthetic end-to-end test is confirmed working. Fixed collector parser to accept `ap_id` and fixed frontend/backend position payload compatibility.

Added:

- `RUNBOOK.md`, operational run and diagnostics guide.
- `HARDWARE_SETUP_WEP30L.md`, detailed WEP-30L hardware setup and real-payload commissioning guide.

Next action: configure WEP-30L APs to send positioning/MQTT data to the RTLS server, capture real payloads with `tools/capture.py`, then update `config.py` AP identifiers and parser if needed.

## 2026-06-15 step-by-step hardware guide

Added `HARDWARE_STEP_BY_STEP_WEP30L.md`, a detailed real-hardware launch instruction without synthetic generator. It covers AP placement, network and Mosquitto setup, WEP-30L positioning/MQTT configuration, payload capture, `config.py` mapping, backend startup, first tracking, diagnostics, calibration, and systemd service setup.

## 2026-06-15 clarification update

Updated `HARDWARE_STEP_BY_STEP_WEP30L.md` with clarified fixed project assumptions: floorplan and room measurements are final, MQTT topic is final as `qtracker_input_mqtt`, and RTLS server means the computer running Mosquitto/backend/UI whose LAN IP must be configured on WEP-30L.

## 2026-06-15 prototype MQTT credentials

Hardcoded prototype MQTT credentials in `config.py`:

- username: `rtls_user`
- password: `rtls_password`

Added `mqtt_broker/README_AUTH.md` with Mosquitto password-file setup commands.

## 2026-06-15 short hardware guide

Rewrote `HARDWARE_STEP_BY_STEP_WEP30L.md` into a shorter operational checklist. It keeps only fixed assumptions, topology, AP placement, Mosquitto auth, WEP-30L active/passive commands, backend startup, capture, UI URL, and minimal diagnostics.

## 2026-06-15 calibration tooling

Added `tools/fit_pathloss.py` to fit `TX_POWER_DBM` and `PATH_LOSS_N` from calibration captures. Updated the short WEP-30L guide with a calibration section.

## 2026-06-15 final hardware step-by-step

Rewrote `HARDWARE_STEP_BY_STEP_WEP30L.md` one final time as a sequential procedure: install APs, find RTLS IP, configure Mosquitto, configure each WEP-30L, verify MQTT, set AP coordinates, start backend, capture payload, connect phone, calibrate APs, validate tracking, troubleshoot.
