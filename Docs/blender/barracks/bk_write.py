"""Materials of Barracks_E_02_GZ_Sand -> <staging>/engine (same tree as the addon). The house is the base game's model: every wall has its own place in the game's second UV set, and the
game's maps there (GLOBAL_MASK, MCR, VFX) say where plaster is worn, wet, dusty or gone. Those stay; the layers that repeat are our scans, calm ones without marks that
the eye finds again, each at its own scale. Scans with patches and joints (worn plaster) only show inside the masks.
  python bk_write.py           stage
  python bk_write.py install   copy the .emat files into the addon (names and GUIDs stay, no .meta changes)"""
import hashlib, os, re, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..')); EN = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_barracks', 'engine')
D = 'Assets/Structures/Military/Houses/Barracks_E_02/Data/'; gid = lambda s: hashlib.sha1(('barracks:' + s).encode()).hexdigest()[:16].upper(); S = 'Prefabs/Structures/'; SH = 'Assets/_SharedData/'
STONE = '{D745FD8FC67DB26A}Common/Materials/Game/stone.gamemat'
OLD, FLAT, CLAY, CONC, CONCD, BRICK = S + 'AfghanHouses/_Layers/HouseLayer_PlasterWorn', S + 'Mosque_01/_Layers/MosqueV5Layer_Plaster', S + 'AfghanHouses/_Layers/HouseLayer_ClayPlaster', S + 'Mosque_01/_Layers/MosqueV5Layer_Concrete', S + 'Mosque_01/_Layers/MosqueV5Layer_ConcreteDark', S + 'FarewellGate_01/_Layers/GateLayer_BrickTan'
SAND = 'Prefabs/Rocks/Cliffs/_Layers/CliffLayer_Sand'
GAME = {k: '{%s}%s' % v for k, v in dict(MCR=('D29487853F44B79C', D + 'Barracks_02_EXT_v2_MCR.edds'), MASK=('B679E9ED8AC05010', D + 'Barracks_02_EXT_v2_GLOBAL_MASK.edds'), VFX=('6655B32EC8A9C4B0', D + 'Barracks_02_EXT_v2_VFX.edds'),
    MLOD=('A159668C0A5AC860', D + 'Barracks_E_02_EXT_MLOD_v2_BCR.edds'), BRIZ=('0353BAA5380E9B7B', SH + 'Plaster/ST_Plaster_Brizolit_01_NMO.edds'), ROUGH=('1C5B574FA1CE7490', SH + 'Concrete/ST_Concrete_Rough_01_NMO.edds'),
    DET9=('490DFFF4475F7EC7', SH + 'DetailMask/ST_Dirt_09_Mask1.edds'), DET2=('8A50472D717443E4', SH + 'DetailMask/ST_Dirt_02_Mask1.edds'), PEEL=('A3B4218CCE57A275', SH + 'DetailMask/ST_Paint_peeling_03_Mask1.edds'), BRIZM=('FC7330716A9E08A7', SH + 'DetailMask/ST_Plaster_Brizolit_01_MASK1.edds'), RUST=('2563D86FF583B1EF', SH + 'DetailMask/ST_Metal_Rust_01_Mask1.edds')).items()}


def layer(p, kind):
    """our scan by its .edds.meta, so that the GUID is the one Workbench uses"""
    if p in GAME: return GAME[p]
    f = os.path.join(ADDON, p + '_%s.edds.meta' % kind); return re.search(r'Name "([^"]+)"', open(f, encoding='utf-8').read()).group(1)


def multi(n, head, layers, mud, dirt):
    f = lambda c: ' '.join('%g' % x for x in c); uv = lambda k, t: ' %s MatUVTransform "{%s}" {\n  TilingU %g\n  TilingV %g\n  OffsetU %g\n  OffsetV %g\n }\n' % (k, gid(n + k), t[0], t[0], t[1], t[2])
    s = 'MatPBRMulti {\n SurfaceProperties "%s"\n GlobalMCRMap "%s"\n UVSrcGlobalMaps "UV set 2"\n MaskMap "%s"\n VFXMap "%s"\n' % (STONE, GAME['MCR'], GAME['MASK'], GAME['VFX']) + ''.join(' %s %g\n' % x for x in head.items() if not isinstance(x[1], tuple))
    s += ''.join(' GlobalNMOMap "%s"\n' % layer(v[0], 'NMO') + uv('GlobalNMOUVTransform', v[1]) for k, v in head.items() if isinstance(v, tuple))
    for nm, x in (('Mud', mud), ('Dirt', dirt)):
        if not x: s += ' %sOpacity 0\n' % nm; continue
        s += ' %sOpacity %g\n' % (nm, x['op']) + (' DirtLayerSharpness %g\n' % x['sharp'] if nm == 'Dirt' else '') + ' %sColor %s 1\n %sRoughness %g\n %sBCRMap "%s"\n' % (nm, f(x['color']), nm, x.get('rough', 1), nm, layer(x['tif'], 'BCR')) + (' MudMetalness 0\n MudDetNormal %g\n MudNMOMap "%s"\n' % (x.get('nrm', 1), layer(x['tif'], 'NMO')) if nm == 'Mud' else '') + ' %sMaskMap "%s"\n' % (nm, GAME[x['mask']]) + uv(nm + 'UVTransform', x['uv'])
    for k in range(4, 0, -1):
        l = layers[k - 1]; s += (' Enabled_%d 1\n' % k if k > 1 else '') + ' Color_%d %s 1\n BCR_%d "%s"\n NMO_%d "%s"\n' % (k, f(l['color']), k, layer(l['tif'], 'BCR'), k, layer(l.get('nmo', l['tif']), 'NMO'))
        if k > 1: s += ' MaskSharpness_%d %g\n MaskOffset_%d %g\n Mask_%d "%s"\n MaskUVScale_%d %g\n' % (k, l['sharp'], k, l['off'], k, GAME[l['mask']], k, l['ms'])
        s += uv('UVTransform_%d' % k, l['uv']) + ' DetNormal_%d %g\n Roughness_%d %g\n Metalness_%d 0\n' % (k, l.get('nrm', 1), k, l.get('rough', 1), k)
    return s + '}\n'


