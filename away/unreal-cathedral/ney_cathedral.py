"""NEY CATHEDRAL -- a cathedral made of light on the projector wall, built live by the rig (Nov 29).

Michael: "this looks more like blobs than light cathedrals" -> "let's reshape our project to play to Unreal's strengths".
The wall becomes a vast dark NAVE whose columns are beams of light in virtual haze -- huge volumetric light at
architectural scale, the thing TouchDesigner can't do:
  * 10 COLUMNS of light, one per fixture in his wave order (Head 1, Head 2, Play, Spot 2, Head 3, Top Lamp, the other
    1A bulb, Shade, Head 4, Spot 1), zig-zagging down the nave -- the room's cascades run down the cathedral
  * the columns lean into POINTED ARCHES over the aisle; a BUILD (a breakdown getting louder) tilts every beam into
    one SPIRE; a DROP floods the nave -- wider beams, full power -- and the ROSE WINDOW at the far end blazes
  * a BREAKDOWN fades it to a few faint shafts; blackout = dark
  * a glossy black floor reflects every beam (Lumen); the camera WALKS slowly down the aisle and back
Run in Unreal (the twin project): Tools > Execute Python Script > this file. Its own level /Game/Ney/NeyCathedral.
Console (Cmd box):  py import ney_cathedral as nc; nc.demo(True)      (nc.status(), nc.light_gain(2), nc.haze(0.8),
                    nc.exposure(1), nc.walk(False), nc.stop() / nc.start())
Nothing here changes the real room: it only LISTENS to the beat feed (UDP 7700).
"""
import math
import os
import random
import socket
import struct
import sys
import time

try:
    import unreal
except ImportError:                       # tests / outside Unreal
    unreal = None

PORT = 7700
LEVEL = '/Game/Ney/NeyCathedral'
MAT = '/Game/Ney/M_NeyGlow'
GLASS = '/Game/Ney/M_NeyGlass'
FLOOR = '/Game/Ney/M_NeyFloor'
TAG = 'neycathedral'
N_FIX = 10
BAY = 650.0                      # cm between column pairs down the nave
HALF = 650.0                     # cm from the aisle to each row of columns
HEIGHT = 3600.0                  # where the beams meet overhead (cm)
SPIRE = (2.0 * BAY, 0.0, 3000.0) # the point a build pulls every beam toward
ROSE = (5.4 * BAY, 0.0, 1700.0)  # the rose window, high at the far end
FLOOR_Z = 0.0
PURPLE = (0.45, 0.0, 1.0)
RB = [(1.0, 0.0, 0.0), (1.0, 0.35, 0.0), (1.0, 0.82, 0.0), (0.0, 1.0, 0.12), (0.0, 0.43, 1.0), (0.24, 0.0, 1.0),
      (0.67, 0.0, 1.0)]

S = sys.modules.setdefault('_ney_cathedral_state', type(sys)('_ney_cathedral_state'))
for _k, _v in dict(tick=None, sock=None, feed=None, nave=None, cols=[], rose=None, window=None, fog=None, floor=None,
                   ppv=None, demo=False, gain=1.0, light_gain=3.0, haze=0.85, bias=0.0, walk=True, err='', frames=0,
                   style='cathedral', auto_demo=True, demo_feed=None).items():
    if not hasattr(S, _k):
        setattr(S, _k, _v)
if getattr(S, 'ver', 0) < 2:                     # Nov 29: brighter defaults for a cathedral already running
    S.ver, S.light_gain, S.haze, S.auto_demo = 2, 3.0, 0.85, True
    S.demo_feed = getattr(S, 'demo_feed', None)


def log(msg):
    if unreal is not None:
        unreal.log('[NEY cathedral] ' + msg)
    else:
        print('[NEY cathedral] ' + msg)


def clamp(x, lo=0.0, hi=1.0):
    return lo if x < lo else hi if x > hi else x


def mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def lerp3(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


# ================================================================================ the beat feed (OSC over UDP)
def osc_decode(pkt):
    """One OSC message -> (address, [args]). Bundles -> a list of messages via osc_messages()."""
    def string(i):
        j = pkt.index(b'\0', i)
        return pkt[i:j].decode('utf-8', 'replace'), (j // 4 + 1) * 4
    addr, i = string(0)
    tags, i = string(i)
    out = []
    for t in tags[1:]:
        if t == 'i':
            out.append(struct.unpack('>i', pkt[i:i + 4])[0]); i += 4
        elif t == 'f':
            out.append(struct.unpack('>f', pkt[i:i + 4])[0]); i += 4
        elif t == 's':
            s_, i = string(i); out.append(s_)
        else:
            break
    return addr, out


def osc_messages(pkt):
    if pkt.startswith(b'#bundle'):
        out, i = [], 16
        while i + 4 <= len(pkt):
            n = struct.unpack('>i', pkt[i:i + 4])[0]
            out += osc_messages(pkt[i + 4:i + 4 + n])
            i += 4 + n
        return out
    try:
        return [osc_decode(pkt)]
    except (ValueError, struct.error, IndexError):
        return []


class Feed:
    """What the rig is doing right now, from /ney/* (beat_sender.py)."""
    def __init__(self):
        self.kick = self.snare = self.hats = self.level = self.drop = 0.0
        self.section, self.colour = 'quiet', (0.45, 0.0, 1.0)
        self.bands = dict(sub=0.0, low=0.0, mid=0.0, high=0.0)
        self.fix, self.fix_t = {}, -99.0
        self.blackout, self.tempo, self.beat = 0, 120.0, 0.0
        self.t_last, self.packets = -99.0, 0

    def handle(self, addr, a, now):
        self.t_last = now
        self.packets += 1
        try:
            if addr in ('/ney/kick', '/ney/snare', '/ney/hats', '/ney/level', '/ney/drop') and a:
                setattr(self, addr[5:], clamp(float(a[0])))
            elif addr == '/ney/section' and a:
                self.section = str(a[0])
            elif addr == '/ney/colour' and len(a) >= 3:
                self.colour = tuple(clamp(float(x)) for x in a[:3])
            elif addr.startswith('/ney/band/') and a:
                self.bands[addr[10:]] = clamp(float(a[0]))
            elif addr == '/ney/fix' and len(a) >= 5:
                self.fix[int(a[0])] = (clamp(float(a[1])), clamp(float(a[2])), clamp(float(a[3])), clamp(float(a[4])))
                self.fix_t = now
            elif addr == '/ney/blackout' and a:
                self.blackout = int(a[0])
            elif addr == '/ney/tempo' and a:
                self.tempo = max(40.0, min(240.0, float(a[0])))
            elif addr == '/ney/beat' and a:
                self.beat = clamp(float(a[0]))
        except (TypeError, ValueError):
            pass

    def poll(self, sock, now):
        n = 0
        while sock is not None and n < 600:
            try:
                pkt, _ = sock.recvfrom(4096)
            except (BlockingIOError, socket.timeout, OSError):
                break
            for addr, a in osc_messages(pkt):
                self.handle(addr, a, now)
            n += 1
        return n

    def live(self, now):
        return now - self.t_last < 2.0


class Demo:
    """A built-in song for previews without the rig: groove (a cascade per kick through the 10 fixtures), a
    breakdown (purple, quiet), a drop (fire / ice, everything on the kick) -- 16 bars each at 124 BPM."""
    PALS = [[(1.0, 0.0, 0.55), (0.0, 0.9, 1.0)], [(1.0, 0.0, 0.0), (1.0, 0.3, 0.0), (1.0, 0.5, 0.0)],
            [(0.0, 0.85, 1.0), (0.0, 0.3, 1.0), (0.35, 0.0, 1.0)], RB]

    def feed(self, f, now):
        bps = 124.0 / 60.0
        beats = now * bps
        bar = int(beats // 4)
        part = ['groove', 'groove', 'breakdown', 'drop'][(bar // 16) % 4]
        frac = beats - math.floor(beats)
        kn = int(math.floor(beats))
        pal = self.PALS[(bar // 16) % len(self.PALS)]
        hit = math.exp(-frac / 0.18)
        f.section = part if not (part == 'drop' and (bar % 64) >= 50) else 'groove'
        f.kick = 0.0 if part == 'breakdown' else hit
        f.snare = hit if (kn % 2 == 1 and part != 'breakdown') else 0.0
        f.drop = 1.0 if (part == 'drop' and bar % 16 == 0) else 0.0
        f.level = 0.3 if part == 'breakdown' else 0.8
        f.bands = dict(sub=0.2 if part == 'breakdown' else 0.4 + 0.5 * hit, low=0.5 * hit, mid=0.4, high=0.3 + 0.3 * (frac < 0.5))
        f.colour = pal[0] if part != 'breakdown' else PURPLE
        for i in range(N_FIX):
            if part == 'breakdown':
                lv = 0.25 + 0.2 * math.sin(now * 0.8 + i * 0.6)
            elif part == 'drop':
                lv = hit
            else:
                pos = kn % (2 * N_FIX - 2)
                pos = pos if pos < N_FIX else 2 * N_FIX - 2 - pos
                age = abs(i - pos) + frac * 3.0
                lv = math.exp(-age / 1.2)
            f.fix[i] = pal[(kn + i) % len(pal)] + (clamp(lv),) if part != 'breakdown' else PURPLE + (clamp(lv),)
        f.fix_t = f.t_last = now
        f.blackout = 0


# ================================================================================ the nave (pure maths)
class Nave:
    """10 light columns down a nave + a rose window + a walking camera. update() -> one frame to draw."""
    def __init__(self, n_fix=N_FIX):
        self.n_fix = n_fix
        self.cols = []
        for k in range(n_fix):                            # zig-zag: fixture 1 left, 2 right, 3 left ... down the nave
            side = -1.0 if k % 2 == 0 else 1.0
            x = (k // 2) * BAY
            self.cols.append(dict(k=k, base=(x, side * HALF, FLOOR_Z), side=side))
        self.lv = [0.0] * n_fix
        self.col = [PURPLE] * n_fix
        self.flood = self.melt = self.spire = 0.0
        self.l_fast = self.l_slow = 0.0
        self.sec_prev, self.drop_prev = 'quiet', 0.0
        self.floods = 0
        self.walk_t = 0.0
        self.rose_kick = 0.0

    def update(self, f, dt, now, live=True):
        dt = clamp(dt, 0.0, 0.1)
        landed = (f.section == 'drop' and self.sec_prev != 'drop') or (f.drop > 0.6 and self.drop_prev <= 0.6)
        if landed and live:
            self.flood = 1.0
            self.floods += 1
            self.spire = 0.0                               # the spire releases into the flood
            self.melt *= 0.2
        self.sec_prev, self.drop_prev = f.section, f.drop
        self.flood *= math.exp(-dt / 2.0)
        quiet = f.section in ('breakdown', 'quiet') or not live
        self.melt += ((1.0 if quiet else 0.0) - self.melt) * (1.0 - math.exp(-dt / (2.0 if quiet else 0.6)))
        # a BUILD = a breakdown that keeps getting louder -> every beam tilts toward the spire
        self.l_fast += (f.level - self.l_fast) * (1.0 - math.exp(-dt / 0.4))
        self.l_slow += (f.level - self.l_slow) * (1.0 - math.exp(-dt / 5.0))
        rising = live and f.section in ('breakdown', 'quiet') and self.l_fast - self.l_slow > 0.03
        self.spire = clamp(self.spire + (dt / 6.0 if rising else -dt / 1.5))
        self.rose_kick = max(f.kick, self.rose_kick * math.exp(-dt / 0.25))
        fresh = now - f.fix_t < 1.0
        for g in range(self.n_fix):                        # each column follows its fixture
            if fresh and g in f.fix:
                r, gg, b, l = f.fix[g]
                tgt, c = l, (r, gg, b)
            else:
                tgt, c = (0.2 + 0.8 * f.kick) if live else 0.1, f.colour
            if f.blackout:
                tgt = 0.0
            self.lv[g] += (tgt - self.lv[g]) * (1.0 - math.exp(-dt / (0.03 if tgt > self.lv[g] else 0.22)))
            if max(c) > 0.02:
                self.col[g] = mix(self.col[g], c, 1.0 - math.exp(-dt / 0.05))
        m, fl, sp = self.melt, self.flood, self.spire
        arch = 0.45 + 0.08 * math.sin(now * 0.2)           # how far the columns lean in: pointed arches
        arch = arch * (1.0 - 0.6 * m) + 0.35 * fl
        cols = []
        for c_ in self.cols:
            bx, by, bz = c_['base']
            top = (bx + 40.0 * math.sin(now * 0.3 + c_['k']), by * (1.0 - arch), HEIGHT)   # an arch over the aisle
            tgt = lerp3(top, SPIRE, sp)                    # ... or the spire
            g = c_['k']
            lv = clamp(self.lv[g] * (1.0 - 0.75 * m) + 0.6 * fl)
            cols.append(dict(pos=c_['base'], target=tgt, col=mix(self.col[g], PURPLE, 0.6 * m), lv=lv,
                             cone=4.0 + 8.0 * fl + 3.0 * sp))
        avg = tuple(sum(self.col[g][i] * (0.2 + self.lv[g]) for g in range(self.n_fix)) /
                    max(1e-6, sum(0.2 + self.lv[g] for g in range(self.n_fix))) for i in range(3))
        rose = dict(pos=ROSE, target=(ROSE[0] - 3000.0, 0.0, 300.0), col=mix(avg, PURPLE, 0.5 * m),
                    lv=clamp(0.08 + 0.25 * self.rose_kick + 0.9 * fl + 0.3 * sp) * (1.0 - 0.5 * m))
        window = dict(col=rose['col'], glow=0.15 + 6.0 * rose['lv'])
        # the camera walks slowly down the aisle and back, looking up toward the rose window
        self.walk_t += dt * (1.0 - 0.6 * m) * (1.0 + 0.5 * fl)
        u = 0.5 - 0.5 * math.cos(2 * math.pi * self.walk_t / 90.0)        # 0 -> 1 -> 0 over 90 s
        cx = -1400.0 + u * (3.2 * BAY + 1400.0)
        cam = dict(pos=(cx, 60.0 * math.sin(now * 0.07), 170.0 + 20.0 * math.sin(now * 0.5)),
                   target=(ROSE[0], 0.0, 900.0 + 300.0 * sp), fstop=2.8)
        return dict(cols=cols, rose=rose, window=window, cam=cam, melt=m, flood=fl, spire=sp)


# ---------------------------------------------------------------- Unreal helpers
def _sub(cls):
    return unreal.get_editor_subsystem(cls)


def _actors():
    return _sub(unreal.EditorActorSubsystem).get_all_level_actors()


def _material():
    """Unlit, additive, glowing edges (fresnel) -- parameters Color + Glow."""
    if unreal.EditorAssetLibrary.does_asset_exist(MAT):
        return unreal.EditorAssetLibrary.load_asset(MAT)
    try:
        unreal.EditorAssetLibrary.make_directory('/Game/Ney')
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset('M_NeyGlow', '/Game/Ney', unreal.Material,
                                                                       unreal.MaterialFactoryNew())
        for k, v in (('blend_mode', unreal.BlendMode.BLEND_ADDITIVE), ('shading_model', unreal.MaterialShadingModel.MSM_UNLIT),
                     ('two_sided', True)):
            try:
                mat.set_editor_property(k, v)
            except Exception as e:
                log('material %s: %s' % (k, e))
        MEL = unreal.MaterialEditingLibrary
        col = MEL.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -700, -100)
        col.set_editor_property('parameter_name', 'Color')
        col.set_editor_property('default_value', unreal.LinearColor(0.45, 0.0, 1.0, 1.0))
        glow = MEL.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -700, 100)
        glow.set_editor_property('parameter_name', 'Glow')
        glow.set_editor_property('default_value', 1.0)
        fres = MEL.create_material_expression(mat, unreal.MaterialExpressionFresnel, -700, 250)
        try:
            fres.set_editor_property('exponent', 2.5)
        except Exception:
            pass
        add = MEL.create_material_expression(mat, unreal.MaterialExpressionAdd, -450, 250)
        add.set_editor_property('const_b', 0.08)      # mostly glowing edges: overlaps stay colourful
        m1 = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -450, 0)
        m2 = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -250, 100)
        MEL.connect_material_expressions(fres, '', add, 'A')
        MEL.connect_material_expressions(col, '', m1, 'A')
        MEL.connect_material_expressions(glow, '', m1, 'B')
        MEL.connect_material_expressions(m1, '', m2, 'A')
        MEL.connect_material_expressions(add, '', m2, 'B')
        MEL.connect_material_property(m2, '', unreal.MaterialProperty.MP_EMISSIVE_COLOR)
        MEL.recompile_material(mat)
        unreal.EditorAssetLibrary.save_loaded_asset(mat)
        log('made the glow material ' + MAT)
        return mat
    except Exception as e:
        log('could not make the glow material (%s) -- using the plain one' % e)
        return unreal.EditorAssetLibrary.load_asset('/Engine/BasicShapes/BasicShapeMaterial')


def _const(mat, v, x, y):
    c = unreal.MaterialEditingLibrary.create_material_expression(mat, unreal.MaterialExpressionConstant, x, y)
    c.set_editor_property('r', float(v))
    return c


def _glass_material():
    """v2: GLASS -- translucent, lit, refracting, a faint tint of the fixture's colour + edges that glow with it.
    Parameters Color + Glow (the same as the glow material, so the tick code is shared)."""
    if unreal.EditorAssetLibrary.does_asset_exist(GLASS):
        return unreal.EditorAssetLibrary.load_asset(GLASS)
    try:
        unreal.EditorAssetLibrary.make_directory('/Game/Ney')
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset('M_NeyGlass', '/Game/Ney', unreal.Material,
                                                                       unreal.MaterialFactoryNew())
        for k, v in (('blend_mode', unreal.BlendMode.BLEND_TRANSLUCENT), ('two_sided', True),
                     ('shading_model', unreal.MaterialShadingModel.MSM_DEFAULT_LIT)):
            try:
                mat.set_editor_property(k, v)
            except Exception as e:
                log('glass %s: %s' % (k, e))
        for mode in ('TLM_SURFACE_PER_PIXEL_LIGHTING', 'TLM_SURFACE'):   # lit like a real surface (specular highlights)
            try:
                mat.set_editor_property('translucency_lighting_mode', getattr(unreal.TranslucencyLightingMode, mode))
                break
            except Exception:
                pass
        try:
            mat.set_editor_property('refraction_method', unreal.RefractionMode.RM_INDEX_OF_REFRACTION)
        except Exception:
            pass
        MEL = unreal.MaterialEditingLibrary
        col = MEL.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -900, -200)
        col.set_editor_property('parameter_name', 'Color')
        col.set_editor_property('default_value', unreal.LinearColor(0.45, 0.0, 1.0, 1.0))
        glow = MEL.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -900, 0)
        glow.set_editor_property('parameter_name', 'Glow')
        glow.set_editor_property('default_value', 1.0)
        fres = MEL.create_material_expression(mat, unreal.MaterialExpressionFresnel, -900, 200)
        try:
            fres.set_editor_property('exponent', 3.0)
        except Exception:
            pass
        tint = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -600, -200)
        MEL.connect_material_expressions(col, '', tint, 'A')
        tint.set_editor_property('const_b', 0.35)
        MEL.connect_material_property(tint, '', unreal.MaterialProperty.MP_BASE_COLOR)
        e1 = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -600, 0)
        MEL.connect_material_expressions(col, '', e1, 'A')
        MEL.connect_material_expressions(glow, '', e1, 'B')
        e2 = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -400, 100)
        MEL.connect_material_expressions(e1, '', e2, 'A')
        MEL.connect_material_expressions(fres, '', e2, 'B')
        MEL.connect_material_property(e2, '', unreal.MaterialProperty.MP_EMISSIVE_COLOR)     # edges glow in colour
        op = MEL.create_material_expression(mat, unreal.MaterialExpressionAdd, -400, 300)
        MEL.connect_material_expressions(fres, '', op, 'A')
        op.set_editor_property('const_b', 0.12)
        MEL.connect_material_property(op, '', unreal.MaterialProperty.MP_OPACITY)           # clear centre, denser edges
        MEL.connect_material_property(_const(mat, 0.03, -400, 450), '', unreal.MaterialProperty.MP_ROUGHNESS)
        MEL.connect_material_property(_const(mat, 1.0, -400, 550), '', unreal.MaterialProperty.MP_SPECULAR)
        try:
            MEL.connect_material_property(_const(mat, 1.45, -400, 650), '', unreal.MaterialProperty.MP_REFRACTION)
        except Exception as e:
            log('glass refraction: %s' % e)
        MEL.recompile_material(mat)
        unreal.EditorAssetLibrary.save_loaded_asset(mat)
        log('made the glass material ' + GLASS)
        return mat
    except Exception as e:
        log('could not make the glass material (%s) -- using the glow one' % e)
        return _material()


