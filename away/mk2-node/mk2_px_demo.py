"""MKII 114CH pixel showcase (Dec 12). Drives ONLY the MKII; the other fixtures held where they are, dark.
python3 mk2_px_demo.py <part> ...   parts: lenses ring ripple chase kaleido rainbow off"""
import colorsys, json, math, socket, struct, sys, time, urllib.request
NODE_IP, PORT, A = '100.127.200.67', 6454, 140
UP, LU = 32768, 65535 / 270.0
st = json.loads(urllib.request.urlopen('http://%s:7060/status' % NODE_IP, timeout=5).read())
cfg = json.loads(urllib.request.urlopen('http://%s:7060/config' % NODE_IP, timeout=5).read())
base = bytearray(512)
for h, s in zip(cfg['heads'], st['heads']):
    if h.get('type', '').startswith('mk2'):
        continue
    a = int(h['addr']) - 1
    base[a:a + 4] = bytes([s['pan'] >> 8, s['pan'] & 255, s['tilt'] >> 8, s['tilt'] & 255])
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
TAPESTRY = (198.6, 85.0)
PINK, CYAN = (1.0, 0.0, 0.6), (0.0, 1.0, 1.0)


def hsv(h):
    return colorsys.hsv_to_rgb(h % 1.0, 1.0, 1.0)


def send(face, ring, zoom=200, rot=0, master=255, ringm=200, aim=TAPESTRY):
    d = bytearray(base)
    p = int(aim[0] / 540 * 65535); t = int(UP + aim[1] * LU)
    f = d[A:A + 114] = bytearray(114)
    d[A:A + 4] = bytes([p >> 8, p & 255, t >> 8, t & 255])
    d[A + 5], d[A + 6], d[A + 7], d[A + 8] = zoom, rot, master, 255
    for n, c in face.items():
        b = A + 23 + 4 * (n - 1)
        d[b:b + 3] = bytes(int(max(0, min(1, x)) * 255) for x in c)
    d[A + 51] = ringm
    for k, c in enumerate(ring):
        b = A + 60 + 3 * k
        d[b:b + 3] = bytes(int(max(0, min(1, x)) * 255) for x in c)
    pkt = b'Art-Net\x00' + struct.pack('<H', 0x5000) + struct.pack('>H', 14) + bytes([1, 0, 0, 0]) + struct.pack('>H', 512) + bytes(d)
    sock.sendto(pkt, (NODE_IP, PORT))


def run(sec, fn):
    t0 = time.time()
    while time.time() - t0 < sec:
        send(*fn(time.time() - t0)); time.sleep(1 / 30.0)


RB = [hsv(k / 7.0) for k in range(7)]
NAMES = ['red', 'orange', 'yellow', 'green', 'cyan', 'blue', 'purple']
OFF = [(0, 0, 0)] * 18
PARTS = {
    # one lens at a time, 3 s each, in rainbow order: LED1 red, LED2 orange, ... LED7 purple
    'lenses': (21, lambda t: ({int(t // 3) + 1: RB[int(t // 3)]}, OFF, 230, 0, 200, 0)),
    # ring: LED1 lit red then walking round, so the direction + start point show
    'ring':   (12, lambda t: ({}, [(1, 0, 0) if k == int(t * 3) % 18 else (0.05, 0.05, 0.05) for k in range(18)], 230, 0, 0, 220)),
    'ripple': (16, lambda t: ({1: tuple(x * (0.4 + 0.6 * math.exp(-(t * 2 % 1) / 0.18)) for x in PINK)},) and (
        dict({1: tuple(x * (0.4 + 0.6 * math.exp(-(t * 2 % 1) / 0.18)) for x in PINK)},
             **{n: tuple(x * (0.4 + 0.6 * math.exp(-max(0, (t * 2 % 1) - 0.22) / 0.2) if (t * 2 % 1) >= 0.22 else 0.4) for x in CYAN) for n in range(2, 8)}),
        [hsv(k / 18 + t / 8) for k in range(18)], 200, 0, 255, 200)),
    'chase':  (14, lambda t: (dict({1: PINK}, **{n: tuple(x * max(0.15, 1 - min((n - 2 - t * 3) % 6, (t * 3 - n + 2) % 6)) for x in CYAN) for n in range(2, 8)}),
                              [CYAN if (k + int(t * 6)) % 6 < 3 else PINK for k in range(18)], 120, 0, 255, 220)),
    'kaleido': (24, lambda t: (dict({1: tuple(a * (0.5 + 0.5 * math.sin(t)) + b * (0.5 - 0.5 * math.sin(t)) for a, b in zip(PINK, CYAN))},
                                    **{n: (PINK if (n + int(t * 2)) % 2 == 0 else CYAN) for n in range(2, 8)}),
                               [hsv(k / 18 + t / 16) for k in range(18)], 230, 205, 255, 200)),
    'rainbow': (14, lambda t: ({n: hsv(n / 7 + t / 4) for n in range(1, 8)}, [hsv(k / 18 + t / 2) for k in range(18)], 200, 0, 255, 230)),
    # slower + dimmer, tilted only 35 deg so the face is easy to look at from the room: 6 s per lens, rainbow order
    'lenses2': (42, lambda t: ({int(t // 6) + 1: RB[int(t // 6)]}, OFF, 230, 0, 60, 0, (198.6, 35.0))),
    # ALL 7 lenses at once, each its own rainbow colour, held still for 10 minutes (dim, tilted 35 deg)
    'hold': (600, lambda t: ({n: RB[n - 1] for n in range(1, 8)}, OFF, 230, 0, 70, 0, (198.6, 35.0))),
    'off':    (2, lambda t: ({}, OFF, 200, 0, 0, 0)),
}
for nm in sys.argv[1:]:
    print('part', nm, flush=True); run(*PARTS[nm])
print('done')
