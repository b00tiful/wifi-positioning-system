#!/usr/bin/env python3
import argparse, json, math, re, statistics
from pathlib import Path
from typing import Optional


def parse_payload_from_line(line: str):
    line = line.strip()
    if not line:
        return None
    # capture.py line: "ts topic payload"
    parts = line.split(' ', 2)
    candidates = []
    if len(parts) == 3:
        candidates.append(parts[2])
    candidates.append(line)
    for c in candidates:
        try:
            return json.loads(c)
        except Exception:
            pass
    return None


def pick(d, *keys):
    for k in keys:
        if isinstance(d, dict) and k in d and d[k] not in (None, ''):
            return d[k]
    return None


def iter_measurements(path: Path, ap_filter: Optional[str], client_filter: Optional[str]):
    for line in path.read_text(encoding='utf-8', errors='ignore').splitlines():
        data = parse_payload_from_line(line)
        if not isinstance(data, dict):
            m = re.search(r'"?rssi"?\s*[:=]\s*(-?\d+(?:\.\d+)?)', line)
            if m:
                yield None, None, float(m.group(1))
            continue
        ap = pick(data, 'ap_id', 'ap_mac', 'ap', 'locator', 'bssid', 'radio_mac', 'sensor_mac')
        client = pick(data, 'device_mac', 'client_mac', 'client', 'station', 'sta', 'mac')
        rssi = pick(data, 'rssi', 'signal', 'signal_dbm', 'rssi_dbm')
        if rssi is None:
            continue
        if ap_filter and str(ap).lower() != ap_filter.lower():
            continue
        if client_filter and str(client).lower() != client_filter.lower():
            continue
        yield str(ap) if ap is not None else None, str(client) if client is not None else None, float(rssi)


def robust_avg(vals):
    if not vals:
        return None
    vals = sorted(vals)
    if len(vals) >= 10:
        lo = int(len(vals) * 0.1)
        hi = int(len(vals) * 0.9)
        vals = vals[lo:hi] or vals
    return statistics.mean(vals)


def main():
    p = argparse.ArgumentParser(description='Fit RSSI path-loss model from calibration captures.')
    p.add_argument('--sample', action='append', required=True, help='file:distance_m, example data/cal_ap1_3m.ndjson:3')
    p.add_argument('--ap', help='filter by AP id/mac from payload')
    p.add_argument('--client', help='filter by client mac from payload')
    ns = p.parse_args()

    points = []
    for spec in ns.sample:
        file_s, dist_s = spec.rsplit(':', 1)
        dist = float(dist_s)
        if dist <= 0:
            raise SystemExit(f'distance must be > 0: {spec}')
        vals = [r for _, _, r in iter_measurements(Path(file_s), ns.ap, ns.client)]
        avg = robust_avg(vals)
        if avg is None:
            print(f'WARN no RSSI samples in {file_s}')
            continue
        points.append((dist, avg, len(vals), file_s))

    if len(points) < 2:
        raise SystemExit('Need at least 2 usable calibration points')

    # Fit y = a + b*x, where y=RSSI, x=log10(distance), a=TX_POWER, b=-10*N
    xs = [math.log10(d) for d, _, _, _ in points]
    ys = [r for _, r, _, _ in points]
    xm, ym = statistics.mean(xs), statistics.mean(ys)
    den = sum((x - xm) ** 2 for x in xs)
    if den == 0:
        raise SystemExit('Need different distances')
    b = sum((x - xm) * (y - ym) for x, y in zip(xs, ys)) / den
    a = ym - b * xm
    n = -b / 10.0

    print('\nFitted model:')
    print(f'TX_POWER_DBM = {a:.2f}')
    print(f'PATH_LOSS_N  = {n:.2f}')
    print('\nTable:')
    print('real_m\tsamples\trssi_avg\tmodel_m\terror_m\tfile')
    for d, r, count, file_s in points:
        model_d = 10 ** ((a - r) / (10 * n)) if n > 0 else float('nan')
        print(f'{d:.2f}\t{count}\t{r:.2f}\t{model_d:.2f}\t{model_d-d:+.2f}\t{file_s}')

    print('\nPut into config.py:')
    print(f'TX_POWER_DBM = {a:.2f}')
    print(f'PATH_LOSS_N = {n:.2f}')


if __name__ == '__main__':
    main()
