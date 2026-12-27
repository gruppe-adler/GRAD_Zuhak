"""Water effects for the river: writes the .emat, .ptc, .et files with their metas, and a rough preview from the same numbers.
  python water_fx.py files <out folder>      the tree Particles/..., Prefabs/... (stage outside the addon, then copy: emat, ptc, et)
  python water_fx.py preview <out folder>    PNGs; needs PIL + numpy and the game textures decoded to <out>/tex/{foam,smoke,strands,dot,sheet}.png
Local +Z of the weir and rapids prefabs points DOWNSTREAM, +X across. Origin: weir = the crest edge, foot 0.7 m below (child 'Foot', move it
to the real water level); rapids = on the water surface; rapids rock = centre of the rock at the water line.
The older river effects (GZ_RiverCurrent_Foam, GZ_RiverRiffle_*, GZ_CurrentSplash*) are placed in the map with local -Z downstream: flow=-1.
Emission is 'up' by default; Angles -90 0 0 turns it to +Z (read from the muzzle effects of the game).
Flat foam: BillboardingType None + Angles 90 <180 + yaw> 0. NEVER give it RandomAngle, RotMultiplier or RotRND: with None the particle angle
turns the card around its emission direction (vs_particle: X = side*cos + normal*sin, Y = emission direction), so a rotated patch stands up
out of the water. All 19 emitters of the game that lie on water have no rotation. The turn around the vertical is the yaw in Angles, one per
emitter and tied to the drift; patches differ by FlipU/FlipV. LocalTransform 1 = moves in the space of the effect, so it can be tilted.
A box ShapeSize may be a full or a half extent (not documented): the boxes are chosen so that both readings look right.

Read from the engine 2026-12-25 (property texts in the Workbench exe, disassembled ps/vs_particle, vanilla materials):
- OverdrawWater 1 = "Ignore water for depth testing". It draws a particle through the water. The game sets it only on flat rings and flat foam.
  So here: flat foam yes, everything that stands or flies no. Without it the depth test hides whatever is under the water.
- SizeMultiplier is HALF the edge of the card (corners are +-1). CenterY -1 puts the lower edge of the card on the particle position.
- SphereSizeMultiplier pulls a billboard towards the camera by that share of its size, so it would show through shallow water: 0 here.
- Softness and DepthScale are shares of the particle size, not metres.
- Nothing in the engine ends a particle at the water: land() ends every thrown particle when it falls back to the height it started from."""
import os, sys, math, random, zlib

FOAM = '{BD3CDEF641B331A7}Particles/_Materials/Fluid/GZ_Water_Foam_Anim.emat'
RIFFLE_TEX = '{131F673780A372FE}Particles/_Materials/Fluid/T_RiverCurrent_FoamRipples_8x8_4096_BCR.edds'
DOTS = '{2ECFAFA31C2E1462}Particles/_Materials/Water_Dots_01.emat'
MIST = '{DBA4D7125E51FA61}Particles/_Materials/Gas/Water_Mist_Big_01.emat'
BASE = '{F87BDCA400309DB2}Prefabs/Particles/EnvironmentParticle_Base.et'
BLANK_N = '{5A67EEB7E9758F16}Particles/_Textures/1x1_blank_N.edds'


KNOWN = {'Particles/_Materials/Fluid/GZ_Water_Foam_Anim.emat': 'BD3CDEF641B331A7',       # files older than this script
         'Particles/_Materials/Fluid/GZ_RiverRiffle_Wide_2K.emat': '6A4B81C2E9061002',
         'Particles/_Materials/Fluid/GZ_RiverRiffle_Wide_4K.emat': '6A4B81C2E9061001',
         'Particles/Enviroment/Water/GZ_RiverCurrent_Foam.ptc': '6A4B81C2E9062003',
         'Particles/Enviroment/Water/GZ_RiverRiffle_Wide_2K.ptc': '6A4B81C2E9062002',
         'Particles/Enviroment/Water/GZ_RiverRiffle_Wide_4K.ptc': '6A4B81C2E9062001',
         'Particles/Enviroment/Water/GZ_CurrentSplash.ptc': 'BBD2FD5A4061DBED',
         'Particles/Enviroment/Water/GZ_CurrentSplashSmall.ptc': 'C4F51BB9618A535D'}


def guid(name):                       # fixed per name: a rebuild keeps every reference
    return KNOWN.get(name) or '6A4B%08X%04X' % (zlib.crc32(name.encode()), zlib.crc32(name[::-1].encode()) & 0xFFFF)


def ref(path):
    return '{%s}%s' % (guid(path), path)