def _floor_material():
    """v2: a glossy black floor -- the sculpture, its lights and the beams reflect in it (Lumen)."""
    if unreal.EditorAssetLibrary.does_asset_exist(FLOOR):
        return unreal.EditorAssetLibrary.load_asset(FLOOR)
    try:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset('M_NeyFloor', '/Game/Ney', unreal.Material,
                                                                       unreal.MaterialFactoryNew())
        MEL = unreal.MaterialEditingLibrary
        bc = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -400, 0)
        bc.set_editor_property('constant', unreal.LinearColor(0.012, 0.012, 0.016, 1.0))
        MEL.connect_material_property(bc, '', unreal.MaterialProperty.MP_BASE_COLOR)
        MEL.connect_material_property(_const(mat, 0.12, -400, 200), '', unreal.MaterialProperty.MP_ROUGHNESS)
        MEL.connect_material_property(_const(mat, 0.8, -400, 300), '', unreal.MaterialProperty.MP_SPECULAR)
        MEL.recompile_material(mat)
        unreal.EditorAssetLibrary.save_loaded_asset(mat)
        log('made the floor material ' + FLOOR)
        return mat
    except Exception as e:
        log('could not make the floor material (%s)' % e)
        return None


def _light(cls, comp_cls, pos, label, radius, scatter, source):
    a = _spawn(cls, pos, label)
    c = a.get_component_by_class(comp_cls)
    c.set_mobility(unreal.ComponentMobility.MOVABLE)
    try:
        c.set_editor_property('intensity_units', unreal.LightUnits.CANDELAS)
    except Exception:
        pass
    for fn, v in (('set_attenuation_radius', radius), ('set_volumetric_scattering_intensity', scatter),
                  ('set_source_radius', source), ('set_intensity', 0.0), ('set_cast_shadows', False)):
        try:
            getattr(c, fn)(v)
        except Exception:
            pass
    return c


