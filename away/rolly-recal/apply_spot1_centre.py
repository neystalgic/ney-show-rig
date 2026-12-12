#!/usr/bin/env python3
"""Spot 1 (rolly desk) may lean further ONLY toward the UV tapestry centre (Nov 29: az 215 lean 54 = centred, Michael).
  v2: 55 in az 205-226 (was 40 in 181-219).

  max lean (was 85 on the node -- NOT 30 as the Nov 29 notes assumed) -> 40, and two zones keep it at 30 everywhere else:
     az 300 +/- 81 (219 -> 21)  max lean 30
     az 100 +/- 81 ( 19 -> 181) max lean 30
  -> only az 181-219 (the UV tapestry direction) may lean up to 40.
Run:  python3 apply_spot1_tilt.py   (shows, asks y/n, backs up, applies, reads back)   --check = only show
"""
import json, os, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
RIG = os.path.dirname(os.path.dirname(HERE))
NODES = ('http://192.168.1.80:7060', 'http://100.127.200.67:7060')
SPOT1 = 4
NEW = dict(tilt_max_deg=55.0, avoid=[dict(az=315.0, width=178.0, lean=30.0), dict(az=124.0, width=162.0, lean=30.0)])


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
    h = cfg['heads'][SPOT1]
    if not str(h.get('name', '')).startswith('Focus Spot 1'):
        print('Fixture 5 is %r, not Focus Spot 1 -- nothing changed.' % h.get('name'))
        return 1
    print('%s now: max lean %s, zones %s' % (h['name'], h.get('tilt_max_deg'), h.get('avoid')))
    print('            new: max lean 55 toward the UV tapestry centre (az 205-226) only, 30 everywhere else')
    if '--check' in argv:
        return 0
    if ask('Apply? (y/n) ').strip().lower() not in ('y', 'yes'):
        print('Nothing changed.')
        return 0
    bak = os.path.join(RIG, 'dmx', 'config_backups', 'node_config.before-spot1tilt55-%s.json' % time.strftime('%Y%m%d-%H%M'))
    os.makedirs(os.path.dirname(bak), exist_ok=True)
    json.dump(cfg, open(bak, 'w'), indent=1)
    post(base, dict(head=SPOT1, **NEW))
    after = get(base)
    g = after['heads'][SPOT1]
    ok = abs(float(g.get('tilt_max_deg', 0)) - 55.0) < 0.01 and len(g.get('avoid') or []) == 2
    json.dump(after, open(os.path.join(RIG, 'dmx', 'config', 'heads_config.json'), 'w'), indent=1)
    print('backup: %s' % bak)
    print('DONE -- Spot 1 can lean to 55 toward the tapestry centre.' if ok else 'Did not save as expected -- tell Claude.')
    return 0 if ok else 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
