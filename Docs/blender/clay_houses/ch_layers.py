"""Material layers of the compounds (preview and .emat writer) and the preview cameras. Tiling is on UV set 1 (1/32 per metre): tile T
repeats T/32 times a metre. Colours are linear multipliers. Mask order: layer 2 = R, 3 = G, 4 = B, each over what is below."""
import math as _math, os as _os
from ch_layout import HOUSES, EXTRA, ZO
_H, _D, _C, _T = 'Prefabs/Structures/AfghanHouses/_Layers/HouseLayer_', 'Prefabs/Structures/DirtWall_01/_Layers/DirtWallLayer_', 'Prefabs/Rocks/Cliffs/_Layers/CliffLayer_', 'Assets/Tunnels/TT/Support/Textures/TT_Sup_'


# Terrace houses and clay compounds: earth walls in the colour of the ground they stand on (rule of ../atc_houses/ah_spec.py soil()). MEAN = mean colour of the layer files, linear
MEAN = {'ClayPlaster': (.396, .276, .166), 'ClayEven': (.450, .345, .245), 'StoneTan': (.522, .405, .271), 'Broken': (.364, .258, .159), 'Mud': (.392, .280, .173), 'Plates': (0.408, 0.291, 0.183), 'Sand': (.344, .204, .102), 'Wall': (.198, .124, .059)}
_M = ((.4124, .3576, .1805), (.2126, .7152, .0722), (.0193, .1192, .9505)); _MI = ((3.2406, -1.5372, -.4986), (-.9689, 1.8758, .0415), (.0557, -.2040, 1.0570)); _W = (.9505, 1.0, 1.089)


def lch(c):
    f = [(v ** (1 / 3) if v > .008856 else 7.787 * v + 16 / 116) for v in (sum(m * x for m, x in zip(r, c)) / w for r, w in zip(_M, _W))]; a, b = 500 * (f[0] - f[1]), 200 * (f[1] - f[2]); return 116 * f[1] - 16, _math.hypot(a, b), _math.degrees(_math.atan2(b, a)) % 360


def unlch(L, C, h):
    y = (L + 16) / 116; f = (y + C * _math.cos(_math.radians(h)) / 500, y, y - C * _math.sin(_math.radians(h)) / 200); x = [w * (v ** 3 if v ** 3 > .008856 else (v - 16 / 116) / 7.787) for v, w in zip(f, _W)]; return [max(0.0, sum(m * v for m, v in zip(r, x))) for r in _MI]


def soil(l, chroma=16.5, new=None, lift=1.5, **more):          # same brightness as the old layer (a touch lighter), chroma and hue of the soil; new = another layer file for it, 4 m wide
    old = l['tif'].split('_')[-1]; L, C, h = lch([x * y for x, y in zip(l['color'], MEAN[old])]); w = unlch(L + lift, chroma + .45 * (C - 25), 74 + .4 * (h - 73)); m = MEAN[new or old]
    return {**l, 'color': tuple(round(min(x / y, 1.0), 3) for x, y in zip(w, m)), **(dict(tif=_H + new, nmo=_H + new, tile=8) if new else {}), **more}

# HouseLayer_ClayPlaster_NMO carries the relief of a thatched wall (fur up close): its colour is used with the relief of CliffLayer_Sand
def layers(i, slot):
    q = _layers(i, slot); foot = ZO or (HOUSES.get(i) or EXTRA[i]).get('stone')      # a house on a rubble foot has the terrace houses' list
    if slot == 'Outside' and not foot:                           # clay compounds: the net of cracks (Plates) becomes patches of even clay
        return [soil(q[0], new='ClayEven', nmo=_H + 'ClayEven'), soil(q[1]), soil(q[2], 15.5, new='ClayEven', tile=9.4), soil(q[3], lift=1)]
    if slot == 'Outside': return [soil(q[0], new='ClayEven', nmo=_H + ('ClayCracked' if i[0] in 'BEG' or i[-1] in 'BEG' else 'ClayEven')), soil(q[1], 12.5), soil(q[2]), soil(q[3], lift=1)]
    if slot == 'Inside': return [soil(q[0], new='ClayEven'), soil(q[1]), soil(q[2], 17.5, lift=0), {**q[3], 'tif': _H + 'ClayEven', 'nmo': _H + 'ClayEven', 'tile': 8.6}]
    return [soil(q[0], 20, lift=0), soil(q[1], 17, lift=0), soil(q[2], 17.5, lift=0), q[3]]          # half way to the tunnels the cellars lead into