# --- materials: textures of the game
SHEET, STRANDS, SPLASH = (ref('Particles/_Materials/Fluid/GZ_Water_%s.emat' % n) for n in ('Sheet', 'Strands', 'SplashSoft'))
WAKE = ref('Particles/_Materials/Fluid/GZ_Water_Wake.emat')
WAKE_TEX = ref('Particles/_Materials/Fluid/T_GZ_Water_Wake_8x8_BCA.edds')      # baked by wake_sheet.py
RIFFLE2, RIFFLE4 = (ref('Particles/_Materials/Fluid/GZ_RiverRiffle_Wide_%s.emat' % n) for n in ('2K', '4K'))
LIT = ''' EmissiveAbsoluteLV 0
 ReceiveShadow 1
 ReceiveProbesLighting 1
 ReceiveLights 1
'''
# broken foam that falls apart by itself (the game's foam flipbook). Blank normal map = lit by the real direction of the card
FLAT = ''' Color %%s 1
 AlbedoMap "{6DA2678FF7B55B0E}Particles/_Textures/Water/Water_Foam_BCA.edds"
 NormalMap "%s"
 Ambient 1 1 1 1
%s TileU 8
 TileV 8
 SphereSizeMultiplier 0
 OverdrawWater 1
 Softness 0.15
 CameraBlendNear 0.15
 CameraBlendFar 0.4
''' % (BLANK_N, LIT)
EMATS = {
    FOAM: FLAT % '1 1 1',
    RIFFLE2: FLAT % '0.95 1 0.98',
    RIFFLE4: FLAT % '0.95 1 0.98',
    # softness is a share of the card: more than this and the big card fades over shallow water and at the stone
    WAKE: (FLAT % '0.52 0.54 0.53').replace('{6DA2678FF7B55B0E}Particles/_Textures/Water/Water_Foam_BCA.edds"', WAKE_TEX + '" clampu clampv').replace('Softness 0.15', 'Softness 0.02'),
    SHEET: ''' Color 0.72 0.77 0.78 1
 AlbedoMap "%s" clampu clampv
%s TileU 8
 TileV 8
 SphereSizeMultiplier 0
 Backlight 0.3
 BacklightStretching 0.25
 Softness 0.2
 CameraBlendNear 0.1
 CameraBlendFar 0.3
''' % (RIFFLE_TEX, LIT),
    STRANDS: ''' AlbedoMap "{612031817F136DE0}Particles/_Textures/Water_splash_01_BC.edds"
 NormalMap "%s"
 Diffuse 0.5 0.5 0.5 1
%s AlphaMul 1.6
 TileU 4
 TileV 2
 SphereSizeMultiplier 0
 NormalMapPower 0
 Backlight 0.3
 Softness 0.3
 CameraBlendFar 0.3
''' % (BLANK_N, LIT),
    SPLASH: ''' Color 0.8 0.83 0.83 1
 AlbedoMap "{9BA1A1AA85EE5903}Particles/_Textures/smoke_explosion_2.edds"
 NormalMap "{156118516E971672}Particles/_Textures/smoke_explosion_2_N.edds"
%s AlphaMul 1.5
 TileU 8
 TileV 8
 SphereSizeMultiplier 0
 NormalMapPower 0.6
 Backlight 0.6
 BacklightStretching 0.5
 Softness 0.6
 CameraBlendFar 0.3
''' % LIT,
}


# --- emitters. at = offset, box = ShapeSize, size = half the card, tilt = degrees of the emission from straight up towards +Z
def foam(at, box, size, rate, drift, alpha, lod=(0, 2), yaw=0, long=1.0, life=3.6, flow=1, mat=None):
    """flat, on the surface: born small, spreads, breaks up, gone before it dies. Small patches: big ones cut into the waves. yaw = drift turned towards +X. long > 1 = stretched along the flow"""
    return dict(mat=mat or FOAM, at=at, box=box, size=size, rnd=size * 0.6, rate=rate, vel=drift, vrnd=drift * 0.5, flat=1, life=life, anim=round(64 / life, 1),
                grav=0, yaw=yaw, flow=flow, long=long, alpha='0 0 0.2 0.75 0.4 1 0.65 0.65 1 0', grow='0 0.55 0.5 0.95 1 1.3', amul=alpha, lod=lod)


def share(n, alpha):
    """opacity of each of n copies of the wake, so that together they cover as much as two of them (measured on half clear foam)"""
    w = lambda s: 0.6 * s / 0.25 if s < 0.25 else 0.6 + 0.4 * (s - 0.25) / 0.25
    cover = lambda n, a: sum(1 - math.prod(1 - 0.5 * a * w(min(q, 1 - q)) for q in ((p / 64 + k) / n for k in range(n))) for p in range(64))
    lo, hi, want = 0, alpha, cover(2, alpha)
    for _ in range(30):
        lo, hi = ((lo + hi) / 2, hi) if cover(n, (lo + hi) / 2) < want else (lo, (lo + hi) / 2)
    return hi


def wake(d, alpha, speed=1):
    """one card with the whole foam wake of a stone d metres wide (wake_sheet.py: 2.4 x 4.8 stone widths, stone 1.7 widths upstream of its middle). size = the FULL edge
    here (seen in the engine 2026-12-27). It hardly moves: the foam moves in the picture.
    The engine does not blend between the frames of a picture. So n cards always lie on each other, each born 64 + 1/n frames after the one before: they show the same loop
    1/n frame apart and fade into each other. That softens the steps, but it makes no movement: 12 frames a second stayed choppy even with five cards, 20 with three are
    smooth, but still sluggish (user, 2026-12-28). So never below 30. All must look the same, hence no random mirroring"""
    fps = max(30, round(speed * max(14, min(40, 24 / d ** 0.8))))     # whole numbers, or the half frame may get lost
    e = foam((0, 0.03, 1.7 * d), (0, 0, 0), 2.4 * 2 ** 0.5 * d, 0.2, 0.005, alpha, (0, 2), long=2.0, mat=WAKE)
    n = max(2, min(5, int(60 / fps))); beat = (64 + 1 / n) / fps
    e.update(rnd=0, vrnd=0, anim=fps, rate=1 / beat, life=n * beat, alpha='0 0 0.25 0.6 0.5 1 0.75 0.6 1 0', grow=None, loop=1, emit=100 * beat, amul=alpha if n == 2 else share(n, alpha))
    return e


