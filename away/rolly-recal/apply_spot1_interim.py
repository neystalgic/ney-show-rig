#!/usr/bin/env python3
"""Spot 1 (rolly desk) -- Nov 30 Tap Dial marks (aim_saves.txt): studio chair az 121 lean 86; projection wall from
   az 151 to 192, reached at lean 75; toward the gray couch (az 260) HEAD 4 blocks the beam.
   INTERIM until Head 4 / Spot 1 maybe swap: max lean 55 everywhere, 40 toward Head 4 (az 260 +/- 30) (was 40 toward the tapestry,
   30 elsewhere) -- under the projection wall (75) and the chair (86) in every direction, and the show's sweeps go to 55.
Run:  python3 apply_spot1_interim.py   (shows, asks y/n, backs up, applies, reads back)   --check = only show
"""
import json, os, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
RIG = os.path.dirname(os.path.dirname(HERE))
NODES = ('http://192.168.1.80:7060', 'http://100.127.200.67:7060')
SPOT2 = 4
NEW = dict(tilt_max_deg=55.0, avoid=[dict(az=260.0, width=60.0, lean=40.0)])   # (toward Head 4: stay over it)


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
    if not str(h.get('name', '')).startswith('Focus Spot 1'):
        print('Fixture 5 is %r, not Focus Spot 1 -- nothing changed.' % h.get('name'))
        return 1
    print('%s now: max lean %s, zones %s' % (h['name'], h.get('tilt_max_deg'), h.get('avoid')))
    print('            new: max lean 55 everywhere, 40 toward Head 4 (az 230-290) -- interim, until the Head 4 / Spot 1 swap')
    if '--check' in argv:
        return 0
    if ask('Apply? (y/n) ').strip().lower() not in ('y', 'yes'):
        print('Nothing changed.')
        return 0
    bak = os.path.join(RIG, 'dmx', 'config_backups', 'node_config.before-spot1interim-%s.json' % time.strftime('%Y%m%d-%H%M'))
    os.makedirs(os.path.dirname(bak), exist_ok=True)
    json.dump(cfg, open(bak, 'w'), indent=1)
    post(base, dict(head=SPOT2, **NEW))
    after = get(base)
    g = after['heads'][SPOT2]
    ok = abs(float(g.get('tilt_max_deg', 0)) - 55.0) < 0.01 and len(g.get('avoid') or []) == 1
    json.dump(after, open(os.path.join(RIG, 'dmx', 'config', 'heads_config.json'), 'w'), indent=1)
    print('backup: %s' % bak)
    print('DONE -- Spot 1 opened to 55.' if ok else 'Did not save as expected -- tell Claude.')
    return 0 if ok else 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
