"""MKII showcase (Dec 12): drives ONLY the MKII (addr 141, 32ch); the other six fixtures are held exactly where the
node says they are, dark. The node still applies every safety rule (65 deg cap, no strobe, no reset, no flashy fx).
python3 mk2_demo.py <part> ...   parts: check up zoom colour ring move patterns spin finale off"""
import colorsys, json, math, socket, struct, sys, time, urllib.request
NODE_IP, PORT = '100.127.200.67', 6454
A = 140
M = dict(pan=0, pan_fine=1, tilt=2, tilt_fine=3, speed=4, focus=5, rot=6, master=7, strobe=8, r=9, g=10, b=11, w=12,
         static=15, bg_r=18, bg_g=19, bg_b=20, bg_w=21, s_master=23, s_r=25, s_g=26, s_b=27)
UP, LEAN_U = 32768, 65535 / 270.0
st = json.loads(urllib.request.urlopen('http://%s:7060/status' % NODE_IP, timeout=5).read())
cfg = json.loads(urllib.request.urlopen('http://%s:7060/config' % NODE_IP, timeout=5).read())
base = bytearray(512)
for h, s in zip(cfg['heads'], st['heads']):
    if h.get('type') == 'mk2_32':
        continue
    a = int(h['addr']) - 1
    base[a], base[a + 1], base[a + 2], base[a + 3] = s['pan'] >> 8, s['pan'] & 255, s['tilt'] >> 8, s['tilt'] & 255
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
seq = [1]


def send(v):
    d = bytearray(base)
    for k, x in v.items():
        d[A + M[k]] = max(0, min(255, int(x)))
    pkt = b'Art-Net\x00' + struct.pack('<H', 0x5000) + struct.pack('>H', 14) + bytes([seq[0], 0, 0, 0]) + struct.pack('>H', 512) + bytes(d)
    sock.sendto(pkt, (NODE_IP, PORT))
    seq[0] = seq[0] % 255 + 1


def aim(az, lean):
    """az 0-540 pan degrees, lean degrees from straight up"""
    p = int(max(0, min(65535, az / 540.0 * 65535)))
    t = int(max(0, min(65535, UP + lean * LEAN_U)))
    return dict(pan=p >> 8, pan_fine=p & 255, tilt=t >> 8, tilt_fine=t & 255)


def hue(h, s=1.0):
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, s, 1.0)
    return dict(r=r * 255, g=g * 255, b=b * 255, w=0)


def run(seconds, fn):
    t0 = time.time()
    while True:
        t = time.time() - t0
        if t > seconds:
            return
        send(fn(t))
        time.sleep(1 / 30.0)


PINK, CYAN, PURPLE = 0.92, 0.5, 0.78
CENTRE = 232.2          # Dec 12: Michael's pick -- the UFO mirror ball (lean 86 on the ball)
UFO = (232.2, 86.2)
TAPESTRY = (198.6, 90.8)   # Dec 12: kaleidoscope canvas (node caps the lean at 85)
PARTS = {
    'check': (6, lambda t: dict(aim(CENTRE, 0), master=min(255, t * 80), focus=200, **hue(PURPLE))),
    'up':    (8, lambda t: dict(aim(CENTRE, 0), master=min(255, t * 60), focus=255, **hue(PURPLE))),
    'zoom':  (14, lambda t: dict(aim(CENTRE, 20), master=255, focus=127.5 + 127.5 * math.cos(t / 14 * 2 * math.pi), **hue(PURPLE))),
    'colour': (16, lambda t: dict(aim(CENTRE, 30), master=255, focus=60, **hue(PURPLE + t / 16.0))),
    'ring':  (12, lambda t: dict(aim(CENTRE, 25), master=220, focus=120, s_master=min(255, t * 60),
                                  s_r=0, s_g=255, s_b=255, **hue(PINK))),
    'move':  (24, lambda t: dict(aim(CENTRE + 120 * math.sin(t / 24 * 2 * math.pi * 2), 55 + 25 * math.sin(t / 24 * 2 * math.pi * 3)),
                                  master=255, focus=40, s_master=180, s_r=0, s_g=255, s_b=255, **hue(PINK))),
    'patterns': (21, lambda t: dict(aim(CENTRE, 35), master=255, focus=180, static=[10, 40, 70, 100, 140, 180, 220][min(6, int(t / 3))],
                                     bg_r=0, bg_g=200, bg_b=255, s_master=150, s_r=255, s_g=0, s_b=150, **hue(PINK))),
    'spin':  (14, lambda t: dict(aim(CENTRE, 30), master=255, focus=220, rot=205, static=70, bg_r=0, bg_g=200, bg_b=255,
                                  s_master=150, s_r=0, s_g=255, s_b=255, **hue(PINK))),
    'finale': (24, lambda t: dict(aim(CENTRE + 160 * math.sin(t / 24 * 2 * math.pi * 1.5), 65 + 18 * math.sin(t / 24 * 2 * math.pi * 4)),
                                   master=255, focus=20 + 40 * (0.5 + 0.5 * math.sin(t)), s_master=200,
                                   **dict(hue(PINK if int(t / 3) % 2 == 0 else CYAN),
                                          **{'s_' + k: v for k, v in hue(CYAN if int(t / 3) % 2 == 0 else PINK).items() if k != 'w'}))),
    'ufo':   (30, lambda t: dict(aim(UFO[0] + 1.5 * math.sin(t * 0.6), UFO[1]), master=255, focus=0,
                                  s_master=140, **dict(hue(PINK if int(t / 2) % 2 == 0 else CYAN),
                                  **{'s_' + k: v for k, v in hue(CYAN if int(t / 2) % 2 == 0 else PINK).items() if k != 'w'}))),
    'kaleido': (60, lambda t: dict(aim(*TAPESTRY), master=255, focus=230, rot=[200, 210, 220, 0][int(t / 15) % 4] if int(t / 15) % 4 < 3 else int(64 + 63 * math.sin(t * 0.4)),
                                     static=int(t * 4.25) % 256, s_master=120,
                                     **dict(hue(PINK + 0.1 * math.sin(t * 0.2)),
                                            **{'bg_' + k: v for k, v in hue(CYAN + 0.1 * math.sin(t * 0.17)).items()},
                                            **{'s_' + k: v for k, v in hue(PURPLE).items() if k != 'w'}))),
    'off':   (3, lambda t: dict(aim(CENTRE, 0), master=max(0, 255 - t * 120), focus=200, **hue(PURPLE))),
}
for name in sys.argv[1:]:
    sec, fn = PARTS[name]
    print('part', name, flush=True)
    run(sec, fn)
print('done')
