#!/usr/bin/env python3
import argparse, time
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import paho.mqtt.client as mqtt
import config


def main():
    p = argparse.ArgumentParser()
    p.add_argument('file')
    p.add_argument('--host', default=config.MQTT_HOST)
    p.add_argument('--port', type=int, default=config.MQTT_PORT)
    p.add_argument('--topic', default=config.MQTT_TOPIC)
    p.add_argument('--delay', type=float, default=.05)
    p.add_argument('-u', '--username', default=config.MQTT_USERNAME)
    p.add_argument('-P', '--password', default=config.MQTT_PASSWORD)
    ns = p.parse_args()

    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    if ns.username:
        c.username_pw_set(ns.username, ns.password)
    c.connect(ns.host, ns.port)

    for line in open(ns.file, encoding='utf-8'):
        parts = line.rstrip('\n').split(' ', 2)
        payload = parts[-1] if len(parts) == 3 else line.strip()
        c.publish(ns.topic, payload)
        time.sleep(ns.delay)


if __name__ == '__main__':
    main()
