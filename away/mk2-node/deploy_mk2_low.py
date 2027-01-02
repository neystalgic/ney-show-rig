#!/usr/bin/env python3
"""MKII can tilt BELOW its own level (Dec 13): the moon + the curtain sit lower than the totem top.
   1. checks the Pi runs the v4 node (else STOPS, nothing changed)   2. shows the change, asks y/n
   3. copies the v5 node (backs v4 up), test-compiles it   4. restarts the node service
   5. lets the MKII lean up to 130 deg from straight up (the node used to stop every fixture at 85)
Run:  python3 deploy_mk2_low.py
"""
import hashlib, json, os, subprocess, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); RIG = os.path.dirname(os.path.dirname(HERE))
PI, NODE, LIVE = 'mjney99@100.127.200.67', 'http://100.127.200.67:7060', '~/NeyDMX/app/dmx_node.py'
V3_MD5 = '3d30b81faf41df7cc560093d16c2f310'   # v4 (pixel mode) -- what the Pi runs now
NEW = os.path.join(HERE, 'dmx_node.py')


def ssh(cmd, stdin=None, tty=False):
    a = ['/usr/bin/ssh'] + (['-t'] if tty else ['-o', 'BatchMode=yes']) + ['-o', 'ConnectTimeout=8', PI, cmd]
    return subprocess.run(a) if tty else subprocess.run(a, input=stdin, capture_output=True, text=True, timeout=60)


def get(path):
    return json.loads(urllib.request.urlopen(NODE + path, timeout=5).read())


def main(argv, ask=input):
    new_md5 = hashlib.md5(open(NEW, 'rb').read()).hexdigest()
    r = ssh('md5sum %s' % LIVE)
    live = (r.stdout.split() or [''])[0]
    if live not in (V3_MD5, new_md5):
        print('The Pi is not running the expected node (%s) -- STOP, nothing changed. Tell Claude.' % live); return 1
    cfg = get('/config'); idx = [i for i, h in enumerate(cfg['heads']) if h.get('type') in ('mk2_32', 'mk2_114')]
    if len(idx) != 1:
        print('MKII not found on the node -- nothing changed.'); return 1
    print('Node running %s. Change: node v5 + MKII max lean 85 -> 130 (it can aim below its own level: the moon, the curtain).' % get('/status').get('version'))
    if ask('Apply? (y/n) ').strip().lower() not in ('y', 'yes'):
        print('Nothing changed.'); return 0
    json.dump(cfg, open(os.path.join(RIG, 'dmx', 'config_backups', 'node_config.before-mk2low-%s.json' % time.strftime('%Y%m%d-%H%M')), 'w'), indent=1)
    if live != new_md5:
        r = ssh('cp %s %s.bak-v4 && cat > %s.new && python3 -m py_compile %s.new && mv %s.new %s' % ((LIVE,) * 6), stdin=open(NEW).read())
        if r.returncode:
            print('Copy failed (%s) -- old node untouched.' % r.stderr.strip()[:160]); return 2
    ssh('sudo systemctl restart ney-dmx-node', tty=True)
    for _ in range(25):
        time.sleep(2)
        try:
            if get('/status').get('version') == 'v5-dec13-mk2low':
                break
        except Exception:
            pass
    else:
        print('The node did not come back on v5 -- tell Claude what the Terminal said.'); return 2
    rq = urllib.request.Request(NODE + '/head', json.dumps(dict(head=idx[0], tilt_max_deg=130.0)).encode(), {'Content-Type': 'application/json'})
    urllib.request.urlopen(rq, timeout=5).read()
    after = get('/config')
    json.dump(after, open(os.path.join(RIG, 'dmx', 'config', 'heads_config.json'), 'w'), indent=1)
    ok = abs(float(after['heads'][idx[0]].get('tilt_max_deg', 0)) - 130.0) < 0.01
    print('DONE -- the MKII can now reach below its own level.' if ok else 'Did not save as expected -- tell Claude.')
    return 0 if ok else 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
