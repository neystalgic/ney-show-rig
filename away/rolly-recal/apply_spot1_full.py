#!/usr/bin/env python3
"""Spot 1 (rolly desk, NEW spot after the Dec 1 swap with Head 4) -- calibrated Dec 1 with the Tap Dial (aim_saves.txt):
   gray couch: first in line of sight at lean 90 (az 267) | studio chair seated head az 121 lean 85.5 |
   projected picture: top-left corner at az 191 lean 65, top-right corner at az 150 lean 72.
   Node:  interim max 55 + zone 260+-30 lean 40  ->  max lean 84 (6 under the gray couch line)
          + zone az 101-141 (studio chair) max 75  + zone az 139-205 (projected picture) max 62
Run:  python3 apply_spot1_full.py   (shows, asks y/n, backs up, applies, reads back)   --check = only show
"""
import json, os, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
RIG = os.path.dirname(os.path.dirname(HERE))
NODES = ('http://192.168.1.80:7060', 'http://100.127.200.67:7060')
SPOT = 4
NEW = dict(tilt_max_deg=84.0, avoid=[dict(az=121.0, width=40.0, lean=75.0), dict(az=172.0, width=66.0, lean=62.0)])


def get(base):
    return json.loads(urllib.request.urlopen(base + '/config', timeout=4).read())


def post(base, body):
    rq = urllib.request.Request(base + '/head', json.dumps(body).encode(), {'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(rq, timeout=4).read())


def main(argv, ask=input):
    base = cfg = None
    for b in NODES:
        try:
            cfg, base = get(b), b
            break
        except Exception:
            continue
    if cfg is None:
        print('The DMX node (Pi) is not answering -- nothing changed.')
        return 1
    h = cfg['heads'][SPOT]
    if not str(h.get('name', '')).startswith('Focus Spot 1'):
        print('Fixture 5 is %r, not Focus Spot 1 -- nothing changed.' % h.get('name'))
        return 1
    print('%s now: max lean %s, zones %s' % (h['name'], h.get('tilt_max_deg'), h.get('avoid')))
    print('            new: max lean 84, studio chair (az 101-141) max 75, projected picture (az 139-205) max 62')
    if '--check' in argv:
        return 0
    if ask('Apply? (y/n) ').strip().lower() not in ('y', 'yes'):
        print('Nothing changed.')
        return 0
    bak = os.path.join(RIG, 'dmx', 'config_backups', 'node_config.before-spot1-%s.json' % time.strftime('%Y%m%d-%H%M'))
    os.makedirs(os.path.dirname(bak), exist_ok=True)
    json.dump(cfg, open(bak, 'w'), indent=1)
    post(base, dict(head=SPOT, **NEW))
    after = get(base)
    g = after['heads'][SPOT]
    ok = abs(float(g.get('tilt_max_deg', 0)) - 84.0) < 0.01 and len(g.get('avoid') or []) == 2
    json.dump(after, open(os.path.join(RIG, 'dmx', 'config', 'heads_config.json'), 'w'), indent=1)
    print('backup: %s' % bak)
    print('DONE -- Spot 1 calibrated.' if ok else 'Did not save as expected -- tell Claude.')
    return 0 if ok else 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
