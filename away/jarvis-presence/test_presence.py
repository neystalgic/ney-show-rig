#!/usr/bin/env python3
"""Jarvis's body (Nov 29): one lamp breathes / shimmers / pulses with Jarvis and goes back exactly as it was."""
import os, random, sys, tempfile, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import jarvis_presence as jp
FAILS, P = [], [0]
def check(n, ok, d=''):
    if ok: P[0] += 1
    else: FAILS.append(n); print('FAIL', n, d)
class Hue:
    def __init__(self, light): self.light, self.puts = light, []
    def find(self, name): return 'L1' if name == 'Behind Desk' else None
    def get(self, lid): return self.light
    def put(self, lid, body): self.puts.append((lid, body))
class Clock:
    t = 1000.0
    def __call__(self): return self.t
rig = tempfile.mkdtemp(); os.makedirs(os.path.join(rig, 'jarvis'))
def make(light, show=False, cfg=None):
    if cfg is not None:
        json.dump(cfg, open(os.path.join(rig, 'jarvis', 'jarvis.json'), 'w'))
    elif os.path.exists(os.path.join(rig, 'jarvis', 'jarvis.json')):
        os.remove(os.path.join(rig, 'jarvis', 'jarvis.json'))
    jp.STATE.update(state='idle', since=0.0, lamp=None, saved=None, err='', steps=0, last='')
    h, c = Hue(light), Clock()
    showbox = [show]
    d = jp.Driver(h, lambda: showbox[0], rig, clock=c, rng=random.Random(1))
    return h, c, d, showbox
def run(d, c, secs):
    end = c.t + secs
    while c.t < end:
        c.t += d.step()
purple = {'on': {'on': True}, 'dimming': {'brightness': 80.0}, 'color': {'xy': {'x': 0.27, 'y': 0.12}}}
h, c, d, sb = make(purple)
jp.set_state('listening'); jp.STATE['since'] = c.t
run(d, c, 5.0)
bris = [b['dimming']['brightness'] for _, b in h.puts]
check('listening: the lamp breathes (rises + falls)', max(bris) >= 55 and min(bris) <= 25, bris[:6])
check('listening: cyan, slow transitions', all(abs(b['color']['xy']['x'] - 0.2155) < 1e-6 and b['dynamics']['duration'] == 1200 for _, b in h.puts))
check('never more than ~4 commands a second', len(h.puts) <= 5 * 4 + 1)
jp.set_state('thinking'); jp.STATE['since'] = c.t; n0 = len(h.puts)
run(d, c, 3.0)
check('thinking: a quicker shimmer', all(b['dynamics']['duration'] == 400 for _, b in h.puts[n0:]) and len(h.puts) - n0 >= 5)
jp.set_state('speaking'); jp.STATE['since'] = c.t; n0 = len(h.puts)
run(d, c, 3.0)
sp = [b['dimming']['brightness'] for _, b in h.puts[n0:]]
check('speaking: voice-like pulses', len(sp) >= 10 and max(sp) - min(sp) > 25 and len(sp) <= 3.0 / 0.25 + 2)
jp.set_state('idle'); jp.STATE['since'] = c.t
run(d, c, 1.0)
last = h.puts[-1][1]
check('done: back exactly as it was (purple 80%)', last['on']['on'] and last['dimming']['brightness'] == 80.0
      and abs(last['color']['xy']['x'] - 0.27) < 1e-9 and last['dynamics']['duration'] == 1500)
check('one restore only', sum(1 for _, b in h.puts if b['dynamics']['duration'] == 1500) == 1)
h, c, d, sb = make({'on': {'on': False}, 'dimming': {'brightness': 40.0}})
jp.set_state('listening'); jp.STATE['since'] = c.t; run(d, c, 2.0)
jp.set_state('idle'); run(d, c, 1.0)
check('a lamp that was OFF goes back off', h.puts[-1][1]['on'] == {'on': False})
h, c, d, sb = make(purple)
jp.set_state('speaking'); jp.STATE['since'] = c.t
run(d, c, 70.0)
check('stuck state ends by itself after 60 s (lamp restored)', jp.STATE['state'] == 'idle' and h.puts[-1][1]['dynamics']['duration'] == 1500)
h, c, d, sb = make(purple, show=True)
jp.set_state('listening'); jp.STATE['since'] = c.t; run(d, c, 3.0)
check('during a light show: the lamp is left alone', h.puts == [])
h, c, d, sb = make(purple, cfg={'presence': False})
jp.set_state('listening'); jp.STATE['since'] = c.t; run(d, c, 3.0)
check('"presence": false turns it off', h.puts == [])
h, c, d, sb = make(purple, cfg={'presence_lamp': 'Nope'})
jp.set_state('listening'); jp.STATE['since'] = c.t; run(d, c, 2.0)
check('unknown lamp: nothing touched, error noted', h.puts == [] and 'Nope' in jp.STATE['err'])
h, c, d, sb = make(purple)
jp.set_state('listening'); jp.STATE['since'] = c.t; run(d, c, 2.0)
sb[0] = True; run(d, c, 1.0); n0 = len(h.puts)
run(d, c, 2.0)
check('a show starting mid-listen takes the lamp (presence stops)', len(h.puts) == n0)
check('bad state refused', 'unknown' in jp.set_state('dancing'))
print('presence tests: %d passed, %d failed' % (P[0], len(FAILS)))
sys.exit(1 if FAILS else 0)