def land(at, vel, tilt, life, grav):
    """thrown particles: the longest total life after which the slowest one is back at its start height (or at the water, if it starts above)"""
    g, vy = 9.81 * grav * 1.15, vel * math.cos(math.radians(tilt))
    if g <= 0:
        return life
    return min(life, (vy + math.sqrt(max(0, vy * vy + 2 * g * max(0, at[1])))) / g)


def splash(at, box, size, rate, vel, tilt, cone=20, life=0.7, alpha=0.3, grav=0.3, lod=(0, 1), yaw=0):
    """low wisps of spray; the lower edge of the visible part sits on the particle position"""
    life = land(at, vel, tilt, life, grav) / 1.25
    return dict(mat=SPLASH, at=at, box=box, size=size, rnd=size * 0.7, rate=rate, vel=vel, vrnd=vel * 0.4, tilt=tilt, cone=cone, life=life, grav=grav, sx=1.35,
                anim=round(48 / life), yaw=yaw, up=-0.5, alpha='0 0 0.25 1 0.55 0.5 0.9 0 1 0', grow='0 0.4 1 1', amul=alpha, lod=lod)


def strands(at, box, size, rate, vel, tilt, cone=12, life=0.5, alpha=0.5, grav=0.35, lod=(0, 1), yaw=0):
    """upright jets as in the water blasts of the game: the foot of the card stays on the water while it shoots up and fades"""
    life = land(at, vel, tilt, life, grav) / 1.25
    return dict(mat=STRANDS, at=at, box=box, size=size, rnd=size * 0.8, rate=rate, vel=vel, vrnd=vel * 0.4, tilt=tilt, cone=cone, life=life, grav=grav, sx=0.8,
                frame=1, up=-0.9, yaw=yaw, alpha='0 0 0.2 1 0.5 0.6 0.9 0 1 0', grow='0 0.25 0.4 0.85 1 1', amul=alpha, lod=lod)


def drops(at, box, rate, vel, tilt, cone=30, life=0.55, size=0.011, yaw=0):
    life = land(at, vel, tilt, life, 1) / 1.25
    return dict(mat=DOTS, at=at, box=box, size=size, rnd=size, rate=rate, vel=vel, vrnd=vel * 0.5, tilt=tilt, cone=cone, life=life, grav=1, stretch=1.02, yaw=yaw,
                alpha='0 1 0.7 1 0.95 0 1 0', amul=0.8, lod=(0, 0))


def mist(at, box, size, rate, alpha):
    return dict(mat=MIST, at=at, box=box, size=size, rnd=size * 0.5, rate=rate, vel=0.25, vrnd=0.2, tilt=30, cone=40, life=2.2, grav=0, anim=25, wind=0.25,
                alpha='0 0 0.25 1 0.6 0.6 1 0', grow='0 0.5 1 1', amul=alpha, lod=(0, 1), air=0.3)


def sheet(at, box, size, rate, alpha, lod):
    return dict(mat=SHEET, at=at, box=box, size=size, rnd=size * 0.25, rate=rate, vel=1.3, vrnd=0.15, tilt=128, cone=3, life=0.2, grav=1, frame=1, along=1,
                alpha='0 0 0.15 1 0.7 0.85 1 0', amul=alpha, lod=lod)


def stone(d, calm=False):
    """water round a stone that is d metres wide at the water line. Upstream face (-Z): a low lip of white water that hardly leaves the surface (user, 2026-12-27:
    high splashes with a gap look wrong). Foam: one baked wake that hugs the stone and trails off downstream (+Z), instead of loose puffs.
    calm: for the weak current between midstream and the bank: fainter foam and no white water in front. As fast as the other: the water of the river
    entity has one speed from bank to bank, and slowed to 60 % the foam looked choppy (user, 2026-12-28)"""
    if calm:
        return {'wake': wake(d, 0.35)}
    s = d ** 0.6
    e = {
        'bow_kick': dict(strands((0, 0, -0.5 * d), (0.55 * d, 0, 0.04 * d), 0.035 * s, 9, 0.1, -6, 12, 0.3, 0.5, grav=0.1, lod=(0, 0)), sx=1.8, life=0.3),
        'wake': wake(d, 0.6),
    }
    if d > 0.5:
        e['bow'] = dict(splash((0, 0, -0.5 * d), (0.5 * d, 0, 0.05 * d), 0.06 * s, 7, 0.08, -6, 15, 0.45, 0.32, grav=0.05, lod=(0, 1)), sx=2.2, up=-0.3, life=0.45, anim=85)
    return e


