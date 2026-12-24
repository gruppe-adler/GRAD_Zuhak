"""Water effects for weirs and rapids: writes the .emat, .ptc, .et files with their metas, and a rough preview from the same numbers.
  python water_fx.py files <out folder>      the tree Particles/..., Prefabs/... (stage outside the addon, then copy: emat, ptc, et)
  python water_fx.py preview <out folder>    PNGs; needs PIL + numpy and the game textures decoded to <out>/tex/{splash,strands,dot,mist}.png
Local +Z of every prefab points DOWNSTREAM, +X across. Origin: weir = the crest edge, foot 0.7 m below (child 'Foot', move it to the real
water level); rapids = on the water surface; rapids rock = centre of the rock at the water line.
Emission is 'up' by default; Angles -90 0 0 turns it to +Z (read from the muzzle effects of the game). Flat foam: Angles 90 180 0.
A box ShapeSize may be a full or a half extent (not documented): the boxes are chosen so that both readings look right."""
import os, sys, math, random, zlib

FOAM = '{BD3CDEF641B331A7}Particles/_Materials/Fluid/GZ_Water_Foam_Anim.emat'
RIFFLE_TEX = '{131F673780A372FE}Particles/_Materials/Fluid/T_RiverCurrent_FoamRipples_8x8_4096_BCR.edds'
DOTS = '{2ECFAFA31C2E1462}Particles/_Materials/Water_Dots_01.emat'
MIST = '{DBA4D7125E51FA61}Particles/_Materials/Gas/Water_Mist_Big_01.emat'
BASE = '{F87BDCA400309DB2}Prefabs/Particles/EnvironmentParticle_Base.et'
BLANK_N = '{5A67EEB7E9758F16}Particles/_Textures/1x1_blank_N.edds'


def guid(name):                       # fixed per name: a rebuild keeps every reference
    return '6A4B%08X%04X' % (zlib.crc32(name.encode()), zlib.crc32(name[::-1].encode()) & 0xFFFF)


def ref(path):
    return '{%s}%s' % (guid(path), path)


# --- materials: the game's splash textures with a small Softness (theirs fade out within 1-2 m of any surface, too much for a creek)
SHEET, STRANDS, SPLASH = (ref('Particles/_Materials/Fluid/GZ_Water_%s.emat' % n) for n in ('Sheet', 'Strands', 'SplashSoft'))
COMMON = ''' EmissiveAbsoluteLV 0
 ReceiveShadow 1
 ReceiveProbesLighting 1
 ReceiveLights 1
'''
EMATS = {
    SHEET: ''' Color 0.92 0.97 1 1
 AlbedoMap "%s" clampu clampv
%s TileU 8
 TileV 8
 SphereSizeMultiplier 0
 Backlight 0.5
 BacklightStretching 0.25
 OverdrawWater 1
 Softness 0.06
 CameraBlendNear 0.1
 CameraBlendFar 0.3
''' % (RIFFLE_TEX, COMMON),
    STRANDS: ''' AlbedoMap "{612031817F136DE0}Particles/_Textures/Water_splash_01_BC.edds"
 NormalMap "%s"
 Diffuse 0.5 0.5 0.5 1
%s AlphaMul 2.2
 TileU 4
 TileV 2
 SphereSizeMultiplier 0
 NormalMapPower 0
 Backlight 0.5
 OverdrawWater 1
 Softness 0.1
 CameraBlendFar 0.3
''' % (BLANK_N, COMMON),
    SPLASH: ''' AlbedoMap "{C5F6406AFDB03C4C}Particles/_Textures/Water/Water_Splash_01.edds"
 NormalMap "{D60C31C252578351}Particles/_Textures/8x8_sphere_N.edds"
 Diffuse 0.503 0.503 0.503 1
%s AlphaMul 1.4
 TileU 8
 TileV 8
 SphereSizeMultiplier 0.1
 NormalMapPower 0
 OverdrawWater 1
 Softness 0.2
 CameraBlendFar 0.3
''' % COMMON,
}