def _layers(i, slot):
    t = (HOUSES.get(i) or EXTRA[i])['tint']; c = lambda *a: tuple(round(x * y, 3) for x, y in zip(a, t))
    if slot == 'Outside':
        return [dict(tif=_H + 'ClayPlaster', nmo=_C + 'Sand', tile=22, color=c(0.86, 0.80, 0.72)), dict(tif=_D + 'Broken', tile=26, color=c(0.86, 0.78, 0.66)), dict(tif=_D + 'Plates', tile=20, color=c(0.92, 0.88, 0.82)), dict(tif=_D + 'Mud', tile=26, color=c(0.62, 0.53, 0.44))] if not (ZO or (HOUSES.get(i) or EXTRA[i]).get('stone')) else [dict(tif=_H + 'ClayPlaster', nmo=_C + 'Sand', tile=22, color=c(0.86, 0.80, 0.72)), dict(tif=_C + 'StoneTan', tile=20, color=c(0.62, 0.58, 0.53)), dict(tif=_D + 'Broken', tile=26, color=c(0.80, 0.71, 0.59)), dict(tif=_D + 'Mud', tile=26, color=c(0.60, 0.52, 0.43))]
    if slot == 'Inside':
        return [dict(tif=_H + 'ClayPlaster', nmo=_C + 'Sand', tile=24, color=c(0.92, 0.86, 0.78)), dict(tif=_D + 'Mud', tile=24, color=c(0.80, 0.72, 0.60)), dict(tif=_C + 'Sand', tile=34, color=(0.62, 0.60, 0.58)), dict(tif=_H + 'ClayPlaster', nmo=_C + 'Sand', tile=19, color=(0.13, 0.11, 0.10))]
    return [dict(tif=_T + 'Wall', tile=24, color=(0.8, 0.68, 0.54)), dict(tif=_C + 'StoneTan', tile=22, color=(0.42, 0.33, 0.23)), dict(tif=_C + 'Sand', tile=34, color=(0.40, 0.37, 0.35)), dict(tif=_T + 'Wall', tile=24, color=(0.17, 0.14, 0.12))]


SIMPLE = {'ClayCompound_Rope': dict(tif=_os.path.join(_os.path.expanduser('~'), 'Documents', 'Shashpul_terrace_houses', 'rope_preview', 'ST_Rope_BW'), ext='.png', maps=('{6D8FCF72B491F7C5}Assets/_SharedData/Fabric/ST_Rope_BW_BCR.edds', '{555774E06DE6A55B}Assets/_SharedData/Fabric/ST_Rope_BW_NMO.edds'), tile=1.0, color=(0.98, 0.76, 0.46)), 'ClayCompound_Slab': dict(tif=_C + 'StoneTan', tile=1.0, color=(0.66, 0.63, 0.59)), 'ClayCompound_WoodEnd': dict(tif='Prefabs/Structures/ClayCompounds/Data/ClayCompound_WoodEnd', tile=1.0, color=(0.66, 0.53, 0.40)), 'ClayCompound_Wood': dict(tif=_D + 'Wood', tile=1.0, color=(0.62, 0.50, 0.38)), 'ClayCompound_Mat': dict(tif='Assets/Props/Bamiyan/Textures/Bamiyan_Burlap', tile=1.0, color=(0.75, 0.66, 0.50)), 'TT_Ground': dict(tif=_T + 'Wall', tile=24, color=(0.6, 0.5, 0.4))}
# matting and poles: four layers whose mask repeats on UV set 1 (ch_ceiling.py): size of the mask, its files, the layers from the bottom up
_B = 'Prefabs/Structures/ClayCompounds/Data/'
TILED = {'ClayCompound_Mat': dict(mask=0.09375, layers=[dict(tif=_B + 'ClayLayer_Reed', tile=1.15, color=(0.50, 0.47, 0.50)), dict(tif=_B + 'ClayLayer_Rush', tile=0.4167, color=(0.66, 0.53, 0.37)), dict(tif=_B + 'ClayLayer_Stems', tile=1.4, color=(0.98, 0.74, 0.47)), dict(tif=_D + 'Mud', tile=0.61, color=(0.36, 0.28, 0.21))]),
         'ClayCompound_Wood': dict(mask=0.2, layers=[dict(tif=_D + 'Wood', tile=1.0, color=(0.62, 0.50, 0.38)), dict(tif=_B + 'ClayLayer_SmoothWood', tile=1.33, color=(0.98, 0.90, 0.80)), dict(tif=_H + 'PoplarBark', tile=0.8, color=(0.80, 0.70, 0.60)), dict(tif=_D + 'Wood', tile=0.62, color=(0.20, 0.15, 0.11))])}
