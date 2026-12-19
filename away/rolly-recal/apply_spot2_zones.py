#!/usr/bin/env python3
"""Spot 2 (totem) -- calibrated Nov 30 with the Tap Dial (aim_saves.txt):
   studio chair (seated head) az 184 lean 86 | projection wall: on the ceiling up to lean 68 at az 218 | fan clear all round
   at lean 60 (the show handles that minimum).
   Node:  max lean 85 -> 80 (everything stays above seated heads, the chair is at 86)
          + one zone az 172-242 (studio chair + projection wall) max lean 66 (stays on the ceiling there)
Run:  python3 apply_spot2_zones.py   (shows, asks y/n, backs up, applies, reads back)   --check = only show
"""
import json, os, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
RIG = os.path.dirname(os.path.dirname(HERE))
NODES = ('http://192.168.1.80:7060', 'http://100.127.200.67:7060')
SPOT2 = 5
NEW = dict(tilt_max_deg=80.0, avoid=[dict(az=207.0, width=70.0, lean=66.0)])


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
    h = cfg['heads'][SPOT2]
    if not str(h.get('name', '')).startswith('Focus Spot 2'):
        print('Fixture 6 is %r, not Focus Spot 2 -- nothing changed.' % h.get('name'))
        return 1
    print('%s now: max lean %s, zones %s' % (h['name'], h.get('tilt_max_deg'), h.get('avoid')))
    print('            new: max lean 80, studio chair + projection wall side (az 172-242) max 66')
    if '--check' in argv:
        return 0
    if ask('Apply? (y/n) ').strip().lower() not in ('y', 'yes'):
        print('Nothing changed.')
        return 0
    bak = os.path.join(RIG, 'dmx', 'config_backups', 'node_config.before-spot2-%s.json' % time.strftime('%Y%m%d-%H%M'))
    os.makedirs(os.path.dirname(bak), exist_ok=True)
    json.dump(cfg, open(bak, 'w'), indent=1)
    post(base, dict(head=SPOT2, **NEW))
    after = get(base)
    g = after['heads'][SPOT2]
    ok = abs(float(g.get('tilt_max_deg', 0)) - 80.0) < 0.01 and len(g.get('avoid') or []) == 1
    json.dump(after, open(os.path.join(RIG, 'dmx', 'config', 'heads_config.json'), 'w'), indent=1)
    print('backup: %s' % bak)
    print('DONE -- Spot 2 calibrated.' if ok else 'Did not save as expected -- tell Claude.')
    return 0 if ok else 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
