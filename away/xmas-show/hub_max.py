# =============================================================================
# THE MAX SHOW (Nov 25, Michael: "cascading effects ... more than just rainbows. I want strobes, I want max colour,
# and max bang for our buck with this powerful equipment"). Setting dmx_pattern = 'max'. A SEPARATE show: the
# rainbow show (hold 4, show_default.json) is untouched. Preview: bridge/tap_cmd.json {"mode": "maxshow"}
# (settings in max_show.json on top of the saved show).
#
# His answers (Nov 25): strobes on DROPS + BUILDS only; palettes NEON PAIRS, FIRE / ICE, MONO + WHITE, UV + PURPLE
# (the rainbow stays in the rotation now and then).
#
# THE SONG SHAPE
#   groove     a cascading piece + a new palette every phrase (8 bars; shuffle bags, never twice in a row)
#     cascade    every kick launches a colour that RUNS through every fixture in his wave order with a fading tail,
#                alternating direction -- several in flight at once on a busy pocket
#     domino     every kick bursts from the middle of the order out to both ends; every snare runs back in from the ends
#     fight      NEON: two teams in two colours -- kick = team A, snare = team B, each hit rippling through its team;
#                the colours swap sides every 2 bars
#     waterfall  the heads fan open and closed one after another (a moving wall of beams), lamps cascade on the kick
#   build      (a breakdown with the drums / loudness rising) RISER: the coming drop's colour, cascades every beat ->
#              8th -> 16th, the room fills up, the heads gather toward the ceiling, STROBE hits speeding up with it
#              (white in the last stretch). Built-in drummer: the last beat goes BLACK -- the inhale before the drop
#   drop       IMPACT: the moment it lands = a 2 s burst on the heads' OWN strobe + the spots' shutters, then every
#              kick a double-speed cascade + every fixture flashing + a strobe hit (first 4 bars on the kicks, then on
#              the snares). Fire <-> ice swap on every drop. Held max_drop_bars (8) unless a breakdown starts
#   breakdown  DEEP: UV + purple -- the lamps breathe in slow purple cascades, the spots' UV on the tapestry
# No music (2 s of silence): the BUILT-IN DRUMMER plays a whole song on a loop -- 3 phrases groove, a breakdown whose
# second half is a build, then a 2-phrase drop -- so a demo always shows the full arc.
#
# SAFETY (the existing rules, enforced in hub_dmx + the Pi node, NOT here): strobe hits only for heads inside the
# strobe cone, at most strobe_max_hz a second (default 3; the hub caps it at 8; the node's flash guard has the last
# word), never in guest mode (the node blocks it too), movie, blackout or quiet. The Hue lamps never strobe.
# =============================================================================
import math

GREEN = (0.0, 1.0, 0.12)   # Nov 29 (Michael): ONE shade of green for the heads + spots
HUE_GREENS = {'neon': (0.0, 1.0, 0.2), 'mono': (0.0, 1.0, 0.25)}   # ... but the Hues keep their previous greens
RB = [(1.0, 0.0, 0.0), (1.0, 0.35, 0.0), (1.0, 0.82, 0.0), GREEN, (0.0, 0.43, 1.0), (0.24, 0.0, 1.0),
      (0.67, 0.0, 1.0)]
WHITE = (1.0, 1.0, 1.0)
PALETTES = {
    'neon': [((1.0, 0.0, 0.55), (0.0, 0.9, 1.0)),       # magenta (pink) vs cyan
             ((0.6, 0.0, 1.0), GREEN),                   # purple vs green
             (GREEN, (1.0, 0.0, 0.55)),                  # Nov 29 (Michael): watermelon -- neon green vs pink
             ((0.6, 0.0, 1.0), (1.0, 0.0, 0.55)),        # Nov 29: purple vs pink
             ((1.0, 0.0, 0.0), (0.0, 0.25, 1.0)),        # Nov 29: red vs blue -- "always a classic" (back by request)
             (GREEN, (0.0, 0.9, 1.0)),                   # Nov 29: neon green vs cyan
            ],                                           # Nov 29 (Michael): orange/blue + red/blue removed (Hue red reads orange)
    'fire': [(1.0, 0.0, 0.0), (1.0, 0.22, 0.0), (1.0, 0.45, 0.0), (1.0, 0.0, 0.1)],
    'ice': [(0.0, 0.85, 1.0), (0.0, 0.45, 1.0), (0.0, 0.1, 1.0), (0.3, 0.0, 1.0)],
    'mono': [(1.0, 0.0, 0.0), (0.0, 0.2, 1.0), (0.6, 0.0, 1.0), (1.0, 0.0, 0.5), GREEN],   # + white hits
    'uv': [(0.55, 0.0, 1.0), (0.35, 0.0, 1.0), (0.75, 0.0, 1.0), (0.25, 0.0, 1.0)],
    'rainbow': RB,
    # CHRISTMAS (Nov 28, Michael liked: red + green, candy cane, snowfall, twinkle, gold drops) -- max_theme 'xmas'
    'xmas': [((1.0, 0.0, 0.0), (0.0, 1.0, 0.15)),        # red vs green
             ((0.85, 0.0, 0.05), (0.0, 0.75, 0.3))],     # deep red vs emerald
    'candy': [(1.0, 0.0, 0.0), WHITE],                    # candy cane: red, white, red, white ...
    'gold': [(1.0, 0.55, 0.05), (1.0, 0.72, 0.25), (1.0, 0.4, 0.0)],
    'frost': [WHITE, (0.6, 0.85, 1.0), (0.25, 0.5, 1.0)],
    'evergreen': [(0.0, 0.85, 0.2), (0.9, 0.0, 0.05), (0.0, 0.55, 0.25), (1.0, 0.0, 0.0)],   # greens + reds, mixed
}
PAL_NAMES = {'neon': 'neon', 'fire': 'fire', 'ice': 'ice', 'mono': 'mono', 'uv': 'UV + purple', 'rainbow': 'rainbow',
             'xmas': 'red + green', 'candy': 'candy cane', 'gold': 'gold', 'frost': 'frost', 'evergreen': 'evergreen'}
GROOVE = ['cascade', 'domino', 'fight', 'waterfall', 'waterfall_rev', 'curtain', 'ballyhoo', 'tiltwave', 'circles', 'sweep',
          'rb_fade', 'rb_steps']   # Nov 29: + the approved head pieces
NAMES = {'cascade': 'Cascade', 'domino': 'Domino', 'fight': 'Neon fight', 'waterfall': 'Waterfall',
         'riser': 'Riser (build)', 'impact': 'Impact (drop)', 'deep': 'Deep UV (breakdown)',
         'snowfall': 'Snowfall', 'twinkle': 'Twinkle', 'waterfall_rev': 'Waterfall (reverse)', 'curtain': 'Curtain (mirror fan)', 'ballyhoo': 'Ballyhoo (figure 8s)', 'tiltwave': 'Tilt wave', 'circles': 'Circles', 'sweep': 'Searchlight sweep', 'handoff': 'Hand-off (pass the light)', 'rb_fade': 'Rainbow fade (unison)', 'rb_steps': 'Rainbow steps (unison)'}
RBF_S, RB_STEP_BEATS, UNI_MOVE_S = 20.0, 4.0, 20.0   # Nov 29: unison rainbow -- a full fade (s), beats per step, the slow shared drift (s)
HANDOFF_S, HANDOFF_FADE_S, HANDOFF_LEAN = 4.0, 0.6, 45.0   # Nov 29: hand-off -- each head's turn (s), the overlap (s), lean (deg)
# each head's sweep in NODE pan degrees (0-540): 'from' = pointing back at the head before it, 'to' = toward the next
HANDOFF_AIMS = {}   # filled in by eye with Michael (see away/rolly-recal/handoff_aims.txt)
TILTW_S, CIRCLE_S, SWEEP_S = 8.0, 10.0, 16.0   # Nov 29: tilt wave / circles / searchlight sweep periods (SECONDS)
BALLY_S = 12.0       # Nov 29: one ballyhoo figure 8 every 12 SECONDS (fixed speed)
CURTAIN_S = 14.0     # Nov 29 (Michael): one open + close every 14 SECONDS -- a fixed pan/tilt speed, whatever the BPM
WATERFALLS = ('waterfall', 'waterfall_rev', 'curtain')
HEAD_ONLY = ('curtain', 'ballyhoo', 'tiltwave', 'circles', 'sweep', 'waterfall_rev', 'handoff')   # pieces that are really head moves   # Nov 29: never in rainbow
HEAD_LAB = ['handoff']   # still being tried (needs its aims calibrated)   # Nov 29 rebuild: head pieces being tried (max_lock only, not in the rotation yet)
DROP_PALS = ['neon', 'mono', 'rainbow']   # Nov 29 (Michael): fire + ice turned off
WHITE_PALS = ('candy', 'frost')                           # palettes whose strobe hits are white (Nov 29: not mono -- too much white)
# THEMES (setting max_theme): which palettes + pieces the show deals. '' = the Max show as built Nov 25.
THEMES = {
    '': dict(pals=['neon', 'mono', 'uv', 'rainbow'], groove=GROOVE, drop=DROP_PALS, swap=('neon', 'mono'),
             breakdown=('deep', 'uv'), pair='neon'),
    # Nov 28 live with carols (Michael): "too much strobing, more green and red, less yellow, avoid the multi colour
    # dot gobo" -> red/green palettes only (+ candy cane), strobes LOW; then "I really liked the look of no gobos" ->
    # open beams (gobo_open)
    'xmas': dict(pals=['xmas', 'candy', 'evergreen'], groove=['cascade', 'snowfall', 'domino', 'fight'],
                 drop=['xmas', 'candy'], swap=('xmas', 'candy'), breakdown=('twinkle', 'xmas'), pair='xmas',
                 strobe='low', gobo_open=True, react='onsets'),
}


def vice_pair(d):
    """Dec 2 (Michael: "a MIAMI VICE mode for GTA -- only the neon pink + cyan, audio reactive to the PlayStation"):
    setting max_pair = which neon pair to hold for the whole show (0 = pink + cyan); -1 / blank = off."""
    try:
        v = int(d.settings().get('max_pair', -1))
    except (TypeError, ValueError):
        return None
    return v if v >= 0 else None


def theme(d):
    return THEMES.get(str(d.settings().get('max_theme', '') or '').strip().lower(), THEMES[''])


NO_ORANGE_HEADS = True     # Nov 29 (Michael: "orange is cool for the rainbow, but the heads + gobos don't do orange great")


def no_orange(c, win=None):
    """Orange -> red or yellow (whichever is nearer) for fixtures that render orange badly. Other colours unchanged."""
    import colorsys
    h_, s_, v_ = colorsys.rgb_to_hsv(*[float(x) for x in c])
    if s_ > 0.5 and 0.03 < h_ < 0.12:
        if win == 0:
            return RB[0]                                      # (red + orange showing: the heads go red)
        if win == 1:
            return RB[2]                                      # (orange + yellow showing: the heads go yellow)
        return RB[0] if h_ < 0.075 else RB[2]
    return c


def is_white(c):
    return min(c) > 0.9