# --- emitters. at = offset, box = ShapeSize, tilt = degrees of the emission from straight up towards +Z
def foam(at, box, size, rate, drift, alpha, lod=(0, 2), rnd=0.4):
    return dict(mat=FOAM, at=at, box=box, size=size, rnd=size * rnd, rate=rate, vel=drift, vrnd=drift * 0.4, flat=1, life=2.13, anim=30, grav=0,
                alpha='0 0 0.15 1 0.8 1 1 0', amul=alpha, lod=lod)


def splash(at, box, size, rate, vel, tilt, cone=25, life=0.7, alpha=0.4, grav=0.7, lod=(0, 1), yaw=0):
    size *= 2.6                      # the sprite fills only about a third of its tile
    return dict(mat=SPLASH, at=at, box=box, size=size, rnd=size * 0.6, rate=rate, vel=vel, vrnd=vel * 0.5, tilt=tilt, cone=cone, life=life, grav=grav,
                anim=round(56 / life), yaw=yaw, alpha='0 0 0.2 0.9 0.6 0.45 1 0', grow='0 0.45 1 1', amul=alpha, lod=lod)


def strands(at, box, size, rate, vel, tilt, cone=12, life=0.45, alpha=0.5, grav=1, lod=(0, 1), yaw=0):
    return dict(mat=STRANDS, at=at, box=box, size=size, rnd=size * 0.5, rate=rate, vel=vel, vrnd=vel * 0.3, tilt=tilt, cone=cone, life=life, grav=grav,
                frame=1, along=1, yaw=yaw, alpha='0 0 0.2 1 0.6 0.7 1 0', grow='0 0.5 1 1', amul=alpha, lod=lod)


def drops(at, box, rate, vel, tilt, cone=45, life=0.55, size=0.022, yaw=0):
    return dict(mat=DOTS, at=at, box=box, size=size, rnd=size, rate=rate, vel=vel, vrnd=vel * 0.7, tilt=tilt, cone=cone, life=life, grav=1, stretch=1.02, yaw=yaw,
                alpha='0 1 0.7 1 1 0', amul=0.9, lod=(0, 0))


def mist(at, box, size, rate, alpha):
    return dict(mat=MIST, at=at, box=box, size=size, rnd=size * 0.5, rate=rate, vel=0.25, vrnd=0.2, tilt=30, cone=40, life=2.2, grav=0, anim=25, wind=0.25,
                alpha='0 0 0.25 1 0.6 0.6 1 0', grow='0 0.5 1 1', amul=alpha, lod=(0, 1), air=0.3)


def sheet(at, box, size, rate, alpha, lod):
    return dict(mat=SHEET, at=at, box=box, size=size, rnd=size * 0.25, rate=rate, vel=1.3, vrnd=0.15, tilt=128, cone=3, life=0.3, grav=1, frame=1, along=1,
                alpha='0 0 0.12 1 0.85 0.9 1 0', amul=alpha, lod=lod)