VIEWS = {
    '01': dict(out=dict(yard=((1.2, 5.6, 1.7), (-1.6, -2.4, 1.3), 68), hallfront=((0.2, 1.6, 1.7), (-2.2, -2.3, 1.45), 66), westfront=((-1.2, 3.2, 1.7), (-5.2, 0.9, 1.4), 62), close=((-3.75, -1.65, 1.35), (-3.9, -2.2, 1.2), 60), closefoot=((-0.45, -1.7, 0.75), (-0.5, -2.25, 0.35), 62), kitchen=((0.2, 3.6, 1.7), (4.6, 0.8, 1.6), 62)),
               **{'in': dict(hall=((-0.95, -3.1, 1.8), (-3.6, -6.0, 1.35), 82), hall2=((-3.8, -6.2, 1.8), (-1.2, -2.9, 1.4), 82), west=((-5.0, -2.3, 1.8), (-8.2, -5.4, 0.9), 84), living=((-5.8, 2.0, 1.8), (-7.6, -1.2, 1.2), 82), dome=((6.7, 2.5, 1.7), (4.4, -0.9, 1.9), 84), inclose=((-2.2, -6.05, 1.5), (-2.5, -6.65, 1.35), 62), stairdown=((-8.7, -4.4, 1.9), (-6.6, -5.4, -0.9), 80))},
               cellar=dict(cellar=((0.3, -3.6, -1.95), (-3.2, -5.4, -2.5), 84), cellar2=((2.0, -4.7, -1.95), (5.4, -3.0, -2.5), 84), stairup=((-3.0, -5.2, -2.0), (-6.5, -5.3, -1.4), 78), tunnel=((3.0, -3.6, -2.0), (6.5, -3.6, -2.4), 72), cclose=((-0.9, -3.15, -2.2), (-1.0, -2.65, -2.4), 66))),
    '02': dict(out=dict(yard=((-1.4, 6.6, 1.7), (-0.6, -1.6, 1.3), 68), hallfront=((-0.4, 1.9, 1.7), (-3.4, -0.7, 1.4), 66), storefront=((-1.0, 5.8, 1.7), (-5.2, 3.0, 1.3), 62), close=((-3.55, -0.05, 1.4), (-3.7, -0.6, 1.25), 60), closefoot=((-1.6, -0.1, 0.8), (-1.75, -0.65, 0.4), 62), kitchen=((0.2, 3.9, 1.7), (4.6, 0.9, 1.6), 62)),
               **{'in': dict(hall=((-2.0, -1.5, 1.8), (-4.6, -4.6, 1.35), 82), sleep=((-6.3, -0.5, 1.8), (-9.0, -3.8, 1.1), 82), passage=((-0.9, -2.9, 1.8), (3.0, -2.9, 1.4), 76), guest=((3.1, -1.7, 1.8), (6.0, -4.8, 1.3), 82), dome=((6.1, 2.6, 1.7), (4.4, -0.5, 1.9), 84), store=((-4.2, 3.3, 1.6), (-5.7, 1.7, 1.5), 84), inclose=((-3.8, -4.25, 1.5), (-4.05, -4.85, 1.35), 62), stairdown=((10.0, -2.3, 1.9), (8.0, -3.4, -0.9), 80))},
               cellar=dict(cellar=((1.1, -2.1, -1.95), (4.6, -4.2, -2.5), 84), cellar2=((-0.7, -2.0, -1.95), (-4.4, -3.6, -2.5), 84), stairup=((4.4, -3.2, -2.0), (7.9, -3.3, -1.4), 78), tunnel=((-2.4, -2.6, -2.0), (-6.0, -2.6, -2.4), 72), cclose=((1.9, -1.8, -2.2), (2.0, -1.25, -2.4), 66)))}
