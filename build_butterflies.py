# build_butterflies.py -- the butterfly swarm (Nov 29)
#
# A flock of glowing butterflies that flies with the lights:
#   wings beat on the beat (never faster than the hub's Flicker Guard)  - colours are the lamps' live colours
#   a drop scatters the swarm and makes it bigger and brighter          - a breakdown settles it into a slow wreath
#   no show running -> a calm drift in purple / cyan / magenta / gold
# It reads /project1/hue_feed (the hub sync) and changes nothing else: not the VJ board, not the projector.
#
# Run inside TouchDesigner (Textport):
#   exec(open('/Users/michaelney/Touchdesigner Designs/Hue Rig/build_butterflies.py').read()); build(); view()
# Knobs on /project1/butterflies, page "Butterflies": How many, Trails, Brightness.
# Undo: op('/project1/butterflies').destroy()

P = op('/project1')
FEED = '/project1/hue_feed'

CORE = r'''
// ---- Butterfly swarm (Nov 29) -- shared by TouchDesigner and the cloud preview ----
// uT = (seconds, fly clock, flap clock, burst)   uM = (kick, loudness, scatter, calm)   uR = (width, height, count, palette size)
float p4(float x) { float x2 = x * x; return x2 * x2; }   // x^4 by hand: a power of a negative number is undefined on the Mac GPU
float h11(float n) { return fract(sin(n * 127.1 + 0.37) * 43758.5453); }
vec2 rot2(vec2 p, float a) { float c = cos(a), s = sin(a); return vec2(c * p.x - s * p.y, s * p.x + c * p.y); }
float sdEll(vec2 p, vec2 r) { float k0 = length(p / r); float k1 = length(p / (r * r)); return k0 * (k0 - 1.0) / max(k1, 1e-4); }
vec2 leader(float t) {
    return vec2(0.55 * sin(t * 0.31) + 0.22 * sin(t * 0.77 + 1.3), 0.26 * sin(t * 0.43 + 0.7) + 0.10 * sin(t * 1.11));
}
vec3 fallbackPal(float k) {                     // purple / cyan / magenta / gold when the room sends nothing
    return 0.55 + 0.45 * cos(6.2832 * (k + vec3(0.62, 0.88, 0.12)));
}
vec3 PAL(float u, float k) {                     // a lamp's live colour, kept saturated; built-in palette if the room is dark
    vec3 c = uR.w >= 1.0 ? roomCol(u) : vec3(0.0);
    float m = max(c.r, max(c.g, c.b));
    return m < 0.04 ? fallbackPal(k) : c / max(m, 0.35) * 0.95;
}
vec2 flyPos(float i, float fl, float depth) {
    float a = h11(i), b = h11(i + 11.0), c = h11(i + 23.0), d = h11(i + 37.0), e = h11(i + 51.0);
    float t = fl - a * 2.4;
    vec2 off = (vec2(b, c) - 0.5) * vec2(1.8, 0.95);
    float spread = mix(0.6, 1.1, uM.z) * (1.0 + uT.w * 0.7);
    vec2 p = leader(t) + off * spread + 0.07 * vec2(sin(t * 1.7 + d * 6.28), cos(t * 1.3 + e * 6.28));
    float ang = a * 6.2832 + fl * (0.18 + 0.10 * b);              // breakdown: a slow wreath
    vec2 ring = vec2(cos(ang), sin(ang)) * vec2(0.52, 0.30) * (0.85 + 0.25 * c);
    p = mix(p, ring, uM.w * 0.8);
    p *= mix(0.72, 1.0, depth);
    return vec2(0.80 * tanh(p.x / 0.80), 0.47 * tanh(p.y / 0.47));   // always on the wall
}
vec4 butterflies(vec2 frag) {
    vec2 res = uR.xy;
    vec2 p = (frag - 0.5 * res) / res.y;
    float kick = uM.x, lvl = uM.y;
    vec3 bg = vec3(0.010, 0.008, 0.022) + 0.03 * vec3(0.4, 0.2, 0.7) * (1.0 - length(p));
    vec3 col = bg;
    vec3 glow = vec3(0.0);
    int n = int(uR.z);
    for (int k = 0; k < 96; k++) {
        if (k >= n) break;
        float i = float(k);
        float depth = (i + 1.0) / uR.z;                             // later = nearer = bigger, drawn on top
        float fl = uT.y;
        vec2 pos = flyPos(i, fl, depth);
        vec2 prev = flyPos(i, fl - 0.06, depth);
        vec2 dir = pos - prev;
        float heading = atan(dir.y, dir.x) - 1.5708;
        float s = mix(0.022, 0.070, depth * depth) * (1.0 + 0.15 * h11(i + 71.0)) * (1.0 + 0.25 * uM.z);
        vec2 q = rot2(p - pos, -heading) / s;
        if (dot(q, q) > 9.0) {                                      // far away: only a faint halo
            continue;
        }
        float flap = 0.5 + 0.5 * cos(6.2832 * (uT.z + 0.08 * h11(i + 83.0)));
        float open = clamp(mix(0.16, 1.0, flap) + kick * 0.25, 0.12, 1.0);
        vec2 w = vec2(abs(q.x) / open, q.y);
        vec2 v = w - vec2(0.03, 0.06);                               // wing root, beside the body
        float r = length(v), th = atan(v.y, v.x);
        float fore = 1.00 * exp(-p4((th - 0.50) / 0.78));      // big forewing, swept up and out
        float hind = 0.70 * exp(-p4((th + 0.78) / 0.62));      // rounder hindwing
        float R = max(max(fore, hind), 0.001);
        float wing = r - R;
        float body = min(sdEll(q - vec2(0.0, -0.05), vec2(0.055, 0.42)), length(q - vec2(0.0, 0.40)) - 0.07);
        float aa = 1.6 / (res.y * s);
        float pn = max(uR.w, 1.0);
        float slot = mod(i, pn);
        vec3 ca = PAL((slot + 0.5) / pn, i / uR.z);
        vec3 cb = PAL((mod(slot + 1.0, pn) + 0.5) / pn, fract(i / uR.z + 0.3));
        float u = r / R;                                             // 0 at the root, 1 at the edge
        vec3 wc = mix(ca, mix(cb, vec3(1.0), 0.2), smoothstep(0.25, 0.95, u));
        float vk = 6.0;
        float vein = smoothstep(0.035, 0.0, abs(fract(th * vk / 3.1416) - 0.5) * 3.1416 / vk * r) * smoothstep(0.15, 0.3, u);
        vein = max(vein, smoothstep(0.03, 0.0, abs(u - 0.62) * R) * 0.7);
        float rim = smoothstep(0.78, 0.88, u);                       // black edge like a monarch's
        float dk = 9.0;
        vec2 dd = vec2((fract(th * dk / 3.1416) - 0.5) * 3.1416 / dk * r, (u - 0.93) * R);
        float dots = smoothstep(0.045, 0.025, length(dd)) * step(0.7, u);
        wc = mix(wc, wc * 0.05, max(rim, vein * 0.8));
        wc = mix(wc, vec3(0.95), dots * 0.85);
        wc *= mix(0.45, 1.0, open) * mix(0.45, 1.0, depth) * (0.8 + 0.35 * lvl);
        float a = smoothstep(aa, -aa, wing);
        col = mix(col, wc, a);
        float ba = smoothstep(aa, -aa, body);
        col = mix(col, vec3(0.02), ba);
        glow += ca * exp(-max(wing, 0.0) * 4.0) * 0.10 * depth * (0.6 + 0.6 * lvl + 0.5 * kick) * (1.0 - a);
    }
    col += glow;
    return vec4(col, 1.0);
}
'''

