"""Preview ONE MKII show look exactly as the show draws it (hub_dmx.mk2_out / mk2_pixels), on a steady 120 bpm clock,
NOT audio-reactive. The hub + Tap Dial DMX pause while it runs (bridge/dmx_pause.flag); other fixtures held dark.
python3 mk2_preview.py <groove|build|drop|breakdown|vice> [seconds]"""
import json, os, socket, struct, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); RIG = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, RIG)
import hub_dmx as hd
NODE_IP, PORT = '100.127.200.67', 6454
look = sys.argv[1]; secs = float(sys.argv[2]) if len(sys.argv) > 2 else 45.0
cfg = json.loads(urllib.request.urlopen('http://%s:7060/config' % NODE_IP, timeout=5).read())
st = json.loads(urllib.request.urlopen('http://%s:7060/status' % NODE_IP, timeout=5).read())
mk = [h for h in cfg['heads'] if h.get('type') == 'mk2_114'][0]
base = bytearray(512)
for h, s_ in zip(cfg['heads'], st['heads']):
    if h is mk:
        continue
    a = int(h['addr']) - 1
    base[a:a + 4] = bytes([s_['pan'] >> 8, s_['pan'] & 255, s_['tilt'] >> 8, s_['tilt'] & 255])
cls = [v for v in vars(hd).values() if isinstance(v, type) and hasattr(v, 'mk2_out')][0]
o = cls.__new__(cls); o._mk2 = None
PINK, CYAN = (1.0, 0.0, 0.6), (0.0, 1.0, 1.0)
part = {'vice': 'groove'}.get(look, look)
s = {'max_pair': 0} if look == 'vice' else {}
pan16 = int(198.6 / 540 * 65535)               # toward the UV tapestry
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
flag = os.path.join(RIG, 'bridge', 'dmx_pause.flag')
t0 = time.time(); last = t0; seq = 1
while time.time() - t0 < secs:
    if int(time.time() - t0) % 60 == 0:
        open(flag, 'a').close(); os.utime(flag)
    now = time.time(); dt = now - last; last = now
    beats = (now - t0) * 2.0                     # 120 bpm
    d = bytearray(base)
    o.mk2_out(d, int(mk['addr']) - 1, mk, pan16, 70.0, 1.0, *PINK, 0.0, s, now, dt, part, {0: CYAN}, False, beats)
    sock.sendto(b'Art-Net\x00' + struct.pack('<H', 0x5000) + struct.pack('>H', 14) + bytes([seq, 0, 0, 0]) +
                struct.pack('>H', 512) + bytes(d), (NODE_IP, PORT))
    seq = seq % 255 + 1
    time.sleep(1 / 30.0)
print('done', look)
