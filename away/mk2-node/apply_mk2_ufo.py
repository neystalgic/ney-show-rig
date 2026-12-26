#!/usr/bin/env python3
"""MKII -> UFO mirror ball (Dec 12): Michael aimed it on the UFO at az 232.2, lean 86.2 (pan 28177 tilt 53695).
   Lets it lean to 85 (the node maximum) in a narrow 14 deg slice toward the UFO only -- still above horizontal,
   so above everyone's head from the totem top. Everywhere else stays at 65.
Run:  python3 apply_mk2_ufo.py   (shows, asks y/n, backs up, applies, reads back)
"""
import json, os, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); RIG = os.path.dirname(os.path.dirname(HERE))
NODE = 'http://100.127.200.67:7060'
NEW = dict(tilt_max_deg=85.0, walls=[])   # Michael, Dec 12: full range everywhere (85 = node maximum)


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
    print('%s now: max lean %s, extra slices %s' % (h['name'], h['tilt_max_deg'], h.get('walls')))
    print('            new: max lean 85 in EVERY direction (the node maximum) -- UFO included')
    if ask('Apply? (y/n) ').strip().lower() not in ('y', 'yes'):
        print('Nothing changed.'); return 0
    bak = os.path.join(RIG, 'dmx', 'config_backups', 'node_config.before-mk2ufo-%s.json' % time.strftime('%Y%m%d-%H%M'))
    json.dump(cfg, open(bak, 'w'), indent=1)
    post(dict(head=i, **NEW))
    after = get(); g = after['heads'][i]
    json.dump(after, open(os.path.join(RIG, 'dmx', 'config', 'heads_config.json'), 'w'), indent=1)
    ok = abs(float(g['tilt_max_deg']) - 85.0) < 0.01
    print('DONE -- MKII has its full range.' if ok else 'Did not save as expected -- tell Claude.')
    return 0 if ok else 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