SHADER = r'''
uniform vec4 uT;
uniform vec4 uM;
uniform vec4 uR;
out vec4 fragColor;
vec3 roomCol(float u) { return texture(sTD2DInputs[0], vec2(u, 0.5)).rgb; }
''' + CORE + r'''
void main() { fragColor = TDOutputSwizzle(butterflies(gl_FragCoord.xy)); }
'''

# the clocks: smooth the hub's numbers so nothing jumps, lock the wing beats to the hub's beat clock
STEP = r'''
import math

def onFrameEnd(frame):
    c = parent()
    f = op('@@FEED@@')
    now = absTime.seconds
    st = me.fetch('st', None, search=False)
    if st is None:
        st = dict(t=now, beats=None, bt=-100.0, flap=0.0, off=0.0, fpb=1.0, sec='quiet')
    dt = min(0.1, max(0.0, now - st['t']))
    st['t'] = now
    beats = float(f.par.Beats.eval()) if f is not None else 0.0
    if st['beats'] is None:
        st['beats'] = beats                                   # first look: not proof the clock is moving
    elif beats != st['beats']:
        st['beats'], st['bt'] = beats, now
    live = f is not None and now - st['bt'] < 3.0             # the hub's clock is moving = a show is on
    sec = str(f.par.Section.eval()) if live else 'quiet'
    kick = float(f.par.Akick.eval()) if live else 0.0
    lvl = float(f.par.Alevel.eval()) if live else 0.3
    drop = max(float(f.par.Adrop.eval()) if live else 0.0, 1.0 if sec == 'drop' else 0.0)
    tempo = float(f.par.Tempo.eval()) if live else 120.0
    guard = max(0.5, float(f.par.Guard.eval())) if f is not None else 2.0
    if sec == 'drop' and st['sec'] != 'drop':
        c.par.Burst = 1.0                                     # the drop: the swarm bursts outward
    st['sec'] = sec
    c.par.Burst = float(c.par.Burst.eval()) * math.exp(-1.2 * dt)
    k = 1.0 - math.exp(-1.5 * dt)
    c.par.Scatter = float(c.par.Scatter.eval()) + (drop - float(c.par.Scatter.eval())) * k
    c.par.Calm = float(c.par.Calm.eval()) + ((1.0 if sec == 'breakdown' else 0.0) - float(c.par.Calm.eval())) * k * 0.6
    c.par.Kick = kick
    c.par.Level = float(c.par.Level.eval()) + (lvl - float(c.par.Level.eval())) * min(1.0, 8.0 * dt)
    target = {'quiet': 0.35, 'groove': 0.55, 'drop': 0.95, 'breakdown': 0.22}.get(sec, 0.45) + 0.3 * lvl
    st.setdefault('spd', 0.4)
    st['spd'] += (target - st['spd']) * k
    c.par.Fly = float(c.par.Fly.eval()) + st['spd'] * dt
    if live:
        fpb = 1.0 if tempo / 60.0 <= 0.9 * guard else 0.5      # one flap a beat, or every other beat when fast
        if sec == 'breakdown':
            fpb *= 0.5
        if fpb != st['fpb']:
            st['off'] = st['flap'] - beats * fpb              # change gear without a jump
            st['fpb'] = fpb
        st['off'] += (round(st['off']) - st['off']) * min(1.0, 2.0 * dt)   # drift back onto the beat
        st['flap'] = beats * fpb + st['off']
    else:
        st['flap'] += dt * 0.8
        st['off'] = st['flap'] - beats * st['fpb']
    c.par.Flap = st['flap']
    me.store('st', st)
    return
'''


