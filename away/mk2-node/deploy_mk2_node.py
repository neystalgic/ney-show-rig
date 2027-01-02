#!/usr/bin/env python3
"""Put the MKII (Betopper LM0740D MKII, 32-ch mode, address 141) on the DMX node -- Dec 12.
   1. checks the Pi's dmx_node.py is the one this patch was built on (else STOPS, nothing changed)
   2. shows what changes, asks y/n
   3. backs the old node up on the Pi, copies the new one, test-compiles it
   4. restarts the node service (sudo: the Pi asks for YOUR password -- type it there)
   5. adds the MKII as fixture 7, UNCALIBRATED = DARK until we calibrate it with the dial
Run in Terminal on the Mac:  python3 deploy_mk2_node.py        (--check = steps 1-2 only)
"""
import hashlib, json, os, urllib.error, subprocess, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
RIG = os.path.dirname(os.path.dirname(HERE))
PI = 'mjney99@100.127.200.67'
NODE = 'http://100.127.200.67:7060'
LIVE = '~/NeyDMX/app/dmx_node.py'
BASE_MD5 = 'b90a8a55f11c14ad9fcfd2ab5f565b4e'          # the Mac's copy the patch was made from
PREV_MD5 = 'c0aaea6cdc9b71d4eb2e6d8e24a25eac'          # Dec 12 first try of this patch (copied, maybe not restarted)
NEW = os.path.join(HERE, 'dmx_node.py')
FIX = dict(name='MKII (totem)', addr=141, type='mk2_32')


def ssh(cmd, stdin=None, tty=False):
    a = ['/usr/bin/ssh'] + (['-t'] if tty else ['-o', 'BatchMode=yes']) + ['-o', 'ConnectTimeout=8', PI, cmd]
    if tty:
        return subprocess.run(a)
    return subprocess.run(a, input=stdin, capture_output=True, text=True, timeout=60)


def get():
    return json.loads(urllib.request.urlopen(NODE + '/config', timeout=5).read())


def post(body):
    rq = urllib.request.Request(NODE + '/head', json.dumps(body).encode(), {'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(rq, timeout=5).read())


def version():
    try:
        return json.loads(urllib.request.urlopen(NODE + '/status', timeout=5).read()).get('version', '?')
    except Exception:
        return '?'


def main(argv, ask=input):
    r = ssh('md5sum %s' % LIVE)
    if r.returncode:
        print('Cannot reach the Pi over SSH (%s) -- nothing changed.' % r.stderr.strip()[:120])
        return 1
    live = r.stdout.split()[0] if r.stdout.split() else ''
    new_md5 = hashlib.md5(open(NEW, 'rb').read()).hexdigest()
    if live not in (BASE_MD5, PREV_MD5, new_md5):
        print('The node on the Pi is not the version this patch was built on (%s) -- STOP, nothing changed. Tell Claude.' % live)
        return 1
    try:
        cfg = get()
    except Exception as e:
        print('The node is not answering (%s) -- nothing changed.' % e)
        return 1
    heads = cfg.get('heads', [])
    print('Fixtures now: %s' % ', '.join(h.get('name', '?') for h in heads))
    print('Node running: %s   (file on the Pi: %s)' % (version(), 'new' if live == new_md5 else 'first try' if live == PREV_MD5 else 'old'))
    have = [h for h in heads if h.get('type') == 'mk2_32']
    print('Change: node learns the MKII 32-ch layout (strobe only light-on/off, reset + built-in effects locked,')
    print('        tilt 270 deg with the usual lean caps), then adds "%s" at address %d, UNCALIBRATED = dark.' % (FIX['name'], FIX['addr']))
    if '--check' in argv:
        return 0
    if ask('Apply? (y/n) ').strip().lower() not in ('y', 'yes'):
        print('Nothing changed.')
        return 0
    bak = os.path.join(RIG, 'dmx', 'config_backups', 'node_config.before-mk2-%s.json' % time.strftime('%Y%m%d-%H%M'))
    os.makedirs(os.path.dirname(bak), exist_ok=True)
    json.dump(cfg, open(bak, 'w'), indent=1)
    keep = '' if live != BASE_MD5 else 'cp %s %s.bak-dec12-mk2 && ' % (LIVE, LIVE)
    r = ssh(keep + 'cat > %s.new && python3 -m py_compile %s.new && mv %s.new %s'
            % (LIVE, LIVE, LIVE, LIVE), stdin=open(NEW).read())
    if r.returncode:
        print('Copy failed (%s) -- the old node is untouched and still running.' % (r.stderr.strip()[:160]))
        return 2
    print('Restarting the node -- the Pi will ask for YOUR Pi password (typing shows nothing, then Enter):')
    rr = ssh('sudo systemctl restart ney-dmx-node', tty=True)
    cfg = None
    for _ in range(20):
        time.sleep(2)
        if version() == 'v3-dec12-mk2':
            cfg = get()
            break
    if cfg is None:
        print('The node is still running the OLD version (restart %s). Nothing else changed -- run this script again,'
              % ('failed' if rr.returncode else 'did not take'))
        print('or tell Claude what the Terminal said above.')
        return 2
    if not have:
        try:
            post(dict(head=len(cfg['heads']), **FIX))
        except urllib.error.HTTPError as e:
            print('The node refused to add the MKII (%s) -- tell Claude.' % e)
            return 2
        cfg = get()
    json.dump(cfg, open(os.path.join(RIG, 'dmx', 'config', 'heads_config.json'), 'w'), indent=1)
    mk = [h for h in cfg['heads'] if h.get('type') == 'mk2_32']
    ok = len(mk) == 1 and int(mk[0]['addr']) == 141 and not mk[0].get('calibrated')
    print('backup: %s' % bak)
    print('DONE -- MKII added (dark until calibrated).' if ok else 'Did not save as expected -- tell Claude.')
    return 0 if ok else 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