L = lambda tif, tile, color, mask=None, sharp=1, off=0, ms=1, **k: dict(tif=tif, uv=(tile + (0, 0))[:3] if isinstance(tile, tuple) else (tile, 0, 0), color=color, mask=mask, sharp=sharp, off=off, ms=ms, **k)
MAT = {                                                        # UV unit = 2 m. Masks: R = layer 2 (faded, from the eaves down), G = layer 3 and B = layer 4 (worn edges, feet, spots); mud = where the plaster has come off
    'Walls': (dict(MaskRedScale=1, MaskGreenScale=1.3, MaskBlueScale=0.75, NormalPower=0.08, nmo=('ROUGH', (0.3, 0, 0))),
              [L(CLAY, 1.37, (0.84, 0.93, 1.03), nmo='BRIZ', nrm=0.8), L(CLAY, (1.13, 0.37, 0.21), (1.06, 1.19, 1.34), 'BRIZM', 4, 0.0, 0.65, nmo='BRIZ', nrm=0.9), L(OLD, (0.275, 0.13, 0.44), (0.70, 0.72, 0.74), 'PEEL', 3, 0.05, 0.71), L(CONC, (0.83, 0.52, 0.09), (0.56, 0.52, 0.46), 'DET9', 6, 0.05, 0.5)],
              dict(op=0.67, color=(0.56, 0.60, 0.59), tif=BRICK, mask='DET9', uv=(1.0, 0.025, 0.0), nrm=1.4), dict(op=0.50, sharp=1.3, color=(0.60, 0.82, 1.12), tif=SAND, mask='RUST', uv=(1.5, 0, 0))),
    'Base': (dict(MaskBlueScale=0.5, NormalPower=0.35, nmo=('ROUGH', (0.9, 0, 0))),
             [L(CONC, 0.77, (0.74, 0.69, 0.60)), L(CLAY, (0.91, 0.3, 0.6), (0.60, 0.57, 0.52), 'PEEL', 2.5, 0.0, 1.59, nmo='BRIZ'), L(CONCD, (1.13, 0.41, 0.17), (0.80, 0.74, 0.64), 'PEEL', 1.3, 0.02, 0.41, nmo=CONC), L(CONCD, (0.67, 0.2, 0.7), (0.62, 0.56, 0.47), 'DET2', 2.7, 0.13, 1.37, nmo=CONC)],
             dict(op=0.70, color=(0.47, 0.50, 0.49), tif=BRICK, mask='DET9', uv=(1.0, 0, 0), nrm=1.2), dict(op=0.38, sharp=2.4, color=(0.50, 0.69, 0.94), tif=SAND, mask='RUST', uv=(1.5, 0, 0))),
    'Chimneys': (dict(MaskRedScale=0.6, MaskGreenScale=0.5, MaskBlueScale=0.41, OverlayBlackPower=0.8, NormalPower=0.10, nmo=('ROUGH', (0.6, 0, 0))),
                 [L(CLAY, 1.37, (0.74, 0.81, 0.88), nmo='BRIZ', nrm=0.6), L(CLAY, (0.79, 0.4, 0.1), (0.95, 1.06, 1.18), 'BRIZM', 6, 0.1, 0.48, nmo='BRIZ', nrm=0.7), L(OLD, (0.302, 0.2, 0.3), (0.66, 0.67, 0.68), 'PEEL', 5, 0.0, 1.3), L(BRICK, 1.0, (0.55, 0.58, 0.56), 'PEEL', 8, 0.0, 1.0)],
                 None, dict(op=0.10, sharp=8, color=(0.60, 0.82, 1.12), tif=SAND, mask='DET9', uv=(1.5, 0, 0)))}


def stage():
    for n, a in MAT.items(): f = os.path.join(EN, D, 'Barracks_E_02_GZ_Sand_%s.emat' % n); os.makedirs(os.path.dirname(f), exist_ok=True); open(f, 'w', newline='\n').write(multi(n, *a))
    # far away the whole house is one picture; ours has to be the game's, it carries the roof and the windows
    open(os.path.join(EN, D, 'Barracks_E_02_GZ_Sand_MLOD.emat'), 'w', newline='\n').write('MatPBRBasic {\n SurfaceProperties "%s"\n Color 1.24 1.2 1.14 1\n BCRMap "%s"\n MetalnessScale 0\n}\n' % (STONE, GAME['MLOD']))


if __name__ == '__main__':
    stage(); print('staged')
    if sys.argv[1:] == ['install']:
        for n in list(MAT) + ['MLOD']: shutil.copyfile(os.path.join(EN, D, 'Barracks_E_02_GZ_Sand_%s.emat' % n), os.path.join(ADDON, D, 'Barracks_E_02_GZ_Sand_%s.emat' % n)); print('installed', n)