VIEWS['01']['out'].update(roof=((-1.2, -6.4, 4.9), (-6.5, -2.5, 3.0), 78), roofstair=((3.4, -9.6, 1.7), (-1.0, -7.4, 2.0), 66))
VIEWS['02']['out'].update(roof=((-2.0, -4.6, 4.95), (5.5, -2.2, 2.9), 78), roofstair=((1.6, -7.9, 1.7), (-3.4, -5.6, 2.0), 66))
VIEWS['03'] = dict(out=dict(yard=((1.6, 5.6, 1.7), (-0.8, -2.0, 1.9), 72), tower=((9.5, 4.5, 1.7), (4.6, -3.6, 3.0), 62), stairfoot=((-1.2, 3.9, 1.7), (-4.4, -0.6, 1.9), 66), roof=((-3.4, -2.6, 4.8), (3.6, -4.4, 4.2), 78), close=((-0.35, -1.3, 1.4), (-0.35, -2.1, 1.3), 60), closefoot=((-1.95, -1.4, 0.8), (-2.1, -2.0, 0.4), 62)),
    **{'in': dict(hall=((1.9, -2.7, 1.8), (-2.2, -5.4, 1.35), 82), corner=((-5.0, -2.2, 1.8), (-8.0, -5.2, 0.9), 84), wing=((-5.4, 2.4, 1.8), (-7.6, -1.0, 1.2), 82), upper=((3.3, -2.8, 4.8), (6.2, -5.6, 4.2), 84), inclose=((0.3, -5.25, 1.5), (0.3, -5.85, 1.35), 62), stairdown=((-8.4, -4.1, 1.9), (-6.3, -5.1, -0.9), 80))},
    cellar=dict(cellar=((0.8, -2.8, -1.95), (-2.8, -5.0, -2.5), 84), cellar2=((1.5, -1.2, -1.95), (-1.0, 1.9, -2.5), 84), stairup=((-2.7, -4.9, -2.0), (-6.2, -5.0, -1.4), 78), tunnel=((0.0, 0.2, -2.0), (0.2, 3.6, -2.4), 72), cclose=((-0.9, -5.1, -2.2), (-0.9, -5.7, -2.4), 66)))
VIEWS['04'] = dict(out=dict(yard=((0.6, 8.2, 1.7), (-0.4, -1.2, 1.8), 74), veranda=((3.2, 0.4, 1.75), (-3.6, -0.6, 1.5), 78), guest=((9.6, 5.2, 1.7), (5.6, -0.6, 2.8), 64), roof=((-3.6, -4.6, 4.85), (4.6, -2.8, 4.0), 78), roofstair=((5.4, -8.2, 1.7), (0.4, -5.9, 2.0), 66), close=((-3.0, -0.3, 1.4), (-3.1, -0.95, 1.3), 60), closefoot=((0.9, -0.35, 0.8), (0.95, -0.95, 0.4), 62)),
    **{'in': dict(living=((-0.9, -1.8, 1.8), (-3.8, -4.6, 1.35), 82), hall=((0.3, -1.8, 1.8), (3.2, -4.8, 1.35), 82), women=((-5.4, -1.8, 1.8), (-7.8, -4.8, 1.0), 82), dome=((-5.7, 2.0, 1.7), (-7.8, -0.5, 1.9), 84), upper=((4.7, -0.3, 4.75), (7.4, -3.6, 4.1), 84), inclose=((-3.6, -4.35, 1.5), (-3.6, -4.95, 1.35), 62), stairdown=((6.4, -0.3, 1.9), (7.4, -2.4, -0.9), 80))},
    cellar=dict(cellar=((4.7, -5.4, -1.95), (7.4, -8.0, -2.5), 84), cellar2=((3.4, -5.0, -1.95), (0.8, -7.6, -2.5), 84), stairup=((7.2, -6.2, -2.0), (7.3, -2.8, -1.4), 78), tunnel=((2.4, -6.5, -2.0), (-1.1, -6.4, -2.4), 72), cclose=((5.4, -7.8, -2.2), (5.4, -8.4, -2.4), 66)))