def _open_level():
    les = _sub(unreal.LevelEditorSubsystem)
    if unreal.EditorAssetLibrary.does_asset_exist(LEVEL):
        les.load_level(LEVEL)
    else:
        les.new_level(LEVEL)
        log('made a new level ' + LEVEL)


def _clear():
    for a in _actors():
        try:
            if a.actor_has_tag(TAG):
                _sub(unreal.EditorActorSubsystem).destroy_actor(a)
        except Exception:
            pass


def _spawn(cls, pos, label):
    a = _sub(unreal.EditorActorSubsystem).spawn_actor_from_class(cls, unreal.Vector(*pos))
    a.set_actor_label(label)
    a.tags = [unreal.Name(TAG)]
    return a


def _shape(mesh, mat, pos, label):
    a = _spawn(unreal.StaticMeshActor, pos, label)
    c = a.static_mesh_component
    c.set_mobility(unreal.ComponentMobility.MOVABLE)
    c.set_static_mesh(mesh)
    try:
        c.set_editor_property('cast_shadow', False)
    except Exception:
        pass
    mid = c.create_dynamic_material_instance(0, mat)
    return dict(actor=a, mid=mid)


# ================================================================================ Unreal
def build():
    """The level: black, thick virtual haze, a glossy floor, 10 light columns, the rose window, the look."""
    _clear()
    glow_mat = _material()
    S.nave = Nave()
    S.cols = []
    for k in range(N_FIX):
        c = _light(unreal.SpotLight, unreal.SpotLightComponent, S.nave.cols[k]['base'], 'NEY Column %02d' % (k + 1),
                   6000.0, 12.0, 4.0)
        for fn, v in (('set_outer_cone_angle', 5.0), ('set_inner_cone_angle', 2.0)):
            try:
                getattr(c, fn)(v)
            except Exception:
                pass
        S.cols.append(c)
    S.rose = _light(unreal.SpotLight, unreal.SpotLightComponent, ROSE, 'NEY Rose Window Light', 9000.0, 10.0, 200.0)
    for fn, v in (('set_outer_cone_angle', 32.0), ('set_inner_cone_angle', 10.0)):
        try:
            getattr(S.rose, fn)(v)
        except Exception:
            pass
    try:                                                   # the window itself: a glowing disc at the far end
        cyl = unreal.EditorAssetLibrary.load_asset('/Engine/BasicShapes/Cylinder')
        S.window = _shape(cyl, glow_mat, (ROSE[0] + 60.0, 0.0, ROSE[2]), 'NEY Rose Window')
        S.window['actor'].set_actor_rotation(unreal.Rotator(roll=0.0, pitch=90.0, yaw=0.0), False)
        S.window['actor'].set_actor_scale3d(unreal.Vector(9.0, 9.0, 0.05))
    except Exception as e:
        S.window = None
        log('window: %s' % e)
    S.floor = None
    fm = _floor_material()
    if fm is not None:
        try:
            plane = unreal.EditorAssetLibrary.load_asset('/Engine/BasicShapes/Plane')
            fl = _spawn(unreal.StaticMeshActor, (2.0 * BAY, 0.0, FLOOR_Z), 'NEY Floor')
            fl.static_mesh_component.set_static_mesh(plane)
            fl.static_mesh_component.set_material(0, fm)
            fl.set_actor_scale3d(unreal.Vector(120.0, 120.0, 1.0))
            S.floor = fl
        except Exception as e:
            log('floor: %s' % e)
    S.fog = _spawn(unreal.ExponentialHeightFog, (0, 0, -100), 'NEY Haze')
    haze(S.haze)
    ppv = _spawn(unreal.PostProcessVolume, (0, 0, 0), 'NEY Look')
    ppv.set_editor_property('unbound', True)
    st = ppv.get_editor_property('settings')
    for k, v in (('bloom_intensity', 1.6), ('bloom_threshold', 0.3),
                 ('auto_exposure_method', unreal.AutoExposureMethod.AEM_HISTOGRAM),
                 ('auto_exposure_min_brightness', 0.0), ('auto_exposure_max_brightness', 0.0),
                 ('auto_exposure_bias', S.bias), ('auto_exposure_apply_physical_camera_exposure', False),
                 ('vignette_intensity', 0.6), ('film_grain_intensity', 0.12),
                 ('depth_of_field_fstop', 2.8), ('depth_of_field_focal_distance', 2500.0),
                 ('depth_of_field_sensor_width', 36.0)):
        try:
            st.set_editor_property('override_' + k, True)
            st.set_editor_property(k, v)
        except Exception:
            pass
    for k, enum, name in (('dynamic_global_illumination_method', 'DynamicGlobalIlluminationMethod', 'LUMEN'),
                          ('reflection_method', 'ReflectionMethod', 'LUMEN')):
        try:
            st.set_editor_property('override_' + k, True)
            st.set_editor_property(k, getattr(getattr(unreal, enum), name))
        except Exception:
            pass
    ppv.set_editor_property('settings', st)
    S.ppv = ppv
    try:
        ps = unreal.get_default_object(unreal.EditorPerformanceSettings)
        ps.set_editor_property('throttle_cpu_when_not_foreground', False)
    except Exception:
        pass
    try:
        _sub(unreal.LevelEditorSubsystem).save_current_level()
    except Exception:
        pass
    log('built: %d columns, rose window, floor %s, haze, look' % (len(S.cols), 'yes' if S.floor else 'no'))