HEAD_COLOUR_STEP = True    # Nov 29: heads change colour once a bar (not on every hit)
RB_HARMONY = True          # Nov 29 (Michael: heads + Hues mustn't clash): rainbow = 2 neighbouring colours at a time
NEON_EXTRA = 1             # Nov 30: neon goes in the palette bag twice (about 2 sections in 5)
NEON_PREVIEW = False       # True = every neon section is pink + cyan (to show Michael)
NEON_WEIGHTS = [4, 1, 1, 1, 1, 1]   # Nov 30: pink/cyan comes up 4x as often as each other neon pair (~44% of neon)
PAL_PHRASES = 3            # Nov 29: a groove palette holds for 3 sections (24 bars)
DRIFT_S = 18.0             # Nov 29: the heads' slow drift in pieces without their own moves (seconds)
HEAD_NOD, NOD_DEG, NOD_EASE_S = True, 14.0, 0.2   # Nov 30: the heads nod on every kick (10 deg, easing back)
SWIVEL_SNARES, SWIVEL_SNAP = True, True   # Nov 30: snares swivel too; swivels at full motor speed (the Nov 18 '808 pivots')
SWIVEL, SWIVEL_ACCENT = True, 0.3   # Nov 30: heads hold a pose + swivel on accented kicks (downbeats, strong kicks, drops)
SWIVEL_POSES = [(0.18, 0.40), (0.82, 0.62), (0.35, 0.72), (0.65, 0.28), (0.12, 0.58), (0.88, 0.45)]   # Nov 30: wider   # (pan, lean) -- mirrored per pair
SNARE_PAN_DEG = 6.0        # ... and nudge sideways on every snare
# Dec 2 GAMING (Michael, Miami Vice for GTA: "less is more -- the screen should be the focus -- and more audio reactive"):
# setting max_game -> the lamps sit LOW and swell with the game's own hits (gunfire, explosions, the car radio's drums);
# the heads only join on strong hits, the spots only on the biggest. Fast rise, smooth fall -- swells, never strobes.
GAME_BASE, GAME_LAMP_MAX = 0.3, 0.95           # lamps: resting glow -> the top of a swell (Dec 3 v2: "we could be doing more"; was 0.12 / 0.75)
GAME_RISE_S, GAME_FALL_S = 0.06, 0.7           # swell attack / fade (no flicker: rapid fire just holds it up)
GAME_HEAD_AT, GAME_SPOT_AT = 0.35, 0.55        # hits that swell the heads / the spots to full (v2; was 0.5 / 0.75)
GAME_HEAD_BASE, GAME_SPOT_BASE = 0.3, 0.3      # v2: heads + spots stay ON low (moving, one spot at a time), not dark
# Dec 5 MIRROR BALLS (Michael: "this one looks sick" -- gobo 4 won the review; "slow the spinning a bit and have the Hues
# colour match"): setting max_ball = {spot index: [az, lean]} holds those spots ON the balls with gobo 4 slowly spinning
# and a slow drift across the ball (the dots sweep the walls -- no motors yet); no relay / spot turns while it's on.
BALL_GOBO, BALL_ROT, BALL_FOCUS = 45, 196, 140     # gobo 4 | 194-255 = CCW slow->fast (was 203 in the demo) | sharp
BALL_DRIFT, BALL_DRIFT_S = 6.0, 10.0               # degrees either side, seconds per drift
# Dec 5 (Michael: "not properly matching -- the spots go PURPLE when the bulbs are pink, and they STEP, they don't fade"):
# a colour wheel can't fade, so in mirror-ball mode the Hues STEP WITH THE WHEEL through the colours the wheel really has,
# each Hue set to what that wheel slot actually looks like (the 'pink' slot reads purple-magenta), and they dip together.
# v2 (Michael: "not stepping in sync -- the spots go completely dark while the Hues only dim"): the wheel only ever moves
# ONE slot (red-blue-green-yellow-pink and back), so it lands inside its dark gap; the Hues go fully dark with the spots,
# and lead them by BALL_HUE_LEAD (the Hue bridge shows a change a little after the DMX does).
_R, _B, _G, _Y, _P = (22, (1.0, 0.0, 0.0)), (37, (0.0, 0.3, 1.0)), (52, (0.0, 1.0, 0.12)), (67, (1.0, 0.8, 0.0)), (82, (0.75, 0.0, 1.0))
BALL_STEPS = [_R, _B, _G, _Y, _P, _Y, _G, _B]   # neighbouring wheel slots only ('pink' reads purple-magenta on the wall)
BALL_STEP_S = 8.0                           # seconds per colour
BALL_HUE_LEAD = 0.1                         # s: the spots change this long after the Hues
# Dec 7 DISCO (Michael: "an audio-reactive light show involving the disco balls"): inside the normal Max show the spots
# visit the mirror balls at the right moments --
#   spots-only bars of the relay: the lit spot lands on a ball (Spot 1 takes turns moon / UFO, Spot 2 the UFO)
#   breakdowns: both spots on the balls, slow spin   |   the first 2 bars of a DROP: both spots on the UFO, fast spin
# the drift is one sweep every 2 bars (tempo), the gobo spin follows the energy, a kick swells the dots (no strobe).
DISCO = True                                   # setting max_disco False turns it off
BALL_AIMS = {4: {'moon': (219.4, 40.0), 'ufo': (243.7, 74.6)},      # Dec 5, aim mode (aim_saves.txt)
             5: {'moon': (198.4, 74.8), 'ufo': (150.4, 65.0)}}                              # Dec 12: Spot 2 from the white shelf
DISCO_DROP_BARS = 4                            # Dec 7 maximalist: was 2
DISCO_DRIFT = 10.0                             # deg either side on the balls in the show (wider sweep of dots)
PARK_DARK = True   # Nov 30 (Michael: "aren't moving if the light they provide is not in use -- looks derpy"): muted = parked
MOMENTS, MOMENT_P, MOMENT_FADE_S = True, 0.4, 1.2   # Nov 30: 40% of groove sections feature one fixture type or a pair
MOMENT_SETS = ['lamps', 'heads', 'spots', 'lamps,heads', 'lamps,spots', 'heads,spots']
SCAN_SLOW_S, SCAN_FAST_S = 14.0, 9.0   # Nov 30: the spots' sweep: calm -> loud (seconds per swing; was 18 -> 8, "stagnant")
# Nov 30 (Michael: "sweeps VERTICAL and HORIZONTAL ... super stagnant ... spinning gobos while sweeping"): each section the
# spots take a sweep style -- 'h' side to side (open circles), 'v' up + down on one heading (spinning gobo), 'x' both at
# once, a figure-of-8 (spinning gobo); the two spots mirror each other
SWEEP_STYLES = ['h', 'v', 'x']
TILT_SLOW_S, TILT_FAST_S = 5.0, 3.0    # 'v': seconds per up-and-down, calm -> loud ('x' ties its tilt to the swing)
# Nov 30 (Michael: "still pretty switchy ... broad sweeps that look more INTENTIONAL ... the pair of spots: DUELS / BATTLES
# as the centerpiece until the new Betopper arrives"): the spots' program runs in 16-bar blocks (no more changing every
# section), half of them a DUEL; no gobo flourishes; the spots' colours hold a whole section
SPOT_PROG, SPOT_PROG_PHRASES = ['ball', 'ball', 'h', 'ball', 'ball', 'x', 'ball', 'ball', 'v'], 2   # Dec 7 "more maximalist": 2/3 balls   # Nov 30: duels OUT | Dec 7 (Michael: "make
# them a BIGGER part of the show"): every other 16-bar block is a 'ball' block -- both spots on the mirror balls --
# with the wave / arc / up-and-down sweeps in between (disco off: the ball blocks become sweeps again)
_DISCO_ON = [False]
DUEL_EVERY_BEATS, DUEL_DEG_S = 2, 200.0   # the spots take turns: every 2 beats one ATTACKS (swings to a new spot), the other holds
DUEL_POSES = {4: [(110.0, 50.0), (180.0, 44.0), (140.0, 34.0), (200.0, 48.0), (100.0, 40.0), (160.0, 54.0)],   # Spot 1 (pan, lean):
              5: [(300.0, 74.0), (400.0, 76.0), (340.0, 68.0), (450.0, 72.0), (280.0, 70.0), (380.0, 78.0)]}  # interim cap 55, clear of
# its 230-290 zone / Spot 2 (pan 0-540, so 400 = az 40): its open side 268-470 the short way round, lean 60-80 (fan / chair)
DUEL_CLASH = {4: (215.0, 54.0), 5: (191.2, 66.0)}   # the last bar of each section: both beams CLASH on the UV tapestry
SPOT_COLOUR_BY_PHRASE = True
# Nov 30 (Michael: "remember the premise of TAKING TURNS and NOT ALL LIGHTS ON ALL THE TIME" -> "Both"):
#  RELAY: in grooves + builds the fixture groups pass the show around every RELAY_BARS bars -- never everything at
#  once; the whole rig together only in DROPS. Dark fixtures stay still (PARK_DARK).
#  SPOT TURNS: whenever the spots have the show, ONE spot at a time -- each turn is one unhurried crossing (it starts
#  exactly where it parked last time, so no jumps), then it goes dark + still and the other takes over.
RELAY, RELAY_BARS, RELAY_FADE_S = True, 4, 0.6
RELAY_SETS = ['lamps', 'heads,spots', 'heads', 'lamps,spots', 'spots', 'lamps,heads']
SPOT_TURNS, SPOT_TURN_BARS, SPOT_TURN_FADE_S = True, 2, 0.3
RELAY_SETS_BALL = ['lamps,heads', 'lamps,heads', 'heads', 'lamps,heads']   # Dec 7 "more maximalist": the room mostly FULL around the balls
SNAP_DIP_S, SNAP_TRAV_BASE, SNAP_TRAV_STEP, SNAP_LEAD_S = 0.05, 0.1, 0.07, 0.3   # Dec 7: colour SNAPS on the balls:
# a quick dark gap sized to the wheel's travel (base + per slot), started SNAP_LEAD_S early so the new colour lands ON the bar


