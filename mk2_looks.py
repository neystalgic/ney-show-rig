"""MKII still looks for one-at-a-time review (Dec 13). While bridge/mk2_look.json exists ({"look": name}), the hub
draws THAT look on the MKII -- held, no timer, no music -- and keeps every other fixture dark (in place).
Delete the file (or set "look": null) to go back to the show."""
import colorsys, math
PINK, CYAN, PURPLE, OFF = (1.0, 0.0, 0.6), (0.0, 1.0, 1.0), (0.55, 0.0, 1.0), (0, 0, 0)
AIM = (198.6, 70.0)          # toward the UV tapestry (az, lean)


def hsv(h):
    return colorsys.hsv_to_rgb(h % 1.0, 1.0, 1.0)


def _sc(c, k):
    return tuple(x * k for x in c)


def _ripple(t):
    ph = t % 1.5
    kc = 0.3 + 0.7 * math.exp(-ph / 0.25)
    ko = 0.3 + 0.7 * math.exp(-(ph - 0.3) / 0.35) if ph >= 0.3 else 0.3
    return ({1: _sc(PINK, kc), **{n: _sc(CYAN, ko) for n in range(2, 8)}}, RAINBOW(t), 180, 255, 255, 0)


FACE = {1: PINK, **{n: CYAN for n in range(2, 8)}}
RAINBOW = lambda t: [hsv(k / 18.0 + t / 12.0) for k in range(18)]
# t -> (face {lens: rgb} (lens 1 = centre), ring [18 rgb], zoom 0 tight..255 wide, face level 0-255, ring level, rotation)
LOOKS = {
    'face':   lambda t: (FACE, [OFF] * 18, 200, 255, 0, 0),
    'ring':   lambda t: (FACE, RAINBOW(t), 200, 255, 255, 0),
    'zoom':   lambda t: (FACE, RAINBOW(t), int(127.5 + 127.5 * math.cos(t / 20.0 * 2 * math.pi)), 255, 255, 0),
    'rotate': lambda t: ({1: PURPLE, **{n: (PINK if n % 2 else CYAN) for n in range(2, 8)}}, RAINBOW(t), 230, 255, 255, 203),
    'chase':  lambda t: ({1: PURPLE, **{n: (PINK if (n - 2) == int(t) % 6 else tuple(x * 0.25 for x in CYAN)) for n in range(2, 8)}},
                         [PINK if int(k / 3.0 - t * 2) % 2 == 0 else CYAN for k in range(18)], 160, 255, 255, 0),
    # ripple: a pink burst at the centre that spreads to the outer six as cyan, every 1.5 s (no music, no beat)
    'ripple': lambda t: _ripple(t),
    # split face: half the outer lenses pink, half cyan (centre purple), swapping sides every 3 s
    'split':  lambda t: ({1: PURPLE, **{n: (PINK if (n <= 4) ^ (int(t / 3) % 2 == 1) else CYAN) for n in range(2, 8)}},
                         [PINK if (k < 9) ^ (int(t / 3) % 2 == 1) else CYAN for k in range(18)], 180, 255, 255, 0),
    # full rainbow face: all 7 lenses different colours, slowly cycling; ring rainbow the other way
    'rainbowface': lambda t: ({n: hsv((n - 1) / 7.0 + t / 10.0) for n in range(1, 8)},
                              [hsv(k / 18.0 - t / 12.0) for k in range(18)], 200, 255, 255, 0),
    # tight beam on the UFO mirror ball (use with aim [232.2, 86.2]): purple, tightest zoom
    'ufo':    lambda t: ({n: PURPLE for n in range(1, 8)}, RAINBOW(t), 0, 255, 200, 0),
}


def draw(data, a, hd, name, t, aim=None):
    """Write look `name` at time t into the MKII's 114 channels starting at a (0-based)."""
    face, ring, zoom, fm, rm, rot = LOOKS[name](t)
    for k in range(114):
        data[a + k] = 0
    az, lean = (float(aim[0]), float(aim[1])) if aim else AIM
    pan = int(az / 540.0 * 65535)
    tilt = int(max(0, min(65535, float(hd.get('tilt_up', 32768)) + int(hd.get('tilt_dir', 1)) * lean / 270.0 * 65535)))
    data[a], data[a + 1], data[a + 2], data[a + 3] = pan >> 8, pan & 255, tilt >> 8, tilt & 255
    data[a + 5], data[a + 6], data[a + 7], data[a + 8], data[a + 51] = zoom, rot, fm, 255 if fm else 0, rm
    for n, c in face.items():
        b = a + 23 + 4 * (n - 1)
        data[b], data[b + 1], data[b + 2] = (int(max(0.0, min(1.0, x)) * 255) for x in c)
    for k, c in enumerate(ring):
        b = a + 60 + 3 * k
        data[b], data[b + 1], data[b + 2] = (int(max(0.0, min(1.0, x)) * 255) for x in c)
