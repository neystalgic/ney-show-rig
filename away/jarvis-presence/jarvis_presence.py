# =============================================================================
# JARVIS GETS A BODY (Nov 29, Michael's pick from the "sci-fi wonderland" list): one lamp becomes Jarvis's presence.
#   "Hey Jarvis"  -> the lamp wakes in a soft cyan glow and BREATHES while he listens
#   thinking      -> a quick, quiet shimmer while he works it out
#   speaking      -> it PULSES like a voice while he talks
#   done          -> it fades back to exactly how it was (colour, brightness, on/off)
# The lamp: jarvis/jarvis.json "presence_lamp" (default "Behind Desk" -- out of the camera frame, dark in the wave).
# "presence": false in jarvis.json turns it off. Only while no light show is running (a show owns every lamp;
# the hub streams them) -- then Jarvis just talks, as before. Never more than ~4 lamp commands a second.
# listen.py tells rig_control the state: GET/POST /presence?state=listening|thinking|speaking|idle (token).
# Safety: a stuck state ends by itself after 60 s (the lamp goes back).
# =============================================================================
import json, math, os, random, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
STATES = ('listening', 'thinking', 'speaking', 'idle')
CYAN_XY = (0.2155, 0.2759)        # soft cyan-white -- Jarvis's colour (jarvis.json "presence_xy" overrides)
TIMEOUT_S = 60.0

STATE = dict(state='idle', since=0.0, lamp=None, saved=None, err='', steps=0, last='')
_lock = threading.Lock()
_wake = threading.Event()


def settings(rig_dir):
    s = {'presence': True, 'presence_lamp': 'Behind Desk', 'presence_xy': list(CYAN_XY)}
    try:
        with open(os.path.join(rig_dir, 'jarvis', 'jarvis.json')) as f:
            s.update({k: v for k, v in json.load(f).items() if k.startswith('presence')})
    except (OSError, ValueError):
        pass
    return s


def set_state(state):
    """Called by rig_control's /presence. Returns what it did (text)."""
    state = str(state or '').strip().lower()
    if state not in STATES:
        return 'unknown state %r (listening / thinking / speaking / idle)' % state
    with _lock:
        STATE.update(state=state, since=time.time())
    _wake.set()
    return 'presence ' + state


def frames(state, t, rng):
    """-> (brightness %, transition ms, wait s) for the next lamp command in this state (pure: testable)."""
    if state == 'listening':                     # a slow breath, 1.2 s in, 1.2 s out
        up = int(t / 1.2) % 2 == 0
        return (60.0 if up else 22.0), 1200, 1.2
    if state == 'thinking':                      # a quick, quiet shimmer
        up = int(t / 0.45) % 2 == 0
        return (52.0 if up else 34.0), 400, 0.45
    if state == 'speaking':                      # syllable-like pulses
        return rng.uniform(38.0, 100.0), 180, 0.25
    return None, 1500, 0.0


