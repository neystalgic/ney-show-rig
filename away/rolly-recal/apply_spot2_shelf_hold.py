#!/usr/bin/env python3
"""Spot 2 moved (Dec 12): totem -> white shelf with Head 2, directly across from the gray couch.
   Its saved limits + aims are from the totem, so until we recalibrate it with the dial it stays DARK (uncalibrated).
   Also renames it. Calibration mode (the dial) still works while it's dark.
Run:  python3 apply_spot2_shelf_hold.py   (shows, asks y/n, backs up, applies, reads back)
"""
import json, os, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); RIG = os.path.dirname(os.path.dirname(HERE))
NODE = 'http://100.127.200.67:7060'
SPOT = 5
NEW = dict(calibrated=False, name='Focus Spot 2 (white shelf)')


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
    print('   new: "Focus Spot 2 (white shelf)", dark until recalibrated from its new place')
    if ask('Apply? (y/n) ').strip().lower() not in ('y', 'yes'):
        print('Nothing changed.'); return 0
    bak = os.path.join(RIG, 'dmx', 'config_backups', 'node_config.before-spot2shelf-%s.json' % time.strftime('%Y%m%d-%H%M'))
    json.dump(cfg, open(bak, 'w'), indent=1)
    post(dict(head=SPOT, **NEW))
    after = get(); g = after['heads'][SPOT]
    json.dump(after, open(os.path.join(RIG, 'dmx', 'config', 'heads_config.json'), 'w'), indent=1)
    ok = not g['calibrated'] and g['name'] == NEW['name']
    print('DONE -- Spot 2 is dark until we recalibrate it.' if ok else 'Did not save as expected -- tell Claude.')
    return 0 if ok else 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
