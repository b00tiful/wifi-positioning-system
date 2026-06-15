#!/usr/bin/env python3
import json, math, random, time, argparse
import paho.mqtt.client as mqtt
import config

def rssi(d):
    d=max(d,0.5); return config.TX_POWER_DBM-10*config.PATH_LOSS_N*math.log10(d)+random.gauss(0,2.5)

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--mac',default='aa:bb:cc:dd:ee:ff'); ap.add_argument('--host',default=config.MQTT_HOST); ns=ap.parse_args()
    c=mqtt.Client(mqtt.CallbackAPIVersion.VERSION2); c.connect(ns.host,config.MQTT_PORT); t=0
    while True:
        x=config.ROOM_WIDTH_M*(.5+.35*math.sin(t)); y=config.ROOM_HEIGHT_M*(.5+.35*math.cos(t*.7))
        for apid,(ax,ay) in config.AP_COORDS.items():
            d=math.hypot(x-ax,y-ay); payload={'ap_id':apid,'device_mac':ns.mac,'rssi':round(rssi(d),1),'ts':time.time(),'ssid':'synthetic'}
            c.publish(config.MQTT_TOPIC,json.dumps(payload))
        t+=.15; time.sleep(1)
if __name__=='__main__': main()