def _set(o, name, v):
    try:
        o.par[name].val = v
        return True
    except Exception:
        return False


def _res(o, w, h):
    _set(o, 'outputresolution', 'custom')
    _set(o, 'resolutionw', w)
    _set(o, 'resolutionh', h)


def _pars(c, keep):
    pg = c.appendCustomPage('Butterflies')
    p = pg.appendInt('Count', label='How many')[0]
    p.default = p.val = 48
    p.normMin, p.normMax, p.clampMin, p.clampMax, p.min, p.max = 8, 96, True, True, 1, 96
    for n, label, d, lo, hi in (('Trails', 'Trails (0 = off)', 0.80, 0.0, 0.95), ('Brightness', 'Brightness', 1.0, 0.0, 1.5)):
        q = pg.appendFloat(n, label=label)[0]
        q.default, q.val, q.normMin, q.normMax = d, d, lo, hi
    sp = c.appendCustomPage('State')                          # written every frame by "step" (read only)
    for n in ('Fly', 'Flap', 'Burst', 'Scatter', 'Calm', 'Kick', 'Level'):
        q = sp.appendFloat(n)[0]
        q.default = q.val = 0.0
    for n, v in keep.items():
        _set(c, n, v)


def build():
    old = P.op('butterflies')
    x0, y0, keep = 0, -1600, {}
    if old is not None:
        x0, y0 = old.nodeX, old.nodeY
        keep = {p.name: p.eval() for p in old.customPars if p.page.name == 'Butterflies'}
        old.destroy()
    c = P.create(baseCOMP, 'butterflies')
    c.nodeX, c.nodeY = x0, y0
    c.color = (0.85, 0.35, 0.7)
    _pars(c, keep)

    # the room's palette: hue_feed/lamps -> a strip, one pixel per lamp
    dc = c.create(dattoCHOP, 'room_chop')
    dc.nodeX, dc.nodeY = -600, 0
    dc.par.dat = FEED + '/lamps'
    _set(dc, 'output', 'chanpercol')
    _set(dc, 'firstrow', 'names')
    _set(dc, 'firstcolumn', 'values')
    sc = c.create(selectCHOP, 'room_rgb')
    sc.nodeX, sc.nodeY = -450, 0
    sc.inputConnectors[0].connect(dc)
    sc.par.channames = 'r g b'
    pal = c.create(choptoTOP, 'room_pal')
    pal.nodeX, pal.nodeY = -300, 0
    pal.par.chop = sc.name
    _set(pal, 'dataformat', 'rgb')
    _set(pal, 'format', 'rgba32float')

    sh = c.create(textDAT, 'swarm_code')
    sh.nodeX, sh.nodeY = -150, -150
    sh.text = SHADER
    g = c.create(glslTOP, 'swarm')
    g.nodeX, g.nodeY = -150, 0
    g.par.pixeldat = sh.name
    for pn in ('format', 'outputpixelformat', 'pixelformat'):
        if _set(g, pn, 'rgba16float'):
            break
    _res(g, 1280, 800)
    lamps = "max(0, op('%s/lamps').numRows - 1) if op('%s/lamps') else 0" % (FEED, FEED)
    dark = c.create(constantTOP, 'no_room')                   # before the hub has ever synced: no lamps yet
    dark.nodeX, dark.nodeY = -300, -150
    _res(dark, 1, 1)
    for ch in ('colorr', 'colorg', 'colorb'):
        _set(dark, ch, 0.0)
    sw = c.create(switchTOP, 'room_or_dark')
    sw.nodeX, sw.nodeY = -225, 75
    sw.inputConnectors[0].connect(dark)
    sw.inputConnectors[1].connect(pal)
    sw.par.index.expr = '1 if (%s) > 0 else 0' % lamps
    g.inputConnectors[0].connect(sw)
    rows = [('uT', ('absTime.seconds', 'parent().par.Fly', 'parent().par.Flap', 'parent().par.Burst')),
            ('uM', ('parent().par.Kick', 'parent().par.Level', 'parent().par.Scatter', 'parent().par.Calm')),
            ('uR', ('1280', '800', 'parent().par.Count', lamps))]
    g.seq.vec.numBlocks = len(rows)
    for k, (uname, exprs) in enumerate(rows):
        g.par['vec%dname' % k].val = uname
        for letter, e in zip('xyzw', exprs):
            g.par['vec%dvalue%s' % (k, letter)].expr = e

    # soft trails: the last frame, a little darker, under the new one
    fb = c.create(feedbackTOP, 'trail_fb')
    fb.nodeX, fb.nodeY = 0, -150
    fb.inputConnectors[0].connect(g)
    lv = c.create(levelTOP, 'trail_fade')
    lv.nodeX, lv.nodeY = 150, -150
    lv.inputConnectors[0].connect(fb)
    lv.par.brightness1.expr = 'parent().par.Trails'
    cp = c.create(compositeTOP, 'trail_mix')
    cp.nodeX, cp.nodeY = 150, 0
    cp.inputConnectors[0].connect(g)
    cp.inputConnectors[1].connect(lv)
    _set(cp, 'operand', 'maximum')
    fb.par.top = cp.name
    br = c.create(levelTOP, 'bright')
    br.nodeX, br.nodeY = 300, 0
    br.inputConnectors[0].connect(cp)
    br.par.brightness1.expr = 'parent().par.Brightness'
    o = c.create(outTOP, 'out1')
    o.nodeX, o.nodeY = 450, 0
    o.inputConnectors[0].connect(br)

    e = c.create(executeDAT, 'step')
    e.nodeX, e.nodeY = -450, -200
    e.text = STEP.replace('@@FEED@@', FEED)
    _set(e, 'frameend', True)
    _set(e, 'active', True)
    print('OK butterflies built: /project1/butterflies/out1 (feed: %s)' % ('found' if op(FEED) else 'MISSING -- run build_hue_hub_td.py'))
    return c


def view():
    o = op('/project1/butterflies/out1')
    if o is None:
        print('build() first')
        return
    o.openViewer()
    print('OK viewer open')