VIEWS['05'] = dict(out=dict(court=((-1.9, 2.2, 1.7), (1.8, -2.4, 1.5), 82), court2=((1.0, -1.9, 1.7), (-2.4, 2.2, 1.7), 82), gate=((-1.6, 10.2, 1.7), (0.2, 4.5, 1.5), 62), roof=((5.6, -5.8, 4.8), (-3.5, 0.5, 2.9), 80), close=((-0.85, -1.9, 1.4), (-0.88, -2.5, 1.3), 60), closefoot=((-2.0, 1.0, 0.8), (-2.7, 0.9, 0.4), 62)),
    **{'in': dict(hall=((2.1, -3.4, 1.8), (-1.7, -6.1, 1.35), 82), sleep=((-3.3, -3.3, 1.8), (-6.3, -6.3, 1.1), 82), dome=((-3.7, -0.3, 1.7), (-6.2, -1.9, 1.9), 84), dome2=((-3.7, 2.6, 1.7), (-6.2, 1.0, 1.9), 84), stable=((2.1, 3.9, 1.8), (6.2, 5.8, 1.2), 82), inclose=((-0.5, -5.85, 1.5), (-0.5, -6.45, 1.35), 62), stairdown=((6.6, -5.2, 1.9), (4.4, -6.2, -0.9), 80))},
    cellar=dict(cellar=((-2.2, -3.6, -1.95), (1.4, -6.2, -2.5), 84), cellar2=((-3.5, -3.6, -1.95), (-6.2, -5.8, -2.5), 84), stairup=((1.0, -5.9, -2.0), (4.4, -6.1, -1.4), 78), tunnel=((-4.8, -4.0, -2.0), (-4.8, -7.6, -2.4), 72), cclose=((-1.2, -6.1, -2.2), (-1.2, -6.7, -2.4), 66)))
# own doors: the scanned timber as base, then bleached (R), damp and rotten foot (G), dark and greasy from hands (B)
DOOR_LAYERS = [dict(tif=_D + 'Wood', tile=1.0, color=(0.60, 0.44, 0.30)), dict(tif=_D + 'Wood', tile=0.83, color=(0.95, 0.88, 0.78)), dict(tif=_D + 'Wood', tile=1.0, color=(0.26, 0.19, 0.14)), dict(tif=_D + 'Wood', tile=1.0, color=(0.34, 0.22, 0.13))]
# small own parts with a relief and a mask of their own (material name -> layers); the pile: old and dry, earth and ash thrown over it, fresh, straw
_SOIL = [dict(tif=_D + 'Mud', tile=40, color=(0.25, 0.180, 0.128)), dict(tif=_C + 'Sand', tile=44, color=(0.40, 0.375, 0.345)), dict(tif=_D + 'Mud', tile=52, color=(0.115, 0.074, 0.046)), dict(tif=_D + 'Straw', tile=52, color=(0.40, 0.31, 0.22))]
OWN = {'ClayCompound_LatrineFlap': DOOR_LAYERS, 'ClayCompound_LatrineFlapFrame': DOOR_LAYERS, 'ClayCompound_LatrinePile': _SOIL}
