#!/usr/bin/env python3
"""Rolly desk recalibration (Nov 29, Michael + Claude walk-around) -> the Pi DMX node.

  Head 4: its old avoid zones were measured from the OLD rolly-desk spot -> replaced with the new ones:
            couch side        az   0 +/- 35   max lean 70
            room/stool/fan/   az  85 +/- 65   max lean 60
              projection
            Spot 1 + studio   az 185 +/- 35   max lean 40
          (its 85 deg max lean, pan window and walls stay as they are)
  Spot 1: its two old zones (az 180 lean 12, az 0 lean 10) now only block the Coexist flag and the UV tapestry -> removed.
          Its 30 deg max lean stays (everything it can reach from there is ceiling or the wall behind the desk).

Run:  python3 apply_rolly_zones.py          shows what will change, asks y/n, backs up, applies, reads it back
      python3 apply_rolly_zones.py --check  only shows
"""
import json, os, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
RIG = os.path.dirname(os.path.dirname(HERE))
NODES = ('http://192.168.1.80:7060', 'http://100.127.200.67:7060')
HEAD4, SPOT1 = 3, 4
NEW = {HEAD4: [dict(az=0.0, width=70.0, lean=70.0), dict(az=85.0, width=130.0, lean=60.0), dict(az=185.0, width=70.0, lean=40.0)],
       SPOT1: []}
NAMES = {HEAD4: 'Head 4 (rolly desk)', SPOT1: 'Focus Spot 1 (rolly desk)'}


def get(base):
    return json.loads(urllib.request.urlopen(base + '/config', timeout=4).read())


def post(base, body):
    rq = urllib.request.Request(base + '/head', json.dumps(body).encode(), {'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(rq, timeout=4).read())


def zones(z):
    return ', '.join('az %g +/- %g (max lean %g)' % (x['az'], x['width'] / 2, x.get('lean', 4)) for x in z) or 'none'


def main(argv, ask=input):
    base, cfg = None, None
    for b in NODES:
        try:
            cfg, base = get(b), b
            break
        except Exception:
            continue
    if cfg is None:
        print('The DMX node (Pi) is not answering -- nothing changed.')
        return 1
    heads = cfg['heads']
    for i in (HEAD4, SPOT1):
        if i >= len(heads) or not str(heads[i].get('name', '')).startswith(NAMES[i].split(' (')[0]):
            print('Fixture %d is %r, expected %s -- nothing changed.' % (i + 1, heads[i].get('name') if i < len(heads) else None, NAMES[i]))
            return 1
    for i in (HEAD4, SPOT1):
        h = heads[i]
        print('%s  (max lean %s)' % (h['name'], h.get('tilt_max_deg')))
        print('   now: ' + zones(h.get('avoid') or []))
        print('   new: ' + zones(NEW[i]))
    if '--check' in argv:
        return 0
    if ask('Apply these? (y/n) ').strip().lower() not in ('y', 'yes'):
        print('Nothing changed.')
        return 0
    bak = os.path.join(RIG, 'dmx', 'config_backups', 'node_config.before-rolly-%s.json' % time.strftime('%Y%m%d-%H%M'))
    os.makedirs(os.path.dirname(bak), exist_ok=True)
    json.dump(cfg, open(bak, 'w'), indent=1)
    print('backup: ' + bak)
    for i in (HEAD4, SPOT1):
        post(base, {'head': i, 'avoid': NEW[i]})
    after = get(base)
    ok = True
    for i in (HEAD4, SPOT1):
        got = after['heads'][i].get('avoid') or []
        same = len(got) == len(NEW[i]) and all(abs(a['az'] - b['az']) < 0.01 and abs(a['width'] - b['width']) < 0.01 and
                                                abs(a['lean'] - b['lean']) < 0.01 for a, b in zip(got, NEW[i]))
        print('%s: %s' % (after['heads'][i]['name'], 'OK ' + zones(got) if same else 'MISMATCH ' + zones(got)))
        ok = ok and same
    json.dump(after, open(os.path.join(RIG, 'dmx', 'config', 'heads_config.json'), 'w'), indent=1)
    print('DONE -- the node uses the new zones now.' if ok else 'Something did not save -- tell Claude (backup kept).')
    return 0 if ok else 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
