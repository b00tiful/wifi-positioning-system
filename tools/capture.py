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
    p.add_argument('-o', '--output', default='data/mqtt_capture.ndjson')
    p.add_argument('--host', default=config.MQTT_HOST)
    p.add_argument('--port', type=int, default=config.MQTT_PORT)
    p.add_argument('--topic', default=config.MQTT_TOPIC)
    p.add_argument('-u', '--username', default=config.MQTT_USERNAME)
    p.add_argument('-P', '--password', default=config.MQTT_PASSWORD)
    ns = p.parse_args()

    Path(ns.output).parent.mkdir(parents=True, exist_ok=True)
    f = open(ns.output, 'a', encoding='utf-8')

    def on_message(c, u, msg):
        payload = msg.payload.decode('utf-8', 'replace')
        line = f"{time.time()} {msg.topic} {payload}\n"
        f.write(line)
        f.flush()
        print(line, end='')

    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    if ns.username:
        c.username_pw_set(ns.username, ns.password)
    c.on_message = on_message
    c.connect(ns.host, ns.port)
    c.subscribe(ns.topic)
    print(f"capturing MQTT {ns.host}:{ns.port} topic={ns.topic} user={ns.username or '-'} -> {ns.output}")
    c.loop_forever()


if __name__ == '__main__':
    main()
