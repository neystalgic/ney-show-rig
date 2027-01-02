# =============================================================================
# HUE HUB -- the MOVING HEADS (4x Betopper LM70S) through the Zephyrus' Enttec
#
#   hub (this Mac)  --Art-Net, ~40 a second-->  dmx_node.py on the Zephyrus  -->  Enttec  -->  heads
#
# The heads follow the room: each head takes the colour and brightness of a Hue lamp
# AFTER the flicker protection, so they can never flash faster than the lamps can.
#   * never white: colour saturation is kept at 55% or more, the white LED only softens pastels
#   * calm movement: slow sweeps locked to the beat, at most 25 degrees a second
#   * lean: only as far from straight up as each head's calibration allows (the node enforces it too)
#   * Movie mode, blackout, rest: heads go dark and point straight up
#   * breakdown -> beams gather toward the ceiling centre; drop -> they open out
#
# Settings (desk > Setup, or POST /api op=setting):
#   dmx_host   the Zephyrus' name or IP (its Tailscale name works), '' = heads off
#   dmx_level  head brightness 0..1 (default 0.8)      dmx_move   movement amount 0..1 (default 1)
#   dmx_strobe when the heads strobe: 'phrase' (default: the moment a drop lands + every 4 bars in it),
#              'drop' (only the moment a drop lands), 'beat' (every beat while a drop plays -- still never
#              more than 3 a second), 'always' (every beat whenever music plays, not in quiet parts), 'off'
#   show_scenes_on  music show rotates through saved scenes (default on): every show_scene_every-th 4-bar phrase
#              (default 2) the heads a scene uses go to it for one phrase, the rest keep dancing; never in a drop.
#              show_scenes = the list (default SHOW_SCENES below). A scene you pick yourself (dmx_cue) wins.
#   strobe_cone how far from straight up a head may be to strobe, degrees (default 45 = between 45 and 135
#              degrees above the surface it sits on). Strobe hits: at most 3 a second, room-wide, in colour
#              (never white), made by the hub -- the heads' own strobe channel stays locked off.
# =============================================================================

import colorsys
import json
import math
import os
import socket
import struct
import threading
import time
import urllib.request

ARTNET_PORT = 6454
NODE_PORT = 7060
SEND_HZ = 40.0
SWEEP_DEG_S = 150.0
MUSIC_SWEEP_DEG_S = 240.0
TURN_DEG_S = 200.0               # phrase turns: every head travels the same angle at the same speed -> they land together        # music sweeps: as quick as the motors go              # movie sweeps only: a quick swing out and back on a loud moment
SNAP_DEG_S = 2000.0              # Nov 18 (Michael: "up to 90 degree turns and pivots with the 808, kick and clap"):
                                 # a SNAP move goes as fast as the head's motors can -- the director asks for it per hit
SCAN_LEAN = {4: (15.0, 78.0), 5: (20.0, 77.0)}   # Nov 30: the full tilt each spot may sweep through (Spot 1 interim cap 55;
# Spot 2:   # Nov 30: Spot 2 (totem) sweeps 60-80 deg from straight up: 60 clears the ceiling fan all
                               # round, 80 stays above seated heads (the chair is at 86); the node caps the studio/screen side
SCAN_AMP = {5: 175.0}            # Nov 30 (Michael: "plenty of range to work with"): Spot 2 sweeps nearly the whole circle
SCAN_CAPS = {4: [(101.0, 141.0, 73.0), (139.0, 205.0, 60.0)], 5: [(162.0, 212.0, 75.0), (224.0, 254.0, 72.0), (250.0, 310.0, 39.0)]}   # Dec 1: Spot 1 recalibrated   # ... easing up under its studio/screen zone (node cap 66 there)
V_AZ = {4: [250.0, 300.0, 335.0, 230.0], 5: [190.0, 150.0, 120.0, 200.0]}   # Nov 30: headings for the VERTICAL sweeps -- clear of
# each spot's capped zone (Spot 1 260+-30, Spot 2 172-242) so they get their full tilt; the two spots alternate sides
SCAN_CENTRE = {4: 215.0, 5: 191.2}


def _swing(x, dwell=0.2):
    """Nov 30: one sweep cycle (x in turns) -> -1..1: an eased glide across, a pause at each end, and back."""
    u = x % 1.0
    h = u * 2.0 if u < 0.5 else (u - 0.5) * 2.0
    m = min(1.0, max(0.0, (h - dwell / 2.0) / (1.0 - dwell)))
    e = m * m * (3.0 - 2.0 * m)
    return -1.0 + 2.0 * e if u < 0.5 else 1.0 - 2.0 * e   # Nov 19: the spots' scans swing round their UV-tapestry headings (az, deg)
MAX_DEG_S = 35.0                 # fastest a beam may swing (degrees a second): quiet motors, no whip pans
MASTER_MIN, MASTER_MAX = 8, 134  # LM70S master: dimming range (135-239 = the head's own strobe, used by 'flash')
# MULTICOLOUR FLASH (Nov 11, Michael's favourite from the full-power test): dmx_strobe = 'flash'
#   the heads use their OWN strobe (needs node v2 with strobe unlocked), every head the same colour,
#   stepping round the rainbow + white one step per beat. STROBE SPARINGLY (Michael): only while a drop is
#   on (+ a 2 s burst when it lands); the rest of the song the colours step on the beat without strobing.
#   Spots strobe their shutter at the same speed. Quiet parts / movie / dark: off.
FLASH_STEPS = [(1, 0, 0, 0), (1, 0.45, 0, 0), (1, 1, 0, 0), (0, 1, 0, 0), (0, 1, 1, 0), (0, 0, 1, 0), (0.6, 0, 1, 0), (0, 0, 0, 1)]
FLASH_SPEED = {'groove': 0.45, 'breakdown': 0.25, 'drop': 0.95}   # 0 = slowest strobe, 1 = fastest
CH = dict(pan=0, pan_fine=1, tilt=2, tilt_fine=3, speed=4, master=5, r=6, g=7, b=8, w=9)
DEFAULT_HEADS = [dict(addr=a, tilt_up=32768, tilt_dir=1, tilt_max_deg=35.0, pan_min=0, pan_max=65535, motor_speed=0)
                 for a in (1, 15, 29, 43)]


AVOID_LEAN = 4.0
# the saved scenes the music show rotates through (setting show_scenes overrides); pairs sweep A <-> B
SHOW_SCENES = ['Gallery', 'Fantasyland', 'Happiness Project flag', 'Coffee table', 'Orange balloon + cloud',
               'Studio', 'Blue balloon', 'Red balloon', 'Green balloon']
SCENE_PAIRS = {'Fantasyland': 'Fantasyland triangles'}


def in_avoid(hd, pan16, lean_deg, margin=0.0):
    """The node's rule: a beam leaning toward one of the head's avoid zones (pan degrees) more than the zone allows
    (AVOID_LEAN, or the zone's own 'lean' -- e.g. 25 = ceiling only, the beam stays above the screen)."""
    if abs(lean_deg) <= AVOID_LEAN:
        return False
    az = (pan16 * 540.0 / 65535.0 + (180.0 if lean_deg < 0 else 0.0)) % 360.0
    for z in hd.get('avoid') or []:
        if abs((az - float(z['az']) + 180.0) % 360.0 - 180.0) < float(z['width']) / 2.0 + margin:
            if abs(lean_deg) > max(AVOID_LEAN, float(z.get('lean', AVOID_LEAN) or AVOID_LEAN)):
                return True
    return False


def avoid_cap(hd, pan16, lean_deg, margin=0.0):
    """Largest lean the head's avoid zones allow in this direction (None = no zone here)."""
    az = (pan16 * 540.0 / 65535.0 + (180.0 if lean_deg < 0 else 0.0)) % 360.0
    cap = None
    for z in hd.get('avoid') or []:
        if abs((az - float(z['az']) + 180.0) % 360.0 - 180.0) < float(z['width']) / 2.0 + margin:
            zl = max(AVOID_LEAN, float(z.get('lean', AVOID_LEAN) or AVOID_LEAN))
            cap = zl if cap is None else min(cap, zl)
    return cap


def clamp(x, lo=0.0, hi=1.0):
    return lo if x < lo else hi if x > hi else x


def artdmx(seq, universe, data):
    return (b'Art-Net\x00' + struct.pack('<H', 0x5000) + struct.pack('>H', 14) +
            bytes([seq & 255, 0, universe & 255, (universe >> 8) & 127]) + struct.pack('>H', len(data)) + bytes(data))


