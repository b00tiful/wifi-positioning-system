#!/usr/bin/env python3
import argparse, statistics, re

def main():
    p=argparse.ArgumentParser(); p.add_argument('file'); ns=p.parse_args(); vals=[]
    for line in open(ns.file,encoding='utf-8',errors='ignore'):
        m=re.search(r'"?rssi"?\s*[:=]\s*(-?\d+(?:\.\d+)?)',line)
        if m: vals.append(float(m.group(1)))
    print({'samples':len(vals),'mean':statistics.mean(vals) if vals else None,'median':statistics.median(vals) if vals else None})
if __name__=='__main__': main()
