#!/usr/bin/env python3
"""Spot 2 on the white shelf -- calibrated Dec 12 with the Tap Dial (aim_saves.txt):
   straight up = tilt 32768 (unchanged) | gray couch: lowest above seated heads az 187 lean 77.5 |
   studio chair: beam starts to hit the top of the chair az 239 lean 81 | projected picture: top edge lean 45 (az ~278) |
   moon az 198 lean 74.8, UFO az 150 lean 65, UV tapestry az 187 lean 51.6.
   Node: calibrated, max lean 80, zones: gray couch az 162-212 max 77, studio chair az 224-254 max 75,
         picture az 250-310 max 42.
Run:  python3 apply_spot2_shelf.py   (shows, asks y/n, backs up, applies, reads back)
"""
import json, os, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); RIG = os.path.dirname(os.path.dirname(HERE))
NODE = 'http://100.127.200.67:7060'
SPOT = 5
NEW = dict(calibrated=True, name='Focus Spot 2 (white shelf)', tilt_up=32768, tilt_dir=1, tilt_max_deg=80.0,
           avoid=[dict(az=187.0, width=50.0, lean=77.0), dict(az=239.0, width=30.0, lean=75.0), dict(az=280.0, width=60.0, lean=42.0)])


def get():
    return json.loads(urllib.request.urlopen(NODE + '/config', timeout=5).read())


def post(body):
    rq = urllib.request.Request(NODE + '/head', json.dumps(body).encode(), {'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(rq, timeout=5).read())


def main(argv, ask=input):
    cfg = get()
    h = cfg['heads'][SPOT]
    if not str(h.get('name', '')).startswith('Focus Spot 2'):
        print('Fixture 6 is %r, not Focus Spot 2 -- nothing changed.' % h.get('name')); return 1
    print('%s now: calibrated %s' % (h['name'], h['calibrated']))
    print('   new: calibrated from the shelf -- max lean 80; gray couch (az 162-212) max 77, studio chair (224-254) max 75,')
    print('        projected picture (250-310) max 42')
    if ask('Apply? (y/n) ').strip().lower() not in ('y', 'yes'):
        print('Nothing changed.'); return 0
    bak = os.path.join(RIG, 'dmx', 'config_backups', 'node_config.before-spot2shelfcal-%s.json' % time.strftime('%Y%m%d-%H%M'))
    json.dump(cfg, open(bak, 'w'), indent=1)
    post(dict(head=SPOT, **NEW))
    after = get(); g = after['heads'][SPOT]
    json.dump(after, open(os.path.join(RIG, 'dmx', 'config', 'heads_config.json'), 'w'), indent=1)
    ok = g['calibrated'] and abs(float(g['tilt_max_deg']) - 80.0) < 0.01 and len(g.get('avoid') or []) == 3
    print('DONE -- Spot 2 calibrated from the shelf.' if ok else 'Did not save as expected -- tell Claude.')
    return 0 if ok else 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