class Heads:
    def __init__(self, hub):
        self.hub = hub
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.seq = 0
        self.t_send = 0.0
        self.node_cfg = None
        self.node_status = None
        self.status = 'off'
        self.ip = None                     # the node's address (looked up off the show thread)
        self.st = []                       # per head: dict(theta, pan, lvl, flash)
        self.mv_fast = self.mv_slow = 0.0     # movie loudness (fast / slow) for the sweeps
        self.mv_bri = 0.0                     # movie loudness for the heads' brightness (soft: never a flash)
        self.k_prev, self.k_last, self.k_target, self.k_tm = 0.0, -10.0, 0.0, 0.0   # kick lock
        self.turn_i, self.turn_t, self.turn_phrase = 0, -10.0, None                   # phrase turns
        self.turn_n, self.wall_t = 0, -10.0                                           # wall sweeps
        self.sweep_t, self.sweep_n, self.sweep_amp = -10.0, 0, 0.0
        self.sec_prev = ''
        self.phrase_prev = None
        self.last_flash = -10.0
        self.flashes = 0
        try:                                       # SHOW DIRECTOR (hub_modes.py, Nov 15): modes + zones + 8-bar switch;
            import hub_modes                       # it also runs the HEAD RELAY (hub_chase.py) as one of its modes
            self.chase = hub_modes.Director(hub)
        except Exception:
            try:
                import hub_chase
                self.chase = hub_chase.Chase(hub)
            except Exception:
                self.chase = None
        self.run = True
        threading.Thread(target=self._poll, name='hub-dmx', daemon=True).start()

    def settings(self):
        return self.hub.state['settings']

    def host(self):
        return str(self.settings().get('dmx_host', '') or '').strip()

    # the node's calibration (tilt 'up', lean limits, pan windows) -- fetched every few seconds
    def _poll(self):
        while self.run:
            hl = self.host()
            # dmx_host may list several addresses, best first: "192.168.1.79,zephyrus" = the wired LAN address,
            # then the Tailscale name as a fallback (e.g. if the router hands the Zephyrus a new address)
            for h in [x.strip() for x in hl.split(',') if x.strip()]:
                try:                                         # IPv4 on purpose: by name the Zephyrus also answers on
                    ip = socket.getaddrinfo(h, NODE_PORT, socket.AF_INET, socket.SOCK_STREAM)[0][4][0]
                except Exception as e:                       # IPv6, where Windows drops it and each call stalls ~3 s
                    self.status = 'cannot find %s on the network (%s)' % (h, e.__class__.__name__)
                    continue
                try:
                    with urllib.request.urlopen('http://%s:%d/config' % (ip, NODE_PORT), timeout=1.5) as r:
                        self.node_cfg = json.loads(r.read())
                    with urllib.request.urlopen('http://%s:%d/status' % (ip, NODE_PORT), timeout=1.5) as r:
                        self.node_status = json.loads(r.read())
                    self.ip = ip
                    self._push_pending(ip)
                    break
                except Exception as e:
                    self.node_status = None
                    self.status = 'cannot reach the DMX node on %s (%s)' % (h, e.__class__.__name__)
            time.sleep(3.0)

    def _push_pending(self, h):
        """Head settings waiting for the Zephyrus (setting 'heads_pending' = {"0": {...}}): sent as soon as the
        node answers, then cleared. Lets safety limits be set while the Zephyrus is asleep."""
        pend = dict(self.settings().get('heads_pending') or {})
        if not pend or not self.node_cfg:
            return
        done = []
        for k, vals in pend.items():
            i = int(k)
            if not 0 <= i < len(self.node_cfg.get('heads', [])) or not isinstance(vals, dict):
                done.append(k)
                continue
            rq = urllib.request.Request('http://%s:%d/head' % (self.ip or h, NODE_PORT),
                                        data=json.dumps(dict(vals, head=i)).encode(), headers={'Content-Type': 'text/plain'})
            with urllib.request.urlopen(rq, timeout=3) as r:
                self.node_cfg['heads'][i] = json.loads(r.read())
            if any(kk not in self.node_cfg['heads'][i] for kk in vals if kk not in ('avoid', 'walls')):
                continue                             # an older node ignored a setting: keep it until the node updates
            done.append(k)
        if done:
            with self.hub.lock:
                left = {k: v for k, v in (self.settings().get('heads_pending') or {}).items() if k not in done}
                self.settings()['heads_pending'] = left
                self.hub.save_soon()

    def heads(self):
        hs = (self.node_cfg or {}).get('heads') or DEFAULT_HEADS
        while len(self.st) < len(hs):
            self.st.append(dict(theta=0.0, pan=None, lvl=0.0, flash=0.0))
        return hs

    @staticmethod
    def match(rgb, s):
        """COLOUR MATCH: lamp colours are gamma-encoded, the heads' LEDs are linear -- linearise, then
        balance the head's red/green/blue LEDs (settings dmx_gamma, dmx_gain) so a head looks like the bulbs."""
        try:
            gm = clamp(float(s.get('dmx_gamma', 2.2)), 1.0, 3.0)
            gain = [clamp(float(x), 0.0, 1.5) for x in (s.get('dmx_gain') or [1.0, 1.0, 1.0])][:3]
            if len(gain) < 3:
                gain = [1.0, 1.0, 1.0]
        except (TypeError, ValueError):
            gm, gain = 2.2, [1.0, 1.0, 1.0]
        out = [clamp(c) ** gm * k for c, k in zip(rgb, gain)]
        mx = max(out) or 1.0
        return tuple(x / mx for x in out)                     # brightness stays on the master channel

    def frame(self, now, dt, beats, cols, pmode):
        """cols: the lamps' colours AFTER the flicker protection (0..1 RGB tuples)."""
        h = self.host()
        if not h or now - self.t_send < 1.0 / SEND_HZ:
            if not h:
                self.status = 'off (set dmx_host to the Zephyrus)'
            return
        dt = now - self.t_send if self.t_send else dt
        self.t_send = now
        s = self.settings()
        live = self.hub.live
        movie = pmode == 'sync' or bool(s.get('movie'))
        dark = (self.hub.blackout or not cols or not s.get('dmx_on', True) or (movie and not s.get('dmx_movie', True)))
        level = clamp(float(s.get('dmx_level', 0.8))) * clamp(float(live.get('master', 1.0)))
        move = clamp(float(s.get('dmx_move', 1.0)))
        section = getattr(getattr(self.hub, 'audioshow', None), 'section', 'groove')
        spread = {'breakdown': 0.3, 'quiet': 0.45, 'groove': 0.75, 'drop': 1.0}.get(section, 0.75)
        tm = float(getattr(self.hub, 't_motion', beats / 4.0))
        # KICK LOCK: while kicks are coming in, the heads' motion steps one beat per kick (eased), so the
        # moves land on the music actually playing -- not on a clock that may be in another tempo.
        aus = getattr(self.hub, 'audioshow', None)
        kick = float((getattr(aus, 'env', None) or {}).get('kick', 0.0)) if aus is not None else 0.0
        if kick > 0.55 and self.k_prev <= 0.55 and now - self.k_last > 0.22:
            if now - self.k_last > 2.5:
                self.k_target = self.k_tm = tm               # (re)join from wherever the clock had them
            self.k_target += 1.0
            self.k_last = now
        self.k_prev = kick
        if s.get('dmx_kick_lock', True) and now - self.k_last < 2.5:
            self.k_tm += (self.k_target - self.k_tm) * (1 - math.exp(-dt / 0.12))
            tm = self.k_tm
        uni = clamp(float(s.get('dmx_unison', 0.8)))         # 1 = all heads move together, 0 = each its own phase
        # PHRASE TURNS: on the first beat of every N bars (counted in kicks while the kicks lead, else the clock),
        # every head turns the same angle at the same speed -- 0, +X, 0, -X, ... -- so they all land together.
        bars = max(1, int(s.get('dmx_turn_bars', 4) or 4))
        if self.k_last == now and now - self.k_last < 2.5 and s.get('dmx_kick_lock', True):
            ph = int(self.k_target) // (4 * bars)
        else:
            ph = int(math.floor(beats / (int(s.get('beats_per_bar', 4) or 4) * bars))) if now - self.k_last >= 2.5 else self.turn_phrase
        if s.get('dmx_turns', True) and ph is not None and self.turn_phrase is not None and ph != self.turn_phrase \
                and not movie and now - self.turn_t > 1.5:
            self.turn_n += 1
            has_walls = any(h_.get('walls') for h_ in self.heads())
            if s.get('dmx_walls', True) and has_walls and self.turn_n % 4 == 0:
                self.wall_t = now                                # this phrase: a WALL SWEEP instead of a turn
            else:
                self.turn_i, self.turn_t = (self.turn_i + 1) % 4, now
        if ph is not None:
            self.turn_phrase = ph
        turn_deg = (0.0, 1.0, 0.0, -1.0)[self.turn_i] * float(s.get('dmx_turn_deg', 90.0))
        turning = now - self.turn_t < 1.2
        if turn_deg and self.turn_t == now:                  # decided once per turn: ONE direction + ONE angle for every head
            want16 = abs(turn_deg) / 540.0 * 65535.0
            room_p = room_m = 65535.0
            for j_, h_ in enumerate(self.heads()):
                lo_, hi_ = int(h_.get('pan_min', 0)), int(h_.get('pan_max', 65535))
                u_ = 0.5 + 0.5 * math.sin(2 * math.pi * (tm / 32.0 + j_ / 4.0 * (1.0 - uni))) * move
                a_ = min((hi_ - lo_) / 2.0, float(s.get('dmx_pan_amp', 90.0)) / 540.0 * 65535.0)
                b_ = (lo_ + hi_) / 2.0 + (u_ - 0.5) * 2.0 * a_
                room_p, room_m = min(room_p, hi_ - b_), min(room_m, b_ - lo_)
            pref = 1.0 if turn_deg > 0 else -1.0             # the way the pattern wants; the other way if it has more room
            if (room_p if pref > 0 else room_m) < want16 and (room_m if pref > 0 else room_p) > (room_p if pref > 0 else room_m):
                pref = -pref
            self.turn_mag = min(want16, room_p if pref > 0 else room_m) * 540.0 / 65535.0 * pref
        turn_deg = getattr(self, 'turn_mag', turn_deg) if turn_deg else 0.0
        # STROBE HITS: when a drop lands (+ each 4-bar phrase in it), only heads in the ceiling cone, max 3 a second
        cone = clamp(float(s.get('strobe_cone', 45.0)), 0.0, 45.0)
        smode = s.get('dmx_strobe', 'phrase')
        smode = 'phrase' if smode is True else 'off' if smode in (False, None) else str(smode)
        strobe_on = ((smode in ('phrase', 'drop', 'beat') and section == 'drop') or
                     (smode == 'always' and section != 'quiet') or bool(s.get('strobe_test'))) and not dark and not movie
        bpb = int(s.get('beats_per_bar', 4) or 4)
        phrase = int(math.floor(beats / (bpb * 4.0)))           # a 4-bar phrase
        landed = section == 'drop' and self.sec_prev != 'drop' and now - getattr(self, 'land_t', -99.0) > 8.0
        if landed:
            self.land_t = now                                  # one 'drop lands' per drop: a flapping detector can't re-fire it
        new_phrase = self.phrase_prev is not None and phrase != self.phrase_prev
        beat_i = int(math.floor(beats))
        new_beat = getattr(self, 'beat_prev', None) is not None and beat_i != self.beat_prev
        self.beat_prev = beat_i
        max_hz = clamp(float(s.get('strobe_max_hz', 3.0)), 1.0, 8.0)       # the node's flash guard has the last word
        if landed or (smode == 'always' and new_phrase):
            self.burst_until = now + 2.0                       # a 2 s burst at the fastest allowed rate
        sub = 4 if (now < getattr(self, 'burst_until', 0.0) or s.get('strobe_test')) else 1   # 16ths in a burst / test
        tick = int(math.floor(beats * sub))
        new_tick = getattr(self, 'tick_prev', None) is not None and tick != self.tick_prev
        self.tick_prev = tick
        fast_strobe = smode == 'always' and max_hz > 3.0
        fire = strobe_on and (landed or (smode == 'phrase' and new_phrase) or (smode == 'beat' and new_beat)
                              or (smode == 'always' and (new_tick if fast_strobe else new_beat))
                              or (bool(s.get('strobe_test')) and new_tick)) \
            and now - self.last_flash >= 1.0 / max_hz + 0.01
        self.sec_prev, self.phrase_prev = section, phrase
        # multicolour flash: the heads' own strobe, one rainbow step per beat
        self.flash_mode = smode == 'flash' and not dark and not movie and section != 'quiet'
        if self.flash_mode:
            sp = clamp(FLASH_SPEED.get(section, 0.55) + 0.1 * (float(s.get('energy', 0.6)) - 0.5))
            sp = clamp(float(s.get('flash_speed', sp)))          # a fixed speed if you set one
            self.flash_master = int(135 + sp * (239 - 135))
            self.flash_shutter = int(16 + sp * (131 - 16))
            per = max(1, int(s.get('flash_beats', 1) or 1))   # Nov 11: beats per colour (1 per beat was distracting)
            self.flash_rgbw = FLASH_STEPS[(beat_i // per) % len(FLASH_STEPS)]
            self.flash_strobe = section == 'drop' or now < getattr(self, 'burst_until', 0.0)
        if fire:
            self.last_flash = now
            self.flashes += 1
        # SWEEPS: a sudden jump in loudness swings the heads out and back -- movie: calm spot sweeps;
        # music: rapid sweeps, every head together, alternating direction
        sweep_e, sweep_kind, sweep_amp = 0.0, 0, 0.0
        if not dark:
            try:                                                 # the Scarlett's total sound (PlayStation in + the Mac's loopback)
                chr_ = dict(getattr(getattr(self.hub, 'audio', None), 'ch_rms', {}) or {})
                if movie and s.get('palette') == 'sync':     # the SAME input the Hue lamps follow (sync_ch)
                    use = [int(s.get('sync_ch', 2))]
                else:                                        # music: the same channels as the lamps (music_ch)
                    want = str(s.get('music_ch', 'all'))
                    use = list(chr_) if want == 'all' else [int(c) for c in want.split(',') if c.strip().isdigit()]
                rms = math.sqrt(sum(float(chr_.get(c, 0.0)) ** 2 for c in use))
            except (TypeError, ValueError):
                rms = 0.0
            db = 20.0 * math.log10(max(rms, 1e-6))
            lo, hi = ((float(s.get('dmx_floor_db', s.get('sync_floor_db', -48.0))),       # heads: their own gate
                       float(s.get('dmx_top_db', s.get('sync_top_db', -12.0)))) if movie else
                      (float(s.get('music_floor_db', -50.0)), float(s.get('music_top_db', -10.0))))
            lv_ = clamp((db - lo) / max(1.0, hi - lo))
            self.mv_fast += (lv_ - self.mv_fast) * (1 - math.exp(-dt / 0.08))
            self.mv_bri += (lv_ - self.mv_bri) * (1 - math.exp(-dt / (0.15 if lv_ > self.mv_bri else 0.8)))
            self.mv_slow += (lv_ - self.mv_slow) * (1 - math.exp(-dt / 1.5))
            sens = clamp(float(s.get('movie_sweep', 0.5) if movie else s.get('dmx_sweep', 0.0)))
            jump = self.mv_fast - self.mv_slow
            busy = now - self.sweep_t < ((3.7 if self.sweep_n % 3 == 2 else 2.5) if movie else 1.0)
            if sens > 0 and jump > 0.30 - 0.20 * sens and not busy:
                self.sweep_t, self.sweep_n = now, self.sweep_n + 1
                self.sweep_amp = clamp(0.45 + (jump - (0.30 - 0.20 * sens)) * 2.0, 0.45, 1.0)
            t_ = now - self.sweep_t
            sweep_kind, sweep_amp = self.sweep_n % 3, self.sweep_amp
            t_out, t_hold, t_back = ((1.3, 0.4, 2.0) if sweep_kind == 2 else (0.35, 0.3, 1.6)) if movie else (0.22, 0.12, 0.6)
            if t_ < t_out:
                sweep_e = t_ / t_out                             # out, fast
            elif t_ < t_out + t_hold:
                sweep_e = 1.0                                    # hold a beat
            elif t_ < t_out + t_hold + t_back:
                sweep_e = 0.5 + 0.5 * math.cos(math.pi * (t_ - t_out - t_hold) / t_back)   # ease back home
        else:
            self.mv_fast = self.mv_slow = self.mv_bri = 0.0
        spots = s.get('movie_spots') or {}
        # SCENES (cues): saved per-head aims ("targets") -- hold one (every head that has it), or sweep A <-> B
        cue = s.get('dmx_cue') if isinstance(s.get('dmx_cue'), dict) else None
        tg = s.get('head_targets') if isinstance(s.get('head_targets'), dict) else {}
        # SCENE ROTATION (music): every Nth 4-bar phrase the heads that a saved scene uses go to it for one phrase,
        # the rest keep dancing. Never in a drop (that's for dancing + strobes). A cue you pick yourself wins.
        if not (cue and cue.get('a')) and not movie and not dark and s.get('show_scenes_on', True):
            if new_phrase:
                self.rot_n = getattr(self, 'rot_n', 0) + 1
                names = [x for x in (s.get('show_scenes') or SHOW_SCENES) if x in tg]
                every = max(1, int(s.get('show_scene_every', 2) or 2))
                if names and section != 'drop' and self.rot_n % every == 0:
                    self.rot_i = (getattr(self, 'rot_i', -1) + 1) % len(names)
                    a = names[self.rot_i]
                    self.auto_cue = dict(a=a, b=SCENE_PAIRS.get(a), period=6.0, t0=now)
                else:
                    self.auto_cue = None
            if section == 'drop':
                self.auto_cue = None                       # a drop lands mid-scene: back to dancing at once
            cue = getattr(self, 'auto_cue', None)
        else:
            self.auto_cue = None
        cue_f = 0.0
        if cue and cue.get('a') in tg:
            per = max(2.0, float(cue.get('period', 8.0) or 8.0))
            cue_f = (0.5 - 0.5 * math.cos(2 * math.pi * (now - float(cue.get('t0', now))) / per)) if cue.get('b') in tg else 0.0
        data = bytearray(512)
        hs = self.heads()
        n = len(hs)
        ch = getattr(self, 'chase', None)           # HEAD RELAY: one head lit at a time (dmx_pattern 'show' / 'relay')
        cz = None
        if ch is not None and not dark and not movie:
            try:
                cz = ch.step(now, beats, pmode, hs)
            except Exception as e:                  # Nov 15: never silent again -- log each kind of error once
                cz = None
                key = '%s: %s' % (type(e).__name__, e)
                if key not in getattr(self, '_cz_err', set()):
                    import traceback
                    self._cz_err = getattr(self, '_cz_err', set()) | {key}
                    print('DIRECTOR ERROR (heads fall back to the normal show): ' + traceback.format_exc(), flush=True)
        self.act_fx = (cz or {}).get('spots') or {}    # SHOW ACTS (Nov 15): gobos / UV for the spots this frame
        if cz:                                      # the relay owns the heads: no strobe, turns, sweeps or scene rotation
            fire, turn_deg, turning, sweep_e, cue, cue_f = False, 0.0, False, 0.0, None, 0.0
            self.flash_mode, self.auto_cue, self.wall_t = False, None, -10.0
        # Nov 25 THE MAX SHOW (hub_max.py): the director asks for strobes itself -- a 2 s burst on the heads' OWN strobe
        # when a drop lands, single hits on builds + drops. Every existing guard still applies: never in guest mode,
        # movie or blackout; hits only inside the strobe cone, at most strobe_max_hz a second per head; the Pi
        # node's flash guard has the last word (guest mode blocks the strobe channel there too).
        mx_ok = bool(cz and cz.get('act') == 'max' and not dark and not movie and not self._guest())   # (no music: its built-in song decides)
        if mx_ok and cz.get('burst') and cz.get('burst_rgbw'):
            sp_ = clamp(float(s.get('flash_speed', FLASH_SPEED['drop'])))
            self.flash_mode = self.flash_strobe = True
            self.flash_master = int(135 + sp_ * (239 - 135))
            self.flash_shutter = int(16 + sp_ * (131 - 16))
            self.flash_rgbw = tuple(clamp(float(x)) for x in cz['burst_rgbw'])
        for i, hd in enumerate(hs):
            st = self.st[i]
            # colour: a lamp spread across the room for each head
            src = cols[int(round(i * (1.0 - uni) * (len(cols) - 1) / max(1, n - 1)))] if cols else (0.0, 0.0, 0.0)
            hh, ss, vv = colorsys.rgb_to_hsv(*[clamp(x) for x in src])
            pf = getattr(self, 'proof', None)
            if pf is not None and s.get('dmx_proof', True) and vv > 0.004:
                try:                                            # the hue/saturation the Hue bulb really shows
                    hh, ss, _ = colorsys.rgb_to_hsv(*[clamp(x) for x in pf(tuple(clamp(x / vv) for x in src))])
                except Exception:
                    pass
            ss = max(ss, 0.55)                                  # never white
            r, g, b = self.match(colorsys.hsv_to_rgb(hh, ss, 1.0), s)
            w = (1.0 - ss) * 0.35
            # MOVIE: a soft ceiling wash in the lamps' colour (which follows the film's sound), slow and calm
            if dark:
                want = 0.0
            elif movie:                                          # MOVIE: brightness follows the film's loudness
                vol_k = clamp(float(s.get('movie_volume_bri', 0.85)))
                m_fl = clamp(float(s.get('movie_floor', 0.12)))         # brightness in silence (0 = dark)
                want = level * float(s.get('dmx_movie_level', 0.5)) * clamp(
                    (1.0 - vol_k) * vv + vol_k * (m_fl + (1.0 - m_fl) * self.mv_bri))
            else:
                want = vv * level
            k = 1 - math.exp(-dt / ((0.12 if want > st['lvl'] else 0.8) if movie else (0.06 if want > st['lvl'] else 0.25)))
            st['lvl'] += (want - st['lvl']) * k
            # movement: slow, beat-locked; lean only inside the calibrated window
            lean_max = min(clamp(float(hd.get('tilt_max_deg', 35.0)), 0.0, 85.0),
                           clamp(float(s.get('dmx_lean_cap', 45.0)), 5.0, 85.0)) * 0.95   # show-wide cap (setting)
            if dark:
                th_t = 0.0
            elif movie:
                th_t = min(lean_max, 6.0 + 5.0 * math.sin(now / 23.0 + i * 1.7))   # near-vertical: the ceiling, not the screen
            else:
                wave = 0.5 + 0.5 * math.sin(2 * math.pi * (tm / 8.0 + i * 0.3 * (1.0 - uni)))
                th_t = lean_max * move * (0.55 + 0.45 * spread) * (0.6 + 0.4 * wave)   # lean out most of the time
                if strobe_on:
                    th_t = min(th_t, cone * 0.8)                 # in drops, stay inside the strobe cone
                if st['pan'] is not None:                       # starts easing 10 deg early (the node is the hard guard)
                    cap_ = avoid_cap(hd, st['pan'], th_t, margin=10.0)
                    if cap_ is not None and th_t > cap_ * 0.9:
                        th_t = cap_ * 0.9                        # toward an unsafe area: only as far as it allows
            cv = cz['heads'].get(i) if cz else None
            if cv is not None:                      # HEAD RELAY: this head's lean (its avoid zones still cap it)
                th_t = ch.theta(cv, lean_max)
                if st['pan'] is not None:
                    cap_ = avoid_cap(hd, st['pan'], th_t, margin=10.0)
                    if cap_ is not None and th_t > cap_ * 0.9:
                        th_t = cap_ * 0.9
            spot = spots.get(str(i)) if isinstance(spots, dict) else None
            spot_p = None
            if movie and not dark and isinstance(spot, dict):
                try:                                             # MOVIE SPOT: hold the beam over one place (az = pan heading)
                    s_lean = min(lean_max, max(0.0, float(spot.get('lean', 30.0))))
                    home = float(spot.get('az', 45.0)) % 360.0
                    s_az, th_s = home, s_lean
                    far = abs(float(spot.get('sweep_deg', 40.0)))
                    if sweep_kind == 0:                          # dip toward straight up and back
                        th_s = s_lean * (1.0 - 0.6 * sweep_amp * sweep_e)
                    elif sweep_kind == 1:                        # quick swing toward the kitchen side
                        s_az = home - far * sweep_amp * sweep_e
                    else:                                        # CEILING SWEEP: along the ceiling toward the walls
                        c_lean = min(lean_max, float(spot.get('ceiling_lean', 25.0)))
                        end = home
                        for a_ in range(int(home) + 5, int(float(spot.get('wall_az', 225.0))) + 1, 5):
                            if in_avoid(hd, a_ / 540.0 * 65535.0, c_lean) or a_ / 540.0 * 65535.0 > int(hd.get('pan_max', 65535)):
                                break                            # stop where the zones say the screen starts
                            end = float(a_)
                        s_az = home + (end - home) * sweep_e
                        th_s = s_lean + (c_lean - s_lean) * min(1.0, sweep_e * 3.0)
                        far = max(far, end - home)
                    p16 = (s_az % 360.0) / 540.0 * 65535.0
                    if not in_avoid(hd, p16, th_s) and int(hd.get('pan_min', 0)) <= p16 <= int(hd.get('pan_max', 65535)):
                        th_t, spot_p = th_s, p16
                        home16 = home / 540.0 * 65535.0
                        reach = (far + 8.0) / 540.0 * 65535.0
                        if st['pan'] is not None and (abs(st['pan'] - home16) > reach or in_avoid(hd, st['pan'], th_s, margin=30.0)):
                            th_t = AVOID_LEAN * 0.9              # still turning toward the spot: travel upright
                except (TypeError, ValueError):
                    spot_p = None
            # WALL SWEEP (every 4th phrase): heads with a wall tip right down onto it and sweep across it, all together;
            # heads without one dip to their max lean on the same beat
            wt = now - self.wall_t
            wall_p = None
            if 0.0 <= wt < 2.6 and not movie and not dark and hd.get('type') != 'focus17':   # spots: walls are movie looks only
                # WALL -> CEILING: snap down onto the safe wall right behind the head (0.35 s),
                # then sweep up it and across the ceiling (to 1.9 s). Heads without a wall (Head 1) carry on as they were.
                walls = hd.get('walls') or []
                if walls:
                    w0 = walls[0]
                    a0, wd = float(w0['az']), float(w0['width'])
                    if wt < 0.35:
                        lift = 0.0
                    else:
                        lift = min(1.0, (wt - 0.35) / 1.55)
                        lift = lift * lift * (3 - 2 * lift)
                    az_ = (a0 - wd / 4.0 + wd / 2.0 * lift) % 360.0       # a little drift across the wall as it climbs
                    wall_p = az_ / 540.0 * 65535.0
                    th_t = min(85.0, float(w0.get('lean', 80))) * 0.95 * (1.0 - lift)
            cue_p = None
            cue_lvl = 1.0                                        # a scene can dim one head (target 'level', 0-1)
            if cue and not dark:
                ta = (tg.get(cue.get('a')) or {}).get(str(i))
                tb = (tg.get(cue.get('b')) or {}).get(str(i)) if cue.get('b') else None
                if isinstance(ta, dict):
                    if not isinstance(tb, dict):
                        tb = ta
                    try:
                        pa, pb = float(ta['pan']), float(tb['pan'])
                        la = (float(ta['tilt']) - int(hd.get('tilt_up', 32768))) * int(hd.get('tilt_dir', 1)) * 180.0 / 65535.0
                        lb = (float(tb['tilt']) - int(hd.get('tilt_up', 32768))) * int(hd.get('tilt_dir', 1)) * 180.0 / 65535.0
                        cue_p = pa + (pb - pa) * cue_f
                        th_t = la + (lb - la) * cue_f               # the node still enforces every limit on top
                        va, vb = clamp(float(ta.get('level', 1.0))), clamp(float(tb.get('level', 1.0)))
                        cue_lvl = va + (vb - va) * cue_f
                    except (KeyError, TypeError, ValueError):
                        cue_p = None
            fast = spot_p is not None and sweep_e > 0.0
            mfast = ((not movie) and sweep_e > 0.0) or bool(cv is not None and cv.get('fast'))   # music sweep / HEAD MOMENT
            snap = bool(cv is not None and cv.get('snap') and not movie)
            step = (SNAP_DEG_S if snap else MUSIC_SWEEP_DEG_S if (mfast or 0.0 <= now - self.wall_t < 2.6) else
                    SWEEP_DEG_S if fast else MAX_DEG_S) * dt
            st['theta'] += clamp(th_t - st['theta'], -step, step)
            pmin, pmax = int(hd.get('pan_min', 0)), int(hd.get('pan_max', 65535))
            if movie:
                u = 0.5 + 0.25 * math.sin(2 * math.pi * (now / 180.0 + i / 4.0))          # a very slow drift
            else:
                u = 0.5 + 0.5 * math.sin(2 * math.pi * (tm / 32.0 + i / 4.0 * (1.0 - uni))) * (move if not dark else 0.0)
            if movie:
                p_t = pmin + u * (pmax - pmin)
            else:                                                # the SAME swing (degrees) on every head -> identical motion
                amp16 = min((pmax - pmin) / 2.0, float(s.get('dmx_pan_amp', 90.0)) / 540.0 * 65535.0)
                p_t = (pmin + pmax) / 2.0 + (u - 0.5) * 2.0 * amp16
            if spot_p is not None:
                p_t = spot_p
            if cue_p is not None:
                p_t = cue_p
            elif wall_p is not None:
                p_t = clamp(wall_p, pmin, pmax)
            if turn_deg and not movie and cue_p is None and spot_p is None and wall_p is None and not dark:
                off = turn_deg / 540.0 * 65535.0
                p_t = clamp(p_t + off, pmin, pmax)              # every head: the same angle, the same way
            if mfast and cue_p is None:                          # music sweep: all heads swing the same way, then back
                sd = float(s.get('dmx_sweep_deg', 70.0)) * sweep_amp * sweep_e * (1.0 if self.sweep_n % 2 else -1.0)
                p_t = clamp(p_t + sd / 540.0 * 65535.0, pmin, pmax)
            if cv is not None:                      # HEAD RELAY: the sweep (inside the head's pan window)
                p_t = ch.pan(cv, pmin, pmax)
                if cv.get('pan16') is not None:     # an exact pan (the pocket's turns round a saved aim)
                    p_t = clamp(float(cv['pan16']), pmin, pmax)
            if st['pan'] is None:
                st['pan'] = p_t
            pstep = (SNAP_DEG_S if snap else MUSIC_SWEEP_DEG_S if mfast else TURN_DEG_S if ((turning or wall_p is not None) and not movie) else
                     SWEEP_DEG_S if fast else MAX_DEG_S) / 540.0 * 65535.0 * dt
            if not dark:
                st['pan'] += clamp(p_t - st['pan'], -pstep, pstep)
            tilt = int(hd.get('tilt_up', 32768)) + int(hd.get('tilt_dir', 1)) * st['theta'] / 180.0 * 65535.0
            tilt = int(clamp(tilt, 0, 65535))
            pan = int(clamp(st['pan'], 0, 65535))
            lv = st['lvl'] * cue_lvl
            if cz:                                  # HEAD RELAY: only the head whose turn it is shines, in the turn's colour
                if cv is None:
                    sp_ = self.act_fx.get(i) if isinstance(self.act_fx, dict) else None
                    lv = (level * clamp(float(sp_.get('level', 0.0)))) if isinstance(sp_, dict) else (lv if s.get('chase_spots') else 0.0)
                else:
                    lv = level * cv['level'] if cz.get('full') else level * max(0.3, clamp(cz['v'])) * cv['level']   # v2: the drums set it, full range
                    rgb_ = cv.get('rgb') or cz.get('rgb')        # SHOW MODES: each zone its own colour
                    if rgb_:
                        hh, ss, _ = colorsys.rgb_to_hsv(*[clamp(x) for x in rgb_])
                        ss = max(ss, 0.55)          # never white
                        r, g, b = self.match(colorsys.hsv_to_rgb(hh, ss, 1.0), s)
                        w = (1.0 - ss) * 0.35
                        if cv.get('wbody') and cz.get('act') == 'max':   # Nov 28 (Christmas): candy cane / snow white
                            r = g = b = 0.55
                            w = 1.0
            if fire and abs(st['theta']) <= cone:
                st['flash'] = now + 0.05
                st['white'] = False
            if mx_ok:                                            # MAX SHOW: the director's own hits (one per id)
                src_ = cv if cv is not None else (self.act_fx.get(i) if isinstance(self.act_fx, dict) else None)
                fid = src_.get('flash') if isinstance(src_, dict) else None
                if fid is not None and fid != st.get('flash_id'):
                    st['flash_id'] = fid
                    if abs(st['theta']) <= cone and now - st.get('flash_t', -10.0) >= 1.0 / max_hz + 0.01:
                        st['flash'], st['flash_t'] = now + 0.05, now
                        st['white'] = bool(src_.get('white'))
            if now < st['flash']:
                lv = 1.0                                         # the hit: full, in the head's colour
                r, g, b = self.match(colorsys.hsv_to_rgb(hh, max(ss, 0.7), 1.0), s)
                w = 0.0
                if st.get('white'):                              # MAX SHOW mono + white: a white hit
                    r = g = b = w = 1.0
            if hd.get('upright_level') is None:              # node too old to dim upright heads itself: do it here
                upc = (s.get('dmx_upright') or {'0': [0.2, 20.0]}).get(str(i))   # Head 1 floods the image upright
                if upc:
                    ul = clamp(float(upc[0]))
                    lv *= ul + (1.0 - ul) * clamp((abs(st['theta']) - float(upc[1])) / 15.0)
            master = 0 if lv < 0.004 else int(round(MASTER_MIN + clamp(lv) * (MASTER_MAX - MASTER_MIN)))
            a = int(hd.get('addr', 1)) - 1
            if hd.get('type') == 'focus17':                  # Focus Spot: its own 17-channel layout
                # Nov 19 (Michael: "I want all the rainbow dancing"): the spots aren't capped by the heads' dmx_level
                # (0.42, there for the bright LM70S beams) -- their own spot_level (default full) instead
                dl_ = clamp(float(s.get('dmx_level', 0.8)))
                if dl_ > 0.01 and not movie:                 # (movie nights keep their gentle UV stars)
                    lv = clamp(lv / dl_ * clamp(float(s.get('spot_level', 1.0))))
                if 0 <= a and a + 17 <= 512:
                    self.focus_out(data, a, i, hd, pan, st['theta'], lv, hh, ss, s, now, dt, movie, dark)
                continue
            if hd.get('type') not in ('mk2_32', 'mk2_114', 'focus17'):
                self.__dict__.setdefault('_hrgb', {})[i] = (r, g, b)
            if hd.get('type') in ('mk2_32', 'mk2_114'):      # Dec 12: Betopper LM0740D MKII (own layouts)
                if hd.get('type') == 'mk2_32' and int(s.get('mk2_mode', 114)) != 32:   # the fixture is set to 114CH
                    continue                                     # but the node still says 32: send it nothing
                dl_ = clamp(float(s.get('dmx_level', 0.8)))      # the heads' dmx_level cap is for the LM70S beams;
                if dl_ > 0.01 and not movie:                     # the centerpiece runs at its own mk2_level (default full)
                    lv = clamp(lv / dl_ * clamp(float(s.get('mk2_level', 1.0))))
                if 0 <= a and a + (114 if hd.get('type') == 'mk2_114' else 32) <= 512:
                    th_ = st['theta']                            # its tilt is 270 deg (the heads' maths assume 180)
                    self.mk2_out(data, a, hd, pan, th_, lv, r, g, b, w, s, now, dt, (cz or {}).get('part'),
                                 getattr(self, '_hrgb', {}), dark or movie, beats)
                continue
            if a < 0 or a + 14 > 512:
                continue
            data[a + CH['pan']], data[a + CH['pan_fine']] = pan >> 8, pan & 255
            data[a + CH['tilt']], data[a + CH['tilt_fine']] = tilt >> 8, tilt & 255
            data[a + CH['speed']] = int(clamp(int(hd.get('motor_speed', 0)), 0, 255))
            if getattr(self, 'flash_mode', False):
                fr, fg, fb, fw = self.flash_rgbw
                k = clamp(cue_lvl)
                master = self.flash_master if getattr(self, 'flash_strobe', False) else MASTER_MAX
                r, g, b, w = fr * k, fg * k, fb * k, fw * k
            data[a + CH['master']] = master
            data[a + CH['r']], data[a + CH['g']] = int(r * 255), int(g * 255)
            data[a + CH['b']], data[a + CH['w']] = int(b * 255), int(w * 255)
        try:                                        # Dec 13 REVIEW: one MKII look held (bridge/mk2_look.json), rest dark
            lk_ = self._mk2_look(now)
            if lk_:
                import mk2_looks
                for i_, hd_ in enumerate(hs):
                    a_ = int(hd_.get('addr', 1)) - 1
                    if hd_.get('type') == 'mk2_114':
                        st_ = self.__dict__.setdefault('_lk', {})
                        if st_.get('name') != lk_:
                            st_.update(name=lk_, t0=now)
                        mk2_looks.draw(data, a_, hd_, lk_, now - st_['t0'], getattr(self, '_lk_aim', None))
                    elif hd_.get('type') == 'focus17':
                        data[a_ + 9] = data[a_ + 11] = 0          # spot dimmer + UV off (stays where it is)
                    elif hd_.get('type') != 'mk2_32':
                        data[a_ + CH['master']] = 0               # head dimmer off (stays where it is)
        except Exception as e:
            self.status = 'mk2 look: %s' % e
        try:
            if not self.ip:
                return
            pf_ = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'bridge', 'dmx_pause.flag')
            if os.path.exists(pf_) and time.time() - os.path.getmtime(pf_) < 600:
                self.status = 'paused (a fixture demo is driving the node)'   # Dec 12: demos talk to the node
                return                                                      # directly; 10 min max, then auto-resume
            self.sock.sendto(artdmx(self.seq, int((self.node_cfg or {}).get('universe', 0)), data), (self.ip, ARTNET_PORT))
            self.seq = (self.seq + 1) % 256 or 1
            ns = self.node_status
            if ns:
                ready = sum(1 for x in ns.get('heads', []) if x.get('calibrated'))
                self.status = 'sending to %s (%s) -- %s, %d of %d heads calibrated%s' % (
                    h, self.ip, ns.get('output', '?'), ready, len(ns.get('heads', [])), (' -- ' + ns['error']) if ns.get('error') else '')
            elif not self.status.startswith('cannot'):
                self.status = 'sending to %s' % h
        except Exception as e:
            self.status = 'cannot send to %s (%s)' % (h, e)

    def _mk2_look(self, now):
        """The MKII review look named in bridge/mk2_look.json (checked once a second), or None."""
        c = getattr(self, '_lkc', (0.0, None))
        if now - c[0] < 1.0:
            return c[1]
        name = None
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'bridge', 'mk2_look.json')) as f:
                lj_ = json.load(f)
            name = lj_.get('look')
            self._lk_aim = lj_.get('aim')
            if self._lk_aim == 'dial':                 # the Tap Dial steers it (aim mode writes calib_aim.json)
                with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'bridge', 'calib_aim.json')) as f2:
                    ca_ = json.load(f2)
                self._lk_aim = [int(ca_['pan']) / 65535.0 * 540.0, (int(ca_['tilt']) - 32768) * 270.0 / 65535.0]
        except (OSError, ValueError):
            name = None
        self._lkc = (now, name)
        return name

    MK2 = dict(pan=0, pan_fine=1, tilt=2, tilt_fine=3, speed=4, focus=5, rot=6, master=7, strobe=8, r=9, g=10, b=11,
               w=12, s_master=23, s_r=25, s_g=26, s_b=27)

    MK2_114 = dict(MK2, s_master=51, s_r=53, s_g=54, s_b=55)   # 114CH: same first 23 channels, ring block moved
    MK2_MIN_LEAN = 28.0          # straight up from the totem = the ceiling fan (Michael, Dec 12): never steeper than this
    MK2_PAN_DEG_S, MK2_TILT_DEG_S = 45.0, 30.0   # Michael: it swept "way too quickly" -- slow, graceful glides

    def mk2_out(self, data, a, hd, pan, theta, lv, r, g, b, w, s, now, dt, part, hrgb, calm, beats=0.0):
        """LM0740D MKII (32ch) -- the CENTERPIECE (Dec 12). Follows the heads' aim but glides slowly (45 deg/s pan,
        30 deg/s tilt), never steeper than 28 deg (the fan). Uses its features by section:
          groove:    mid zoom breathing on the bar, ring in a CONTRASTING colour (another head's)
          build:     zoom slowly tightens, ring brightens
          drop:      tightest beam, ring full, face + ring swap colours each bar
          breakdown / calm: wide beam + slow face rotation + built-in two-colour lens patterns (kaleidoscope)
        Settings: mk2_ring (0-1, default 0.8), mk2_zoom (override, 0 tight .. 255 wide). The node enforces the rest."""
        C = self.MK2_114 if hd.get('type') == 'mk2_114' else self.MK2
        lv = clamp(lv)
        st = getattr(self, '_mk2', None)
        tilt_t = float(hd.get('tilt_up', 32768)) + int(hd.get('tilt_dir', 1)) * theta / 270.0 * 65535.0
        if st is None:
            st = self._mk2 = dict(pan=float(pan), tilt=tilt_t, t0=now)
        dt = max(0.0, min(0.2, dt))
        mp = self.MK2_PAN_DEG_S / 540.0 * 65535.0 * dt
        mt = self.MK2_TILT_DEG_S / 270.0 * 65535.0 * dt
        st['pan'] += max(-mp, min(mp, pan - st['pan']))
        st['tilt'] += max(-mt, min(mt, tilt_t - st['tilt']))
        up = float(hd.get('tilt_up', 32768))
        lean = (st['tilt'] - up) * 270.0 / 65535.0
        if abs(lean) < self.MK2_MIN_LEAN:                      # keep out of the fan
            st['tilt'] = up + math.copysign(self.MK2_MIN_LEAN, lean if lean else 1.0) / 270.0 * 65535.0
        p16, t16 = int(clamp(st['pan'], 0, 65535)), int(clamp(st['tilt'], 0, 65535))
        data[a + C['pan']], data[a + C['pan_fine']] = p16 >> 8, p16 & 255
        data[a + C['tilt']], data[a + C['tilt_fine']] = t16 >> 8, t16 & 255
        data[a + C['speed']] = int(clamp(int(hd.get('motor_speed', 0)), 0, 255))
        # a contrasting colour for the ring: the head colour most different from the face
        alt = (r, g, b)
        best = -1.0
        for c_ in (hrgb or {}).values():
            dd = abs(c_[0] - r) + abs(c_[1] - g) + abs(c_[2] - b)
            if dd > best:
                best, alt = dd, c_
        t = now - st['t0']
        part = part or 'groove'
        rot, static, bg = 0, 0, (0.0, 0.0, 0.0)
        rk = clamp(float(s.get('mk2_ring', 0.8)))
        if calm:
            zoom = 180
        elif part == 'drop':
            zoom = 10
            rk = 1.0
            if int(t / 2.0) % 2:                               # face + ring swap colours every couple of seconds
                (r, g, b), alt = alt, (r, g, b)
        elif part == 'build':
            st.setdefault('b0', now)
            zoom = int(160 - 140 * clamp((now - st['b0']) / 16.0))   # tightening over ~16 s
        elif part in ('breakdown', 'calm'):
            zoom = 220                                          # wide (rotation needs focus >= 140)
            rot = 200 + int(8 * (0.5 + 0.5 * math.sin(t * 0.15)))   # slow counter-clockwise
            static = 1 + int(t * 3.0) % 129                     # built-in two-colour lens patterns, slowly changing
            bg = alt
        else:
            zoom = int(90 + 40 * math.sin(t * 0.8))             # groove: the beam breathes
        if part != 'build':
            st.pop('b0', None)
        if s.get('mk2_zoom') is not None:
            zoom = int(s.get('mk2_zoom'))
        data[a + C['focus']] = int(clamp(zoom, 0, 255))
        data[a + C['rot']] = int(clamp(rot, 0, 255))
        m = 0 if lv < 0.004 else int(round(lv * 255))
        data[a + C['master']] = m
        data[a + C['strobe']] = 255 if m > 0 else 0
        data[a + C['r']], data[a + C['g']] = int(clamp(r) * 255), int(clamp(g) * 255)
        data[a + C['b']], data[a + C['w']] = int(clamp(b) * 255), int(clamp(w) * 255)
        data[a + 15] = static                                   # ch 16: static pattern (0 = none)
        data[a + 18], data[a + 19], data[a + 20] = (int(clamp(x) * 255) for x in bg)   # ch 19-21: pattern background
        data[a + C['s_master']] = int(round(lv * rk * 255))
        data[a + C['s_r']], data[a + C['s_g']], data[a + C['s_b']] = (int(clamp(x) * 255) for x in alt)
        if hd.get('type') == 'mk2_114':
            self.mk2_pixels(data, a, s, part, calm, beats, (r, g, b), alt, rk, lv, w)

    def mk2_pixels(self, data, a, s, part, calm, beats, ca, cb, rk, lv, w):
        """114CH PIXEL MODE (Dec 12): the 7 face lenses (ch 24-51, RGBW) + the 18 ring LEDs (ch 61-114, RGB) drawn
        here, beat-locked. Main R/G/B/W (10-13) and the ring colour (54-56) go to 0 so the pixels take over.
          groove:    centre = colour A, the outer six = colour B; a ripple from the centre out on every beat;
                     ring = a rainbow turning once every 2 bars
          build:     a bright lens runs round the outer six, faster as the build goes; ring turns once a bar
          drop:      the face splits in two halves (A | B) that swap every beat; ring rainbow once every 2 beats
          breakdown / calm: KALEIDOSCOPE -- outer lenses alternate A/B and step round one place a beat, centre
                     blends; ring rainbow drifting slowly (with the face rotation + wide zoom set above)
          Miami Vice (max_pair set): the ring alternates the two colours instead of the rainbow.
        Settings: mk2_centre (lens number in the middle, default 1), mk2_order (outer lens numbers clockwise)."""
        import colorsys as _cs
        for k in range(9, 13):
            data[a + k] = 0                                     # main RGBW off -> point control takes over
        data[a + 15] = 0                                        # no built-in static pattern
        for k in (53, 54, 55):
            data[a + k] = 0                                     # ring colour off -> ring LEDs take over
        centre = int(s.get('mk2_centre', 1))
        order = [int(x) for x in (s.get('mk2_order') or [n for n in range(1, 8) if n != centre])][:6]
        bb = beats % 1.0
        part = 'calm' if calm else (part or 'groove')
        face = {}
        if part == 'drop':
            sw = int(beats) % 2
            for j, n in enumerate(order):
                face[n] = (ca if (j < 3) ^ sw else cb, 1.0)
            face[centre] = (ca if sw else cb, 1.0)
        elif part == 'build':
            pos = (beats * (2.0 if beats % 16 > 8 else 1.0)) % 6
            for j, n in enumerate(order):
                d = min((j - pos) % 6, (pos - j) % 6)
                face[n] = (cb, 0.25 + 0.75 * max(0.0, 1.0 - d))
            face[centre] = (ca, 0.6)
        elif part in ('breakdown', 'calm'):
            step = int(beats)
            for j, n in enumerate(order):
                face[n] = (ca if (j + step) % 2 == 0 else cb, 0.85)
            mix = 0.5 + 0.5 * math.sin(beats * math.pi / 4)
            face[centre] = (tuple(x * mix + y * (1 - mix) for x, y in zip(ca, cb)), 0.9)
        else:                                                   # groove: ripple out from the centre each beat
            face[centre] = (ca, 0.45 + 0.55 * math.exp(-bb / 0.18))
            for n in order:
                face[n] = (cb, 0.45 + 0.55 * math.exp(-max(0.0, bb - 0.22) / 0.2) if bb >= 0.22 else 0.45)
        for n in range(1, 8):
            col, k = face.get(n, ((0, 0, 0), 0.0))
            base = a + 23 + 4 * (n - 1)
            data[base], data[base + 1], data[base + 2] = (int(clamp(x * k) * 255) for x in col)
            data[base + 3] = int(clamp(w * k) * 255)
        rev = {'drop': 2.0, 'build': 4.0}.get(part, 32.0 if part in ('breakdown', 'calm') else 8.0)   # beats a turn
        rot = (beats / rev) % 1.0
        mp_ = s.get('max_pair', -1)
        pair = mp_ is not None and int(mp_) >= 0
        for k_ in range(18):
            ph = (k_ / 18.0 + rot) % 1.0
            if pair:
                col = ca if int(ph * 6) % 2 == 0 else cb
            else:
                col = _cs.hsv_to_rgb(ph, 1.0, 1.0)
            base = a + 60 + 3 * k_
            data[base], data[base + 1], data[base + 2] = (int(clamp(x) * 255) for x in col)

    def focus_out(self, data, a, i, hd, pan, theta, lv, hh, ss, s, now, dt, movie, dark):
        """FOCUS SPOT (ADJ Focus Spot One, 17ch): the same brightness as the heads and the lamps' colour on the
        COLOUR WHEEL, an open beam or a gobo, and the focus (soft <-> crisp). Setting 'spot_fx' (all optional):
          gobo (0 = open), gobo_rot, focus (0-255), breathe (focus swing 0-127), breathe_s (seconds a breath),
          level (0-1), hold = {'az': deg, 'lean': deg, 'drift': deg} (aim at one place, e.g. the curtains),
          hold_when = 'movie' | 'always'.  The node still enforces every safety rule on top."""
        fx = s.get('spot_fx') or {}
        if not isinstance(fx, dict):
            fx = {}
        ph = (fx.get('per_head') or {}).get(str(i))                # per-spot look + aim (e.g. Spot 2 over the couches)
        if isinstance(ph, dict):
            fx = dict(fx, **ph)
        ao = (getattr(self, 'act_fx', None) or {}).get(i)           # SHOW ACTS: gobos / UV reveal for this spot
        if isinstance(ao, dict) and isinstance(ao.get('fx'), dict):
            fx = dict(fx, **ao['fx'])
        fs = getattr(self, 'fstate', None)
        if fs is None:
            fs = self.fstate = {}
        f = fs.setdefault(i, dict(pan=float(pan), lean=float(theta)))
        t_pan, t_lean = float(pan), float(theta)
        hold = fx.get('hold') if hd.get('calibrated') else None    # an uncalibrated spot never gets aimed at a wall
        if hold is not None and i != int(fx.get('hold_head', 4)):   # the curtain / flag aims were measured from SPOT 1
            hold = None                                              # (head 4) -- from anywhere else they point elsewhere
        if isinstance(hold, dict) and not dark and (movie or fx.get('hold_when') == 'always'):
            try:
                az = float(hold['az']) % 360.0
                az += float(hold.get('drift', 0.0)) * math.sin(2 * math.pi * now / max(5.0, float(hold.get('drift_s', 40.0))))
                t_pan = (az % 360.0) / 540.0 * 65535.0
                if hold.get('pan') is not None:                  # Nov 30: an exact pan (0-540) -- the duel's short way round
                    t_pan = clamp(float(hold['pan']), 0.0, 540.0) / 540.0 * 65535.0
                t_lean = float(hold.get('lean', 30.0))
            except (KeyError, TypeError, ValueError):
                pass
        spd = MAX_DEG_S
        if isinstance(hold, dict) and hold.get('deg_s') and not dark:
            spd = clamp(float(hold['deg_s']), 10.0, 400.0)       # Nov 30: the spots' beat-locked aims + duel attacks
        sc = fx.get('scan')
        if sc and not movie and not dark and hd.get('calibrated'):
            # Nov 19 (Michael: "the spots feel confined -- I'd love them to act as RAINBOW SPOTLIGHTS THAT SCAN THE
            # ROOM"): each spot sweeps wide round its tapestry heading and rises / falls, the two in mirror image;
            # beams stay high (20-55 deg from straight up: walls + ceiling, over people's heads). The node still
            # enforces every no-go zone on top.
            sc = sc if isinstance(sc, dict) else {}
            first = i == min(SCAN_CENTRE) if i in SCAN_CENTRE else True
            ph = 0.0 if first else 0.5
            c_az = float(sc.get('az', SCAN_CENTRE.get(i, 190.0)))
            amp = clamp(float(sc.get('deg', SCAN_AMP.get(i, 120.0))), 0.0, 200.0)
            sty = sc.get('style')
            per_ = max(4.0, float(sc.get('period', 12.0)))
            if sty == 'v':                                       # Nov 30: VERTICAL -- up + down on one fixed heading
                hl_ = V_AZ.get(i) or [c_az]
                t_az = float(hl_[int(sc.get('v_i', 0)) % len(hl_)])
            elif sty in ('h', 'x'):                              # Nov 30 ("more INTENTIONAL"): a broad, even swing that
                t_az = c_az + amp * _swing(now / per_ + ph)      # pauses at each end before coming back
            else:
                t_az = c_az + amp * math.sin(2 * math.pi * (now / per_ + ph))
            t_pan = clamp(t_az, 0.0, 540.0) / 540.0 * 65535.0
            lo_, hi_ = float(sc.get('lean_lo', 20.0)), min(55.0, float(sc.get('lean_hi', 55.0)))
            if i in SCAN_LEAN:                                   # Nov 30: calibrated with Michael (Tap Dial aim mode)
                lo_, hi_ = SCAN_LEAN[i]
            if sty == 'v':                                       # Nov 30: the full tilt range, pausing top + bottom
                t_lean = lo_ + (hi_ - lo_) * (0.5 + 0.5 * _swing(now / max(1.5, float(sc.get('tilt_s', 3.0))) + ph))
            elif sty == 'x':                                     # figure-of-8: two rises per swing, locked to it
                t_lean = lo_ + (hi_ - lo_) * (0.5 + 0.5 * math.sin(2 * math.pi * (2.0 * now / per_ + 2.0 * ph)))
            elif sty == 'h':                                     # horizontal: one steady height (no wobble)
                t_lean = lo_ + (hi_ - lo_) * 0.7
            else:
                t_lean = lo_ + (hi_ - lo_) * (0.5 + 0.5 * math.sin(2 * math.pi * (now / 7.3 + ph)))
            for z_lo, z_hi, z_cap in SCAN_CAPS.get(i, ()):   # Nov 30: respect the node's zone SMOOTHLY (the glide below
                if z_lo <= t_az % 360.0 <= z_hi:                # eases the beam up before it gets there -- no node 'pop')
                    t_lean = min(t_lean, z_cap)
                elif min(abs((t_az - z_lo + 180) % 360 - 180), abs((t_az - z_hi + 180) % 360 - 180)) < 25.0:
                    t_lean = min(t_lean, z_cap + (hi_ - z_cap) * min(abs((t_az - z_lo + 180) % 360 - 180),
                                                                     abs((t_az - z_hi + 180) % 360 - 180)) / 25.0)
            spd = clamp(float(sc.get('deg_s', 120.0)), 10.0, 200.0)
            f['scan_az'] = t_az
        if fx.get('freeze'):                                     # Nov 30: a muted spot parks (no sweeping in the dark)
            t_pan, t_lean = f['pan'], f['lean']
            f.pop('scan_az', None)
        step16 = spd / 540.0 * 65535.0 * dt                      # glide, never snap (quiet, no whip pans)
        f['pan'] += clamp(t_pan - f['pan'], -step16, step16)
        f['lean'] += clamp(t_lean - f['lean'], -spd * dt, spd * dt)
        p16 = int(clamp(f['pan'], 0, 65535))
        tilt = int(clamp(int(hd.get('tilt_up', 32768)) + int(hd.get('tilt_dir', 1)) * f['lean'] / 240.0 * 65535.0, 0, 65535))
        deg = (hh * 360.0) % 360.0                               # nearest colour-wheel slot to the lamps' hue
        if ss < 0.35:
            slot = 37
        elif deg >= 345 or deg < 20:
            slot = 22                                            # red
        elif deg < 75:
            slot = 67                                            # yellow
        elif deg < 190:
            slot = 52                                            # green
        elif deg < 262:
            slot = 37                                            # blue
        elif deg < 292:
            slot = 97                                            # navy / deep blue-violet
        else:
            slot = 82                                            # pink
        if fx.get('color') is not None:                          # a fixed wheel slot / slow wheel spin (node limits it)
            slot = int(clamp(int(fx['color']), 0, 255))
        foc = float(fx.get('focus', 128))
        br = clamp(float(fx.get('breathe', 0)), 0.0, 127.0)
        if br > 0:
            foc += br * math.sin(2 * math.pi * now / max(2.0, float(fx.get('breathe_s', 12.0))))
        gobo, grot = int(clamp(int(fx.get('gobo', 0)), 0, 255)), int(clamp(int(fx.get('gobo_rot', 0)), 0, 255))
        # SPOTS IN SYNC (Nov 15, Michael: "sloppy when they aren't on the same gobo -- always stay with one another"):
        # the first spot each frame decides colour slot / gobo / rotation / focus; the other copies it
        sync = getattr(self, '_spot_sync', None)
        if sync is not None and sync[0] == now and not fx.get('no_sync'):
            slot, gobo, grot, foc = sync[1]
        else:
            self._spot_sync = (now, (slot, gobo, grot, foc))
        lvl = clamp(lv * clamp(float(fx.get('level', 1.0))))
        m = 0 if lvl < 0.004 else int(round(lvl * 255))
        data[a + 0], data[a + 1] = p16 >> 8, p16 & 255
        data[a + 2], data[a + 3] = tilt >> 8, tilt & 255
        data[a + 4] = slot
        data[a + 5] = gobo
        data[a + 6] = grot
        data[a + 7] = int(clamp(int(foc), 0, 255))
        data[a + 8] = 12 if m > 0 else 0                         # shutter open
        if getattr(self, 'flash_mode', False):
            m = 255
            data[a + 8] = self.flash_shutter if getattr(self, 'flash_strobe', False) else 12   # strobe only in drops
        uvl = clamp(float(fx.get('uv', 0) or 0)) * lvl / 0.8       # UV follows the same loudness (0-1 setting)
        if fx.get('uv_steady') and not dark:                      # Nov 15: UV stars steady, whatever the film/music does
            uvl = clamp(float(fx.get('uv', 0) or 0))
        uv = 0 if uvl < 0.004 else int(round(clamp(uvl) * 255))
        if fx.get('uv_only'):
            m = 0
            data[a + 8] = 0
        data[a + 9] = m
        data[a + 10] = 12 if uv > 0 else 0                       # UV shutter open (never strobe)
        data[a + 11] = uv
        data[a + 15] = int(clamp(int(hd.get('motor_speed', 0)), 0, 255))

    def _guest(self):
        """Guest mode (rig_control's guest_mode.json): no strobe of any kind. Read every 5 s; unreadable = guest
        (safe side) only if the file exists."""
        t = time.time()
        c = getattr(self, '_guest_c', None)
        if c and t - c[0] < 5.0:
            return c[1]
        g = False
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'guest_mode.json')
        try:
            with open(p) as f:
                g = bool(json.load(f).get('guest'))
        except FileNotFoundError:
            g = False
        except (OSError, ValueError):
            g = True
        self._guest_c = (t, g)
        return g

    def describe(self):
        return self.status