STONES = (0.18, 0.25, 0.48, 0.82, 1.22, 1.85, 2.3)
L, R = -0.5, 0.5                      # the 2 m weir is two 1 m halves, so its density stays even across the width
FX = {
    'GZ_Weir_2m_Fall': {
        **{'sheet_' + n: sheet((x, -0.17, 0.07), (0.62, 0, 0.03), 0.3, 56, 0.65, (0, 1)) for n, x in (('L', L), ('R', R))},
        'sheet_far': sheet((0, -0.25, 0.08), (1.3, 0, 0.03), 0.42, 16, 0.6, (2, 2)),
        'lip_foam': foam((0, 0.02, -0.12), (1.2, 0.05, 0), 0.2, 4, 0.12, 0.35, (0, 1), life=1.6),
    },
    'GZ_Weir_2m_Foot': {
        **{'churn_' + n: splash((x, 0.02, 0.02), (0.62, 0, 0.12), 0.24, 9, 0.7, 15, 20, 0.7, 0.4) for n, x in (('L', L), ('R', R))},
        **{'kick_' + n: strands((x, 0.01, 0.06), (0.62, 0, 0.1), 0.16, 11, 0.7, 12, 15, 0.5, 0.55, lod=(0, 0)) for n, x in (('L', L), ('R', R))},
        **{'foam_' + n: foam((x, 0.03, 0.3), (0.55, 0.25, 0), 0.24, 3.6, 0.4, 0.5, yaw=y) for n, x, y in (('L', L, -8), ('R', R, 8))},
        'foam_tail': foam((0, 0.025, 1.1), (0.9, 0.5, 0), 0.35, 2.4, 0.45, 0.35, (0, 1), long=1.5, life=4.5),
        'drops': drops((0, 0.03, 0.1), (1.5, 0, 0.15), 22, 1.5, 15, 30, 0.45),
        'mist': mist((0, 0.25, 0.2), (1.3, 0, 0.2), 0.5, 1.2, 0.05),
    },
    'GZ_Rapids_Gentle': {
        'foam_a': foam((-0.4, 0.03, -0.9), (0.5, 0.4, 0), 0.27, 1.9, 0.4, 0.45, yaw=-5),
        'foam_b': foam((0.4, 0.03, -0.1), (0.5, 0.4, 0), 0.27, 1.9, 0.45, 0.42, yaw=6),
        'foam_c': foam((-0.15, 0.025, 0.8), (0.6, 0.5, 0), 0.32, 1.5, 0.4, 0.3, (0, 1), long=1.5, life=4.5),
        'lap_a': strands((-0.4, 0.01, -0.7), (0.5, 0, 0.3), 0.07, 5, 0.45, 20, 12, 0.4, 0.45),
        'lap_b': strands((0.45, 0.01, 0.1), (0.5, 0, 0.3), 0.06, 4, 0.45, 20, 12, 0.4, 0.4, lod=(0, 0)),
        'drops': drops((0, 0.02, -0.2), (0.9, 0, 1.0), 4, 0.9, 20, 20, 0.35, 0.008),
    },
    'GZ_Rapids_Rough': {
        'foam_a': foam((-0.5, 0.03, -1.0), (0.7, 0.5, 0), 0.3, 3.2, 0.7, 0.55, yaw=-6),
        'foam_b': foam((0.55, 0.03, -0.1), (0.7, 0.5, 0), 0.3, 3.2, 0.7, 0.55, yaw=7),
        'foam_c': foam((-0.2, 0.03, 1.0), (0.9, 0.6, 0), 0.4, 2.0, 0.65, 0.42, long=1.5, life=4.5),
        'crest_a': splash((-0.5, 0.02, -0.8), (0.55, 0, 0.2), 0.26, 7, 0.8, 20, 20, 0.65, 0.36),
        'crest_b': splash((0.55, 0.02, 0.1), (0.55, 0, 0.2), 0.24, 6, 0.8, 20, 20, 0.65, 0.36),
        'crest_c': splash((-0.2, 0.02, 1.0), (0.6, 0, 0.2), 0.18, 4, 0.7, 20, 20, 0.6, 0.3, lod=(0, 0)),
        'kick_a': strands((-0.5, 0.01, -0.8), (0.55, 0, 0.2), 0.2, 12, 0.8, 18, 15, 0.5, 0.6),
        'kick_b': strands((0.55, 0.01, 0.1), (0.55, 0, 0.2), 0.18, 11, 0.8, 18, 15, 0.5, 0.6, lod=(0, 0)),
        'drops': drops((0, 0.05, -0.2), (1.0, 0, 1.2), 26, 2.0, 25, 28, 0.55),
        'mist': mist((0, 0.25, 0), (0.8, 0, 0.8), 0.55, 0.9, 0.045),
    },
    'GZ_Rapids_Rock': {               # for a rock about 1 m across
        'bow': splash((0, 0.02, -0.5), (0.45, 0, 0.08), 0.2, 7, 0.7, -6, 20, 0.6, 0.36),
        'bow_kick': strands((0, 0.01, -0.5), (0.45, 0, 0.06), 0.16, 12, 0.7, -6, 15, 0.45, 0.6, lod=(0, 0)),
        'flank_L': strands((-0.52, 0.01, -0.1), (0.08, 0, 0.4), 0.1, 9, 0.6, 20, 12, 0.45, 0.5, yaw=-18),
        'flank_R': strands((0.52, 0.01, -0.1), (0.08, 0, 0.4), 0.1, 9, 0.6, 20, 12, 0.45, 0.5, yaw=18),
        'bow_foam': foam((0, 0.03, -0.55), (0.6, 0.08, 0), 0.2, 4, 0.08, 0.5, life=1.8),
        'wake_L': foam((-0.5, 0.03, 0.2), (0.12, 0.25, 0), 0.24, 4.2, 0.55, 0.58, yaw=-13),
        'wake_R': foam((0.5, 0.03, 0.2), (0.12, 0.25, 0), 0.24, 4.2, 0.55, 0.58, yaw=13),
        'wake_mid': foam((0, 0.025, 0.7), (0.4, 0.2, 0), 0.26, 2.2, 0.4, 0.38, (0, 1), life=3.0),
        'wake_tail': foam((0, 0.025, 1.7), (0.8, 0.4, 0), 0.35, 1.6, 0.5, 0.28, (0, 1), long=1.6, life=5.0),
        'drops': drops((0, 0.04, -0.45), (0.5, 0, 0.1), 14, 1.7, 0, 30, 0.5),
    },
    'GZ_Rapids_Stone_S': stone(0.35),  # all four are placed by the river reach generator, by the width of the stone at the water line
    'GZ_Rapids_Stone_M': stone(0.65),
    'GZ_Rapids_Stone_L': stone(1.0),
    'GZ_Rapids_Stone_XL': stone(1.5),
    **{'GZ_Rapids_Stone_%03d' % round(100 * d): stone(d) for d in STONES},      # sizes between those four
    **{'GZ_Rapids_Stone_%s_Calm' % n: stone(d, True) for n, d in [('S', 0.35), ('M', 0.65), ('L', 1.0), ('XL', 1.5)] + [('%03d' % round(100 * d), d) for d in STONES]},
    # --- placed with local -Z downstream
    'GZ_RiverCurrent_Foam': {
        'RiverCurrent_LOD0': foam((0, 0.03, 0.6), (1.6, 1.0, 0), 0.4, 2.4, 0.5, 0.42, (0, 1), flow=-1, long=1.4, life=5.0),
        'RiverCurrent_flecks': foam((0, 0.03, 0), (2.4, 2.0, 0), 0.25, 4, 0.55, 0.45, (0, 1), flow=-1, life=4.0),
        'RiverCurrent_LOD1': foam((0, 0.03, 0.4), (1.8, 1.4, 0), 0.7, 1.4, 0.5, 0.42, (2, 2), flow=-1, long=1.4, life=5.0),
    },
    **{'GZ_RiverRiffle_Wide_' + n: {   # a broken line of foam across the current that is carried off
        'RiffleWide_LOD0': foam((0, 0.03, 0.2), (w, 0.15, 0), 0.25 * k, 4.5, 0.3, 0.55, (0, 1), flow=-1, life=2.8, mat=m),
        'RiffleWide_tail': foam((0, 0.025, -0.4), (w * 1.05, 0.3, 0), 0.32 * k, 2.6, 0.45, 0.32, (0, 1), flow=-1, long=1.6, life=4.5, mat=m),
        'RiffleWide_LOD1': foam((0, 0.03, 0), (w, 0.4, 0), 0.5 * k, 2, 0.35, 0.45, (2, 2), flow=-1, life=4.0, mat=m),
    } for n, m, w, k in (('2K', RIFFLE2, 2.6, 1.0), ('4K', RIFFLE4, 1.6, 0.8))},
    # water mill (GZ_WaterMill_01), its water is a river
    # where the jet meets the paddles; the outlet: foam that runs out through the arch
    'GZ_Mill_Wheel': {
        'jet': strands((0, 0, 0), (0.24, 0.02, 0.10), 0.15, 16, 1.1, 25, 30, 0.5, 0.55, lod=(0, 1)),
        'spray': splash((0, 0, 0.1), (0.5, 0.04, 0.4), 0.18, 8, 0.8, 20, 35, 0.7, 0.3, lod=(0, 1)),
        'drops': drops((0, 0.05, 0), (0.4, 0, 0.3), 26, 1.5, 20, 50),
        'mist': mist((0, 0.05, 0.3), (0.5, 0, 0.5), 0.22, 2.5, 0.16),
    },
    'GZ_Mill_Outlet': {
        'pool': foam((0, 0.012, 0.1), (0.7, 0, 0.5), 0.16, 7, 0.45, 0.6, (0, 1), life=2.2),
        'run': foam((0, 0.016, 0.6), (0.7, 0, 0.3), 0.13, 8, 0.75, 0.55, (0, 1), long=1.8, life=2.8),
        'far': foam((0, 0.02, 0.6), (0.7, 0, 0.5), 0.26, 3, 0.7, 0.55, (2, 2), life=3.0),
    },
    # these are placed tilted by 28 degrees, so no flat foam in them
    'GZ_CurrentSplash': {
        'spray': dict(strands((0, 0.01, 0), (1.0, 0.05, 0), 0.24, 11, 0.8, 0, 12, 0.5, 0.5, 0.15), tilt=-90, life=0.36),
        'wisps': dict(splash((0, 0.02, 0), (1.0, 0.05, 0), 0.26, 6, 0.7, 0, 15, 0.6, 0.3, 0.15), tilt=-90, life=0.42, anim=114),
    },
    'GZ_CurrentSplashSmall': {
        'spray': dict(strands((0, 0.01, 0), (0.8, 0.05, 0), 0.1, 6, 0.6, 0, 12, 0.45, 0.45, 0.15), tilt=-90, life=0.32),
    },
}
HAND = ('GZ_CurrentSplash',)          # tuned by hand in the Particle Editor since: the .ptc in the addon is the master, files() leaves it out
# prefab: effect at the root, children (name, effect, offset)
PREFABS = {**{n: (n, []) for n in FX if n.startswith('GZ_Mill_')}, 'GZ_Weir_2m': ('GZ_Weir_2m_Fall', [('Foot', 'GZ_Weir_2m_Foot', (0, -0.7, 0.36))]),
           'GZ_Rapids_Gentle': ('GZ_Rapids_Gentle', []), 'GZ_Rapids_Rough': ('GZ_Rapids_Rough', []), 'GZ_Rapids_Rock': ('GZ_Rapids_Rock', []),
           'GZ_Rapids_Stone_S': ('GZ_Rapids_Stone_S', []), 'GZ_Rapids_Stone_M': ('GZ_Rapids_Stone_M', []),
           'GZ_Rapids_Stone_L': ('GZ_Rapids_Stone_L', []), 'GZ_Rapids_Stone_XL': ('GZ_Rapids_Stone_XL', []),
           **{n: (n, []) for n in FX if n.startswith('GZ_Rapids_Stone_') and (n[-1].isdigit() or n.endswith('_Calm'))}}


