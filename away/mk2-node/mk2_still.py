"""Hold ONE still MKII look (no beat, no music) so Michael can judge it. Hub + Tap Dial DMX paused meanwhile.
python3 mk2_still.py <look> [seconds]"""
import json, os, socket, struct, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); RIG = os.path.dirname(os.path.dirname(HERE))
NODE_IP, PORT = '100.127.200.67', 6454
PINK, CYAN, PURPLE, OFF = (1.0, 0.0, 0.6), (0.0, 1.0, 1.0), (0.55, 0.0, 1.0), (0, 0, 0)
import colorsys, math
def hsv(h):
    return colorsys.hsv_to_rgb(h % 1.0, 1.0, 1.0)
FACE = {1: PINK, **{n: CYAN for n in range(2, 8)}}
LOOKS = {   # t -> (face {lens: colour} (lens 1 = centre), ring [18 colours], zoom (0 tight..255 wide), face master, ring master)
    'face': lambda t: (FACE, [OFF] * 18, 200, 255, 0),
    # the RGB ring: a full rainbow round its 18 LEDs, turning slowly (one turn every 12 s); face as before
    'ring': lambda t: (FACE, [hsv(k / 18.0 + t / 12.0) for k in range(18)], 200, 255, 255),
    # zoom: the beam slowly opens fully wide, then closes to its tightest pencil beam (20 s a cycle); ring rainbow on
    'zoom': lambda t: (FACE, [hsv(k / 18.0 + t / 12.0) for k in range(18)], int(127.5 + 127.5 * math.cos(t / 20.0 * 2 * math.pi)), 255, 255),
    # face rotation (needs a wide beam): outer lenses alternate pink / cyan, centre purple, the whole face turning
    # slowly counter-clockwise; rainbow ring
    'rotate': lambda t: ({1: PURPLE, **{n: (PINK if n % 2 else CYAN) for n in range(2, 8)}},
                         [hsv(k / 18.0 + t / 12.0) for k in range(18)], 230, 255, 255, 203),
    # pixel chase: one bright pink lens walking slowly round the outer six over dim cyan (one step a second);
    # the ring chases the opposite way in pink + cyan segments
    'chase': lambda t: ({1: PURPLE, **{n: (PINK if (n - 2) == int(t) % 6 else tuple(x * 0.25 for x in CYAN)) for n in range(2, 8)}},
                        [PINK if int(k / 3.0 - t * 2) % 2 == 0 else CYAN for k in range(18)], 160, 255, 255),
}
look = sys.argv[1]; secs = float(sys.argv[2]) if len(sys.argv) > 2 else 150.0
cfg = json.loads(urllib.request.urlopen('http://%s:7060/config' % NODE_IP, timeout=5).read())
st = json.loads(urllib.request.urlopen('http://%s:7060/status' % NODE_IP, timeout=5).read())
base = bytearray(512); A = None
for h, s_ in zip(cfg['heads'], st['heads']):
    a = int(h['addr']) - 1
    if h.get('type') == 'mk2_114':
        A = a; continue
    base[a:a + 4] = bytes([s_['pan'] >> 8, s_['pan'] & 255, s_['tilt'] >> 8, s_['tilt'] & 255])
def build(tt):
  L = LOOKS[look](tt)
  face, ring, zoom, fm, rm = L[:5]
  rot = L[5] if len(L) > 5 else 0
  d = bytearray(base)
  p, t = int(198.6 / 540 * 65535), int(32768 + 70 * 65535 / 270)
  d[A:A + 4] = bytes([p >> 8, p & 255, t >> 8, t & 255])
  d[A + 5], d[A + 6], d[A + 7], d[A + 8], d[A + 51] = zoom, rot, fm, 255, rm
  for n, c in face.items():
      b = A + 23 + 4 * (n - 1); d[b:b + 3] = bytes(int(x * 255) for x in c)
  for k, c in enumerate(ring):
      b = A + 60 + 3 * k; d[b:b + 3] = bytes(int(x * 255) for x in c)
  return b'Art-Net\x00' + struct.pack('<H', 0x5000) + struct.pack('>H', 14) + bytes([1, 0, 0, 0]) + struct.pack('>H', 512) + bytes(d)
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); flag = os.path.join(RIG, 'bridge', 'dmx_pause.flag')
t0 = time.time()
while time.time() - t0 < secs:
    open(flag, 'a').close(); os.utime(flag)
    sock.sendto(build(time.time() - t0), (NODE_IP, PORT)); time.sleep(1 / 30.0)
print('done', look)
