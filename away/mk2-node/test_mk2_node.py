"""MKII (mk2_32) node patch: offline, nothing sent anywhere. Compares against the live dmx_node.py for the old fixtures."""
import copy, importlib.util, json, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__)); RIG = os.path.dirname(os.path.dirname(HERE))
def load(name, path):
    sp = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
NEW = load('node_new', os.path.join(HERE, 'dmx_node.py'))
OLD = load('node_old', os.path.join(RIG, 'dmx', 'app', 'dmx_node.py'))
base = json.load(open(os.path.join(RIG, 'dmx', 'config', 'heads_config.json')))
P = F = 0
def check(name, ok):
    global P, F
    P, F = P + bool(ok), F + (not ok)
    if not ok: print('FAIL', name)

def node(mod, cfg):
    mod.load_cfg = lambda: copy.deepcopy(cfg)
    n = mod.Node(mod.SimOut() if hasattr(mod, 'SimOut') else None)
    for h in n.cfg['heads']:
        for k, v in mod.HEAD_DEFAULTS.items():
            h.setdefault(k, copy.deepcopy(v))
    return n

cfg_old = copy.deepcopy(base)
cfg_new = copy.deepcopy(base)
cfg_new['heads'].append(dict(name='MKII (totem)', addr=141, type='mk2_32', calibrated=False, tilt_max_deg=30.0))

# 1) the old fixtures come out byte-identical
random.seed(7); same = True
for k in range(300):
    a, b = node(OLD, cfg_old), node(NEW, cfg_new)
    buf = bytearray(random.randrange(256) for _ in range(512))
    for n in (a, b):
        n.inbuf[:] = buf; n.last_rx = 1000.0
    oa, ob = a.safe_frame(1000.0), b.safe_frame(1000.0)
    if oa[:140] != ob[:140]: same = False; break
check('old heads + spots unchanged (300 random frames)', same)

M = NEW.MK2_32; A = 140
def frame(n, vals, t=1000.0):
    n.inbuf[:] = bytes(512)
    for k, v in vals.items(): n.inbuf[A + M[k]] = v
    n.last_rx = t
    return n.safe_frame(t)[A:A + 32]

# 2) uncalibrated: dark, ring dark, no strobe
n = node(NEW, cfg_new)
o = frame(n, dict(master=255, strobe=100, r=255, s_master=255, s_r=255, s_strobe=200, reset=203, dynamic=200))
check('uncalibrated: dimmer 0', o[M['master']] == 0)
check('uncalibrated: light off (strobe ch 0)', o[M['strobe']] == 0)
check('uncalibrated: ring dark', o[M['s_master']] == 0 and o[M['s_r']] == 0)
check('uncalibrated: reset / dynamic locked', o[M['reset']] == 0 and o[M['dynamic']] == 0)

# 3) calibrated: strobe channel only 0 or 255, reset/effects locked, rotation slow halves only
cfg_c = copy.deepcopy(cfg_new); cfg_c['heads'][-1].update(calibrated=True, tilt_max_deg=60.0)
ok_strobe = ok_reset = ok_fx = ok_rot = True
for sv in range(256):
    n = node(NEW, cfg_c)
    o = frame(n, dict(master=200, strobe=sv, reset=sv, wash=sv, dynamic=sv, dyn_speed=sv, s_master=150,
                      s_ringfx=sv, s_preset=sv, s_speed=sv, s_bg=sv, rot=sv))
    ok_strobe &= o[M['strobe']] in (0, 255)
    ok_reset &= o[M['reset']] == 0
    ok_fx &= o[M['wash']] == o[M['dynamic']] == o[M['dyn_speed']] == o[M['s_ringfx']] == o[M['s_preset']] == o[M['s_speed']] == o[M['s_bg']] == 0
    r = o[M['rot']]
    ok_rot &= r <= 127 or 160 <= r <= 223
check('calibrated: strobe channel only light-on/off, never 4-251', ok_strobe)
check('calibrated: reset never sent', ok_reset)
check('calibrated: built-in fades / dynamic / ring effects locked', ok_fx)
check('calibrated: rotation only fixed angles or slow spins', ok_rot)
n = node(NEW, cfg_c); o = frame(n, dict(master=200, r=10, g=20, b=30, w=40, focus=33, static=50, bg_b=99, s_master=150, s_g=77))
check('calibrated: lit, light on', o[M['master']] > 0 and o[M['strobe']] == 255)
check('calibrated: colours + zoom + static pattern pass', (o[M['r']], o[M['g']], o[M['b']], o[M['w']], o[M['focus']], o[M['static']], o[M['bg_b']]) == (10, 20, 30, 40, 33, 50, 99))
check('calibrated: ring lit with its colour', o[M['s_master']] > 0 and o[M['s_g']] == 77)
o = frame(n, dict(master=0, s_master=0))
check('dimmer 0 -> light off', o[M['strobe']] == 0 and o[M['master']] == 0)

# 4) tilt stays inside its lean cap (270 deg fixture)
n = node(NEW, cfg_c); h = n.cfg['heads'][-1]
o = frame(n, dict(master=200, tilt=255, tilt_fine=255))
t16 = (o[M['tilt']] << 8) | o[M['tilt_fine']]
lean = abs(t16 - int(h['tilt_up'])) * 270.0 / 65535.0
check('tilt capped at its max lean (%.1f <= 60)' % lean, lean <= 60.5)

# 5) hub gone: fades out
n = node(NEW, cfg_c); frame(n, dict(master=200))
dark = None
for k in range(120):
    o = n.safe_frame(1000.0 + 3 + k * 0.05)[A:A + 32]
dark = o[M['master']] == 0 and o[M['strobe']] == 0
check('hub silent -> fades to dark, light off', dark)

print('mk2 node tests: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
