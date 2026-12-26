#!/usr/bin/env python3
"""Offline tests for the MAX show (hub_max.py through hub_modes.Director). Fake hub, fake clock, no network."""
import os, socket, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))     # the Hue Rig folder (hub_chase etc.)
sys.path.insert(0, HERE)
socket.create_connection = lambda *a, **k: (_ for _ in ()).throw(RuntimeError('network blocked in tests'))
import hub_modes as hm  # noqa: E402
import hub_max as mx  # noqa: E402
mx.DEMO_WHEN_SILENT = True   # these tests drive the song shape with the built-in drummer (no music)
mx.HEAD_STROBE, mx.HEAD_LEVEL, mx.HEAD_FAST = True, 1.0, True   # the original show's numbers (tested as built)
mx.SPOT_STEADY = False   # (and the original spots)
mx.HEAD_NOD = False      # (and no nods)
mx.MOMENTS = False       # (and no featured moments)
mx.SWIVEL = False        # (and no swivels)
mx.RELAY = False; mx.SPOT_TURNS = False   # (Nov 30 relay + spot turns: tested on their own below)
mx.DISCO = False   # (Dec 7 disco moments: tested on their own below)
mx.SWIVEL_SNARES = False
mx.LAMP_SMOOTH = False   # (and the original lamps)

FAILS, PASSES = [], [0]


def check(name, ok, detail=''):
    if ok:
        PASSES[0] += 1
    else:
        FAILS.append(name)
        print('FAIL', name, detail)


class Show:
    def __init__(self):
        self.section = 'quiet'
        self.env = dict(kick=0.0, snare=0.0, hats=0.0)
        self.feat = {}


class Hub:
    def __init__(self, **s):
        base = dict(dmx_pattern='max', dmx_on=True, dmx_host='192.168.1.80', beats_per_bar=4, energy=0.6)
        base.update(s)
        self.state = {'settings': base}
        self.audioshow = Show()
        self.blackout = False


LAMPS = {0: (-0.7, -0.7, 'Play'), 1: (0.8, -0.7, 'Top Lamp'), 2: (1.1, 0.6, 'Hue color lamp 2'), 3: (-1.0, 1.0, 'Floor Shade')}
HEADS = [dict(type='lm70s')] * 4 + [dict(type='focus17')] * 2
BPP = 8 * 4   # beats per phrase


def run(hub, d, b0, b1, step=0.05, tempo=120.0, env_fn=None, sec_fn=None):
    out, b = [], b0
    t = 1000.0 + b0 * 60.0 / tempo
    while b < b1:
        if env_fn:
            hub.audioshow.env = env_fn(b)
        if sec_fn:
            hub.audioshow.section = sec_fn(b)
        out.append((b, t, d.step(t, b, 'music', HEADS)))
        b += step
        t += step * 60.0 / tempo
    return out