class Driver:
    """Runs the lamp. hue = object with get(lamp_id) -> light dict, put(lamp_id, body), find(name) -> id;
    show_on() -> True while a light show owns the lamps. Everything injectable for tests."""
    def __init__(self, hue, show_on, rig_dir, clock=time.time, sleep=time.sleep, rng=None):
        self.hue, self.show_on, self.rig_dir = hue, show_on, rig_dir
        self.clock, self.sleep, self.rng = clock, sleep, rng or random.Random()
        self.active = False

    def _restore(self):
        sv, lid = STATE.get('saved'), STATE.get('lamp')
        if not (sv and lid):
            return
        body = {'dynamics': {'duration': 1500}}
        if sv.get('on'):
            body['on'] = {'on': True}
            if sv.get('bri') is not None:
                body['dimming'] = {'brightness': sv['bri']}
            if sv.get('xy'):
                body['color'] = {'xy': {'x': sv['xy'][0], 'y': sv['xy'][1]}}
            elif sv.get('mirek'):
                body['color_temperature'] = {'mirek': sv['mirek']}
        else:
            body['on'] = {'on': False}
        try:
            self.hue.put(lid, body)
        except Exception as e:
            STATE['err'] = 'restore: %s' % e
        STATE.update(saved=None, last='restored')
        self.active = False

    def _begin(self, s):
        lid = self.hue.find(s['presence_lamp'])
        if not lid:
            STATE['err'] = 'no lamp called %r' % s['presence_lamp']
            return False
        l = self.hue.get(lid) or {}
        saved = dict(on=bool((l.get('on') or {}).get('on')), bri=(l.get('dimming') or {}).get('brightness'),
                     xy=None, mirek=None)
        xy = ((l.get('color') or {}).get('xy') or {})
        if 'x' in xy:
            saved['xy'] = (xy['x'], xy['y'])
        ct = (l.get('color_temperature') or {}).get('mirek')
        if ct and not saved['xy']:
            saved['mirek'] = ct
        STATE.update(lamp=lid, saved=saved)
        self.active = True
        return True

    def step(self):
        """One lamp command (or a restore). -> seconds to wait before the next step."""
        s = settings(self.rig_dir)
        with _lock:
            st, since = STATE['state'], STATE['since']
        now = self.clock()
        if st != 'idle' and now - since > TIMEOUT_S:
            with _lock:
                STATE.update(state='idle', since=now)
            st = 'idle'
        if st == 'idle' and not self.active:          # resting: no Hue or hub traffic at all
            return 0.5
        if not s.get('presence', True) or self.show_on():
            if self.active:
                self._restore() if not self.show_on() else STATE.update(saved=None, last='show took the lamp')
                self.active = False
            return 0.5
        if st == 'idle':
            if self.active:
                self._restore()
            return 0.5
        if not self.active and not self._begin(s):
            return 1.0
        bri, ms, wait = frames(st, now - since, self.rng)
        xy = s.get('presence_xy') or CYAN_XY
        body = {'on': {'on': True}, 'dimming': {'brightness': round(bri, 1)}, 'color': {'xy': {'x': xy[0], 'y': xy[1]}},
                'dynamics': {'duration': ms}}
        try:
            self.hue.put(STATE['lamp'], body)
            STATE['steps'] += 1
            STATE['last'] = '%s %.0f%%' % (st, bri)
        except Exception as e:
            STATE['err'] = 'lamp: %s' % e
            return 1.0
        return wait

    def run(self):
        while True:
            try:
                wait = self.step()
            except Exception as e:
                STATE['err'] = 'driver: %s' % e
                wait = 1.0
            _wake.wait(wait)
            _wake.clear()


def status():
    return {k: STATE[k] for k in ('state', 'lamp', 'err', 'steps', 'last')}


class HueV2:
    """The real lamp, through hue_stream's CLIP v2 calls (config path is absolute -- no chdir)."""
    def __init__(self, rig_dir):
        import sys
        if rig_dir not in sys.path:
            sys.path.insert(0, rig_dir)
        import hue_stream, head_power
        self.hs, self.hp, self.ids = hue_stream, head_power, {}

    def find(self, name):
        if name not in self.ids:
            for l in self.hs.v2(self.hs.load_config(), 'light').get('data', []):
                if (l.get('metadata') or {}).get('name') == name and 'dimming' in l and not self.hp.is_plug(l):
                    self.ids[name] = l['id']
        return self.ids.get(name)

    def get(self, lid):
        return self.hs.v2(self.hs.load_config(), 'light/%s' % lid)['data'][0]

    def put(self, lid, body):
        self.hs.v2(self.hs.load_config(), 'light/%s' % lid, 'PUT', body)


def cached(fn, secs=2.0):
    """show_on is an HTTP check -- ask at most every couple of seconds."""
    box = {'t': -1e9, 'v': False}
    def f():
        if time.time() - box['t'] > secs:
            try:
                box['v'] = bool(fn())
            except Exception:
                box['v'] = False
            box['t'] = time.time()
        return box['v']
    return f


def start(hue, show_on, rig_dir):
    d = Driver(hue, show_on, rig_dir)
    threading.Thread(target=d.run, name='jarvis-presence', daemon=True).start()
    return d