L, R = -0.5, 0.5                      # the 2 m weir is two 1 m halves, so its density stays even across the width
FX = {
    'GZ_Weir_2m_Fall': {
        **{'sheet_' + n: sheet((x, -0.17, 0.07), (0.62, 0, 0.03), 0.52, 48, 0.8, (0, 1)) for n, x in (('L', L), ('R', R))},
        'sheet_far': sheet((0, -0.25, 0.08), (1.3, 0, 0.03), 0.8, 14, 0.7, (2, 2)),
        **{'strands_' + n: strands((x, -0.12, 0.07), (0.65, 0, 0.03), 0.42, 16, 1.2, 125, 6, 0.32, 0.55, lod=(0, 0)) for n, x in (('L', L), ('R', R))},
        'lip_foam': foam((0, 0.015, -0.12), (1.2, 0, 0.05), 0.7, 1.6, 0.35, 0.35, (0, 1)),
    },
    'GZ_Weir_2m_Foot': {
        **{'churn_' + n: splash((x, 0.02, 0.02), (0.62, 0, 0.12), 0.34, 11, 0.7, 25, 35, 0.65, 0.42) for n, x in (('L', L), ('R', R))},
        **{'kick_' + n: strands((x, 0, 0.08), (0.6, 0, 0.1), 0.38, 9, 1.1, 30, 28, 0.45, 0.6, 0.8, (0, 0)) for n, x in (('L', L), ('R', R))},
        **{'foam_' + n: foam((x, 0.02, 0.3), (0.4, 0.3, 0), 1.3, 1.6, 0.45, 0.85) for n, x in (('L', L), ('R', R))},
        'foam_tail': foam((0, 0.015, 1.2), (0.7, 0.5, 0), 1.7, 1.1, 0.5, 0.45, (0, 1)),
        'drops': drops((0, 0.03, 0.1), (1.5, 0, 0.15), 22, 1.3, 20, 40, 0.45),
        'mist': mist((0, 0.1, 0.2), (1.3, 0, 0.2), 0.9, 1.2, 0.07),
    },
    'GZ_Rapids_Gentle': {
        'foam_a': foam((-0.4, 0.015, -0.9), (0.5, 0.4, 0), 1.5, 1.2, 0.5, 0.6),
        'foam_b': foam((0.4, 0.015, -0.1), (0.5, 0.4, 0), 1.5, 1.2, 0.55, 0.55),
        'foam_c': foam((-0.15, 0.015, 0.8), (0.5, 0.5, 0), 1.6, 1.0, 0.5, 0.45, (0, 1)),
        'lap_a': splash((-0.4, 0, -0.5), (0.5, 0, 0.3), 0.15, 5, 0.6, 45, 20, 0.6, 0.35),
        'lap_b': splash((0.45, 0, 0.5), (0.5, 0, 0.3), 0.13, 4, 0.6, 45, 20, 0.6, 0.33, lod=(0, 0)),
        'drops': drops((0, 0.02, 0), (0.9, 0, 1.0), 4, 0.8, 30, 30, 0.35, 0.016),
    },
    'GZ_Rapids_Rough': {
        'foam_a': foam((-0.5, 0.02, -1.0), (0.6, 0.5, 0), 1.9, 1.5, 0.9, 0.9),
        'foam_b': foam((0.55, 0.02, -0.1), (0.6, 0.5, 0), 1.8, 1.5, 0.9, 0.9),
        'foam_c': foam((-0.2, 0.015, 1.0), (0.7, 0.6, 0), 2.1, 1.2, 0.9, 0.7),
        'crest_a': splash((-0.5, 0.02, -0.8), (0.5, 0, 0.2), 0.36, 9, 1.0, 40, 28, 0.65, 0.42),
        'crest_b': splash((0.55, 0.02, 0.1), (0.5, 0, 0.2), 0.34, 8, 1.0, 40, 28, 0.65, 0.42),
        'crest_c': splash((-0.2, 0.02, 1.0), (0.6, 0, 0.2), 0.28, 6, 0.8, 45, 25, 0.6, 0.38, lod=(0, 0)),
        'kick_a': strands((-0.5, 0, -0.8), (0.5, 0, 0.2), 0.6, 10, 1.7, 32, 24, 0.5, 0.65),
        'kick_b': strands((0.55, 0, 0.1), (0.5, 0, 0.2), 0.55, 9, 1.7, 32, 24, 0.5, 0.65, lod=(0, 0)),
        'drops': drops((0, 0.05, -0.2), (1.0, 0, 1.2), 26, 1.8, 35, 38, 0.55),
        'mist': mist((0, 0.12, 0), (0.8, 0, 0.8), 1.0, 0.9, 0.06),
    },
    'GZ_Rapids_Rock': {               # for a rock about 1 m across
        'bow': splash((0, 0.03, -0.5), (0.4, 0, 0.08), 0.3, 9, 0.9, -10, 30, 0.6, 0.45),
        'bow_kick': strands((0, 0, -0.5), (0.35, 0, 0.06), 0.5, 11, 1.4, -8, 24, 0.45, 0.65, lod=(0, 0)),
        'flank_L': splash((-0.5, 0.02, -0.1), (0.08, 0, 0.35), 0.24, 10, 0.9, 50, 18, 0.6, 0.42, yaw=-18),
        'flank_R': splash((0.5, 0.02, -0.1), (0.08, 0, 0.35), 0.24, 10, 0.9, 50, 18, 0.6, 0.42, yaw=18),
        'bow_foam': foam((0, 0.015, -0.6), (0.4, 0.08, 0), 0.9, 1.2, 0.1, 0.7),
        'wake_L': foam((-0.55, 0.015, 0.45), (0.12, 0.3, 0), 1.2, 1.2, 0.8, 0.85),
        'wake_R': foam((0.55, 0.015, 0.45), (0.12, 0.3, 0), 1.2, 1.2, 0.8, 0.85),
        'wake_tail': foam((0, 0.012, 1.5), (0.45, 0.4, 0), 1.7, 0.9, 0.7, 0.5, (0, 1)),
        'drops': drops((0, 0.05, -0.45), (0.5, 0, 0.1), 14, 1.5, 0, 45, 0.5),
    },
}
# prefab: effect at the root, children (name, effect, offset)
PREFABS = {'GZ_Weir_2m': ('GZ_Weir_2m_Fall', [('Foot', 'GZ_Weir_2m_Foot', (0, -0.7, 0.36))]),
           'GZ_Rapids_Gentle': ('GZ_Rapids_Gentle', []), 'GZ_Rapids_Rough': ('GZ_Rapids_Rough', []), 'GZ_Rapids_Rock': ('GZ_Rapids_Rock', [])}