def haze(level=None):
    """nc.haze(0.8) -- thicker virtual haze = more visible beams."""
    if level is not None:
        S.haze = clamp(float(level))
    if S.fog is None:
        return
    c = S.fog.component
    for k, v in (('fog_density', 0.005 + 0.03 * S.haze), ('fog_height_falloff', 0.0002), ('volumetric_fog', S.haze > 0),
                 ('volumetric_fog_scattering_distribution', 0.7), ('volumetric_fog_extinction_scale', 0.3 + 3.0 * S.haze),
                 ('fog_max_opacity', 1.0), ('fog_inscattering_color', unreal.LinearColor(0, 0, 0, 1))):
        try:
            c.set_editor_property(k, v)
        except Exception:
            pass
    log('haze %.2f' % S.haze)


def exposure(bias=0.0):
    """nc.exposure(1) brighter picture, -1 darker (whole stops)."""
    S.bias = float(bias)
    if S.ppv is None:
        return
    st = S.ppv.get_editor_property('settings')
    st.set_editor_property('override_auto_exposure_bias', True)
    st.set_editor_property('auto_exposure_bias', S.bias)
    S.ppv.set_editor_property('settings', st)
    log('exposure %+.1f' % S.bias)


def light_gain(g=1.0):
    """nc.light_gain(2) brighter columns + window, 0.5 dimmer."""
    S.light_gain = max(0.0, float(g))
    log('lights x%.2f' % S.light_gain)