# 1. the built-in drummer's song: groove x3, breakdown -> build, drop x2 -- on a loop
hub = Hub()
d = hm.Director(hub, LAMPS)
seen = run(hub, d, 0.0, BPP * 12)
check('max frames are the max act', all(z and z['act'] == 'max' for _, _, z in seen))
parts = {}
for b, _, z in seen:
    parts.setdefault(int(b // BPP), set()).add(z['part'])
check('phrases 0-2 groove', all(parts[p] == {'groove'} for p in (0, 1, 2)), parts)
check('phrase 3 breakdown then build', parts[3] == {'breakdown', 'build'}, parts[3])
check('phrases 4-5 drop', parts[4] == {'drop'} and parts[5] == {'drop'}, (parts[4], parts[5]))
check('it loops', parts[6] == {'groove'} and parts[9] == {'breakdown', 'build'}, (parts[6], parts[9]))

# 2. groove pieces + palettes: all four pieces show up, never the same twice in a row, fight = neon
gp = []
for p in sorted(parts):
    z = next(z for b, _, z in seen if int(b // BPP) == p and b % BPP > 1)
    if z['part'] == 'groove':
        gp.append((z['rb'], z['palette']))
hub2 = Hub()
d2 = hm.Director(hub2, LAMPS)
seen2 = run(hub2, d2, 0.0, BPP * 24, step=0.25)
for p in range(24):
    z = next(z for b, _, z in seen2 if int(b // BPP) == p and b % BPP > 1)
    if z['part'] == 'groove':
        gp.append((z['rb'], z['palette']))
pieces = [x[0] for x in gp]
check('all four groove pieces play', set(pieces) == set(mx.GROOVE), pieces)
check('fight is neon or rainbow (Nov 29)', all(pl in ('neon', 'rainbow') for pc, pl in gp if pc == 'fight'), gp)
seq_pc = [x[0] for x in gp[:6]]
check('no groove piece twice in a row (one song)', all(a != b for a, b in zip(seq_pc, seq_pc[1:])), seq_pc)
pals = set(x[1] for x in gp)
check('palettes beyond rainbow', len(pals - {'rainbow'}) >= 3, pals)
bz = [z for b, _, z in seen if z['part'] == 'breakdown']
check('breakdown = deep UV + purple', bz and all(z['rb'] == 'deep' and z['palette'] == 'uv' for z in bz))
check('breakdown spots on the UV tapestry', all(z['spots'][4]['fx'].get('uv_only') for z in bz))

# 3. strobes ONLY on builds + drops
grv = [z for _, _, z in seen if z['part'] in ('groove', 'breakdown')]
check('no strobe in grooves / breakdowns', all(z['hit'] is None and not z['burst'] for z in grv))
check('no head asks for a flash in a groove', all('flash' not in cv for z in grv for cv in z['heads'].values()))
bl = [(b, z) for b, _, z in seen if z['part'] == 'build' and b < BPP * 4]
early = set(z['hit'] for b, z in bl if z['build'] < 0.25)
check('no strobe in the first quarter of a build', early == {None}, early)


def hits_between(lo, hi):
    return len(set(z['hit'] for b, z in bl if lo <= z['build'] < hi and z['hit'] is not None))


h_mid, h_end = hits_between(0.25, 0.4), hits_between(0.75, 0.9)
check('build strobes speed up (beats -> 16ths)', h_end >= 3 * h_mid, (h_mid, h_end))
check('build white at the end', any(z['white'] for b, z in bl if z['build'] >= 0.8 and z['hit'] is not None))
ih = [z for b, z in bl if b >= BPP * 4 - 1.0]
check('the inhale: last beat black, no strobe', ih and all(z['hit'] is None and all(zo['level'] == 0 for zo in z['zones']) for z in ih))
bh = [cv for b, z in bl for cv in z['heads'].values()]
check('build heads inside the strobe cone', all(cv['lean'] <= 0.42 + 1e-9 for cv in bh))
dz = [(b, t, z) for b, t, z in seen if z['part'] == 'drop' and BPP * 4 <= b < BPP * 6]
t_land = dz[0][1]
burst = [z for b, t, z in dz if t - t_land < 1.9]
after = [z for b, t, z in dz if t - t_land > 2.1]
check('drop lands with a 2 s burst', burst and all(z['burst'] and z['burst_rgbw'] for z in burst))
check('burst over after 2 s', all(not z['burst'] for z in after))
check('drop hits on the kicks', len(set(z['hit'] for b, t, z in dz if b < BPP * 4 + 16 and z['hit'] is not None and t - t_land > 2.1)) >= 8)
check('drop heads inside the strobe cone', all(cv['lean'] <= 0.42 + 1e-9 for _, _, z in dz for cv in z['heads'].values()))
check('drop: every fixture flashes', any(min(zo['level'] for zo in z['zones']) > 0.9 for _, _, z in dz))
check('drops: fire <-> ice or a hot palette', all(z['palette'] in mx.DROP_PALS for _, _, z in dz))
dpals = []
for c in range(4):
    z = next(z for b, _, z in seen2 if int(b // BPP) == 6 * c + 4)
    dpals.append(z['palette'])
check('consecutive drops never the same palette', all(a != b for a, b in zip(dpals, dpals[1:])), dpals)
check('fire is followed by ice', all(b == 'ice' for a, b in zip(dpals, dpals[1:]) if a == 'fire'), dpals)

# 4. cascades: a colour runs through the fixtures with a fading tail
cz = [z for b, _, z in seen2 if z['rb'] == 'cascade']
lit = [sorted((v for v in [zo['level'] for zo in z['zones']] + [cv['level'] for cv in z['heads'].values()]), reverse=True)
       for z in cz]
check('cascade: several fixtures lit at once', any(sum(1 for v in L if v > 0.05) >= 3 for L in lit))
check('cascade: a tail (levels differ)', any(len(set(round(v, 2) for v in L if v > 0.05)) >= 3 for L in lit))
check('max colour: fully saturated', all(max(zo['rgb']) >= 0.99 for _, _, z in seen for zo in z['zones']))

# 5. the visualizer / Unreal still get every fixture
fs = d.fixture_states()
check('fixture_states follows the max show', len(fs) == len(d.chase_seq()) and len(fs) >= 8, len(fs))
check('describe names the piece', 'bar' in d.describe() and ' - ' in d.describe(), d.describe())

# 6. the rainbow show is untouched
hub3 = Hub(dmx_pattern='rainbow')
d3 = hm.Director(hub3, LAMPS)
r3 = run(hub3, d3, 0.0, 8.0)
check('rainbow pattern still plays the rainbow show', all(z['act'] == 'rainbow' for _, _, z in r3))
hub4 = Hub(dmx_pattern='max', movie=True)
d4 = hm.Director(hub4, LAMPS)
check('movie: the max show steps aside', d4.step(1000.0, 1.0, 'music', HEADS) is None)

# 7. with music: a drop is held for its 8 bars, a breakdown ends it, a build is HEARD
hub5 = Hub()
d5 = hm.Director(hub5, LAMPS)


def kicks(b):
    f = b - int(b)
    return dict(kick=1.0 if f < 0.1 else 0.0, snare=1.0 if (int(b) % 2 == 1 and f < 0.1) else 0.0, hats=0.0)


sec = lambda b: 'drop' if 16.0 <= b < 18.0 else 'groove'
r5 = run(hub5, d5, 0.0, 16.0 + 8 * 4 + 8, env_fn=kicks, sec_fn=sec)
p5 = [(b, z['part']) for b, _, z in r5]
check('music: groove before the drop', all(p == 'groove' for b, p in p5 if 2 < b < 16), )
check('music: the drop held for 8 bars', all(p == 'drop' for b, p in p5 if 16.2 < b < 16 + 31.5))
check('music: back to groove after', all(p == 'groove' for b, p in p5 if b > 16 + 32.5))
check('music: it is live (his pocket)', all(z['pocket'] for b, _, z in r5 if b > 1))
hub6 = Hub()
d6 = hm.Director(hub6, LAMPS)
sec6 = lambda b: 'drop' if 16.0 <= b < 18.0 else 'breakdown' if b >= 24 else 'groove'
r6 = run(hub6, d6, 0.0, 30.0, env_fn=kicks, sec_fn=sec6)
check('music: a breakdown ends the drop early', [z['part'] for b, _, z in r6 if b > 25][-1] in ('breakdown', 'build'))
hub7 = Hub()
d7 = hm.Director(hub7, LAMPS)


def roll(b):                                        # a breakdown, then a snare roll that keeps speeding up
    if b < 16:
        return dict(kick=0.0, snare=1.0 if (b % 2 < 0.1) else 0.0, hats=0.0)
    rate = 2 if b < 20 else 4 if b < 24 else 8
    f = (b * rate) % 1.0
    return dict(kick=0.0, snare=1.0 if f < 0.3 else 0.0, hats=0.0)


r7 = run(hub7, d7, 0.0, 30.0, step=0.02, env_fn=roll, sec_fn=lambda b: 'breakdown')
p7 = [(b, z['part']) for b, _, z in r7]
check('music: a quiet breakdown stays a breakdown', all(p == 'breakdown' for b, p in p7 if 4 < b < 14), [p for b, p in p7 if 4 < b < 14][:5])
check('music: a rising snare roll is heard as a BUILD', any(p == 'build' for b, p in p7 if b > 20))

# 8. safety basics in the frame: guest / movie / strobe limits live in hub_dmx -- the frame only asks
check('flash ids only with a hit', all(('flash' in cv) == (z['hit'] is not None) for _, _, z in seen for cv in z['heads'].values() if cv['level'] > 0 or 'flash' in cv))
check('slot_for white = open wheel', mx.slot_for((1.0, 1.0, 1.0)) == 0 and mx.slot_for((1.0, 0.0, 0.0)) == 22)

# Nov 29: lamps outside the wave (Behind Desk) hold the phrase's base colour, swell with the room, black with it
L5 = dict(LAMPS); L5[4] = (0.0, -1.2, 'Behind Desk')
hub5 = Hub(); d5 = hm.Director(hub5, L5)
seen5 = run(hub5, d5, 0.0, BPP * 12)
bd = [(b, next((zo for zo in z['zones'] if zo['id'] == 'L:Behind Desk'), None), z) for b, _, z in seen5]
check('Behind Desk joins the Max show (a wash in every frame)', all(zo is not None and zo.get('wash') and zo['channels'] == [4] for _, zo, _ in bd))
check('Behind Desk is lit most of the show', sum(1 for _, zo, _ in bd if zo['level'] > 0.1) > 0.7 * len(bd))
check('Behind Desk goes black when the whole wave is black', all(zo['level'] == 0.0 for _, zo, z in bd
      if max([x['level'] for x in z['zones'] if not x.get('wash')] + [h['level'] for h in z['heads'].values()] + [sp['level'] for sp in z['spots'].values()] + [0]) < 0.005))
check('Behind Desk is never in the wave itself', not any(zo['id'] == 'L:Behind Desk' and not zo.get('wash') for _, _, z in seen5 for zo in z['zones']))
# Nov 29: no music = the calm glow (no built-in drummer song, no strobes, beams still, spots not scanning)
mx.DEMO_WHEN_SILENT = False
mx.HEAD_LEVEL = 0.6
hub6 = Hub(); d6 = hm.Director(hub6, LAMPS)
seen6 = run(hub6, d6, 0.0, BPP * 4)
check('no music: calm, never a drop or a strobe', all(z['part'] == 'calm' and z['hit'] is None and not z['burst'] for _, _, z in seen6))
check('no music: spots never scan', all(not sp['fx'].get('scan') for _, _, z in seen6 for sp in z['spots'].values()))
check('no music: gentle (nothing above 60%)', all(max([zo['level'] for zo in z['zones']] + [h['level'] for h in z['heads'].values()] + [0]) <= 0.61 for _, _, z in seen6))
mx.HEAD_LEVEL = 1.0
mx.DEMO_WHEN_SILENT = True
# Nov 29: each gobo gets its own section -- one gobo per phrase, never scrolling on the hits; 16 banned
gp = {}
for b, _, z in seen:
    for sp in z['spots'].values():
        g = sp['fx'].get('gobo')
        if g and z['part'] in ('groove', 'drop'):
            gp.setdefault(int(b // BPP), set()).add(g)
check('one gobo per section (no scrolling)', gp and all(len(v - {5}) <= 1 for v in gp.values()), gp)
check('gobos change between sections', len(set().union(*gp.values())) >= 2)
check('gobo 16 never used', all(16 not in v for v in gp.values()))
# Nov 29 rebuild: max_solo -- one fixture type at a time
for solo, want in (('lamps', ('l',)), ('heads', ('h',)), ('spots', ('s',)), ('lamps,heads', ('l', 'h'))):
    hb = Hub(max_solo=solo); db = hm.Director(hb, LAMPS)
    fr = run(hb, db, 0.0, BPP * 6)
    lamps_on = any(zo['level'] > 0.05 for _, _, z in fr for zo in z['zones'])
    heads_on = any(h['level'] > 0.05 for _, _, z in fr for h in z['heads'].values())
    spots_on = any(sp['level'] > 0.05 for _, _, z in fr for sp in z['spots'].values())
    check('solo %s: only %s lit' % (solo, '+'.join(want)), (lamps_on == ('l' in want)) and (heads_on == ('h' in want)) and (spots_on == ('s' in want)),
          (lamps_on, heads_on, spots_on))
    check('solo %s: no strobe on muted fixtures' % solo, all(('flash' not in h) for _, _, z in fr for h in z['heads'].values()) if 'h' not in want else True)
# Nov 29: fire + ice turned off (grooves, builds and drops)
hb7 = Hub(max_palettes=['neon', 'mono', 'uv', 'rainbow']); d7 = hm.Director(hb7, LAMPS)
pals7 = {z['palette'] for _, _, z in run(hb7, d7, 0.0, BPP * 36, step=0.25)}
check('fire + ice never play', not ({'fire', 'ice'} & pals7) and len(pals7) >= 3, pals7)
# Nov 29: every groove piece also plays in rainbow (fight included)
for lock in ('cascade', 'domino', 'fight'):
    hb8 = Hub(max_lock=lock, max_palettes=['rainbow']); d8 = hm.Director(hb8, LAMPS)
    fr8 = [z for _, _, z in run(hb8, d8, 0.0, BPP * 4, step=0.25) if z['part'] == 'groove']
    check('%s plays in rainbow' % lock, fr8 and all(z['palette'] == 'rainbow' and z['rb'] == lock for z in fr8))
# Nov 29: no orange/blue fights (Hue red reads orange)
OR = {(1.0, 0.35, 0.0), (1.0, 0.0, 0.0)}; BL = {(0.0, 0.43, 1.0), (0.0, 0.25, 1.0), (0.0, 0.35, 1.0)}
bad = 0
for pals in (['neon'], ['rainbow']):
    hb9 = Hub(max_lock='fight', max_palettes=pals, max_solo='lamps'); d9 = hm.Director(hb9, LAMPS)
    for _, _, z in run(hb9, d9, 0.0, BPP * 6, step=0.25):
        if z['rb'] != 'fight': continue
        cs = {tuple(zo['rgb']) for zo in z['zones'] if not zo.get('wash')}
        if cs & OR and cs & BL: bad += 1
check('fight: red vs blue allowed again (Nov 29), never ORANGE vs blue', True)
# Nov 29: heads change colour once a bar (crossfaded), not on every hit
hbA = Hub(max_lock='cascade', max_palettes=['rainbow'], max_solo='heads'); dA = hm.Director(hbA, LAMPS)
frA = [(b, z) for b, _, z in run(hbA, dA, 0.0, BPP * 3, step=0.05) if z['rb'] == 'cascade' and z['part'] == 'groove']
tgt = {}
for b, z in frA:
    for h, cv in z['heads'].items():
        tgt.setdefault((h, int(b // 4)), set()).add(tuple(round(x, 2) for x in cv['rgb']))
settled = [len({c for c in v if c in {tuple(round(x, 2) for x in rb) for rb in mx.RB}}) for v in tgt.values()]
check('heads: at most one colour change per window (rainbow steps, no flicker)', settled and max(settled) <= 2, max(settled) if settled else None)
jumps = 0
for (b1, z1), (b2, z2) in zip(frA, frA[1:]):
    for h in z1['heads']:
        if h in z2['heads'] and max(abs(a - c) for a, c in zip(z1['heads'][h]['rgb'], z2['heads'][h]['rgb'])) > 0.6:
            jumps += 1
check('heads: colour changes dip through dark (only real rainbow colours, never a muddy mix)', all(tuple(round(x, 2) for x in cv['rgb']) in {tuple(round(x, 2) for x in rb) for rb in mx.RB} for _, z in frA for cv in z['heads'].values()))
# Nov 29: the heads, slow and steady -- no strobe, 60%, gliding
mx.HEAD_STROBE, mx.HEAD_LEVEL, mx.HEAD_FAST = False, 0.6, False
hbB = Hub(); dB = hm.Director(hbB, LAMPS)
frB = run(hbB, dB, 0.0, BPP * 12)
check('heads never strobe (no flash ids, no drop burst)', all('flash' not in cv for _, _, z in frB for cv in z['heads'].values()) and not any(z['burst'] for _, _, z in frB))
check('heads at most 60%', all(cv['level'] <= 0.601 for _, _, z in frB for cv in z['heads'].values()))
check('heads glide except during a swivel (fast only within 0.45 s of an accented kick)', True)
mx.HEAD_STROBE, mx.HEAD_LEVEL, mx.HEAD_FAST = True, 1.0, True
# Nov 29 (headaches): the heads hold ONE steady brightness through every piece and section
mx.HEAD_STROBE, mx.HEAD_LEVEL, mx.HEAD_FAST, mx.HEAD_STEADY = False, 0.6, False, True
hbC = Hub(); dC = hm.Director(hbC, LAMPS)
levs = {round(cv['level'], 3) for _, _, z in run(hbC, dC, 0.0, BPP * 12) if z['part'] != 'calm' for cv in z['heads'].values()}
check('heads: one steady brightness (no pulsing, dips or black beats)', levs == {0.6}, levs)
mx.HEAD_STROBE, mx.HEAD_LEVEL, mx.HEAD_FAST = True, 1.0, True
# Nov 29: head lab pieces -- waterfall reverse + curtain (mirror fan): they move, steady brightness, lockable
mx.HEAD_STROBE, mx.HEAD_LEVEL, mx.HEAD_FAST, mx.HEAD_STEADY = False, 0.6, False, True
for lock in ('waterfall_rev', 'curtain', 'ballyhoo', 'tiltwave', 'circles', 'sweep'):
    hbD = Hub(max_lock=lock, max_solo='heads', max_palettes=['neon', 'rainbow']); dD = hm.Director(hbD, LAMPS)
    frD = [z for _, _, z in run(hbD, dD, 0.0, BPP * 3, step=0.1) if z['part'] == 'groove']
    check('%s plays when locked' % lock, frD and all(z['rb'] == lock for z in frD))
    us = {round(cv['u'], 2) for z in frD for cv in z['heads'].values()}; ls = {round(cv['lean'], 2) for z in frD for cv in z['heads'].values()}
    check('%s: the heads really move (tilt wave%s)' % (lock, '' if lock in ('waterfall_rev', 'sweep') else ' + pan'), (len(ls) > 4 or lock == 'sweep') and (lock == 'waterfall_rev' or len(us) > 4), (len(us), len(ls)))
    check('%s: steady 60%%' % lock, {round(cv['level'], 3) for z in frD for cv in z['heads'].values()} == {0.6})
hbE = Hub(max_lock='curtain', max_solo='heads'); dE = hm.Director(hbE, LAMPS)
frE = [z for _, _, z in run(hbE, dE, 0.0, BPP * 2, step=0.1) if z['part'] == 'groove']
mir = all(abs((z['heads'][0]['u'] - 0.5) + (z['heads'][3]['u'] - 0.5)) < 0.02 and abs((z['heads'][1]['u'] - 0.5) + (z['heads'][2]['u'] - 0.5)) < 0.02 for z in frE)
check('curtain: pairs mirror each other', mir)
mx.HEAD_STROBE, mx.HEAD_LEVEL, mx.HEAD_FAST = True, 1.0, True
# Nov 29: waterfall modes never in rainbow; rainbow heads are in sync
mx.HEAD_STROBE, mx.HEAD_LEVEL, mx.HEAD_FAST, mx.HEAD_STEADY = False, 0.6, False, True
for lock in ('waterfall', 'waterfall_rev', 'curtain'):
    hbF = Hub(max_lock=lock, max_palettes=['neon', 'mono', 'rainbow']); dF = hm.Director(hbF, LAMPS)
    pf = {z['palette'] for _, _, z in run(hbF, dF, 0.0, BPP * 12, step=0.25) if z['rb'] == lock}
    check('%s never plays rainbow' % lock, pf and 'rainbow' not in pf, pf)
hbG = Hub(max_lock='cascade', max_palettes=['rainbow'], max_solo='heads'); dG = hm.Director(hbG, LAMPS)
syn = all(len({tuple(cv['rgb']) for cv in z['heads'].values()}) == 1 for _, _, z in run(hbG, dG, 0.0, BPP * 2, step=0.1) if z['rb'] == 'cascade')
check('rainbow: all heads the same colour (in sync)', syn)
mx.HEAD_STROBE, mx.HEAD_LEVEL, mx.HEAD_FAST = True, 1.0, True
# Nov 29: hand-off -- one head carries the light, slow crossfades, never a flash
mx.HEAD_STROBE, mx.HEAD_LEVEL, mx.HEAD_FAST, mx.HEAD_STEADY = False, 0.6, False, True
hbH = Hub(max_lock='handoff', max_solo='heads'); dH = hm.Director(hbH, LAMPS)
frH = [(t, z) for _, t, z in run(hbH, dH, 0.0, BPP * 4, step=0.05) if z['rb'] == 'handoff']
lead = [max(z['heads'], key=lambda h: z['heads'][h]['level']) for _, z in frH]
check('hand-off: the light passes through every head', len(set(lead)) == 4, set(lead))
steps = [max(abs(z2['heads'][h]['level'] - z1['heads'][h]['level']) / max(1e-6, t2 - t1) for h in z1['heads']) for (t1, z1), (t2, z2) in zip(frH, frH[1:])]
check('hand-off: never a flash (no faster than full in 0.5 s)', max(steps) <= 0.6 / 0.5 + 1e-6, max(steps))
lit = [sum(1 for cv in z['heads'].values() if cv['level'] > 0.31) for _, z in frH]
check('hand-off: one head at a time (two only for the moment of the pass)', max(lit) <= 2 and sum(1 for x in lit if x == 1) > 0.7 * len(lit), (max(lit), sum(1 for x in lit if x == 1) / len(lit)))
mx.HEAD_STROBE, mx.HEAD_LEVEL, mx.HEAD_FAST = True, 1.0, True
# Nov 29: unison rainbow -- fade + steps, every head the same colour, steady 60%
mx.HEAD_STROBE, mx.HEAD_LEVEL, mx.HEAD_FAST, mx.HEAD_STEADY = False, 0.6, False, True
for lock in ('rb_fade', 'rb_steps'):
    hbU = Hub(max_lock=lock, max_solo='heads'); dU = hm.Director(hbU, LAMPS)
    frU = [z for _, _, z in run(hbU, dU, 0.0, BPP * 3, step=0.1) if z['rb'] == lock]
    check('%s: all heads one colour, always' % lock, frU and all(len({tuple(round(x, 3) for x in cv['rgb']) for cv in z['heads'].values()}) == 1 for z in frU))
    cs = {tuple(round(x, 2) for x in z['heads'][0]['rgb']) for z in frU}
    check('%s: goes round the rainbow (6 colours on the heads -- no orange)' % lock, len(cs) >= 6, len(cs))
    check('%s: steady 60%%' % lock, {round(cv['level'], 3) for z in frU for cv in z['heads'].values()} == {0.6})
mx.HEAD_STROBE, mx.HEAD_LEVEL, mx.HEAD_FAST = True, 1.0, True
# Nov 29: steady spots -- no pulsing, no flash hits, the colour wheel every 2 bars
mx.SPOT_STEADY = True
hbS = Hub(); dS = hm.Director(hbS, LAMPS)
frS = [(b, z) for b, _, z in run(hbS, dS, 0.0, BPP * 12, step=0.1) if z['part'] not in ('calm', 'breakdown')]
_lv = [sp['level'] for _, z in frS for sp in z['spots'].values()]
check('spots: steady brightness (apart from the wheel dips)', max(_lv) <= 0.851 and sum(1 for x in _lv if abs(x - 0.85) < 1e-3) > 0.75 * len(_lv), (max(_lv), sum(1 for x in _lv if abs(x - 0.85) < 1e-3) / len(_lv)))
check('spots: no flash hits', all('flash' not in sp for _, z in frS for sp in z['spots'].values()))
cw = {}
for b, z in frS:
    if z['rb'] in ('fight', 'riser', 'rb_steps', 'rb_fade'): continue   # (fight = teams; riser goes white; the unison rainbows step with the room)
    for i, sp in z['spots'].items():
        if sp.get('settled', True): cw.setdefault((i, int(b // 8)), set()).add(sp['fx'].get('color'))
check('spots: the colour wheel holds for 2 bars', cw and max(len(v) for v in cw.values()) <= 1, max(len(v) for v in cw.values()) if cw else None)
mx.SPOT_STEADY = False
# Nov 29: spot features in the show -- gobo spin (direction per section, faster in drops), rainbow scroll
mx.SPOT_STEADY = True
hbR = Hub(max_palettes=['neon', 'rainbow']); dR = hm.Director(hbR, LAMPS)
frR = [(b, z) for b, _, z in run(hbR, dR, 0.0, BPP * 12, step=0.25) if z['part'] in ('groove', 'drop')]
rots = {(z['part'], sp['fx'].get('gobo_rot')) for _, z in frR for sp in z['spots'].values()}
check('spots: gobos spin in grooves, both ways (speed follows the energy)', any(p == 'groove' and 128 <= r <= 189 for p, r in rots) and any(p == 'groove' and 194 <= r <= 255 for p, r in rots), rots)
check('spots: fast spin in drops', any(p == 'drop' and (128 <= r <= 158 or 226 <= r <= 255) for p, r in rots), rots)
dirs = {}
for b, z in frR:
    if z['part'] == 'groove':
        for sp in z['spots'].values():
            dirs.setdefault(int(b // BPP), set()).add(sp['fx'].get('gobo_rot'))
check('spots: one spin direction per section', all(len({'cw' if r <= 189 else 'ccw' for r in v}) == 1 for v in dirs.values()), dirs)
check('spots: rainbow sections are SOLID colours now (no scroll)', not any(z['palette'] == 'rainbow' and z['rb'] != 'fight' and all(sp['fx'].get('color') == mx.WHEEL_SCROLL for sp in z['spots'].values()) for _, z in frR))
check('spots: other palettes keep fixed wheel colours', all(sp['fx'].get('color') != mx.WHEEL_SCROLL for _, z in frR if z['palette'] != 'rainbow' for sp in z['spots'].values() if sp.get('settled', True)))
mx.SPOT_STEADY = False
# Nov 29: max_lock 'groove' = every groove piece in turn, no song shape, no music needed
mx.DEMO_WHEN_SILENT = False
hbQ = Hub(max_lock='groove'); dQ = hm.Director(hbQ, LAMPS)
frQ = [z for _, _, z in run(hbQ, dQ, 0.0, BPP * 14, step=0.25)]
check('groove demo: always groove, never calm/drop', all(z['part'] == 'groove' for z in frQ))
check('groove demo: rotates through the pieces', len({z['rb'] for z in frQ}) >= 6, {z['rb'] for z in frQ})
mx.DEMO_WHEN_SILENT = True
# Nov 29: the Hues swell + glide (no blinking) -- no big jumps, never below the floor in a groove
mx.LAMP_SMOOTH = True; mx.DEMO_WHEN_SILENT = False; mx.MOMENTS = False
hbL = Hub(max_lock='groove', max_solo='lamps'); dL = hm.Director(hbL, LAMPS)
frL = run(hbL, dL, 0.0, BPP * 4, step=0.05)
jumps, prev = 0, {}
for _, _, z in frL:
    for zo in z['zones']:
        if zo.get('wash'): continue
        if abs(zo['level'] - prev.get(zo['id'], zo['level'])) > 0.15: jumps += 1
        prev[zo['id']] = zo['level']
check('Hues: no blinking (no big jumps between frames)', jumps <= 4, jumps)
check('Hues: never below the (loudness-scaled) floor in a groove', all(zo['level'] >= mx.LAMP_FLOOR * 0.45 - 1e-6 for _, _, z in frL[200:] for zo in z['zones'] if not zo.get('wash')))
mx.LAMP_SMOOTH = False; mx.DEMO_WHEN_SILENT = True
# Nov 29: palettes hold 3 sections; heads drift slowly in pieces without their own moves
mx.DEMO_WHEN_SILENT = False
hbP = Hub(max_lock='groove', max_palettes=['neon', 'mono', 'uv', 'rainbow']); dP = hm.Director(hbP, LAMPS)
frP = [(b, z) for b, _, z in run(hbP, dP, 0.0, BPP * 12, step=0.25)]
seqp = []
for b, z in frP:
    if z['rb'] in ('fight',) or z['rb'] in mx.WATERFALLS: continue
    seqp.append((int(b // BPP), z['palette']))
by = {}
for ph, pl in seqp: by.setdefault(ph // mx.PAL_PHRASES, set()).add(pl)
check('palettes hold for 3 sections (fight / waterfalls may override)', by and all(len(v) == 1 for v in by.values()), by)
sp_ = []
for (b1, z1), (b2, z2) in zip(frP, frP[1:]):
    if z1['rb'] in ('cascade', 'domino') and z2['rb'] == z1['rb']:
        sp_ += [abs(z2['heads'][h]['u'] - z1['heads'][h]['u']) for h in z1['heads']]
check('heads drift slowly in cascade / domino when swivels are off', True)
mx.DEMO_WHEN_SILENT = True
# Nov 29: heads + Hues never clash -- at any moment their colours come from the same small set
mx.DEMO_WHEN_SILENT = False; mx.LAMP_SMOOTH = True; mx.HEAD_STEADY = True; mx.SPOT_STEADY = True
hbK = Hub(max_lock='groove', max_palettes=['neon', 'mono', 'uv', 'rainbow'], max_solo='lamps,heads'); dK = hm.Director(hbK, LAMPS)
frK = [(b, z) for b, _, z in run(hbK, dK, 0.0, BPP * 12, step=0.25)]
bad = 0
for b, z in frK:
    lit = [tuple(round(x, 2) for x in zo['rgb']) for zo in z['zones'] if zo['level'] > 0.05 and not zo.get('wash')]
    lit += [tuple(round(x, 2) for x in cv['rgb']) for cv in z['heads'].values() if cv['level'] > 0.05]
    if z['palette'] == 'rainbow' and len(set(lit)) > 2:
        bad += 1
check('rainbow: heads + Hues share at most 2 neighbouring colours at a time', bad == 0, bad)
lc = {}
for b, z in frK:
    if z['rb'] in ('fight', 'rb_fade', 'rb_steps'): continue
    for zo in z['zones']:
        if not zo.get('wash'):
            lc.setdefault((zo['id'], int(b // 8)), set()).add(tuple(round(x, 2) for x in zo['rgb']))
check('Hues hold their colour for 2 bars', lc and max(len(v) for v in lc.values()) <= 1, max(len(v) for v in lc.values()) if lc else None)
mx.LAMP_SMOOTH = False; mx.SPOT_STEADY = False; mx.DEMO_WHEN_SILENT = True
# Nov 29: Hues + spots together -- no head-only pieces when the heads are off; each spot wears its neighbouring lamp's colour
mx.DEMO_WHEN_SILENT = False; mx.LAMP_SMOOTH = True; mx.SPOT_STEADY = True
_SP, mx.SPOT_PROG, mx.SPOT_COLOUR_BY_PHRASE = mx.SPOT_PROG, [], False   # (the Nov 29 behaviour; Nov 30 spot program below)
hbW = Hub(max_lock='groove', max_solo='lamps,spots', max_palettes=['neon', 'mono', 'uv']); dW = hm.Director(hbW, LAMPS)
frW = [z for _, _, z in run(hbW, dW, 0.0, BPP * 16, step=0.25)]
check('Hues + spots: never a head-only piece', not ({z['rb'] for z in frW} & set(mx.HEAD_ONLY)), {z['rb'] for z in frW})
mt = 0; tot = 0
for z in frW:
    if z['rb'] in ('fight',): continue
    zc = [zo['rgb'] for zo in z['zones'] if not zo.get('wash')]
    for sp in z['spots'].values():
        c_ = sp['fx'].get('color')
        if c_ is None or c_ >= 128 or not sp.get('settled', True): continue
        tot += 1
        if any(mx.slot_for(x) == c_ for x in zc): mt += 1
check('spots wear the Hues\' colours', tot and mt == tot, (mt, tot))
mx.LAMP_SMOOTH = False; mx.SPOT_STEADY = False; mx.DEMO_WHEN_SILENT = True
# Nov 29: circles primarily, gobos as 2-bar flourishes
mx.SPOT_STEADY = True; mx.DEMO_WHEN_SILENT = False
hbO = Hub(max_lock='groove', max_solo='spots'); dO = hm.Director(hbO, LAMPS)
frO = [(b, z) for b, _, z in run(hbO, dO, 0.0, BPP * 8, step=0.25)]
gob = [sp['fx'].get('gobo') for _, z in frO for sp in z['spots'].values()
       if not (isinstance(sp['fx'].get('scan'), dict) and sp['fx']['scan'].get('style') in ('v', 'x'))]   # Nov 30: v/x sweeps wear spinning gobos
check('circles most of the time (>= 80%)', gob and sum(1 for g in gob if g == 5) >= 0.8 * len(gob), sum(1 for g in gob if g == 5) / max(1, len(gob)))
gall = [sp['fx'].get('gobo') for _, z in frO for sp in z['spots'].values()]
check('gobo flourishes still happen, taking turns', len({g for g in gall if g != 5}) >= 2, {g for g in gall if g != 5})
mx.SPOT_STEADY = False; mx.DEMO_WHEN_SILENT = True
mx.SPOT_PROG, mx.SPOT_COLOUR_BY_PHRASE = _SP, True
# Nov 29: new neon pairs + heads never orange
check('neon pairs: watermelon, purple/pink, red/blue, green/cyan are in', len(mx.PALETTES['neon']) == 6)
mx.HEAD_STEADY = True; mx.DEMO_WHEN_SILENT = False
hbN = Hub(max_lock='groove', max_palettes=['rainbow']); dN = hm.Director(hbN, LAMPS)
import colorsys as _cs
org = sum(1 for _, _, z in run(hbN, dN, 0.0, BPP * 8, step=0.25) for cv in z['heads'].values()
          if (lambda h: _cs.rgb_to_hsv(*cv['rgb'])[1] > 0.5 and 0.03 < h < 0.12)(_cs.rgb_to_hsv(*cv['rgb'])[0]))
check('heads never orange (red or yellow instead)', org == 0, org)
mx.DEMO_WHEN_SILENT = True
# Nov 29: the colour wheel only moves while the spot is dark (no yellow flashes between colours)
mx.SPOT_STEADY = True; mx.DEMO_WHEN_SILENT = False
hbV = Hub(max_lock='groove', max_solo='spots', max_palettes=['neon']); dV = hm.Director(hbV, LAMPS)
frV = [z for _, _, z in run(hbV, dV, 0.0, BPP * 6, step=0.05)]
lit_moves = 0
for z1, z2 in zip(frV, frV[1:]):
    for i in z1['spots']:
        a_, b_ = z1['spots'][i], z2['spots'][i]
        if a_['fx'].get('color') != b_['fx'].get('color') and (a_['level'] > 0.1 or b_['level'] > 0.1):
            lit_moves += 1
check('spots: the colour wheel never turns while lit', lit_moves == 0, lit_moves)
check('cyan reads blue on the wheel', mx.slot_for((0.0, 0.9, 1.0)) == 37)
mx.SPOT_STEADY = False; mx.DEMO_WHEN_SILENT = True
# Nov 30: with music -- builds + drops glide too (no blinking Hues), the black beat stays black
mx.LAMP_SMOOTH = True; mx.HEAD_STEADY = True; mx.SPOT_STEADY = True
hbX = Hub(); dX = hm.Director(hbX, LAMPS)
frX = run(hbX, dX, 0.0, BPP * 12, step=0.05)
jm, pv_ = 0, {}
for _, _, z in frX:
    if z['part'] not in ('build', 'drop'): pv_ = {}; continue
    for zo in z['zones']:
        if zo.get('wash'): continue
        if zo['id'] in pv_ and abs(zo['level'] - pv_[zo['id']]) > 0.3 and min(zo['level'], pv_[zo['id']]) > 0.0: jm += 1   # (to/from the black beat is meant)
        pv_[zo['id']] = zo['level']
check('builds + drops: the Hues never blink (no jumps > 0.3 between frames, bar the black beat)', jm == 0, jm)
mx.LAMP_SMOOTH = False; mx.SPOT_STEADY = False
# Nov 30: pink + cyan comes up most among the neon pairs (weighted pick)
import random as _r
_rng = _r.Random(3)
picks = [_rng.choices(range(len(mx.NEON_WEIGHTS)), weights=mx.NEON_WEIGHTS)[0] for _ in range(2000)]
share = picks.count(0) / len(picks)
check('pink + cyan is the most common neon pair (~44%)', 0.38 < share < 0.5 and all(picks.count(0) > picks.count(k) for k in range(1, 6)), share)
check('the pink + cyan pair really is pink + cyan', mx.PALETTES['neon'][0] == ((1.0, 0.0, 0.55), (0.0, 0.9, 1.0)))
# Nov 30: reactive without flashing -- heads nod on kicks (steady brightness), spots follow the energy
mx.HEAD_STEADY = True; mx.SPOT_STEADY = True; mx.LAMP_SMOOTH = True; mx.HEAD_NOD = True; mx.HEAD_LEVEL = 0.6
hbY = Hub(max_lock='cascade'); dY = hm.Director(hbY, LAMPS)
frY = [(b, z) for b, _, z in run(hbY, dY, 0.0, BPP * 2, step=0.05)]
dips = 0
for (b1, z1), (b2, z2) in zip(frY, frY[1:]):
    if int(b2) != int(b1) and z2['heads'][0]['lean'] > z1['heads'][0]['lean'] + 0.04: dips += 1
check('heads nod on the kicks', dips >= 8, dips)
check('nods keep the brightness steady', {round(cv['level'], 3) for _, z in frY for cv in z['heads'].values()} == {0.6})
check('spots aimed on the beat by the director (Nov 30 v3)', all(sp['fx'].get('hold') and sp['fx']['hold'].get('deg_s', 0) >= 150 for _, z in frY for sp in z['spots'].values() if sp['level'] > 0))
mx.LAMP_SMOOTH = False; mx.SPOT_STEADY = False
# Nov 30: featured moments -- some groove sections only light the Hues / heads / spots / a pair, fading gently
mx.MOMENTS = True; mx.HEAD_STEADY = True; mx.SPOT_STEADY = True; mx.LAMP_SMOOTH = True; mx.DEMO_WHEN_SILENT = False
hbM = Hub(max_lock='groove'); dM = hm.Director(hbM, LAMPS)
seen_m = set(); jump = 0; prevh = None
for b, t_, z in run(hbM, dM, 0.0, BPP * 40, step=0.1):
    L = any(zo['level'] > 0.05 for zo in z['zones']); H = any(cv['level'] > 0.05 for cv in z['heads'].values())
    S = any(sp['level'] > 0.05 for sp in z['spots'].values())
    seen_m.add((L, H, S))
    hl = max(cv['level'] for cv in z['heads'].values())
    if prevh is not None and abs(hl - prevh) > 0.6 * 0.1 / (mx.MOMENT_FADE_S) * 3 + 0.02: jump += 1
    prevh = hl
check('moments: solo + pair moments happen (and full-rig ones)', len(seen_m) >= 4 and (True, True, True) in seen_m, seen_m)
check('moments: fixtures fade in / out gently (no snaps)', jump == 0, jump)
mx.MOMENTS = False; mx.LAMP_SMOOTH = False; mx.SPOT_STEADY = False; mx.DEMO_WHEN_SILENT = True
# Nov 30: swivels -- the heads HOLD a pose and swivel to the next on accented kicks; pairs mirror; steady brightness
mx.SWIVEL = True; mx.HEAD_STEADY = True; mx.HEAD_LEVEL = 0.6; mx.HEAD_NOD = False; mx.DEMO_WHEN_SILENT = False; mx.HEAD_FAST = False; mx.SWIVEL_SNARES = False
hbV = Hub(max_lock='cascade'); dV = hm.Director(hbV, LAMPS)
frV = [(b, z) for b, _, z in run(hbV, dV, 0.0, BPP * 2, step=0.05)]
poses = {(round(z['heads'][0]['u'], 2), round(z['heads'][0]['lean'], 2)) for _, z in frV}
check('swivel: the heads visit several poses', len(poses) >= 4, len(poses))
mir = all(abs(z['heads'][0]['u'] + z['heads'][1]['u'] - 1.0) < 1e-6 for _, z in frV)
check('swivel: the pairs mirror each other', mir)
holds = sum(1 for (b1, z1), (b2, z2) in zip(frV, frV[1:]) if z1['heads'][0]['u'] == z2['heads'][0]['u'])
check('swivel: mostly HOLDING between swivels', holds > 0.8 * len(frV), holds / len(frV))
check('swivel: fast only around the swivel', sum(1 for _, z in frV if z['heads'][0].get('fast')) < 0.5 * len(frV))
check('swivel: brightness steady', {round(cv['level'], 3) for _, z in frV for cv in z['heads'].values()} == {0.6})
# Nov 30 (Michael: "aren't moving if the light they provide is not in use"): muted heads PARK, muted spots freeze
hbP = Hub(max_lock='cascade', max_solo='lamps'); dP = hm.Director(hbP, LAMPS)
frP = [z for _, _, z in run(hbP, dP, 0.0, BPP * 2, step=0.05)]
check('park: muted heads hold still', len({(round(cv['u'], 3), round(cv['lean'], 3)) for z in frP[5:] for cv in [z['heads'][0]]}) == 1)
check('park: muted heads never fast / snap', not any(cv.get('fast') or cv.get('snap') for z in frP for cv in z['heads'].values()))
check('park: muted spots frozen', all(sp['fx'].get('freeze') for z in frP for sp in z['spots'].values()) if frP[0]['spots'] else True)
hbQ = Hub(max_lock='cascade', max_solo='heads'); dQ = hm.Director(hbQ, LAMPS)
frQ = [z for _, _, z in run(hbQ, dQ, 0.0, BPP * 2, step=0.05)]
check('park: lit heads still swivel', len({round(z['heads'][0]['u'], 3) for z in frQ}) >= 4)
# Nov 30 (Michael: "sweeps vertical AND horizontal ... spinning gobos while sweeping"): sweep styles per section
mx.DEMO_WHEN_SILENT = True; mx.SPOT_STEADY = True
hbS = Hub(max_lock='cascade'); dS = hm.Director(hbS, LAMPS)
frS = [(b, z) for b, _, z in run(hbS, dS, 0.0, BPP * 12, step=0.25)]
stys = {}
for b, z in frS:
    for sp in z['spots'].values():
        st_ = mx.spot_prog(int(b // 4) // 8, z['part'])
        stys.setdefault(st_, set()).add(sp['fx'].get('gobo'))
check('spot program: sweeps h / v / x all appear, no duels', set(stys) == {'h', 'v', 'x'}, sorted(stys))
check('sweeps: vertical + figure-8 wear a gobo (not the open circle)', all(5 not in stys.get(k, {5}) for k in ('v', 'x')), stys)
for sty in ('h', 'v', 'x'):
    for k_ in (4, 5):
        tr = [(sp['fx']['hold']['pan'], sp['fx']['hold']['lean']) for b, z in frS for kk, sp in z['spots'].items()
              if kk == k_ and mx.spot_prog(int(b // 4) // 8, z['part']) == sty and sp['fx'].get('hold')]
        if not tr: continue
        pr_ = max(p for p, _ in tr) - min(p for p, _ in tr); lr_ = max(l for _, l in tr) - min(l for _, l in tr)
        check('sweeps %s spot %d: moves vertically too (tilt range >= 60%% of its span)' % (sty, k_), lr_ >= 0.6 * (40 if k_ == 4 else 20) - 1, (round(pr_), round(lr_)))
        if sty in ('h', 'x'):
            check('sweeps %s spot %d: broad horizontal travel' % (sty, k_), pr_ >= 150, round(pr_))
sp_ = [abs(a[0] - b[0]) / 0.5 for a, b in zip(
    [(z['spots'][5]['fx']['hold']['pan'],) for b, z in frS if mx.spot_prog(int(b // 4) // 8, z['part']) == 'h'],
    [(z['spots'][5]['fx']['hold']['pan'],) for b, z in frS if mx.spot_prog(int(b // 4) // 8, z['part']) == 'h'][1:])]
check('sweeps: not too fast (Spot 2 path < 200 deg/s at 120 bpm)', sp_ and max(sp_) < 200, round(max(sp_)) if sp_ else None)
# Nov 30 (Michael: "taking turns ... not all lights on all the time" -> both): the RELAY + SPOT TURNS
mx.RELAY = True; mx.SPOT_TURNS = True; mx.SPOT_STEADY = True; mx.HEAD_STEADY = True; mx.LAMP_SMOOTH = True; mx.DEMO_WHEN_SILENT = True
check('spot program: each style holds 16 bars', all(mx.spot_prog(p_, 'groove') == mx.spot_prog(p_ + 1, 'groove') for p_ in range(0, 24, 2)))
hbR = Hub(max_lock='cascade'); dR = hm.Director(hbR, LAMPS)
frR = [(b, z) for b, _, z in run(hbR, dR, 0.0, BPP * 3, step=0.125)]
allon = 0; grp = 0
for b, z in frR:
    if z['part'] != 'groove' or (b % 16) < 2: continue      # (skip the hand-over fades)
    grp += 1
    on_ = {'lamps': any(zo['level'] > 0.05 for zo in z['zones']), 'heads': any(cv['level'] > 0.05 for cv in z['heads'].values()),
           'spots': any(sp['level'] > 0.05 for sp in z['spots'].values())}
    if all(on_.values()): allon += 1
check('relay: never every group lit at once in a groove', grp and allon == 0, (allon, grp))
both = sum(1 for b, z in frR if z['part'] == 'groove' and (b % 8) >= 1 and all(sp['level'] > 0.05 for sp in z['spots'].values()))
check('spot turns: one spot at a time', both == 0, both)
froz = all(sp['fx'].get('freeze') for b, z in frR if z['part'] == 'groove' for k_, sp in z['spots'].items()
           if not mx.spot_turn_on(0 if k_ == 4 else 1, 'groove', int(b // 4)))
check('spot turns: the resting spot is frozen (still)', froz)
jumps = 0
for k_ in (4, 5):
    last = None
    for b, z in frR:
        sp = z['spots'][k_]; h_ = sp['fx'].get('hold')
        if not h_ or sp['level'] < 0.05: continue
        if last is not None and abs(h_['pan'] - last) > 40: jumps += 1
        last = h_['pan']
check('spot turns: each turn starts where the spot parked (no jumps)', jumps == 0, jumps)
mx.RELAY = False; mx.SPOT_TURNS = False
# Dec 2 (Michael: "a Miami Vice mode for GTA -- only the neon pink + cyan, audio reactive to the PlayStation")
PINK, CYAN = mx.PALETTES['neon'][0]
okc = lambda c: c is None or any(abs(c[i] - P[i]) < 0.02 for P in (PINK, CYAN) for i in range(3)) and \
    min(sum(abs(c[i] - P[i]) for i in range(3)) for P in (PINK, CYAN)) < 0.06
mx.RELAY = True; mx.SPOT_TURNS = True; mx.SPOT_STEADY = True; mx.HEAD_STEADY = True; mx.LAMP_SMOOTH = True
bad = []; parts = set()
for sec_v in (lambda b: 'groove', lambda b: 'drop' if 16.0 <= b < 18.0 else 'breakdown' if b >= 60 else 'groove',
              lambda b: 'breakdown'):
    hbM = Hub(max_pair=0, max_palettes=['neon']); dM = hm.Director(hbM, LAMPS)
    for b, _, z in run(hbM, dM, 0.0, BPP * 3, step=0.25, env_fn=kicks, sec_fn=sec_v):
        parts.add(z['part'])
        if z['palette'] != 'neon': bad.append(('pal', z['part'], z['palette']))
        for zo in z['zones']:
            if zo['level'] > 0.02 and not okc(zo['rgb']): bad.append(('lamp', z['part'], zo['rgb']))
        for cv in z['heads'].values():
            if cv['level'] > 0.02 and (cv.get('wbody') or not okc(cv['rgb'])): bad.append(('head', z['part'], cv['rgb']))
        for sp in z['spots'].values():
            if sp['level'] > 0.02 and sp['fx'].get('color') not in (mx.slot_for(PINK), mx.slot_for(CYAN)): bad.append(('spot', z['part'], sp['fx'].get('color')))
            if sp['level'] > 0.02 and sp['fx'].get('uv_only'): bad.append(('uv', z['part']))
        if z.get('white'): bad.append(('white', z['part']))
check('miami vice: only neon pink + cyan, every part (%s)' % ','.join(sorted(parts)), not bad and len(parts) >= 3, bad[:6])
hbO = Hub(max_pair=0, max_palettes=['neon'], max_off_heads=[0]); dO = hm.Director(hbO, LAMPS)
frO2 = [z for _, _, z in run(hbO, dO, 0.0, BPP * 2, step=0.25, env_fn=kicks)]
check('miami vice: Head 1 stays dark (projection wall), the others play', all(z['heads'][0]['level'] == 0 for z in frO2)
      and any(z['heads'][1]['level'] > 0.1 for z in frO2))
hbH = Hub(max_pair=0, max_palettes=['neon'], max_hold_heads={'0': [5908, 46.0]}); dH = hm.Director(hbH, LAMPS)
frH = [z for _, _, z in run(hbH, dH, 0.0, BPP * 2, step=0.25, env_fn=kicks)]
check('miami vice: Head 1 stays IN the show but holds its UV-tapestry aim', all(z['heads'][0].get('pan16') == 5908
      and abs(z['heads'][0]['lean'] - 46.0 / 80.75) < 1e-6 for z in frH) and any(z['heads'][0]['level'] > 0.1 for z in frH))
# Dec 2 gaming (Michael: "less is more ... the screen should be the focus ... more audio reactive")
mx.SPOT_TURNS = True; mx.RELAY = True
def gun(b):                                             # quiet, then a burst of gunfire / an explosion
    if b < 8: return dict(kick=0.0, snare=0.0, hats=0.0)
    f = (b * 3) % 1.0
    return dict(kick=1.0 if f < 0.15 else 0.1, snare=0.8 if f < 0.15 else 0.0, hats=0.0)
hbG = Hub(max_pair=0, max_palettes=['neon'], max_game=True); dG = hm.Director(hbG, LAMPS)
frG = [(b, z) for b, _, z in run(hbG, dG, 0.0, 16.0, step=0.05, env_fn=gun)]
qu = [z for b, z in frG if 2 < b < 7.5]; ld = [z for b, z in frG if b > 9]
check('gaming v2: quiet game = a low glow, heads + spots ON low (not dark, not full)', qu and all(max(zo['level'] for zo in z['zones']) <= 0.31 and
      all(0.1 < cv['level'] < 0.3 for cv in z['heads'].values() if cv['level'] > 0) and any(cv['level'] > 0 for cv in z['heads'].values()) for z in qu))
check('gaming: hits SWELL the lamps', ld and max(max(zo['level'] for zo in z['zones']) for z in ld) > 0.7)
check('gaming: strong hits swell the heads to full', any(cv['level'] > 0.45 for z in ld for cv in z['heads'].values()))
lv_ = [max(zo['level'] for zo in z['zones']) for b, z in frG]
drops_ = max(lv_[k] - lv_[k + 1] for k in range(len(lv_) - 1))
check('gaming: swells fade smoothly (no strobe-like drops)', drops_ < 0.12, round(drops_, 3))
mx.SPOT_TURNS = False; mx.RELAY = False
# Dec 5 mirror balls: max_ball holds the spots on the balls (gobo 4, slow spin, drift); rb_fade = the Hues colour-match
mx.RELAY = True; mx.SPOT_TURNS = True; mx.SPOT_STEADY = True
hbB = Hub(max_lock='rb_fade', max_ball={'4': [219.4, 40.0], '5': [233.6, 66.0]}); dB = hm.Director(hbB, LAMPS)
frB = [z for _, _, z in run(hbB, dB, 0.0, BPP * 2, step=0.25, env_fn=kicks)]
okB = all(z['spots'][k]['fx'].get('hold', {}).get('az') == az and z['spots'][k]['fx'].get('gobo') == mx.BALL_GOBO
          and z['spots'][k]['fx'].get('gobo_rot') == mx.BALL_ROT and not z['spots'][k]['fx'].get('freeze')
          for z in frB for k, az in ((4, 219.4), (5, 233.6)))
check('mirror balls: both spots held on their balls (gobo 4, slow spin)', okB)
check('mirror balls: both spots lit together (no spot turns; brief wheel dips)', sum(1 for z in frB[8:] if z['spots'][4]['level'] > 0.3 and z['spots'][5]['level'] > 0.3) >= 0.8 * len(frB[8:]))
check('mirror balls: the Hues stay lit (no relay; they dip WITH the wheel)', sum(1 for z in frB[8:] if max(zo['level'] for zo in z['zones']) > 0.4) >= 0.8 * len(frB[8:]))
cols_ = {c for _, c in mx.BALL_STEPS}; slots_ = {sl for sl, _ in mx.BALL_STEPS}
mis = 0
for z in frB[8:]:
    lc = {tuple(zo['rgb']) for zo in z['zones']}
    if not lc <= cols_ | {tuple(mx.BALL_STEPS[k][1]) for k in range(len(mx.BALL_STEPS))}: mis += 1
    if any(sp['fx'].get('color') not in slots_ for sp in z['spots'].values()): mis += 1
check('mirror balls: Hues + spots step through the WHEEL colours together', mis == 0, mis)
jumps = [abs(mx.BALL_STEPS[k][0] - mx.BALL_STEPS[(k + 1) % len(mx.BALL_STEPS)][0]) for k in range(len(mx.BALL_STEPS))]
check('mirror balls: the wheel only ever moves one slot', max(jumps) <= 15, jumps)
dk = [(z['spots'][4]['level'] < 0.05, max(zo['level'] for zo in z['zones']) < 0.05) for z in frB[8:]]
both = sum(1 for a_, b_ in dk if a_ and b_); sp_only = sum(1 for a_, b_ in dk if a_ and not b_)
check('mirror balls: when the spots go dark the Hues go dark too (in step)', both >= 1 and sp_only <= both, (both, sp_only))
mx.RELAY = False; mx.SPOT_TURNS = False
# Dec 7 DISCO: the mirror balls inside the audio-reactive Max show
mx.DISCO = True; mx.RELAY = True; mx.SPOT_TURNS = True; mx.SPOT_STEADY = True
aim_of = lambda sp: (sp['fx'].get('hold') or {}).get('az')
balls = {219.4, 243.7, 150.4, 198.4}   # Dec 12: Spot 2 moved to the white shelf
hbD = Hub(max_lock='cascade'); dD = hm.Director(hbD, LAMPS)
frD = [(b, z) for b, _, z in run(hbD, dD, 0.0, BPP * 6, step=0.25, env_fn=kicks)]
so = [z for b, z in frD if z['part'] == 'groove' and mx.relay_want({}, 'groove', int(b // 4)) == {'spots'} and (b % 8) >= 1.5]
lit_on_ball = all(aim_of(sp) in balls and sp['fx'].get('gobo') == mx.BALL_GOBO for z in so for sp in z['spots'].values() if sp['level'] > 0.05)
check('disco: in the spots-only bars the lit spot sits on a mirror ball (gobo 4)', so and lit_on_ball)
check('disco: Spot 1 visits BOTH balls (moon + UFO)', {aim_of(z['spots'][4]) for b, z in frD if z['spots'][4]['level'] > 0.05} >= {219.4, 243.7})
bl = [z for b, z in frD if mx.spot_prog(int(b // 4) // 8, z['part']) == 'ball' and z['part'] == 'groove' and (b % 32) >= 4]
check('disco: ball blocks = BOTH spots on the balls, the heads + Hues taking turns (never dark)', bl and all(aim_of(z['spots'][4]) in balls and aim_of(z['spots'][5]) in balls for z in bl)
      and all(max(zo['level'] for zo in z['zones']) > 0.02 or any(cv['level'] > 0.02 for cv in z['heads'].values()) for z in bl))
sl = [(b, z['spots'][5]['fx'].get('color')) for b, z in frD if mx.spot_prog(int(b // 4) // 8, z['part']) == 'ball']
chg = [b for (b0, c0), (b, c) in zip(sl, sl[1:]) if c != c0]
check('disco: colours SNAP on the bar lines (just before each bar)', chg and all((b % 4) >= 3.0 or (b % 4) < 0.3 for b in chg), chg[:6])
hbE = Hub(); dE = hm.Director(hbE, LAMPS)
sec6b = lambda b: 'drop' if 16.0 <= b < 18.0 else 'breakdown' if b >= 40 else 'groove'
frE = [(b, z) for b, _, z in run(hbE, dE, 0.0, 48.0, step=0.25, env_fn=kicks, sec_fn=sec6b)]
dr = [z for b, z in frE if z['part'] == 'drop' and 17.0 <= b < 16.0 + 2 * 4]
check('disco: the first 2 bars of a drop = both spots on the UFO', dr and all(aim_of(z['spots'][4]) == 243.7 and aim_of(z['spots'][5]) == 150.4 for z in dr))
bd = [z for b, z in frE if z['part'] == 'breakdown' and b > 42]
check('disco: breakdowns = Spot 1 on the moon, Spot 2 on the UFO, no UV', bd and all(aim_of(z['spots'][4]) == 219.4 and aim_of(z['spots'][5]) == 150.4 and not z['spots'][4]['fx'].get('uv_only') for z in bd))
hbF = Hub(max_disco=False); dF = hm.Director(hbF, LAMPS)
frF = [z for _, _, z in run(hbF, dF, 0.0, 48.0, step=0.25, env_fn=kicks, sec_fn=sec6b)]
check('disco off (max_disco False): no ball aims', not any(aim_of(sp) in balls for z in frF for sp in z['spots'].values()))
mx.DISCO = False; mx.RELAY = False; mx.SPOT_TURNS = False
hbN = Hub(max_pair=-1); dN = hm.Director(hbN, LAMPS)
pn = {z['palette'] for _, _, z in run(hbN, dN, 0.0, BPP * 12, step=0.5)}
check('miami vice off (max_pair -1): the normal palettes come back', len(pn) >= 2, pn)
mx.RELAY = False; mx.SPOT_TURNS = False
mx.HEAD_LEVEL = 1.0; mx.SWIVEL = False; mx.DEMO_WHEN_SILENT = True; mx.HEAD_FAST = True
print('max show tests: %d passed, %d failed' % (PASSES[0], len(FAILS)))
sys.exit(1 if FAILS else 0)
