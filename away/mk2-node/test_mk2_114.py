"""MKII 114CH (pixel mode) node patch -- offline."""
import copy, importlib.util, json, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__)); RIG = os.path.dirname(os.path.dirname(HERE))
def load(n, p):
    sp = importlib.util.spec_from_file_location(n, p); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
NEW = load('n5', os.path.join(HERE, 'dmx_node.py')); OLD = load('n4', os.path.join(HERE, 'dmx_node_v4.py'))
base = json.load(open(os.path.join(RIG, 'dmx', 'config', 'heads_config.json')))
P = F = 0
def check(name, ok):
    global P, F
    P, F = P + bool(ok), F + (not ok)
    if not ok: print('FAIL', name)
def node(mod, cfg):
    mod.load_cfg = lambda: copy.deepcopy(cfg)
    n = mod.Node(mod.SimOut())
    for h in n.cfg['heads']:
        for k, v in mod.HEAD_DEFAULTS.items(): h.setdefault(k, copy.deepcopy(v))
    return n
random.seed(3); same = True
for _ in range(200):
    a, b = node(OLD, base), node(NEW, base)
    buf = bytearray(random.randrange(256) for _ in range(512))
    for n in (a, b): n.inbuf[:] = buf; n.last_rx = 1000.0
    if a.safe_frame(1000.0) != b.safe_frame(1000.0): same = False; break
check('every frame unchanged vs v4 (200 random frames)', same)
c = copy.deepcopy(base); m = [h for h in c['heads'] if h.get('type') in ('mk2_32', 'mk2_114')][0]; m['type'] = 'mk2_114'
M = NEW.MK2_114; A = int(m['addr']) - 1
def frame(n, vals, pts=None, rpts=None):
    n.inbuf[:] = bytes(512)
    for k, v in vals.items(): n.inbuf[A + M[k]] = v
    for k, v in (pts or {}).items(): n.inbuf[A + k] = v
    for k, v in (rpts or {}).items(): n.inbuf[A + k] = v
    n.last_rx = 1000.0
    return n.safe_frame(1000.0)[A:A + 114]
pt = {23 + k: 200 for k in range(28)}; rp = {60 + k: 150 for k in range(54)}
cu = copy.deepcopy(c); [h for h in cu['heads'] if h.get('type') == 'mk2_114'][0]['calibrated'] = False
o = frame(node(NEW, cu), dict(master=255, s_master=255), pt, rp)
check('uncalibrated 114: dark (master, strobe, every lens, every ring LED = 0)', o[M['master']] == 0 and o[M['strobe']] == 0 and not any(o[23:51]) and not any(o[60:114]))
ok_s = ok_r = ok_fx = True
for sv in range(256):
    o = frame(node(NEW, c), dict(master=200, strobe=sv, reset=sv, dynamic=sv, wash=sv, dyn_speed=sv, s_master=150, s_ringfx=sv, s_preset=sv, s_speed=sv, s_bg=sv))
    ok_s &= o[M['strobe']] in (0, 255); ok_r &= o[M['reset']] == 0
    ok_fx &= o[M['dynamic']] == o[M['wash']] == o[M['dyn_speed']] == o[M['s_ringfx']] == o[M['s_preset']] == o[M['s_speed']] == o[M['s_bg']] == 0
check('114: strobe channel only light-on/off', ok_s); check('114: reset never sent', ok_r); check('114: built-in effects locked', ok_fx)
o = frame(node(NEW, c), dict(master=200, s_master=150), pt, rp)
check('114: every face lens passes (RGBW x 7)', all(o[23 + k] == 200 for k in range(28)))
check('114: every ring LED passes (RGB x 18)', all(o[60 + k] == 150 for k in range(54)))
o = frame(node(NEW, c), dict(master=200, s_master=0), pt, rp)
check('114: ring master 0 -> ring LEDs dark', not any(o[60:114]))
o = frame(node(NEW, c), dict(master=0, s_master=150), pt, rp)
check('114: face master 0 -> lenses dark, light off', not any(o[23:51]) and o[M['strobe']] == 0)
print('mk2 114 node tests: %d passed, %d failed' % (P, F)); sys.exit(1 if F else 0)