def num(v):
    return ('%.3f' % v).rstrip('0').rstrip('.') or '0'


def vec(v):
    return ' '.join(num(x) for x in v)


def emitter(name, e):
    flat, life = e.get('flat'), e['life'] * 1.25
    p = [('ShapeType', 'Box'), ('ShapeSize', vec(e['box'])), ('ConeAngle', '0 0 0' if flat else '360 0 %s' % num(e['cone']))]
    p += [('MaxNum', max(3, math.ceil(e['rate'] * 1.4 * max(life, 0.5)) + 2)), ('BirthRate', num(e['rate'])), ('BirthRateRND', num(e['rate'] * 0.3)), ('Offset', vec(e['at']))]
    p += [('Angles', '90 180 0' if flat else vec((-e['tilt'], e.get('yaw', 0), 0))), ('LodMin', e['lod'][0]), ('LodMax', e['lod'][1]), ('Material', '"%s"' % e['mat'])]
    if e.get('stretch'):
        p += [('StretchMultiplier', e['stretch'])]
    p += [('SizeMultiplier', num(e['size'])), ('SizeRND', num(e['rnd']))]
    if flat:
        p += [('RotMultiplier', 0), ('RotRND', 0), ('RandomRotDir', 0), ('BillboardingType', 'None'), ('AngularFadeOutStart', 0), ('AngularFadeOutEnd', 0), ('VelAngle', 0)]
    elif e.get('along'):
        p += [('RotMultiplier', 0), ('RotRND', 0), ('VelAngle', 1)]
    elif not e.get('stretch'):
        p += [('RotMultiplier', 15), ('RotRND', 20), ('RandomRotDir', 1), ('RandomAngle', 1)]
    p += [('FlipU', 'Random'), ('Velocity', num(e['vel'])), ('VelocityRND', num(e['vrnd']))]
    p += [('AirResistance', num(e.get('air', 0))), ('AirResistanceRND', 0), ('WindInfluence', num(e.get('wind', 0))), ('GravityMultiply', num(e['grav'])), ('GravityMultiplyRND', num(e['grav'] * 0.15))]
    if e.get('frame'):
        p += [('RandomFrame', 1)]
    elif e.get('anim'):
        p += [('AnimOnce', 1), ('AnimFPS', e['anim'])] + ([('LifetimeByAnim', 1)] if flat else [])
    p += [('Lifetime', num(e['life'])), ('LifetimeRND', num(0 if flat else e['life'] * 0.25))]
    out = ['  EmitterDef %s {' % name] + ['   %s %s' % q for q in p] + ['   Alpha {', '    ' + e['alpha'], '   }']
    if e.get('grow'):
        out += ['   Size {', '    ' + e['grow'], '   }']
    return '\n'.join(out + ['   EmittingTime 1', '   AlphaMast {', '    0 ' + num(e['amul']), '   }', '  }'])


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
    for r, body in EMATS.items():
        put(r[18:], 'Particle {\n%s}' % body, 'EMATResourceClass')
    ptc = 'Particles/Enviroment/Water/%s.ptc'
    for n, ems in FX.items():
        put(ptc % n, 'EffectDef {\n Version 2\n Emitters {\n%s\n }\n}' % '\n'.join(emitter(k, e) for k, e in ems.items()), 'PTCResourceClass')
    for n, (root, kids) in PREFABS.items():
        t = 'ParticleEffectEntity : "%s" {\n ID "%s"\n EffectPath "%s"\n' % (BASE, guid(n + 'id'), ref(ptc % root))
        if kids:
            t += ' {\n%s }\n' % ''.join('  ParticleEffectEntity %s : "%s" {\n   ID "%s"\n   coords %s\n   EffectPath "%s"\n  }\n' % (k, BASE, guid(n + k), vec(at), ref(ptc % fx)) for k, fx, at in kids)
        put('Prefabs/Particles/Water/%s.et' % n, t + '}', 'EntityTemplateResourceClass')
    for n, ems in FX.items():
        print(n, len(ems), 'emitters, at most', sum(max(3, math.ceil(e['rate'] * 1.4 * max(e['life'] * 1.25, 0.5)) + 2) for e in ems.values()), 'particles')