def num(v):
    return ('%.3f' % v).rstrip('0').rstrip('.') or '0'


def vec(v):
    return ' '.join(num(x) for x in v)


def emitter(name, e):
    flat, life = e.get('flat'), e['life'] * (1 if e.get('flat') else 1.25)
    p = [('ShapeType', 'Box'), ('ShapeSize', vec(e['box'])), ('ConeAngle', '360 0 %s' % num(0 if flat else e['cone']))]
    p += [('MaxNum', max(3, math.ceil(e['rate'] * 1.3 * life) + 2)), ('BirthRate', '%.5f' % e['rate'] if e.get('loop') else num(e['rate'])), ('BirthRateRND', num(0 if e.get('loop') else e['rate'] * 0.3)), ('Offset', vec(e['at']))]
    p += [('Angles', vec((90, (180 if e['flow'] > 0 else 0) + e['yaw'], 0)) if flat else vec((-e['tilt'], e.get('yaw', 0), 0)))]
    if flat:
        p += [('LocalTransform', 1)]
    p += [('LodMin', e['lod'][0]), ('LodMax', e['lod'][1]), ('Material', '"%s"' % e['mat'])]
    if e.get('stretch'):
        p += [('StretchMultiplier', e['stretch'])]
    p += [('SizeMultiplier', num(e['size'])), ('SizeRND', num(e['rnd']))]
    if flat:                          # lies on the water: no rotation at all, see the note at the top
        if e['long'] != 1:
            p += [('ScaleX', num(e['long'] ** -0.5)), ('ScaleY', num(e['long'] ** 0.5))]
        p += [('RotMultiplier', 0), ('RotRND', 0), ('RandomRotDir', 0), ('BillboardingType', 'None'), ('AngularFadeOutStart', 0), ('AngularFadeOutEnd', 0),
              ('VelAngle', 0), ('RandomAngle', 0)]
    elif e.get('along'):
        p += [('RotMultiplier', 0), ('RotRND', 0), ('VelAngle', 1)]
    elif e.get('up'):                 # stands on its lower edge: never turned
        p += [('ScaleX', num(e['sx'])), ('CenterX', 0), ('CenterY', num(e['up'])), ('RotMultiplier', 0), ('RotRND', 0), ('RandomRotDir', 0),
              ('BillboardingType', 'Full'), ('VelAngle', 0), ('RandomAngle', 0)]
    elif not e.get('stretch'):
        p += [('RotMultiplier', 15), ('RotRND', 20), ('RandomRotDir', 1), ('RandomAngle', 1)]
    p += ([] if e.get('loop') else [('FlipU', 'Random')]) + ([('FlipV', 'Random')] if flat and not e.get('loop') else []) + [('Velocity', num(e['vel'])), ('VelocityRND', num(e['vrnd']))]
    p += [('AirResistance', num(e.get('air', 0))), ('AirResistanceRND', 0), ('WindInfluence', num(e.get('wind', 0))), ('GravityMultiply', num(e['grav'])), ('GravityMultiplyRND', num(e['grav'] * 0.15))]
    if e.get('frame'):
        p += [('RandomFrame', 1)]
    elif e.get('anim'):
        p += [('AnimOnce', 0 if e.get('loop') else 1), ('AnimFPS', '%.4f' % e['anim'] if e.get('loop') else num(e['anim']))] + ([('LifetimeByAnim', 0)] if flat else [])
    p += [('Lifetime', '%.4f' % e['life'] if e.get('loop') else num(e['life'])), ('LifetimeRND', num(0 if flat else e['life'] * 0.25))]
    out = ['  EmitterDef %s {' % name] + ['   %s %s' % q for q in p] + ['   Alpha {', '    ' + e['alpha'], '   }']
    if e.get('grow'):
        out += ['   Size {', '    ' + e['grow'], '   }']
    return '\n'.join(out + ['   EmittingTime %s' % num(e.get('emit', 1)), '   AlphaMast {', '    0 ' + num(e['amul']), '   }', '  }'])


