# Mosquitto auth for prototype

Prototype credentials are hardcoded in `config.py` and should match WEP-30L settings:

```text
username: rtls_user
password: rtls_password
```

Create the Mosquitto password file:

```bash
sudo mosquitto_passwd -b -c /etc/mosquitto/passwd rtls_user rtls_password
sudo cp /home/user/wifi-positioning-system/mqtt_broker/mosquitto.conf /etc/mosquitto/conf.d/rtls.conf
sudo systemctl restart mosquitto
```

Test:

```bash
mosquitto_sub -h 127.0.0.1 -p 1883 -u rtls_user -P rtls_password -t qtracker_input_mqtt
mosquitto_pub -h 127.0.0.1 -p 1883 -u rtls_user -P rtls_password -t qtracker_input_mqtt -m '{"ap_id":"ap1","device_mac":"aa:bb:cc:dd:ee:ff","rssi":-55}'
```