def glow(g=1.0):
    S.gain = max(0.0, float(g))
    log('window glow x%.2f' % S.gain)


def auto_demo(on=True):
    """nc.auto_demo(False) = stay dark when the rig is silent (default: play the built-in song)."""
    S.auto_demo = bool(on)
    log('auto demo ' + ('ON' if on else 'OFF'))


def walk(on=True):
    """nc.walk(False) stops the camera (it stays where it is)."""
    S.walk = bool(on)
    log('camera walk ' + ('ON' if on else 'OFF'))


def _aim(comp, p, t):
    V = unreal.Vector
    comp.set_world_location_and_rotation(V(*p), unreal.MathLibrary.make_rot_from_x(V(t[0] - p[0], t[1] - p[1], t[2] - p[2])),
                                         False, True)


def _tick(dt):
    try:
        now = time.time()
        f = S.feed
        if S.demo:
            Demo().feed(f, now)
        else:
            f.poll(S.sock, now)
        live = S.demo or f.live(now)
        if not live and S.auto_demo:                       # Nov 29: no rig heard -> play the built-in song by itself,
            if S.demo_feed is None:                        # so the cathedral is never a black screen
                S.demo_feed = Feed()
            Demo().feed(S.demo_feed, now)
            f, live = S.demo_feed, True
        fr = S.nave.update(f, dt, now, live)
        for comp, c in zip(S.cols, fr['cols']):
            _aim(comp, c['pos'], c['target'])
            col = c['col']
            comp.set_light_color(unreal.LinearColor(col[0], col[1], col[2], 1.0), True)
            comp.set_intensity(2500.0 * c['lv'] * S.light_gain)
            try:
                comp.set_outer_cone_angle(c['cone'])
            except Exception:
                pass
        r = fr['rose']
        _aim(S.rose, r['pos'], r['target'])
        S.rose.set_light_color(unreal.LinearColor(r['col'][0], r['col'][1], r['col'][2], 1.0), True)
        S.rose.set_intensity(4000.0 * r['lv'] * S.light_gain)
        if S.window and S.window['mid'] is not None:
            w = fr['window']
            S.window['mid'].set_vector_parameter_value('Color', unreal.LinearColor(w['col'][0], w['col'][1], w['col'][2], 1.0))
            S.window['mid'].set_scalar_parameter_value('Glow', w['glow'] * S.gain)
        if S.walk:
            cam = fr['cam']
            p, t = cam['pos'], cam['target']
            unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).set_level_viewport_camera_info(
                unreal.Vector(*p), unreal.MathLibrary.make_rot_from_x(unreal.Vector(t[0] - p[0], t[1] - p[1], t[2] - p[2])))
        S.frames += 1
        S.err = ''
    except Exception as e:
        if str(e) != S.err:
            S.err = str(e)
            unreal.log_warning('[NEY cathedral] ' + S.err)