def meta(path, kind):
    plat = ['PC', 'XBOX_ONE', 'XBOX_SERIES', 'PS4', 'PS5', 'HEADLESS', 'Xbox']
    if kind == 'PTCResourceClass':
        ids = dict(PC='4B4500E061CCD624', XBOX_ONE='73FE8562A95EBA36', XBOX_SERIES='DC1673718B31CF7E', PS4='B94602D6C3160C98', PS5='E8F9F77ECEB75947', HEADLESS='EED8908A9A55ED1C')
        rows = ['  %s %s : %s {\n  }' % (kind, q, '"{%s}Configs/System/ResourceTypes/%s/ParticleEffect.conf"' % (ids[q], q) if q in ids else 'PC') for q in plat]
    else:
        rows = ['  %s %s%s {\n  }' % (kind, q, '' if q == 'PC' else ' : PC') for q in plat]
    return 'MetaFileClass {\n Name "%s"\n Configurations {\n%s\n }\n}' % (ref(path), '\n'.join(rows))


def files(out):
    def put(path, text, kind):
        f = os.path.join(out, path)
        os.makedirs(os.path.dirname(f), exist_ok=True)
        open(f + '.meta', 'w', encoding='utf-8', newline='\n').write(meta(path, kind))
        open(f, 'w', encoding='utf-8', newline='\n').write(text)
    t = os.path.join(out, WAKE_TEX[18:] + '.meta')                     # the picture itself comes from wake_sheet.py
    os.makedirs(os.path.dirname(t), exist_ok=True)
    ids = dict(PC='EAB5DE3219F9CBA8', XBOX_ONE='91D862F89991BFBE', XBOX_SERIES='5FEAED1642ECE679', PS4='12273E1A0928F0C4', PS5='531A0D167B1ABD97', HEADLESS='BEAF5CD0C438676E')
    rows = ['  PNGResourceClass %s : "{%s}Configs/System/ResourceTypes/%s/TextureColorMap.conf" {\n  }' % (q, i, q) for q, i in ids.items()] + ['  PNGResourceClass Xbox : PC {\n  }']
    open(t, 'w', encoding='utf-8', newline='\n').write('MetaFileClass {\n Name "%s"\n Configurations {\n%s\n }\n}' % (WAKE_TEX, '\n'.join(rows)))
    for r, body in EMATS.items():
        put(r[18:], 'Particle {\n%s}' % body, 'EMATResourceClass')
    ptc = 'Particles/Enviroment/Water/%s.ptc'
    for n, ems in FX.items():
        if n in HAND:
            continue
        put(ptc % n, 'EffectDef {\n Version 2\n Emitters {\n%s\n }\n}' % '\n'.join(emitter(k, e) for k, e in ems.items()), 'PTCResourceClass')
    for n, (root, kids) in PREFABS.items():
        t = 'ParticleEffectEntity : "%s" {\n ID "%s"\n EffectPath "%s"\n' % (BASE, guid(n + 'id'), ref(ptc % root))
        if kids:
            t += ' {\n%s }\n' % ''.join('  ParticleEffectEntity %s : "%s" {\n   ID "%s"\n   coords %s\n   EffectPath "%s"\n  }\n' % (k, BASE, guid(n + k), vec(at), ref(ptc % fx)) for k, fx, at in kids)
        put('Prefabs/Particles/Water/%s.et' % n, t + '}', 'EntityTemplateResourceClass')
    for n, ems in FX.items():
        print(n, len(ems), 'emitters, at most', sum(max(3, math.ceil(e['rate'] * 1.3 * e['life'] * (1 if e.get('flat') else 1.25)) + 2) for e in ems.values()), 'particles; lowest point of thrown ones',
              '%.2f m' % min([0] + [e['at'][1] + e['vel'] * math.cos(math.radians(e['tilt'])) * t - 0.5 * 9.81 * e['grav'] * 1.15 * t * t
                                    for e in ems.values() if not e.get('flat') for t in (e['life'], e['life'] * 1.25)]))