def relay_want(st, part, bar):
    """Nov 30: which fixture groups have the show right now (a set of 'lamps' / 'heads' / 'spots')."""
    if RELAY and part in ('groove', 'build'):
        if st.get('disco_on') and spot_prog(bar // max(1, st.get('bpp', 8)), part) == 'ball':   # Dec 7: spots stay on the balls
            return set(RELAY_SETS_BALL[(bar // max(1, RELAY_BARS)) % len(RELAY_SETS_BALL)].split(',')) | {'spots'}
        return set(RELAY_SETS[(bar // max(1, RELAY_BARS)) % len(RELAY_SETS)].split(','))
    mo_ = st.get('moment', 'all') if (MOMENTS and part == 'groove') else 'all'
    return {'lamps', 'heads', 'spots'} if mo_ == 'all' else set(mo_.split(','))


def spot_turn_on(j, part, bar):
    """Nov 30: is spot j (0 / 1) taking its turn? (both spots together in drops, breakdowns + calm)"""
    if not SPOT_TURNS or part not in ('groove', 'build'):
        return True
    return (bar // max(1, SPOT_TURN_BARS)) % 2 == j
# Nov 30 v3 (Michael: sweeps + duels "leave something to be desired": beams TOO HIGH, moves TIMID / SLOW, NOT LOCKED TO THE
# MUSIC): the director now aims the spots itself every frame, on the BEAT -- low (at each spot's lowest allowed tilt), wide,
# fast, and punching up on the kicks. Geometry (pan 0-540 = az; lean = deg from straight up; caps = the node's zones):
SPOT_GEOM = {4: dict(c=250.0, amp=110.0, lo=15.0, hi=78.0, caps=[(101.0, 141.0, 73.0), (139.0, 205.0, 60.0)], v=[250.0, 300.0, 335.0, 230.0]),   # Spot 1 (Dec 1: new spot, node max 84 + chair / picture zones; show keeps 6 deg more margin)
             5: dict(c=185.0, amp=80.0, lo=20.0, hi=77.0, caps=[(162.0, 212.0, 75.0), (224.0, 254.0, 72.0), (250.0, 310.0, 39.0)], v=[190.0, 150.0, 120.0, 200.0])}  # Spot 2 (Dec 12: white shelf -- gray couch / studio chair / picture zones)
SPOT_BEAT_AIM = True
SPOT_TRACK_DEG_S, SPOT_HIT_DEG_S = 180.0, 400.0   # sweeps follow their beat-locked path smoothly / duel attacks go flat out
SPOT_CROSS_BARS = 2               # Nov 30 v4 ("too fast"): one crossing of the room every 2 bars (was 1)
SPOT_KICK_POP = 9.0                # deg: each kick pops the beam UP, falling back to the wall (the transient you can see)
DUEL_GAP_S = 0.4                   # a spot never attacks twice inside this


def _swing(x, dwell=0.25):
    """Nov 30: one sweep cycle (x in turns) -> -1..1: an eased glide across, a pause at each end, and back."""
    u = x % 1.0
    h = u * 2.0 if u < 0.5 else (u - 0.5) * 2.0
    m = min(1.0, max(0.0, (h - dwell / 2.0) / (1.0 - dwell)))
    e = m * m * (3.0 - 2.0 * m)
    return -1.0 + 2.0 * e if u < 0.5 else 1.0 - 2.0 * e


def _spot_cap(g, az, ln):
    """Nov 30: ease a spot's lean under its node zones (no node 'pop')."""
    a = az % 360.0
    for z_lo, z_hi, z_cap in g.get('caps', ()):
        if z_lo <= a <= z_hi:
            ln = min(ln, z_cap)
        else:
            dd = min(abs((a - z_lo + 180) % 360 - 180), abs((a - z_hi + 180) % 360 - 180))
            if dd < 25.0:
                ln = min(ln, z_cap + (g['hi'] - z_cap) * dd / 25.0)
    return ln


def spot_prog(phrase, part):
    """Nov 30: the spots' program for this section: 'h' / 'v' / 'x' sweeps or a 'duel'."""
    if not SPOT_PROG or part not in ('groove', 'drop', 'build'):
        return 'h'
    p_ = SPOT_PROG[(phrase // max(1, SPOT_PROG_PHRASES)) % len(SPOT_PROG)]
    if p_ == 'ball' and not _DISCO_ON[0]:
        p_ = ['h', 'x', 'v'][(phrase // max(1, 2 * SPOT_PROG_PHRASES)) % 3]
    return p_
# ('v' headings per spot: hub_dmx V_AZ, clear of the capped zones)
HEAD_COLOUR_BARS = 2       # Nov 29 (Michael: "swap colours a little less"): every 2 bars (curtain: once per open/close)
HEAD_STROBE = False        # Nov 29 (Michael: "no need to strobe rn"): no strobe hits / drop bursts on the heads
HEAD_LEVEL = 0.6           # ... and at 60% of what they were (they flood the place already)
HEAD_FAST = False          # ... gliding at the calm speed: slow and steady
HEAD_STEADY = True         # ... at ONE steady brightness (no pulsing, no dips, no black beats on the heads)
HEAD_FADE_S = 0.5           # ... dipping through dark over this long (no muddy mixes)


def _head_fade(st, key, c, now):
    """A head's colour change dips through darkness over HEAD_FADE_S (no muddy in-between mixes like red->green =
    brown): -> (colour, level factor)."""
    hf = st.setdefault('head_fade', {})
    cur = hf.get(key)
    c = tuple(float(x) for x in c)
    if cur is None:
        hf[key] = cur = dict(frm=c, to=c, t0=now - HEAD_FADE_S)
    elif cur['to'] != c:
        hf[key] = cur = dict(frm=cur['to'] if now - cur['t0'] >= HEAD_FADE_S / 2 else cur['frm'], to=c, t0=now)
    k_ = clamp((now - cur['t0']) / HEAD_FADE_S)
    return (cur['frm'] if k_ < 0.5 else cur['to']), max(0.2, abs(1.0 - 2.0 * k_))


LAMP_SMOOTH, LAMP_RISE_S, LAMP_FALL_S, LAMP_FLOOR = True, 0.25, 1.2, 0.45   # Nov 29: the Hues swell + glide gently (no blinking)
LAMP_FALL_HOT_S, LAMP_FLOOR_HOT = 0.45, 0.25   # Nov 30: builds + drops glide too -- a bit livelier, never blinking
LAMP_EVERY_KICKS = 2       # Nov 29: a new Hue cascade every 2nd kick in grooves
OPEN_EVERY_OTHER = True    # Nov 29: open-beam circles every other section (superseded by OPEN_PRIMARY)
WHEEL_DIP_S, WHEEL_TRAVEL_S = 0.25, 0.45   # Nov 29: spot dims out, the wheel travels in the dark, dims back in
OPEN_PRIMARY = True        # Nov 29: circles are the look; gobos = 2-bar flourishes at the end of every other section
FLOURISH_BARS = 2
SPOT_STEADY = True         # Nov 29 (Michael: "gobos have their moments, less flickering + flashing"): steady spots,
SPOT_LEVEL = 0.85          # ... no flash hits,
SPOT_COLOUR_BARS = 2       # ... and the colour wheel moves every 2 bars
# Focus Spot One raw values (manual): gobo rotation 128-189 CW fast->slow, 194-255 CCW slow->fast; colour wheel 128-189 CW scroll
ROT_CW_SLOW, ROT_CW_FAST, ROT_CCW_SLOW, ROT_CCW_FAST = 180, 150, 203, 235
WHEEL_SCROLL = 185        # a slow rainbow scroll (Michael's test value)
SCROLL_IN_RAINBOW = False  # Nov 29 (Michael: "spots showing 2 colours most of the time"): solid colours -- the scroll
                           # splits the beam between colours as it turns; kept for special moments later


def spot_test(now):
    """Nov 29: bridge/spot_test.json (written in the last 120 s) = both spots held on these features, everything else
    dark: {"gobo": 25, "gobo_rot": 160, "color": 150, "focus": 60} (Focus Spot One raw values). -> dict or None."""
    c = getattr(spot_test, '_c', None)
    if c and now - c[0] < 1.0:
        return c[1]
    import json, os, time
    v = None
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'bridge', 'spot_test.json')
    try:
        if time.time() - os.path.getmtime(p) < 120.0:
            with open(p) as f:
                v = {k: int(x) for k, x in json.load(f).items() if k in ('gobo', 'gobo_rot', 'color', 'focus')}
    except (OSError, ValueError, TypeError, AttributeError):
        v = None
    spot_test._c = (now, v)
    return v


def gobo_test(now):
    """Nov 28: bridge/gobo_test.json {"gobo": 48} (written in the last 90 s) holds both spots on that gobo -- so Michael
    can say which wheel slot is the tacky one. Read at most once a second. -> int or None."""
    c = getattr(gobo_test, '_c', None)
    if c and now - c[0] < 1.0:
        return c[1]
    import json, os, time
    v = None
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'bridge', 'gobo_test.json')
    try:
        if time.time() - os.path.getmtime(p) < 90.0:
            with open(p) as f:
                v = int(json.load(f).get('gobo'))
    except (OSError, ValueError, TypeError):
        v = None
    gobo_test._c = (now, v)
    return v


def gobos_for(d):
    if theme(d).get('gobo_open'):
        return [0]                                       # open beams, no gobo
    skip = set(theme(d).get('gobo_skip') or []) | set(d.settings().get('max_gobo_skip') or [])
    gl = [g for g in GOBOS if g not in skip] or GOBOS
    if OPEN_EVERY_OTHER and theme(d) is THEMES[''] and 5 in gl:
        # Nov 29 (Michael: "I love when the spots just use circles -- super clean, like actual spotlights"):
        # every other section is a clean open beam, the gobos take turns in between
        pats = [g for g in gl if g != 5]
        return [x for g in pats for x in (5, g)] or [5]
    return gl
RB_FIGHT = [(0, 3), (2, 5), (3, 6), (2, 6)]   # rainbow fight pairs: red/green, yellow/indigo, green/violet, yellow/violet
DOM_SP, DOM_TAIL = 0.6, 4.0   # Nov 29: Domino slower with longer tails (was 1.0 / 1.2) -- less flicker on the Hues
DEMO_WHEN_SILENT = False   # Nov 29: True = the built-in drummer plays a whole song when there's no music (demo)
GOBOS = [25, 35, 45, 61, 5]   # Nov 29 (+ g6 kept) (manual: 0-9 open, 10-19 g1, 20-29 g2 ... 60-63 g6, 64+ SHAKE): wagon wheel (g2), zig zag (g3),
                          # spots (g4), g6, open beam. BANNED g1 (16), g5 (56) + every shake value.   # Nov 29: gobo 16 BANNED (Michael: doesn't match the colourful show)
UV_AIMS = {4: {'az': 215.0, 'lean': 54.0}, 5: {'az': 187.2, 'lean': 51.6}}   # Spot 2: Dec 12 white shelf   # Spot 1: Nov 29 rolly-desk recal (tapestry centre)
POS = [(0.15, 0.9), (0.85, 0.6), (0.35, 0.9), (0.65, 0.6)]          # the heads' jump spots (u, lean)
LOW = [(0.2, 0.42), (0.8, 0.25), (0.4, 0.42), (0.6, 0.25)]          # drops / builds: inside the strobe cone


def clamp(x, lo=0.0, hi=1.0):
    return lo if x < lo else hi if x > hi else x


def pal_col(pal, var, k):
    """Colour k of a palette (var = which pair / which mono colour this phrase)."""
    if pal in ('neon', 'xmas'):
        return PALETTES[pal][var % len(PALETTES[pal])][k % 2]
    if pal == 'mono':
        return PALETTES['mono'][var % len(PALETTES['mono'])]
    if pal == 'rainbow' and _RB_WIN[0] is not None:          # Nov 29: rainbow harmony -- only two NEIGHBOURING colours
        return RB[(_RB_WIN[0] + (k % 2)) % len(RB)]           # at a time, so the heads and the Hues never clash
    p = PALETTES.get(pal) or RB
    return p[k % len(p)]


_RB_WIN = [None]


def slot_for(rgb):
    """The Focus Spot colour-wheel slot nearest a colour (0 = open white)."""
    if min(rgb) > 0.9:
        return 0
    mx, mn = max(rgb), min(rgb)
    if mx <= 0:
        return 37
    r, g, b = rgb
    d = mx - mn
    if d == 0:
        h = 0.0
    elif mx == r:
        h = ((g - b) / d) % 6.0
    elif mx == g:
        h = (b - r) / d + 2.0
    else:
        h = (r - g) / d + 4.0
    deg = h * 60.0
    if deg >= 345 or deg < 20:
        return 22
    if deg < 75:
        return 67
    if deg < 165:                                            # Nov 29: cyan reads BLUE on the wheel (was green)
        return 52
    if deg < 262:
        return 37
    if deg < 292:
        return 97
    return 82


def _setting_f(s, k, dflt, lo, hi):
    try:
        return clamp(float(s.get(k, dflt)), lo, hi)
    except (TypeError, ValueError):
        return dflt


def fixtures(d, zl):
    """His wave order (chase_seq); without one: lamp zones, then heads, then spots."""
    seq = list(d.chase_seq() or [])
    if len(seq) >= 3:
        return seq
    out = [('l', z['id'], z['channels']) for z in zl]
    out += [('h', h, []) for h in d.heads_i] + [('s', i, []) for i in d.spots_i]
    return out


# ------------------------------------------------------------------------------ cascades
def launch(st, b0, col, direction, origin, speed, tail, key='casc'):
    """A colour that runs through the fixtures from origin: direction +1 / -1 / 0 (both ways), speed in fixtures
    per beat, tail = how many fixtures it takes to fade (e-fold)."""
    L = st.setdefault(key, [])
    L.append(dict(b0=b0, col=col, dir=direction, o=origin, sp=speed, tail=tail))
    del L[:-10]


def cascade_levels(st, n, beats, key='casc'):
    lv, cols = [0.0] * n, [None] * n
    keep = []
    for L in st.get(key, []):
        pos = (beats - L['b0']) * L['sp']
        if pos > n + 6 * L['tail']:
            continue                                         # run out the far end: done
        keep.append(L)
        for k in range(n):
            if L['dir'] == 0:
                dist = abs(k - L['o'])
            elif L['dir'] > 0:
                dist = k - L['o']
            else:
                dist = L['o'] - k
            if dist < 0:
                continue
            behind = pos - dist
            if behind < 0:
                continue
            v = math.exp(-behind / max(0.2, L['tail']))
            if v > lv[k]:
                lv[k], cols[k] = v, L['col']
    st[key] = keep
    return lv, cols


# ------------------------------------------------------------------------------ the song shape
def shape(d, st, beats, now, live, sec, bpb, bar, phrase, bpp, cnt):
    """-> (part, progress): groove / build / drop / breakdown. Records a drop landing (st land_b / land_t)."""
    s = d.settings()
    if s.get('max_calm'):
        return 'calm', 0.0                                   # the calm December look: no song shape, no strobes
    lk_ = str(s.get('max_lock', '') or '').strip().lower()
    if lk_ and (lk_ in GROOVE or lk_ in HEAD_LAB or lk_ == 'groove'):
        return 'groove', 0.0                                 # Nov 29: a LOCKED piece (testing) ignores the song shape + silence;
                                                             # max_lock 'groove' = every groove piece in turn, no audio needed
    drop_bars = int(_setting_f(s, 'max_drop_bars', 8, 2, 32))
    if not live and not DEMO_WHEN_SILENT:                    # Nov 29 (Michael: "intense for no music"): no music = the calm glow
        return 'calm', 0.0
    if not live:                                             # the built-in drummer: a whole song on a loop
        st['hist'] = []
        cyc = phrase % 6
        bar_in = bar - phrase * bpp
        if cyc < 3:
            part, p = 'groove', 0.0
        elif cyc == 3:
            half = max(1, bpp // 2)
            if bar_in < half:
                part, p = 'breakdown', 0.0
            else:
                b_start = (phrase * bpp + half) * bpb
                p = clamp((beats - b_start) / float(half * bpb))
                part = 'build'
                if beats >= (phrase + 1) * bpp * bpb - 1.0:
                    st['inhale'] = True
                    return 'build', 1.0
        else:
            part, p = 'drop', 0.0
            lb = (phrase - (cyc - 4)) * bpp * bpb
            if st.get('land_b') != lb:
                st['land_b'], st['land_t'] = lb, now - max(0.0, beats - lb) * st.get('spb', 0.5)
                st['landed'] = True
        st['inhale'] = False
        st['aud'] = None
        return part, p
    st['inhale'] = False
    # the music: the hub's own sections + a drop held for its bars + a build heard as rising drums / loudness
    if sec == 'drop' and st.get('aud') != 'drop':
        st['aud'], st['land_b'], st['land_t'], st['landed'] = 'drop', beats, now, True
        st['build_t'] = None
    if st.get('aud') == 'drop':
        if beats - st.get('land_b', beats) < drop_bars * bpb and sec != 'breakdown':
            return 'drop', 0.0
        st['aud'] = None
    hist = st.setdefault('hist', [])
    tot = int(cnt.get('kick', 0)) + int(cnt.get('snare', 0)) + int(cnt.get('hats', 0))
    f = getattr(getattr(d.hub, 'audioshow', None), 'feat', None) or {}
    db = f.get('db') if isinstance(f, dict) else None
    db = float(db) if isinstance(db, (int, float)) and db > -100.0 else None
    hist.append((now, tot, db))
    while hist and now - hist[0][0] > 10.0:
        hist.pop(0)

    def tot_at(age):
        for t_, n_, _ in hist:
            if t_ >= now - age:
                return n_
        return tot

    def db_mean(a0, a1):
        v = [x for t_, _, x in hist if x is not None and now - a1 <= t_ <= now - a0]
        return sum(v) / len(v) if v else None

    r2 = (tot - tot_at(2.0)) / 2.0
    r8 = (tot_at(2.0) - tot_at(8.0)) / 6.0
    d_new, d_old = db_mean(0.0, 1.0), db_mean(4.0, 5.0)
    rising = (r2 >= 3.0 and r2 >= 1.4 * r8 + 0.5) or (d_new is not None and d_old is not None and d_new - d_old >= 3.0)
    if rising:
        st['rise_t'] = now
    if sec in ('breakdown', 'quiet'):
        if st.get('brk_t') is None:
            st['brk_t'] = now
        if st.get('build_t') is None and rising and now - st['brk_t'] >= 2.0:
            st['build_t'] = now
        if st.get('build_t') is not None and now - st.get('rise_t', now) > 4.0:
            st['build_t'] = None                             # it stopped rising: back to the breakdown
        if st.get('build_t') is not None:
            return 'build', clamp((now - st['build_t']) / _setting_f(s, 'max_build_s', 8.0, 2.0, 30.0))
        return 'breakdown', 0.0
    st['brk_t'] = st['build_t'] = None
    return 'groove', 0.0


def _bag_pick(d, st, key, items, last):
    bag = [x for x in st.get(key, []) if x != last and x in items]
    if not bag:
        bag = [x for x in items if x != last] or list(items)
        d.rng.shuffle(bag)
    nxt = bag.pop(0)
    st[key] = bag
    return nxt


def _next_drop(d, st, th):
    """The next drop's palette: the theme's swap pair alternates (fire <-> ice, gold <-> candy), else something hot."""
    last = st.get('drop_pal')
    a, b = th['swap']
    if last == a:
        return b
    if last == b:
        return a
    opts = [p for p in th['drop'] if p != last and p in PALETTES] or list(th['drop'])
    return opts[d.rng.randrange(len(opts))]


def plan(d, st, part, phrase):
    """The piece + palette for this phrase / part (new on every phrase and every part change)."""
    s = d.settings()
    th = theme(d)
    key = (phrase, part) if part != 'calm' else (phrase // 2, part)      # calm: a new colour every 2 phrases
    if st.get('plan_key') == key:
        return
    prev_part = (st.get('plan_key') or (None, None))[1]
    st['plan_key'] = key
    if th is THEMES['']:
        pals = [p for p in (s.get('max_palettes') or th['pals']) if p in PALETTES] or list(th['pals'])
    else:
        pals = list(th['pals'])
    if part == 'calm':
        st['piece'] = 'twinkle'
        st['pal'] = _bag_pick(d, st, 'pal_bag', pals, st.get('pal'))
        st['var'] = d.rng.randrange(20)
    elif part == 'drop':
        st['moment'] = 'all'
        if prev_part != 'drop':                              # a NEW drop: the swap pair alternates
            nxt = st.pop('next_drop', None) or _next_drop(d, st, th)
            st['drop_pal'] = st['pal'] = nxt
            st['var'] = d.rng.randrange(20)
        st['piece'] = 'impact'
    elif part == 'build':
        if prev_part != 'build':
            st['next_drop'] = st['pal'] = _next_drop(d, st, th)   # the build previews the drop's colour
            st['var'] = d.rng.randrange(20)
        st['piece'] = 'riser'
    elif part == 'breakdown':
        st['piece'], st['pal'] = th['breakdown']
    else:
        lock = str(s.get('max_lock', '') or '').strip().lower()
        groove = th['groove']
        solo_ = {x.strip() for x in str(s.get('max_solo', '') or '').replace('+', ',').split(',') if x.strip()}
        if solo_ and 'heads' not in solo_:                   # Nov 29: the heads' own pieces mean nothing with the heads off
            groove = [g for g in groove if g not in HEAD_ONLY] or groove
        if 'rainbow' not in pals:                           # Dec 2: no rainbow palette = no rainbow pieces either
            groove = [g for g in groove if g not in ('rb_fade', 'rb_steps')] or groove
        piece = lock if (lock in groove or lock in HEAD_LAB) else _bag_pick(d, st, 'piece_bag' + ('_nh' if solo_ and 'heads' not in solo_ else ''), groove, st.get('piece'))
        if th is THEMES[''] and st.get('gpal') in pals and phrase - st.get('gpal_ph', -99) < PAL_PHRASES:
            pal = st['gpal']                                 # Nov 29 (Michael: "palettes keep changing"): a palette holds
        else:                                                # for PAL_PHRASES sections
            pw_ = pals + (['neon'] * NEON_EXTRA if (th is THEMES[''] and 'neon' in pals) else [])   # Nov 30: neon more often
            pal = _bag_pick(d, st, 'pal_bag', pw_, st.get('gpal'))
            st['gpal'], st['gpal_ph'], st['gvar'] = pal, phrase, d.rng.randrange(20)
            if pal == 'neon' and th is THEMES['']:            # Nov 30 (Michael): more pink + cyan -- weighted pair pick
                st['gvar'] = d.rng.choices(range(len(NEON_WEIGHTS)), weights=NEON_WEIGHTS)[0]
                if NEON_PREVIEW or str(s.get('max_lock', '')) == 'groove' and s.get('max_palettes') == ['neon']:
                    st['gvar'] = 0
        if piece in WATERFALLS and pal == 'rainbow' and th is THEMES['']:
            # Nov 29 (Michael): the waterfall modes are for the other palettes -- rainbow works best with the heads in sync
            others = [p_ for p_ in pals if p_ != 'rainbow'] or ['neon']
            pal = _bag_pick(d, st, 'pal_bag_wf', others, st.get('pal'))
        if piece == 'fight' and pal not in (th['pair'], 'rainbow'):
            pal = th['pair']                                 # the fight IS two colours (Nov 29: rainbow fights too)
        st['piece'], st['pal'], st['var'] = piece, pal, (st.get('gvar', 0) if th is THEMES[''] else d.rng.randrange(20))
        if th is THEMES[''] and MOMENTS:                    # Nov 30 (Michael): moments with just the Hues / heads / spots / a pair
            st['moment'] = d.rng.choice(MOMENT_SETS) if d.rng.random() < MOMENT_P else 'all'
    vp_ = vice_pair(d)
    if vp_ is not None and th is THEMES['']:                 # Dec 2 MIAMI VICE: every part of the show in the one neon pair
        st['pal'], st['var'] = 'neon', vp_                   # (calm, builds, drops + breakdowns included -- no white, no UV)
        if part == 'drop':
            st['drop_pal'] = 'neon'
        if st.get('piece') in ('deep', 'rb_fade', 'rb_steps'):
            st['piece'] = 'twinkle' if part in ('breakdown', 'calm') else 'cascade'


# ------------------------------------------------------------------------------ the frame
def max_frame(d, beats, now):
    s = d.settings()
    th = theme(d)
    st = d.__dict__.setdefault('_mx', {})
    ball_ = s.get('max_ball') if isinstance(s.get('max_ball'), dict) and s.get('max_ball') else None   # Dec 5 mirror balls
    ball_i = int(now / BALL_STEP_S) % len(BALL_STEPS) if ball_ else 0
    ball_si = int((now - BALL_HUE_LEAD) / BALL_STEP_S) % len(BALL_STEPS) if ball_ else 0   # (the spots: a beat later)
    bpb = int(s.get('beats_per_bar', 4) or 4)
    bpp = d.bars_per_phrase()
    bar = int(math.floor(beats / bpb))
    phrase = bar // bpp
    fdt = clamp(now - st['t_prev'], 0.0, 0.2) if st.get('t_prev') is not None else 0.02   # seconds since the last frame
    if st.get('t_prev') is not None and beats > st.get('b_prev', beats) and now > st['t_prev']:
        spb = (now - st['t_prev']) / (beats - st['b_prev'])
        st['spb'] = clamp(0.8 * st.get('spb', 0.5) + 0.2 * spb, 0.2, 2.0)
    st['t_prev'], st['b_prev'] = now, beats
    cnt, live = d.pocket(now)
    bn = int(math.floor(beats))
    frac = beats - bn
    if live:
        e = d._pk['a']
        ed = d._pk.get('d') or e
        kn, sn = cnt['kick'], cnt['snare']
        kick = e['kick']
    else:
        e = d.clock_hits(beats)
        ed = e
        kn = bn
        sn = (bn // bpb) * 2 + sum(1 for x in (1, 3) if x <= bn % bpb)     # the drummer's snares: 2 + 4
        kick = max(e['kick'], math.exp(-frac / 0.22))
    dk, ds = ed['kick'], ed['snare']
    sec = d.section()
    part, prog = shape(d, st, beats, now, live, sec, bpb, bar, phrase, bpp, cnt)
    st['part_prev'] = part
    plan(d, st, part, phrase)
    st['bpp'] = bpp                                          # Dec 7 DISCO: what the spots + mirror balls do right now
    st['disco_on'] = (DISCO and s.get('max_disco', True) is not False and not ball_ and not s.get('max_game')
                      and th is THEMES[''] and bool(getattr(d, 'spots_i', None)))
    _DISCO_ON[0] = st['disco_on']
    dropb0_ = beats - st.get('land_b', -1e9)
    st['disco'] = None
    if st['disco_on']:
        if part == 'drop' and 0.0 <= dropb0_ < DISCO_DROP_BARS * bpb:
            st['disco'] = 'drop'
        elif part == 'breakdown':
            st['disco'] = 'breakdown'
        elif part in ('groove', 'build') and spot_prog(phrase, part) == 'ball':
            st['disco'] = 'ball'
        elif part == 'groove' and relay_want(st, part, bar) == {'spots'}:
            st['disco'] = 'spots'
    piece, pal, var = st['piece'], st['pal'], st.get('var', 0)
    _RB_WIN[0] = (bar // HEAD_COLOUR_BARS) % len(RB) if (RB_HARMONY and th is THEMES[''] and pal == 'rainbow'
                                                           and piece not in ('fight',)) else None
    zl = d.zone_list()
    seq = fixtures(d, zl)
    n = len(seq)
    new_k = kn != st.get('kn_prev')
    new_s = sn != st.get('sn_prev')
    if new_s:
        st['snare_t'] = now
        st['snare_dir'] = -st.get('snare_dir', 1)
        if SWIVEL_SNARES:
            st['pose_i'] = st.get('pose_i', 0) + 1           # Nov 30: the snares swivel them too (call + response)
            st['swivel_t'] = now
    if new_k:
        st['kick_t'] = now                                   # Nov 30: the head NOD follows every real kick
        st['kick_str'] = clamp(e['kick']) if live else 0.25    # (demo clock: swivel on the downbeats only)
        if bn % bpb == 0 or st['kick_str'] > SWIVEL_ACCENT or st.get('part_prev') == 'drop':
            st['pose_i'] = st.get('pose_i', 0) + 1           # Nov 30: an ACCENTED kick swivels the heads to a new pose
            st['swivel_t'] = now
    st['kn_prev'], st['sn_prev'] = kn, sn
    dp_ = st.setdefault('duel_pose', [0, 0])                # Nov 30 v3: the DUEL is the drums -- Spot 1 attacks on the kicks
    dt_ = st.setdefault('duel_at', [-9.0, -9.0])            # (beats 1 + 3), Spot 2 answers on the snares
    if new_k and bn % 2 == 0 and now - dt_[0] >= DUEL_GAP_S:
        dp_[0] += 1; dt_[0] = now
    if new_s and now - dt_[1] >= DUEL_GAP_S:
        dp_[1] += 1; dt_[1] = now
    st['launches'] = st.get('launches', 0)
    # Nov 28 live with carols (Michael: "it should be audio reactive -- right now it just looks chaotic"): carols have
    # almost no kick, so the christmas theme moves on EVERY onset the analyser hears (bells, voices, snares, hats --
    # the same small transients SCATTER uses) and never on a clock while the music plays; loudness sets the level.
    soft = theme(d).get('react') == 'onsets' and live
    tr = (d._pk.get('tr') or {}) if live else {}
    tot = sum(int(tr.get(k, 0) or 0) for k in ('kick', 'snare', 'hats')) if live else bn * 2 + (1 if frac >= 0.5 else 0)
    new_any = tot != st.get('tot_prev') and now - st.get('any_t', -9.0) > 0.12
    st['tot_prev'] = tot
    if new_any:
        st['any_t'] = now
    hit_str = clamp(max(ed.get('kick', 0.0), ed.get('snare', 0.0), ed.get('hats', 0.0))) if live else 1.0
    trig_k = new_k or (soft and new_any)
    st['energy'] = st.get('energy', 0.5) + ((hit_str if live else 0.6) - st.get('energy', 0.5)) * clamp(fdt / 2.0)   # ~2 s
    st['loud'] = st.get('loud', 0.7) + ((float(d._pk.get('dyn', 1.0)) if live else 0.7) - st.get('loud', 0.7)) * clamp(fdt / 1.5)
    if th is THEMES[''] and LAMP_SMOOTH and part == 'groove' and LAMP_EVERY_KICKS > 1:
        # Nov 29 (Michael: "the Hues change colour + brightness pretty fast"): a new cascade every LAMP_EVERY_KICKS kicks
        if new_k:
            st['kick_ct'] = st.get('kick_ct', 0) + 1
        new_k = new_k and st.get('kick_ct', 0) % LAMP_EVERY_KICKS == 0
        trig_k = new_k
        new_s = new_s and st.get('kick_ct', 0) % LAMP_EVERY_KICKS == 1
    lv, cols = [0.0] * n, [None] * n
    flash_slot, white, burst, burst_rgbw = None, False, False, None
    lean_cap = None
    head_pos = {}
    max_pos = POS[(kn + sn) % 4]
    k_sp = _setting_f(s, 'max_cascade_speed', 1.0, 0.25, 4.0)      # whole wave per beat (1 = the order in 1 beat)
    if piece == 'cascade':
        if trig_k:
            st['launches'] += 1
            dr = 1 if st['launches'] % 2 else -1
            launch(st, beats, pal_col(pal, var, st['launches']), dr, 0 if dr > 0 else n - 1, n * k_sp, 1.4)
        lv, cols = cascade_levels(st, n, beats)
    elif piece == 'domino':
        if trig_k and not (soft and new_s):
            st['launches'] += 1
            launch(st, beats, pal_col(pal, var, st['launches']), 0, (n - 1) / 2.0, n * k_sp * DOM_SP, DOM_TAIL)
        if new_s:                                             # Nov 29 (Michael: "too much flicker"): slower + longer tails
            st['launches'] += 1
            c = pal_col(pal, var, st['launches'])
            launch(st, beats, c, 1, 0, n * k_sp * DOM_SP, DOM_TAIL * 0.85, key='casc2')
            launch(st, beats, c, -1, n - 1, n * k_sp * DOM_SP, DOM_TAIL * 0.85, key='casc3')
        lv, cols = cascade_levels(st, n, beats)
        for key in ('casc2', 'casc3'):
            l2, c2 = cascade_levels(st, n, beats, key)
            for k in range(n):
                if l2[k] > lv[k]:
                    lv[k], cols[k] = l2[k], c2[k]
    elif piece == 'fight':
        swap = (bar // 2) % 2
        if soft:
            if new_any:                                          # onsets take turns: team A, team B, A ...
                st['f_turn'] = 1 - st.get('f_turn', 1)
                st['fb_b' if st['f_turn'] else 'fa_b'] = beats
        else:
            if new_k:
                st['fa_b'] = beats
            if new_s:
                st['fb_b'] = beats
        for k in range(n):
            team = (k % 2) ^ swap
            b0 = st.get('fa_b' if team == 0 else 'fb_b')
            rank = k // 2
            if b0 is None:
                v = 0.0
            else:
                age = (beats - b0) - rank * 0.06                       # the hit ripples through its team
                v = 0.0 if age < 0 else math.exp(-age / 0.35)
            lv[k] = 0.06 + 0.94 * v
            if pal == 'rainbow':                                       # Nov 29: rainbow fight -- opposite colours of the
                pr = RB_FIGHT[(var + bar // 4) % len(RB_FIGHT)]       # rainbow, a new pair every 4 bars (never orange/blue)
                cols[k] = RB[pr[team]]
            else:
                cols[k] = pal_col(pal if pal in ('neon', 'xmas') else 'neon', var, team)
    elif piece == 'waterfall':
        if new_k:
            st['launches'] += 1
            launch(st, beats, pal_col(pal, var, st['launches']), 1, 0, n * k_sp * 0.75, 2.0)
        lv, cols = cascade_levels(st, n, beats)
        hk = [k for k, f in enumerate(seq) if f[0] == 'h']
        for j, k in enumerate(hk):
            ph = beats / 4.0 - j * 0.18                                # each head a little after the last
            tri = 1.0 - abs((ph % 1.0) * 2.0 - 1.0)
            head_pos[seq[k][1]] = (0.2 + 0.6 * j / max(1, len(hk) - 1), 0.25 + 0.65 * tri)
            lv[k] = max(lv[k], 0.35 + 0.65 * tri)
            cols[k] = cols[k] or pal_col(pal, var, j)
    elif piece == 'waterfall_rev':
        # Nov 29: the waterfall the other way round -- the fan wave starts at the LAST head, the lamps run back
        if new_k:
            st['launches'] += 1
            launch(st, beats, pal_col(pal, var, st['launches']), -1, n - 1, n * k_sp * 0.75, 2.0)
        lv, cols = cascade_levels(st, n, beats)
        hk = [k for k, f in enumerate(seq) if f[0] == 'h']
        for j, k in enumerate(hk):
            ph = beats / 4.0 - (len(hk) - 1 - j) * 0.18
            tri = 1.0 - abs((ph % 1.0) * 2.0 - 1.0)
            head_pos[seq[k][1]] = (0.2 + 0.6 * j / max(1, len(hk) - 1), 0.25 + 0.65 * tri)
            lv[k] = max(lv[k], 0.35 + 0.65 * tri)
            cols[k] = cols[k] or pal_col(pal, var, j)
    elif piece == 'ballyhoo':
        # Nov 29: BALLYHOO -- each head draws slow, wide figure 8s across the room; the two pairs mirror each other and
        # the second head of each pair runs a quarter behind, so the beams cross and part (fixed speed, in seconds)
        if new_k:
            st['launches'] += 1
            launch(st, beats, pal_col(pal, var, st['launches']), 1, 0, n * k_sp * 0.6, 2.5)
        lv, cols = cascade_levels(st, n, beats)
        hk = [k for k, f in enumerate(seq) if f[0] == 'h']
        for j, k in enumerate(hk):
            side = 1.0 if j % 2 == 0 else -1.0
            ph = 2 * math.pi * (now / BALLY_S + 0.25 * (j // 2))
            head_pos[seq[k][1]] = (clamp(0.5 + side * 0.3 * math.sin(ph), 0.05, 0.95), 0.45 + 0.3 * math.sin(2 * ph))
            lv[k] = max(lv[k], 0.6)
            cols[k] = cols[k] or pal_col(pal, var, j)
    elif piece in ('rb_fade', 'rb_steps'):
        # Nov 29 (Michael's favourites from the rainbow show): ALL the heads one colour, in unison --
        #   rb_fade   gliding round the whole rainbow (RBF_S seconds a lap, steady brightness)
        #   rb_steps  stepping ROY G BIV together, a step every RB_STEP_BEATS beats
        # moving together in one slow shared drift
        if new_k:
            st['launches'] += 1
            launch(st, beats, pal_col('rainbow', var, st['launches']), 1, 0, n * k_sp * 0.6, 2.5)
        lv, cols = cascade_levels(st, n, beats)
        if piece == 'rb_fade':
            import colorsys
            uc = colorsys.hsv_to_rgb((now / RBF_S) % 1.0, 1.0, 1.0)
        else:
            uc = RB[int(math.floor(beats / RB_STEP_BEATS)) % len(RB)]
        dr_ = (0.5 + 0.25 * math.sin(2 * math.pi * now / UNI_MOVE_S), 0.5 + 0.15 * math.sin(2 * math.pi * now / (0.65 * UNI_MOVE_S)))
        for j, k in enumerate(k_ for k_, f in enumerate(seq) if f[0] == 'h'):
            head_pos[seq[k][1]] = dr_
            lv[k] = 0.6
            cols[k] = uc
        for k in range(n):                                    # Nov 29: the Hues glow in the SAME colour (no clash)
            if seq[k][0] == 'l':
                cols[k] = uc
        st['uni_rgb'] = uc
    elif piece == 'handoff':
        # Nov 29 (Michael): ONE head at a time carries the light and PASSES it to the next head in the wave order by
        # sweeping toward it; the next head (already waiting in the dark, pointed back at the giver) takes it and
        # sweeps on toward the one after. Short overlap at the hand-over so it reads as one beam travelling.
        if new_k:
            st['launches'] += 1
            launch(st, beats, pal_col(pal, var, st['launches']), 1, 0, n * k_sp * 0.6, 2.5)
        lv, cols = cascade_levels(st, n, beats)
        hk = [k for k, f in enumerate(seq) if f[0] == 'h']
        m_ = max(1, len(hk))
        turn = now / HANDOFF_S
        ov = HANDOFF_FADE_S / HANDOFF_S
        for j, k in enumerate(hk):
            h_ = seq[k][1]
            mine_t = (turn - j) % m_                                  # 0..1 = this head's turn
            if mine_t < 1.0:
                w = 1.0 if mine_t >= ov / 2 else 0.5 + mine_t / ov   # (the start overlaps the giver's end)
                w = min(w, 1.0 if mine_t <= 1.0 - ov / 2 else 0.5 + (1.0 - mine_t) / ov)
            elif mine_t < 1.0 + ov / 2:
                w = 0.5 - (mine_t - 1.0) / ov                         # fading out, just after its turn
            elif mine_t > m_ - ov / 2:
                w = 0.5 - (m_ - mine_t) / ov                          # fading in, just before its turn
            else:
                w = 0.0
            aim = HANDOFF_AIMS.get(h_) or {'from': 160.0, 'to': 380.0}
            a0, a1 = float(aim['from']), float(aim['to'])
            arc = clamp(mine_t, 0.0, 1.0) if mine_t < 1.0 else (0.0 if mine_t > 1.0 + ov else 1.0)
            az_ = a0 + (a1 - a0) * (0.5 - 0.5 * math.cos(math.pi * arc))   # eases in + out
            head_pos[h_] = (clamp(az_ / 540.0, 0.0, 1.0), clamp(float(aim.get('lean', HANDOFF_LEAN)) / 80.75, 0.05, 1.0))
            st.setdefault('handoff_w', {})[h_] = clamp(w)
            lv[k] = 0.6
            cols[k] = cols[k] or pal_col(pal, var, j)
    elif piece in ('tiltwave', 'circles', 'sweep'):
        # Nov 29 head pieces (fixed speeds in seconds, steady brightness):
        #   tiltwave  every head faces the same way; a wave rolls through their TILT one head after another
        #   circles   each head traces a slow circle, a quarter behind the last -- a turning ring
        #   sweep     all four together, side to side, like searchlights
        if new_k:
            st['launches'] += 1
            launch(st, beats, pal_col(pal, var, st['launches']), 1, 0, n * k_sp * 0.6, 2.5)
        lv, cols = cascade_levels(st, n, beats)
        hk = [k for k, f in enumerate(seq) if f[0] == 'h']
        for j, k in enumerate(hk):
            if piece == 'tiltwave':
                pos_ = (0.5 + 0.08 * math.sin(2 * math.pi * now / (4 * TILTW_S)),
                        0.4 + 0.35 * math.sin(2 * math.pi * (now / TILTW_S - 0.15 * j)))
            elif piece == 'circles':
                ph = 2 * math.pi * (now / CIRCLE_S + j / 4.0)
                pos_ = (0.5 + 0.18 * math.cos(ph), 0.45 + 0.2 * math.sin(ph))
            else:
                pos_ = (0.5 + 0.35 * math.sin(2 * math.pi * now / SWEEP_S), 0.55)
            head_pos[seq[k][1]] = (clamp(pos_[0], 0.05, 0.95), clamp(pos_[1], 0.1, 0.9))
            lv[k] = max(lv[k], 0.6)
            cols[k] = cols[k] or pal_col(pal, var, j)
    elif piece == 'curtain':
        # Nov 29: MIRROR FAN -- the heads in two mirrored pairs (outer + inner) open out from the middle and close
        # again like curtains, once every CURTAIN_S seconds (fixed speed); the beams rise as they open
        if new_k:
            st['launches'] += 1
            launch(st, beats, pal_col(pal, var, st['launches']), 0, (n - 1) / 2.0, n * k_sp * 0.6, 2.5)
        lv, cols = cascade_levels(st, n, beats)
        hk = [k for k, f in enumerate(seq) if f[0] == 'h']
        m_ = len(hk)
        opn = 1.0 - abs(((now / CURTAIN_S) % 1.0) * 2.0 - 1.0)   # 0 closed .. 1 open -- in SECONDS, so the speed never follows the BPM
        for j, k in enumerate(hk):
            side = -1.0 if j < m_ / 2.0 else 1.0
            rank = abs(j - (m_ - 1) / 2.0) / max(0.5, (m_ - 1) / 2.0)        # 0 inner .. 1 outer
            u_ = 0.5 + side * (0.04 + 0.34 * opn * (0.5 + 0.5 * rank))
            head_pos[seq[k][1]] = (clamp(u_, 0.05, 0.95), 0.3 + 0.5 * opn)
            lv[k] = max(lv[k], 0.6)
            cols[k] = cols[k] or pal_col(pal, var, j)
    elif piece == 'snowfall':
        # Nov 28 (Christmas): white flakes settle on the fixtures -- a couple every 8th, more on the hats -- each one
        # melting away slowly over the palette's colour; the heads' beams drift DOWN like falling snow over 2 bars
        fl = st.setdefault('flakes', {})
        if soft:                                                 # the music's onsets drop the flakes
            if new_any:
                for _ in range(1 + int(2 * hit_str)):
                    fl[d.rng.randrange(n)] = beats
        else:
            slot = int(math.floor(beats * 2))
            if slot != st.get('snow_slot'):
                st['snow_slot'] = slot
                for _ in range(1 + (1 if (live and ed.get('hats', 0) > 0.5) else 0) + (1 if new_k else 0)):
                    fl[d.rng.randrange(n)] = beats
        for k in range(n):
            b0 = fl.get(k)
            v = math.exp(-(beats - b0) / 0.7) if b0 is not None and beats >= b0 else 0.0
            lv[k] = 0.14 + 0.86 * v
            cols[k] = WHITE if v > 0.35 else pal_col(pal, var, k)
        hk = [k for k, f in enumerate(seq) if f[0] == 'h']
        fall = (beats % (2.0 * bpb)) / (2.0 * bpb)
        for j, k in enumerate(hk):
            head_pos[seq[k][1]] = (0.2 + 0.6 * j / max(1, len(hk) - 1), 0.12 + 0.7 * ((fall + 0.15 * j) % 1.0))
    elif piece == 'twinkle':
        # Nov 28 (Christmas): every fixture twinkles on its own -- a soft rise, a slow fade, a new colour each time;
        # breakdowns twinkle a little faster, the calm December look slower and dimmer
        tw = st.setdefault('tw', {})
        rate = 0.35 if part == 'calm' else 0.05 if soft else 0.9   # background twinkles per fixture per second
        if soft and new_any:                                     # each onset lights one or two resting lights
            idle = [k for k in range(n) if k not in tw or now - tw[k][0] > 0.8]
            d.rng.shuffle(idle)
            for k in idle[:1 + int(hit_str > 0.6)]:
                tw[k] = (now, d.rng.randrange(8))
        for k in range(n):
            if k not in tw or now - tw[k][0] > 1.6:
                if d.rng.random() < rate * fdt:
                    tw[k] = (now, d.rng.randrange(8))
            t0, ci = tw.get(k, (-99.0, 0))
            a = now - t0
            v = (a / 0.35) if a < 0.35 else math.exp(-(a - 0.35) / 0.5) if a < 4.0 else 0.0
            lv[k] = 0.16 + 0.84 * clamp(v)
            cols[k] = pal_col(pal, var, ci)
    elif piece == 'riser':
        interval = 1.0 if prog < 0.4 else 0.5 if prog < 0.75 else 0.25
        slot = int(math.floor(beats / interval))
        if slot != st.get('riser_slot'):
            st['riser_slot'] = slot
            st['launches'] += 1
            dr = 1 if st['launches'] % 2 else -1
            launch(st, beats, pal_col(pal, var, 0), dr, 0 if dr > 0 else n - 1, n / max(0.25, interval), 1.6 + 2.0 * prog)
        lv, cols = cascade_levels(st, n, beats)
        fill = 0.08 + 0.55 * prog                                    # the room fills up
        lv = [max(x, fill) for x in lv]
        cols = [c or pal_col(pal, var, 0) for c in cols]
        lean_cap = 0.42 * (1.0 - 0.6 * prog)                         # the heads gather toward the ceiling
        low = theme(d).get('strobe') == 'low'
        if prog >= (0.6 if low else 0.25):
            flash_slot = ('b', int(math.floor(beats)) if low else slot)
            white = (prog >= 0.8 or pal in WHITE_PALS) and vice_pair(d) is None   # Dec 2: Miami Vice never goes white
        if st.get('inhale'):
            lv, flash_slot = [0.0] * n, None                         # the inhale: black, then the drop
    elif piece == 'impact':
        land_t = st.get('land_t', now)
        since_b = beats - st.get('land_b', beats)
        low = theme(d).get('strobe') == 'low'
        burst = 0.0 <= now - land_t < (1.0 if low else 2.0)
        if new_k or st.get('landed'):
            st['landed'] = False
            st['launches'] += 1
            dr = 1 if st['launches'] % 2 else -1
            launch(st, beats, pal_col(pal, var, st['launches']), dr, 0 if dr > 0 else n - 1, 2.0 * n * k_sp, 1.2)
        lv, cols = cascade_levels(st, n, beats)
        flash = max(dk, 0.7 * ds) if live else max(e['kick'], 0.7 * e['snare'], math.exp(-frac / 0.18))
        c0 = pal_col(pal, var, kn)
        for k in range(n):
            base = 0.04 + 0.96 * flash
            if base > lv[k]:
                lv[k], cols[k] = base, cols[k] or c0
        lean_cap = 0.42
        if burst:
            q = int(math.floor(beats * 4))
            c_ = pal_col(pal, var, q // 2)
            burst_rgbw = (0.0, 0.0, 0.0, 1.0) if (q % 2 or is_white(c_)) else (c_[0], c_[1], c_[2], 0.0)
        elif low:
            flash_slot = ('bar', bar) if since_b < 4 * bpb else None    # low: one hit a bar, first 4 bars only
        elif since_b < 4 * bpb:
            flash_slot = ('k', kn)
        else:
            flash_slot = ('s', sn)
        white = pal in WHITE_PALS
    else:                                                           # DEEP: UV + purple, the room breathes
        slot = int(math.floor(beats / 2.0))
        if slot != st.get('deep_slot'):
            st['deep_slot'] = slot
            st['launches'] += 1
            dr = 1 if st['launches'] % 2 else -1
            launch(st, beats, pal_col('uv', 0, st['launches']), dr, 0 if dr > 0 else n - 1, n / 8.0, 3.0)
        lv, cols = cascade_levels(st, n, beats)
        br = 0.5 - 0.5 * math.cos(2 * math.pi * beats / (4.0 * bpb))
        lv = [0.12 + 0.3 * br + 0.58 * x for x in lv]
        cols = [c or pal_col('uv', 0, 0) for c in cols]
    # one strobe hit = a new id on every slot change (hub_dmx flashes a head once per id, rate-limited)
    if flash_slot is not None and flash_slot != st.get('flash_slot'):
        st['flash_slot'] = flash_slot
        st['flash_n'] = st.get('flash_n', 0) + 1
    hit = st.get('flash_n', 0) if flash_slot is not None else None
    # ------------------------------------------------------------------ build the frame
    dyn = 0.3 + 0.7 * d._pk.get('dyn', 1.0) if (live and (part == 'groove' or soft)) else 1.0
    if part == 'calm':
        dyn = _setting_f(s, 'max_calm_level', 0.6, 0.1, 1.0)   # an evening glow, not a show
        hit = None
    zout, hs, spots = [], {}, {}
    mine = th is THEMES['']                                  # (the Christmas show stays exactly as approved)
    for k, (kind, key, chans) in enumerate(seq):
        c = cols[k] or pal_col(pal, var, k)
        v = clamp(lv[k] * dyn)
        if kind == 'l':
            if mine and LAMP_SMOOTH and part != 'calm' and not st.get('inhale'):   # (the build's black beat stays black)
                # Nov 29 (Michael: "the Hues are too flickery"): every lamp swells up quickly and fades down slowly,
                # never below a floor -- the cascades become travelling glows, not blinks
                ls_ = st.setdefault('lamp_s', {})
                pv = ls_.get(key, v)
                tc = LAMP_RISE_S if v > pv else (LAMP_FALL_S if part in ('groove', 'breakdown') else LAMP_FALL_HOT_S)
                pv += (v - pv) * (1.0 - math.exp(-fdt / tc))
                ls_[key] = pv
                ld_ = st.get('loud', 0.7)                     # Nov 30: the Hues follow the song's LOUDNESS (slowly) --
                fl_ = (LAMP_FLOOR if part in ('groove', 'breakdown') else LAMP_FLOOR_HOT) * (0.45 + 0.55 * ld_)   # a quiet verse
                v = max(fl_, pv * (0.5 + 0.5 * ld_)) if v > 0.0 or pv > 0.02 else 0.0   # glows low, the drop fills the room
            if mine and LAMP_SMOOTH and part == 'groove' and piece not in ('fight', 'rb_fade', 'rb_steps', 'twinkle'):
                lj_ = sum(1 for f in seq[:k] if f[0] == 'l')     # Nov 29: the Hues hold their colours for HEAD_COLOUR_BARS
                c = pal_col(pal, var, bar // HEAD_COLOUR_BARS + lj_)   # bars, in step with the heads -- no clash
            if mine and tuple(c) == GREEN:                   # Nov 29 (Michael): the Hues keep their previous greens
                c = HUE_GREENS.get(pal, GREEN)
            zo_ = dict(id='L:' + str(key), level=v, rgb=c, channels=chans)
            if is_white(c):
                zo_['white'] = True                          # (the lamps would otherwise push white to a pastel)
            zout.append(zo_)
        elif kind == 'h':
            if key in head_pos:
                u, ln = head_pos[key]
            elif mine and HEAD_STEADY and SWIVEL and part in ('groove', 'drop'):
                # Nov 30 (Michael: "snappy swivels ... bounce to the groove"): pieces without their own head moves
                # HOLD a pose, then SWIVEL snappily to the next one on each accented kick; the pairs mirror each other
                hj_ = sorted(d.heads_i).index(key) if key in d.heads_i else 0
                pu_, pl_ = SWIVEL_POSES[st.get('pose_i', 0) % len(SWIVEL_POSES)]
                u = pu_ if hj_ % 2 == 0 else 1.0 - pu_
                ln = pl_ + (0.06 if hj_ >= 2 else 0.0)
                swiv_ = 0.0 <= now - st.get('swivel_t', -9.0) < 0.45
            elif mine and HEAD_STEADY and part == 'groove':
                # Nov 29 (Michael: "heads moving too fast"): pieces without their own head moves = a slow shared drift,
                # each head a quarter behind the last (no jumping on the hits)
                hj_ = sorted(d.heads_i).index(key) if key in d.heads_i else 0
                dsec_ = DRIFT_S * (1.6 - 0.9 * clamp(st.get('energy', 0.5)))   # Nov 30: louder = livelier drift
                u = 0.5 + 0.25 * math.sin(2 * math.pi * (now / dsec_ + 0.25 * hj_))
                ln = 0.45 + 0.15 * math.sin(2 * math.pi * (now / (0.6 * dsec_) + 0.25 * hj_))
            elif lean_cap is not None:
                u, ln = LOW[(kn + sn + key) % 4]
                ln = min(ln, lean_cap)
                if piece == 'riser':
                    u = 0.5 + (u - 0.5) * (1.0 - prog)
            else:
                u, ln = max_pos if (key + kn) % 2 == 0 else POS[(kn + sn + 2) % 4]
            hv = clamp(max(v, 0.3 + 0.7 * max(dk, ds)) if v > 0.05 else v)
            if part == 'calm' or piece in ('twinkle', 'snowfall'):
                hv = v                                       # soft pieces: no punch on the drums
            if part == 'calm':
                u, ln = 0.5, 0.1                             # calm: beams straight up, still
            fk = 1.0
            if mine and HEAD_COLOUR_STEP and piece not in ('fight', 'deep', 'twinkle', 'snowfall', 'rb_fade', 'rb_steps'):
                # Nov 29 (Michael: "very quick colour changes ... distracting"): the heads step colour once a bar
                # (each head one colour along from the last), dipping through dark -- the beat lives in movement
                hj = sorted(d.heads_i).index(key) if key in d.heads_i else 0
                if piece == 'curtain':                        # Nov 29: a new colour each time the curtain is CLOSED
                    step_ = int(math.floor(now / CURTAIN_S))
                else:                                         # ... else every HEAD_COLOUR_BARS bars
                    step_ = bar // HEAD_COLOUR_BARS
                c = pal_col(pal, var, step_ + (0 if pal == 'rainbow' else hj))   # rainbow = all heads in sync
            if mine and HEAD_STEADY:
                hv = HEAD_LEVEL * (dyn if part == 'calm' else 1.0) * (st.get('handoff_w', {}).get(key, 1.0) if piece == 'handoff' else 1.0)   # Nov 29 (Michael: intensity changes = HEADACHES): steady
            elif mine:                                       # brightness -- only pan, tilt + colour follow the music
                hv *= HEAD_LEVEL
            if mine and HEAD_NOD and part in ('groove', 'build', 'drop') and piece not in ('handoff',):
                # Nov 30 (Michael: "we've had better audio-reactive shows"): every kick DIPS the beams a few degrees and
                # they ease back -- the rig bounces with the drums at a steady brightness (bigger in drops)
                ka_ = now - st.get('kick_t', -9.0)
                if 0.0 <= ka_ < 0.8:
                    nd_ = NOD_DEG * (1.6 if part == 'drop' else 1.0) * (0.5 + 0.5 * st.get('kick_str', 0.8))
                    ln = clamp(ln + nd_ / 80.75 * math.exp(-ka_ / NOD_EASE_S), 0.05, 0.95)
                sa_ = now - st.get('snare_t', -9.0)              # ... and every snare NUDGES them sideways, alternating
                if 0.0 <= sa_ < 0.8:
                    u = clamp(u + st.get('snare_dir', 1) * SNARE_PAN_DEG / 540.0 * math.exp(-sa_ / NOD_EASE_S), 0.02, 0.98)
            if mine and NO_ORANGE_HEADS:
                c = no_orange(c, _RB_WIN[0])                 # Nov 29: the heads don't do orange well
            cv = dict(level=hv, u=u, lean=ln, rgb=c, fast=(HEAD_FAST or not mine) and part != 'calm')
            if mine and SWIVEL and key not in head_pos and part in ('groove', 'drop') and 0.0 <= now - st.get('swivel_t', -9.0) < 0.45:
                cv['fast'] = True                            # the swivel itself is quick; the hold is still
                if SWIVEL_SNAP:
                    cv['snap'] = True                        # Nov 30 ("not as much as I know they're capable of"): full motor speed
            if is_white(c):
                cv['wbody'] = True                           # hub_dmx: the head's white LED, not a pastel
            if hit is not None and (HEAD_STROBE or not mine):
                cv['flash'], cv['white'] = hit, white
            hs[key] = cv
        else:
            if piece == 'deep':
                aim = UV_AIMS.get(key, {'az': 180, 'lean': 50})
                spots[key] = dict(level=0.85, fx=dict(hold=dict(aim, drift=0), hold_when='always', hold_head=key, uv=1.0,
                                                      uv_only=True, uv_steady=True, gobo=0, focus=128))
                continue
            uv = 0.6 if pal == 'uv' else 0.0
            gl_ = gobos_for(d)
            gb = gobo_test(now)
            sc_ = c
            if mine and SPOT_STEADY and piece not in ('fight',):
                # Nov 29 (Michael: "working together, not against each other"): each spot wears the colour of the Hue
                # lamp just before it in the wave order -- the same colour, changing on the same bars
                lj_ = max(0, sum(1 for f in seq[:k] if f[0] == 'l') - 1)
                sc_ = pal_col(pal, var, (phrase * 4 if SPOT_COLOUR_BY_PHRASE else bar // HEAD_COLOUR_BARS) + lj_)   # (Nov 30: a whole section)
                if piece in ('rb_fade', 'rb_steps') and st.get('uni_rgb'):
                    sc_ = st['uni_rgb']                      # the unison rainbow: spots in the same colour too

            if OPEN_PRIMARY and mine and gb is None:
                # Nov 29 (Michael: "circles primarily, the gobos as flourishes / accents"): open circles all the way,
                # and in every other section the LAST 2 BARS flash up one gobo (taking turns) as a flourish
                pats_ = [g_ for g_ in GOBOS if g_ != 5] or [5]
                bar_in_ = bar - phrase * bpp
                flour_ = phrase % 2 == 1 and bar_in_ >= bpp - FLOURISH_BARS and part in ('groove', 'drop')
                gl_ = [pats_[(phrase // 2) % len(pats_)]] if flour_ else [5]
                sty_ = spot_prog(phrase, part) if SPOT_PROG else 'h'
                if SPOT_PROG:
                    gl_ = [5]                                 # Nov 30 ("switchy"): no flourishes; circles in 'h' + duels
                if sty_ in ('v', 'x'):                        # Nov 30: these sweeps wear a SPINNING gobo the whole block
                    gl_ = [pats_[(phrase // (2 * max(1, SPOT_PROG_PHRASES))) % len(pats_)]]
            fx = dict(gobo=gb if gb is not None else (gl_[phrase % len(gl_)] if piece != 'riser' else 0),   # not on every hit
                      color=0 if white else slot_for(sc_),
                      gobo_rot=0, uv=uv, uv_only=False, breathe=0,
                      focus=90 if piece == 'riser' else 150)
            if mine and SPOT_STEADY and part != 'calm':
                # Nov 29 (Michael loved both): the gobo SPINS -- slow in grooves, faster in drops, the direction flipping
                # every section; in rainbow sections the colour wheel SCROLLS slowly through all its colours
                cw_ = phrase % 2 == 0
                fast_ = part == 'drop'
                en_ = clamp(st.get('energy', 0.5)) if part != 'breakdown' else 0.0   # Nov 30: the spin follows the energy
                if fast_:
                    en_ = max(en_, 0.8)
                fx['gobo_rot'] = int(round(ROT_CW_SLOW + (ROT_CW_FAST - ROT_CW_SLOW) * en_)) if cw_ else \
                    int(round(ROT_CCW_SLOW + (ROT_CCW_FAST - ROT_CCW_SLOW) * en_))
                fx['scan'] = dict(period=SCAN_SLOW_S - (SCAN_SLOW_S - SCAN_FAST_S) * en_)   # ... and so does the sweep
                if SPOT_PROG and OPEN_PRIMARY and SPOT_BEAT_AIM and key in SPOT_GEOM:
                    sty_ = spot_prog(phrase, part)
                    g_ = SPOT_GEOM[key]
                    j_ = 0 if key == min(d.spots_i) else 1
                    lo_, hi_ = g_['lo'], g_['hi']
                    ka_ = now - st.get('kick_t', -9.0)
                    pop_ = SPOT_KICK_POP * math.exp(-ka_ / 0.18) if 0.0 <= ka_ < 0.9 else 0.0
                    vi_ = phrase // (2 * max(1, SPOT_PROG_PHRASES))
                    if sty_ == 'duel':
                        # every kick on 1 + 3 Spot 1 strikes to a new place in the room, every snare Spot 2 answers --
                        # flat out, low on the walls; each wears one colour of the pair; the last bar they CLASH
                        rng_ = st.get('duel_pose', [0, 0])[j_]
                        if bar % bpp == bpp - 1 and key in DUEL_CLASH:
                            az_, ln_ = DUEL_CLASH[key]
                        else:
                            fr_ = ((rng_ * 0.618034 + 0.31 * j_) % 1.0) * 2.0 - 1.0   # golden-ratio walk: always a big jump
                            az_ = g_['c'] + g_['amp'] * fr_
                            ln_ = hi_ - (hi_ - lo_) * 0.25 * ((rng_ * 0.381966) % 1.0)
                        spd_ = SPOT_HIT_DEG_S
                        fx.update(no_sync=True, gobo=5, gobo_rot=0)
                        if not white:
                            fx['color'] = slot_for(pal_col(pal, var, 4 * (phrase // 2) + j_))
                    else:
                        # Nov 30 v4 (Michael: "too fast and aggressive ... only horizontal, not vertical at all"): one
                        # crossing every SPOT_CROSS_BARS bars (pausing on the downbeat), and the tilt ALWAYS moves too --
                        # 'h' = a WAVE (one rise + fall per bar while it crosses), 'x' = an ARC (up over the middle, down
                        # at the ends), 'v' = mostly up + down (one rise + fall per bar, a short drift side to side)
                        sw_ = _swing(beats / (2.0 * SPOT_CROSS_BARS * bpb) + 0.5 * j_, 0.15)
                        if SPOT_TURNS and part in ('groove', 'build'):
                            # its own turn: ONE crossing from wherever it parked last time to the other side
                            tid_ = bar // max(1, SPOT_TURN_BARS)
                            tr_ = st.setdefault('sturn', {}).setdefault(key, {'tid': None, 'from': -1.0, 'last': -1.0})
                            if spot_turn_on(j_, part, bar) and 'spots' in relay_want(st, part, bar):
                                if tr_['tid'] != tid_:
                                    tr_['tid'], tr_['from'] = tid_, (1.0 if tr_['last'] > 0 else -1.0)
                                pt_ = clamp((beats - tid_ * SPOT_TURN_BARS * bpb) / (0.9 * SPOT_TURN_BARS * bpb))
                                sw_ = tr_['from'] * (1.0 - 2.0 * pt_ * pt_ * (3.0 - 2.0 * pt_))
                                tr_['last'] = sw_
                            else:
                                sw_ = tr_['last']                # (dark: parked where its turn ended)
                        wave_ = 0.5 + 0.5 * math.cos(2 * math.pi * (beats / bpb + 0.5 * j_))   # 1 = low on the downbeat
                        if sty_ == 'v':
                            az_ = g_['v'][vi_ % len(g_['v'])] + 25.0 * sw_
                            tl_ = wave_
                        elif sty_ == 'x':
                            az_ = g_['c'] + g_['amp'] * sw_
                            tl_ = abs(sw_)
                        else:
                            az_ = g_['c'] + g_['amp'] * sw_
                            tl_ = wave_
                        ln_ = lo_ + (hi_ - lo_) * tl_
                        pop_ = 0.0                               # (no kick pops on the sweeps -- smooth)
                        spd_ = SPOT_TRACK_DEG_S
                    if sty_ != 'duel' or not (bar % bpp == bpp - 1 and key in DUEL_CLASH):
                        ln_ = _spot_cap(g_, az_, clamp(ln_ - pop_, lo_, hi_))
                    fx['scan'] = False
                    fx.update(hold=dict(az=az_ % 360.0, pan=clamp(az_, 0.0, 540.0), lean=ln_, drift=0, deg_s=spd_),
                              hold_when='always', hold_head=key)
                elif SPOT_PROG and OPEN_PRIMARY:
                    sty_ = spot_prog(phrase, part)
                    fx['scan'].update(style=sty_, deg_s=180.0, tilt_s=TILT_SLOW_S - (TILT_SLOW_S - TILT_FAST_S) * en_,
                                      v_i=phrase // (2 * max(1, SPOT_PROG_PHRASES)))
                    if sty_ == 'duel':
                        # Nov 30 (Michael: "duels / battles with the pair of spots as the centerpiece"): every 2 beats one
                        # spot ATTACKS -- a fast swing to a new place in the room -- while the other holds its ground;
                        # each wears one colour of the pair; the last bar of the section both beams CLASH on the tapestry
                        j_ = 0 if key == min(d.spots_i) else 1
                        poses_ = DUEL_POSES.get(key) or [(180.0, 45.0)]
                        if bar % bpp == bpp - 1 and key in DUEL_CLASH:
                            az_, ln_ = DUEL_CLASH[key]
                        else:
                            az_, ln_ = poses_[st.get('duel_pose', [0, 0])[j_] % len(poses_)]
                        fx['scan'] = False
                        fx.update(hold=dict(az=az_ % 360.0, pan=az_, lean=ln_, drift=0, deg_s=DUEL_DEG_S), hold_when='always', hold_head=key,
                                  no_sync=True, gobo=5, gobo_rot=0)
                        if not white:
                            fx['color'] = slot_for(pal_col(pal, var, 4 * (phrase // 2) + j_))
                if SCROLL_IN_RAINBOW and pal == 'rainbow' and piece != 'fight' and not white:
                    fx['color'] = WHEEL_SCROLL
                if piece == 'riser':
                    fx['focus'] = int(90 + 60 * clamp(prog))    # a light touch: the pattern sharpens through the build
            if s.get('spot_scan', True) and part != 'calm' and not isinstance(fx.get('scan'), dict) and not fx.get('hold'):
                fx['scan'] = True
            sp = dict(level=clamp(max(v, 0.3 + 0.7 * max(dk, ds)) if v > 0.05 else v), fx=fx)
            if part == 'calm' or piece in ('twinkle', 'snowfall'):
                sp['level'] = v
            if mine and SPOT_STEADY:
                sp['level'] = SPOT_LEVEL * (dyn if part == 'calm' else 1.0)   # Nov 29: steady -- the gobos get their moment
            st_ = spot_test(now)
            if gb is not None or st_ is not None:            # the gobo / feature check: both spots on, steady
                sp['level'], fx['color'], fx['scan'] = 0.85, 0, False
                for k_ in ('gobo', 'gobo_rot', 'color', 'focus'):
                    if st_ and st_.get(k_) is not None:
                        fx[k_] = int(st_[k_])
                aim_ = UV_AIMS.get(key)                       # Nov 29: held on the UV tapestry -- never straight up into the fan
                if aim_:
                    fx.update(hold=dict(aim_, drift=0), hold_when='always', hold_head=key)
            if hit is not None and (not mine or not SPOT_STEADY):
                sp['flash'], sp['white'] = hit, white
            if mine and ball_ and (str(key) in ball_ or key in ball_):
                fx['color'] = BALL_STEPS[ball_si][0]          # Dec 5: the mirror-ball colour step
            snap_ = mine and st.get('disco') and key in BALL_AIMS and not white
            if snap_:                                         # Dec 7 (Michael: "SNAP colours on the disco balls on the beat"):
                spb_ = st.get('spb', 0.5)                     # the pair's colours trade every bar (every 2 when it's fast),
                ev_ = 0.5 if spb_ >= 0.6 else 1 if bpb * spb_ >= 1.6 else 2   # maximalist: every 2 BEATS when the tempo allows (<=100 bpm)
                k_ = int(int((beats + SNAP_LEAD_S / max(0.05, spb_)) / (bpb * ev_)))   # so the new colour lands ON the beat
                jj_ = 0 if key == min(d.spots_i) else 1
                fx['color'] = slot_for(pal_col(pal, var, k_ + jj_))
            if mine and SPOT_STEADY and WHEEL_DIP_S > 0 and st_ is None and gb is None:
                # Nov 29 (Michael: "yellow flashing between colours"): the colour wheel physically passes the colours in
                # between (pink -> blue crosses yellow + green). The node won't do the fixture's own "blackout with colour
                # change", so the spot dips dark while its wheel travels: fade out, move, fade back in.
                wh = st.setdefault('wheel', {}).setdefault(key, {'shown': fx.get('color'), 't0': -99.0, 'to': fx.get('color')})
                want_ = fx.get('color')
                if want_ != wh['to']:
                    wh['to'], wh['t0'] = want_, now
                    try:                                      # Dec 7: a snap = a short gap sized to the wheel's travel
                        wh['trav'] = SNAP_TRAV_BASE + SNAP_TRAV_STEP * abs(int(want_) - int(wh['shown'])) / 15.0
                    except (TypeError, ValueError):
                        wh['trav'] = WHEEL_TRAVEL_S
                    wh['snap'] = bool(snap_)
                dip_s_, trav_s_ = (SNAP_DIP_S, wh.get('trav', WHEEL_TRAVEL_S)) if wh.get('snap') else (WHEEL_DIP_S, WHEEL_TRAVEL_S)
                el_ = now - wh['t0']
                if el_ < dip_s_:                              # fading out on the OLD colour
                    fx['color'] = wh['shown']
                    sp['level'] *= 1.0 - el_ / dip_s_
                elif el_ < dip_s_ + trav_s_:                  # dark while the wheel turns
                    fx['color'] = wh['to']
                    sp['level'] = 0.0
                elif el_ < 2 * dip_s_ + trav_s_:              # fading back in on the NEW colour
                    fx['color'] = wh['to']
                    sp['level'] *= (el_ - dip_s_ - trav_s_) / dip_s_
                    wh['shown'] = wh['to']
                else:
                    wh['shown'] = wh['to']
                sp['settled'] = el_ >= 2 * dip_s_ + trav_s_
            spots[key] = sp
    # Nov 29 (Michael: "Behind Desk is not being involved"): lamps OUTSIDE the wave order hold the phrase's base colour
    # as a background wash that swells with the room -- and goes black with it (the build's black beat stays black)
    in_wave = {key for kind, key, _ in seq if kind == 'l'}
    extra = {}
    for ch, val in (getattr(d, 'lamp_xy', None) or {}).items():
        nm = val[2] if isinstance(val, (tuple, list)) and len(val) > 2 else None
        if nm and nm not in in_wave:
            extra.setdefault(nm, []).append(ch)
    if extra:
        mx_ = (max(lv) if lv else 0.0) * dyn
        avg = sum(lv) / max(1, len(lv))
        base_c = pal_col('uv' if piece == 'deep' else pal, var, 0)
        wv = 0.0 if mx_ < 0.02 else clamp((0.15 + 0.7 * avg) * dyn)
        for nm in sorted(extra):
            zo_ = dict(id='L:' + nm, level=wv, rgb=base_c, channels=extra[nm], wash=True)
            if is_white(base_c):
                zo_['white'] = True
            zout.append(zo_)
    for h in d.heads_i:
        hs.setdefault(h, dict(level=0.0, lean=0.5, u=0.5, rgb=pal_col(pal, var, 0)))
    for i in d.spots_i:
        spots.setdefault(i, dict(level=0.0, fx=dict(gobo=0, color=slot_for(pal_col(pal, var, 0)), uv=0, uv_only=False)))
    if gobo_test(now) is not None or spot_test(now) is not None:   # Nov 29 (Michael): the gobo / feature check = ONLY the spots
        for zo_ in zout:
            zo_['level'] = 0.0
        for cv_ in hs.values():
            cv_['level'] = 0.0
            cv_.pop('flash', None)
    if mine and s.get('max_game'):
        pk_ = getattr(d, '_pk', None) or {}
        a_ = pk_.get('a') or {}
        hit_ = max(float(a_.get('kick', 0.0)), 0.85 * float(a_.get('snare', 0.0)), 0.4 * float(a_.get('hats', 0.0)))
        dyn_ = float(pk_.get('dyn', 1.0))
        hit_ *= 0.4 + 0.6 * dyn_                               # loud moments (explosions) swell more than quiet ones
        gp_ = st.get('gpulse', 0.0)
        gp_ += (hit_ - gp_) * clamp(fdt / (GAME_RISE_S if hit_ > gp_ else GAME_FALL_S))
        st['gpulse'] = gp_
        for zo_ in zout:
            zo_['level'] = GAME_BASE + (GAME_LAMP_MAX - GAME_BASE) * gp_
            zo_.pop('flash', None)
        hl_ = clamp((gp_ - GAME_HEAD_AT) / (1.0 - GAME_HEAD_AT))
        for cv_ in hs.values():
            cv_['level'] = HEAD_LEVEL * (GAME_HEAD_BASE + (1.0 - GAME_HEAD_BASE) * hl_)
            cv_.pop('flash', None)
        sl_ = clamp((gp_ - GAME_SPOT_AT) / (1.0 - GAME_SPOT_AT))
        for sp_ in spots.values():
            sp_['level'] = SPOT_LEVEL * (GAME_SPOT_BASE + (1.0 - GAME_SPOT_BASE) * sl_)
            sp_.pop('flash', None)
    if mine and (MOMENTS or RELAY) and not s.get('max_game') and not ball_:   # (gaming / mirror balls: no relay)
        want_ = relay_want(st, part, bar)
        mf_ = st.setdefault('mfade', {'lamps': 1.0, 'heads': 1.0, 'spots': 1.0})
        fs_ = RELAY_FADE_S if (RELAY and part in ('groove', 'build')) else MOMENT_FADE_S
        for t_ in mf_:                                        # each fixture type fades in / out
            mf_[t_] += clamp((1.0 if t_ in want_ else 0.0) - mf_[t_], -fdt / fs_, fdt / fs_)   # (linear: really dark in time)
        for zo_ in zout:
            zo_['level'] *= mf_['lamps']
        for cv_ in hs.values():
            cv_['level'] *= mf_['heads']
        for sp_ in spots.values():
            sp_['level'] *= mf_['spots']
    if mine and SPOT_TURNS and d.spots_i and not ball_ and st.get('disco') not in ('ball',):
        tf_ = st.setdefault('tfade', {})
        for key, sp_ in spots.items():
            j_ = 0 if key == min(d.spots_i) else 1
            on_ = spot_turn_on(j_, part, bar)
            tf_[key] = tf_.get(key, 1.0) + clamp((1.0 if on_ else 0.0) - tf_.get(key, 1.0), -fdt / SPOT_TURN_FADE_S, fdt / SPOT_TURN_FADE_S)
            sp_['level'] *= tf_[key]
            if not on_:
                sp_.setdefault('fx', {})['freeze'] = True    # the resting spot: dark + still
    disco_ = mine and DISCO and s.get('max_disco', True) is not False and not ball_ and not s.get('max_game') and d.spots_i
    if disco_:
        mode_ = st.get('disco')
        if mode_:
            en_ = clamp(st.get('energy', 0.5))
            rot_ = 235 if mode_ == 'drop' else 205 + int(round(28 * en_)) if mode_ in ('spots', 'ball') else 200   # maximalist: faster
            kt_ = now - st.get('kick_t', -9.0)
            swell_ = 0.8 + 0.2 * math.exp(-kt_ / 0.25) if 0.0 <= kt_ < 1.5 else 0.8
            dr_s = max(3.0, 1.0 * bpb * st.get('spb', 0.5))          # maximalist: one sweep across the ball per bar
            for key, sp_ in spots.items():
                aims_ = BALL_AIMS.get(key) or {}
                if not aims_:
                    continue
                j_ = 0 if key == min(d.spots_i) else 1
                if mode_ == 'drop':
                    ball_n = 'ufo' if 'ufo' in aims_ else next(iter(aims_))
                elif mode_ == 'breakdown':
                    ball_n = 'moon' if 'moon' in aims_ else 'ufo'
                elif mode_ == 'ball':                         # Spot 1: moon one block, the UFO (with Spot 2) the next
                    ball_n = ('moon' if (phrase // max(1, 2 * SPOT_PROG_PHRASES)) % 2 == 0 else 'ufo') if 'moon' in aims_ else 'ufo'
                else:                                         # spots-only bars: Spot 1 alternates moon / UFO turn by turn
                    ball_n = ('moon' if (bar // max(1, RELAY_BARS * len(RELAY_SETS))) % 2 == 0 else 'ufo') if 'moon' in aims_ else 'ufo'
                if j_ == 1 and mode_ != 'drop' and 'moon' in aims_ and 'ufo' in aims_:
                    ball_n = 'ufo' if ball_n == 'moon' else 'moon'    # Dec 12: Spot 2 reaches both now -> the other ball
                az_, ln_ = aims_.get(ball_n, next(iter(aims_.values())))
                fx_ = sp_.setdefault('fx', {})
                fx_.update(scan=False, hold=dict(az=az_ % 360.0, lean=ln_, drift=DISCO_DRIFT, drift_s=dr_s + 0.5 * j_, deg_s=200.0),
                           hold_when='always', hold_head=key, gobo=BALL_GOBO, gobo_rot=rot_, focus=BALL_FOCUS, uv=0, uv_only=False)
                if mode_ in ('breakdown', 'drop', 'ball'):
                    fx_.pop('freeze', None)
                    if sp_.get('settled', True):
                        sp_['level'] = max(sp_.get('level', 0.0), SPOT_LEVEL * (0.8 if mode_ == 'breakdown' else 1.0))
                sp_['level'] = sp_.get('level', 0.0) * swell_ / 0.8 if mode_ != 'breakdown' else sp_.get('level', 0.0) * 0.85
                sp_['level'] = min(sp_['level'], 1.0)
    if mine and ball_:
        for key, sp_ in spots.items():
            aim_ = ball_.get(str(key), ball_.get(key))
            if not (isinstance(aim_, (list, tuple)) and len(aim_) == 2):
                continue
            fx_ = sp_.setdefault('fx', {})
            fx_.update(scan=False, hold=dict(az=float(aim_[0]) % 360.0, lean=float(aim_[1]), drift=BALL_DRIFT,
                                             drift_s=BALL_DRIFT_S + 1.5 * (key % 2)),
                       hold_when='always', hold_head=key, gobo=BALL_GOBO, gobo_rot=BALL_ROT, focus=BALL_FOCUS, uv=0, uv_only=False)
            fx_.pop('freeze', None)
            if sp_.get('settled', True):
                sp_['level'] = max(sp_.get('level', 0.0), SPOT_LEVEL * (0.5 if part == 'calm' else 1.0))
        el_ = now - int(now / BALL_STEP_S) * BALL_STEP_S          # seconds into this colour step
        tot_ = 2 * WHEEL_DIP_S + WHEEL_TRAVEL_S
        prev_ = BALL_STEPS[(ball_i - 1) % len(BALL_STEPS)][1]
        if el_ < WHEEL_DIP_S:
            dip_, col_ = 1.0 - el_ / WHEEL_DIP_S, prev_                # fading out on the old colour -- to DARK, like the spots
        elif el_ < WHEEL_DIP_S + WHEEL_TRAVEL_S:
            dip_, col_ = 0.0, BALL_STEPS[ball_i][1]                   # dark while the wheel turns
        elif el_ < tot_:
            dip_, col_ = (el_ - WHEEL_DIP_S - WHEEL_TRAVEL_S) / WHEEL_DIP_S, BALL_STEPS[ball_i][1]
        else:
            dip_, col_ = 1.0, BALL_STEPS[ball_i][1]
        for zo_ in zout:
            zo_['rgb'] = col_
            zo_.pop('white', None)
            zo_['level'] = max(zo_['level'], 0.6) * dip_
    solo = {x.strip().lower() for x in str(s.get('max_solo', '') or '').replace('+', ',').split(',') if x.strip()}
    if solo:                                                  # Nov 29 rebuild: test one fixture type (or a pair) at a time
        if 'lamps' not in solo:
            for zo_ in zout:
                zo_['level'] = 0.0
        if 'heads' not in solo:
            for cv_ in hs.values():
                cv_['level'] = 0.0
                cv_.pop('flash', None)
        if 'spots' not in solo:
            for sp_ in spots.values():
                sp_['level'] = 0.0
                sp_.pop('flash', None)
    off_ = s.get('max_off_heads') or []                     # Dec 2 (Michael, playing GTA: "Head 1 is hitting the projector
    if mine and isinstance(off_, list):                       # wall"): these heads stay dark (+ parked) in this show
        for key in hs:
            if key in off_ or str(key) in [str(x) for x in off_]:
                hs[key]['level'] = 0.0
                hs[key].pop('flash', None)
    hold_ = s.get('max_hold_heads') or {}                   # Dec 2 (Michael: "don't take it out -- point it at the curtain
    if mine and isinstance(hold_, dict):                      # or the UV tapestry"): {head index: [pan16, lean deg]}
        for key in hs:                                        # = this head stays IN the show (colours, brightness, turns)
            aim_ = hold_.get(str(key), hold_.get(key))        # but HOLDS that aim -- no swivels, nods or sweeps
            if isinstance(aim_, (list, tuple)) and len(aim_) == 2:
                hs[key]['pan16'] = int(clamp(float(aim_[0]), 0.0, 65535.0))   # exact node pan (hub_dmx honours pan16)
                hs[key]['lean'] = clamp(float(aim_[1]) / 80.75, 0.0, 1.0)    # (hub_dmx: lean x 80.75 = degrees)
                hs[key]['fast'] = False
                hs[key].pop('snap', None)
    if mine and PARK_DARK:
        # Nov 30: a head / spot whose light isn't in use (a moment without it, max_solo, the spot tests) PARKS where it
        # last was instead of swivelling / sweeping in the dark; it picks the dance back up as it fades in
        tst_ = gobo_test(now) is not None or spot_test(now) is not None
        want_ = relay_want(st, part, bar) if not (s.get('max_game') or ball_) else {'lamps', 'heads', 'spots'}
        if solo:
            want_ &= solo
        park_ = st.setdefault('head_park', {})
        for key, cv_ in hs.items():
            if piece != 'handoff' and (tst_ or 'heads' not in want_ or cv_.get('level', 0.0) < 0.02):
                park_.setdefault(key, (cv_.get('u', 0.5), cv_.get('lean', 0.5)))   # (muted from the start: park here)
                cv_['u'], cv_['lean'] = park_[key]
                cv_['fast'] = False
                cv_.pop('snap', None)
            else:
                park_[key] = (cv_.get('u', 0.5), cv_.get('lean', 0.5))
        if 'spots' not in want_:
            for sp_ in spots.values():
                sp_.setdefault('fx', {})['freeze'] = True
    cur = zout[0]['rgb'] if zout else pal_col(pal, var, 0)
    name = '%s - %s' % (NAMES.get(piece, piece), PAL_NAMES.get(pal, pal))
    return dict(heads=hs, zones=zout, spots=spots, lamp_floor=0.0, full=True, rgb=cur, v=d.v, head=None, turn=phrase,
                new=False, p=0.0, mode='mx_' + piece, act='max', bar=bar, phrase_bar=bar % bpp, rb=piece, rb_name=name,
                pocket=live, part=part, build=round(prog, 3), palette=pal, burst=bool(burst) and (HEAD_STROBE or th is not THEMES['']),
                burst_rgbw=burst_rgbw, hit=hit, white=bool(white))
