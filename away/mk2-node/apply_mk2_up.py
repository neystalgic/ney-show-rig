#!/usr/bin/env python3
"""MKII first calibration (Dec 12): straight up = tilt 32768 (Michael: 'pointing straight up' at pan 32768 / tilt 32768).
   Turns it ON with a safe cap: the beam stays within 65 deg of straight up (walls + ceiling, never below the totem top even zoomed wide), full brightness.
   Full calibration (couches, mirror, fan, ball aims) comes later and can only narrow this.
Run:  python3 apply_mk2_up.py   (shows, asks y/n, backs up, applies, reads back)
"""
import json, os, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); RIG = os.path.dirname(os.path.dirname(HERE))
NODE = 'http://100.127.200.67:7060'
NEW = dict(calibrated=True, tilt_up=32768, tilt_max_deg=65.0, max_level=1.0, motor_speed=0)   # full brightness + speed (Michael); tilt opens after zones


def get():
    return json.loads(urllib.request.urlopen(NODE + '/config', timeout=5).read())


def post(body):
    rq = urllib.request.Request(NODE + '/head', json.dumps(body).encode(), {'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(rq, timeout=5).read())


def main(argv, ask=input):
    cfg = get()
    idx = [i for i, h in enumerate(cfg['heads']) if h.get('type') == 'mk2_32']
    if len(idx) != 1:
        print('MKII not found on the node -- nothing changed.'); return 1
    i = idx[0]; h = cfg['heads'][i]
    print('%s now: calibrated %s, straight-up %s, max lean %s' % (h['name'], h['calibrated'], h['tilt_up'], h['tilt_max_deg']))
    print('            new: calibrated, straight-up 32768, max lean 65 (walls + ceiling, always above head height), full brightness, full speed')
    if ask('Apply? (y/n) ').strip().lower() not in ('y', 'yes'):
        print('Nothing changed.'); return 0
    bak = os.path.join(RIG, 'dmx', 'config_backups', 'node_config.before-mk2up-%s.json' % time.strftime('%Y%m%d-%H%M'))
    json.dump(cfg, open(bak, 'w'), indent=1)
    post(dict(head=i, **NEW))
    after = get(); g = after['heads'][i]
    json.dump(after, open(os.path.join(RIG, 'dmx', 'config', 'heads_config.json'), 'w'), indent=1)
    ok = g['calibrated'] and int(g['tilt_up']) == 32768 and abs(float(g['tilt_max_deg']) - 65.0) < 0.01
    print('DONE -- MKII is on (walls + ceiling).' if ok else 'Did not save as expected -- tell Claude.')
    return 0 if ok else 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