def _listen():
    if S.sock is not None:
        return
    s_ = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s_.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s_.bind(('0.0.0.0', PORT))
    except OSError as e:
        log('port %d is busy (%s) -- is the Beat Deck blueprint playing? The demo still works.' % (PORT, e))
        s_.close()
        return
    s_.setblocking(False)
    S.sock = s_
    log('listening for the rig on UDP %d' % PORT)


def _pause_others():
    for name in ('ney_unreal_live', 'ney_sculpture'):     # the room twin + the old sculpture
        m = sys.modules.get(name)
        if m is not None:
            try:
                m.stop()
                log('paused ' + name)
            except Exception:
                pass


def start():
    if S.tick is not None:
        log('already running -- ' + status(True))
        return
    _pause_others()
    _open_level()
    build()
    S.feed = Feed()
    _listen()
    S.tick = unreal.register_slate_post_tick_callback(_tick)
    log('running. Click the viewport, press G then F11 for the projector. nc.demo(True) = preview without the rig.')


def stop():
    if S.tick is not None:
        unreal.unregister_slate_post_tick_callback(S.tick)
        S.tick = None
    if S.sock is not None:
        try:
            S.sock.close()
        except Exception:
            pass
        S.sock = None
    log('stopped')


def demo(on=True):
    S.demo = bool(on)
    log('demo ' + ('ON (built-in song)' if on else 'OFF (following the rig)'))