def preview(out):
    import numpy as np
    from PIL import Image, ImageDraw
    here = os.path.dirname(os.path.abspath(__file__))
    tex = {k: Image.open(os.path.join(out, 'tex', k + '.png')).convert('RGBA') for k in ('splash', 'strands', 'dot', 'mist')}
    tex['foam'] = Image.open(os.path.join(here, '../../Particles/_Materials/Fluid/T_RiverCurrent_FoamRipples_8x8_4096_BCR.png')).resize((2048, 2048))
    kind = {FOAM: ('foam', 8, 8, 1), SHEET: ('foam', 8, 8, 1), STRANDS: ('strands', 4, 2, 2.2), SPLASH: ('splash', 8, 8, 1.4), DOTS: ('dot', 1, 1, .5), MIST: ('mist', 8, 8, 1.7)}
    W, H = 900, 560

    def curve(s, t):
        v = [float(x) for x in s.split()]
        return float(np.interp(t, v[0::2], v[1::2]))
    for name, (root, kids) in PREFABS.items():
        weir = 'Weir' in name
        cam = np.array((1.9, 1.0, 3.4) if weir else (1.6, 1.5, 3.0))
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
        quad([(-1.6, y, 0 if weir else -3), (1.6, y, 0 if weir else -3), (1.3, y, 2.4), (-1.6, y, 2.4)], (46, 62, 60))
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
                        o = np.array((b[0], 0, b[1])); d = np.array((0, 0, 1.))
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
            h = size / 2
            if e.get('flat'):
                cs = [pos + (-h, 0, -h), pos + (h, 0, -h), pos + (h, 0, h), pos + (-h, 0, h)]
            else:
                a = math.atan2(vel @ r, vel @ u) if e.get('along') else (q * 6.28 if not e.get('stretch') else 0)
                x, yv = r * math.cos(a) - u * math.sin(a), r * math.sin(a) + u * math.cos(a)
                cs = [pos - x * h + yv * h, pos + x * h + yv * h, pos + x * h - yv * h, pos - x * h - yv * h]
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
            im.paste(Image.new('RGB', s.size, (205, 214, 216)), (x0, y0), s.split()[3].point(lambda v: int(v * al)))
        im.save(os.path.join(out, name + '.png')); print(name, len(P), 'particles in view')


if __name__ == '__main__':
    {'files': files, 'preview': preview}[sys.argv[1]](sys.argv[2])