def preview(out):
    import numpy as np
    from PIL import Image, ImageDraw
    tex = {k: Image.open(os.path.join(out, 'tex', k + '.png')).convert('RGBA') for k in ('foam', 'smoke', 'strands', 'dot', 'sheet')}
    kind = {FOAM: ('foam', 8, 8, 1), RIFFLE2: ('foam', 8, 8, 1), RIFFLE4: ('foam', 8, 8, 1), SHEET: ('sheet', 8, 8, 1), STRANDS: ('strands', 4, 2, 1.6), SPLASH: ('smoke', 8, 8, 1.5), DOTS: ('dot', 1, 1, .5), MIST: ('smoke', 8, 8, 1.7)}
    W, H = 900, 560

    def curve(s, t):
        v = [float(x) for x in s.split()]
        return float(np.interp(t, v[0::2], v[1::2]))
    for name, (root, kids) in {**PREFABS, **{n: (n, []) for n in FX if 'River' in n or 'Current' in n}}.items():
        weir = 'Weir' in name
        cam = np.array((1.9, 1.0, 3.4) if weir else (1.6, 1.5, 3.0) if 'Rapids' in name else (2.6, 1.7, 3.6))
        look = np.array((0, -0.35, 0.2) if weir else (0, 0.05, 0))
        f = look - cam; f /= np.linalg.norm(f); r = np.cross(f, (0, 1, 0)); r /= np.linalg.norm(r); u = np.cross(r, f)

        def pj(p):
            d = np.asarray(p, float) - cam; z = d @ f
            return W / 2 + d @ r / z * 780, H / 2 - d @ u / z * 780, z
        im = Image.new('RGB', (W, H), (92, 84, 70)); dr = ImageDraw.Draw(im)
        def quad(ps, c):
            dr.polygon([pj(p)[:2] for p in ps], fill=c)
        y = -0.7 if weir else 0
        if weir:
            quad([(-1, 0, -3), (1, 0, -3), (1, 0, 0), (-1, 0, 0)], (58, 74, 70)); quad([(-1, y, 0), (1, y, 0), (1, 0, 0), (-1, 0, 0)], (66, 58, 48))
        quad([(-1.6, y, 0), (1.6, y, 0), (1.3, y, 2.4), (-1.6, y, 2.4)] if weir else [(-9, y, -9), (9, y, -9), (2, y, 1.3), (-3, y, 2.4)], (88, 94, 68))
        if 'Rock' in name:
            pass
        rnd, P = random.Random(4), []
        for fx, at in [(root, (0, 0, 0))] + [(k[1], k[2]) for k in kids]:
            for e in FX[fx].values():
                if e['lod'][0] > 0:
                    continue
                T = 0.0
                while T < e['life'] * 1.25:           # a frozen moment of the steady state
                    T += 1 / (e['rate'] * 1.15); life = e['life'] * (1 if e.get('flat') else 1 + rnd.random() * .25)
                    if T > life:
                        continue
                    b = [rnd.uniform(-.75, .75) * x for x in e['box']]            # between the two readings of ShapeSize
                    v = e['vel'] + rnd.random() * e['vrnd']
                    if e.get('flat'):
                        o = np.array((b[0], 0, b[1])); w = math.radians(e['yaw']); d = np.array((math.sin(w), 0, math.cos(w))) * e['flow']
                    else:
                        o = np.array(b); a, z = math.radians(e['cone']) * math.sqrt(rnd.random()), rnd.uniform(0, 6.283); t = math.radians(e['tilt'])
                        l = np.array((math.sin(a) * math.cos(z), math.cos(a), math.sin(a) * math.sin(z)))
                        d = np.array((l[0], l[1] * math.cos(t) - l[2] * math.sin(t), l[1] * math.sin(t) + l[2] * math.cos(t))); w = math.radians(e.get('yaw', 0))
                        d = np.array((d[0] * math.cos(w) + d[2] * math.sin(w), d[1], d[2] * math.cos(w) - d[0] * math.sin(w)))
                    g = np.array((0, -9.81 * e['grav'], 0)); pos = np.array(at) + e['at'] + o + d * v * T + g * T * T / 2; vel = d * v + g * T
                    P.append((e, pos, vel, T / life, T, (e['size'] + rnd.random() * e['rnd']) * (curve(e['grow'], T / life) if e.get('grow') else 1), rnd.random()))
        P.sort(key=lambda q: -((q[1] - cam) @ f))
        rock = 'Rock' in name
        for e, pos, vel, t, T, size, q in P + [(None,) * 7]:
            if rock and (e is None or (pos - cam) @ f < (np.array((0, .1, 0)) - cam) @ f):
                c = pj((0, .1, 0)); ImageDraw.Draw(im).polygon([(c[0] + a * 100, c[1] + b * 70) for a, b in ((-1, .55), (-.9, 0), (-.5, -.75), (.1, -1), (.65, -.7), (1, .1), (.9, .7), (.2, .95), (-.6, .85))], fill=(112, 103, 92)); rock = False
            if e is None:
                break
            k, nu, nv, am = kind[e['mat']]; tx = tex[k]; cw, ch = tx.width // nu, tx.height // nv
            n = int(q * nu * nv) if e.get('frame') else min(nu * nv - 1, int(T * e.get('anim', 0)))
            if e['mat'] == SHEET:
                n = 10 + int(q * 32)
            s = tx.crop((n % nu * cw, n // nu * ch, n % nu * cw + cw, n // nu * ch + ch))
            if q * 7 % 1 > .5:
                s = s.transpose(Image.FLIP_LEFT_RIGHT)
            h = size; sy = e.get('long', 1) ** .5; ang = -math.radians(e.get('yaw', 0))
            if e.get('flat'):
                cs = [pos + ((x * math.cos(ang) - z * math.sin(ang)) * h / sy, 0, (x * math.sin(ang) + z * math.cos(ang)) * h * sy) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            else:
                a = math.atan2(vel @ r, vel @ u) if e.get('along') else (q * 6.28 if not e.get('stretch') and not e.get('up') else 0)
                x, yv = r * math.cos(a) - u * math.sin(a), r * math.sin(a) + u * math.cos(a)
                x = x * e.get('sx', 1); c0 = pos - yv * h * e.get('up', 0); cs = [c0 - x * h + yv * h, c0 + x * h + yv * h, c0 + x * h - yv * h, c0 - x * h - yv * h]
            c = [pj(p) for p in cs]
            if min(p[2] for p in c) < .1:
                continue
            x0, y0, x1, y1 = int(min(p[0] for p in c)), int(min(p[1] for p in c)), int(max(p[0] for p in c)) + 1, int(max(p[1] for p in c)) + 1
            if x1 - x0 < 1 or y1 - y0 < 1 or x1 - x0 > 1500:
                continue
            A, B = [], []
            for (px, py, _), (sx, sy) in zip(c, ((0, 0), (cw, 0), (cw, ch), (0, ch))):
                px -= x0; py -= y0
                A += [[px, py, 1, 0, 0, 0, -sx * px, -sx * py], [0, 0, 0, px, py, 1, -sy * px, -sy * py]]; B += [sx, sy]
            try:
                m = np.linalg.solve(np.array(A), np.array(B))
            except np.linalg.LinAlgError:
                continue
            s = s.transform((x1 - x0, y1 - y0), Image.PERSPECTIVE, tuple(m), Image.BILINEAR)
            al = min(1, e['amul'] * curve(e['alpha'], t) * am)
            im.paste(s.convert('RGB').point(lambda v: min(255, int(v * 1.35))), (x0, y0), s.split()[3].point(lambda v: int(v * al)))
        im.save(os.path.join(out, name + '.png')); print(name, len(P), 'particles in view')


if __name__ == '__main__':
    {'files': files, 'preview': preview}[sys.argv[1]](sys.argv[2])