def status(quiet=False):
    f = S.feed
    if f is None:
        msg = 'not started -- nc.start()'
    else:
        now = time.time()
        n = S.nave
        msg = '%s | %d frames | %d packets, section %s, %d fixtures heard | floods %d | spire %.2f | melt %.2f%s' % (
            'DEMO' if S.demo else ('hearing the rig' if f.live(now) else
                                   'NOT hearing the rig -- playing the built-in song (start a light show on the Mac; Windows firewall?)'),
            S.frames, f.packets, f.section, len(f.fix), n.floods if n else 0, n.spire if n else 0.0,
            n.melt if n else 0.0, (' | error: ' + S.err) if S.err else '')
    if not quiet:
        log(msg)
    return msg


def _install(src):
    """Copy this file into Content/Python so  import ney_cathedral  works in the console."""
    try:
        d = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()), 'Python')
        os.makedirs(d, exist_ok=True)
        dst = os.path.join(d, 'ney_cathedral.py')
        if src and os.path.abspath(src) != os.path.abspath(dst):
            with open(src, encoding='utf-8') as fi, open(dst, 'w', encoding='utf-8') as fo:
                fo.write(fi.read())
        if d not in sys.path:
            sys.path.append(d)
    except Exception as e:
        log('could not copy into Content/Python: %s' % e)



if __name__ == '__main__' and unreal is not None:
    _install(globals().get('__file__'))
    if sys.modules.get('ney_cathedral') is sys.modules.get('__main__'):
        sys.modules.pop('ney_cathedral', None)
    _was = S.tick is not None
    try:
        import importlib
        _m = importlib.import_module('ney_cathedral')
        if _was:
            _m.stop()
        _m.start()
    except Exception as e:
        log('could not import the installed copy (%s) -- starting from here' % e)
        if _was:
            stop()
        start()
