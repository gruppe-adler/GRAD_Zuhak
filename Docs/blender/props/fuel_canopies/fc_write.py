"""Scans to layers, materials and metas of the two canopies at the fuel station -> <staging>/engine (same tree as the addon). Names and GUIDs of models, prefabs and tarp materials stay.
  python fc_write.py                                    stage
  python fc_write.py install textures | materials | models | prefabs      one step into the addon, in this order; wait for the .edds in between; prefabs only once GZ_CanopyWindComponent is compiled"""
import glob, os, re, shutil, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; argv, sys.argv = sys.argv, sys.argv[:1]; sys.path[:0] = [os.path.join(HERE, '..', '..', 'clay_houses')]
import ch_write as cw; sys.argv = argv
WORK = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_canopies'); cw.EN = EN = os.path.join(WORK, 'engine'); ADDON = cw.ADDON; P = 'Assets/Props/Bamiyan/'; D = P + 'Data/'; T = P + 'Textures/'; put, ref, gid = cw.put, cw.ref, cw.gid
FABRIC = '{13581C35484F3000}Common/Materials/Game/fabric.gamemat'; SAND, ROPE = 'Prefabs/Rocks/Cliffs/_Layers/CliffLayer_Sand', P + 'Wells/WellLayer_Rope'; SH = 'Assets/_SharedData/DetailMask/'
DET = dict(dirt9='{490DFFF4475F7EC7}' + SH + 'ST_Dirt_09_Mask1.edds', dirt2='{8A50472D717443E4}' + SH + 'ST_Dirt_02_Mask1.edds', brizolit='{FC7330716A9E08A7}' + SH + 'ST_Plaster_Brizolit_01_MASK1.edds', rust='{2563D86FF583B1EF}' + SH + 'ST_Metal_Rust_01_Mask1.edds')
FAB = {'Synthetic': 'terlenka', 'Canvas': 'rough_linen'}


def fabrics():
    """two cloth scans without their colour (the materials dye them): BCR = weave around a middle grey, roughness in alpha; NMO"""
    import numpy as np
    from PIL import Image
    for n, src in FAB.items():
        o = T + 'Bamiyan_TarpLayer_' + n; f = os.path.join(EN, o)
        if os.path.exists(f + '_NMO.edds.meta'): continue
        im = lambda k, m: np.asarray(Image.open(glob.glob(os.path.join(WORK, 'src', '%s_%s_2k.*' % (src, k)))[0]).convert(m).resize((2048, 2048), Image.LANCZOS)).astype(np.float32) / 255      # the scans are 2052 and 2053 high: no mip levels in the engine
        c, g, a, nr = im('Diffuse', 'RGB'), im('Rough', 'L'), im('AO', 'L'), im('nor_dx', 'RGB'); lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).mean(2); lin = np.clip(lin / lin.mean() * 0.42, 0, 1); s = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055); g = np.clip(g * (0.62 if n == 'Synthetic' else 0.86) / g.mean(), 0, 1); b = lambda x: (np.clip(x, 0, 1) * 255 + 0.5).astype(np.uint8); os.makedirs(os.path.dirname(f), exist_ok=True)
        for A, k in ((np.dstack([b(s)] * 3 + [b(g)]), 'BCR'), (np.dstack([b(nr[..., 0]), b(nr[..., 1]), b(0 * g), b(a)]), 'NMO')): x = f + '_%s.x.tif' % k; Image.fromarray(A, 'RGBA').save(x, compression='tiff_lzw'); cw.texture(x, o + '_' + k, k); os.remove(x)
        print(n, 'grey', lin.std().round(3), 'rough', g.mean().round(2))


def rope_mask():
    """where the rope is bleached (R), dusty (G) and dirty (B): closes on itself, laid along the rope over 24 lays"""
    import numpy as np
    from PIL import Image
    n = 512; r = np.random.RandomState(4); fy, fx = np.fft.fftfreq(n)[:, None] * n, np.fft.fftfreq(n)[None] * n

    def nz(sx, sy): a = np.fft.ifft2(np.fft.fft2(r.normal(size=(n, n))) * np.exp(-(fx / sx) ** 2 - (fy / sy) ** 2)).real; return a / a.std()
    st = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1)); M = np.stack([st(-0.9, 1.3, nz(2, 20) + 0.5 * nz(12, 90)), st(-0.2, 1.8, nz(3, 16) + 0.6 * nz(20, 80)), st(0.7, 1.9, nz(2, 24) + 0.5 * nz(16, 90))], -1); f = os.path.join(EN, T + 'x.tif'); os.makedirs(os.path.dirname(f), exist_ok=True); Image.fromarray((M * 255).astype(np.uint8)).save(f); cw.texture(f, T + 'Bamiyan_CanopyRope_MASK', 'MASK'); os.remove(f)


def layer(p):
    try: return cw.guid_of(p)
    except StopIteration: return ref(p + '.edds')


uv = lambda k, n, t: ' %s MatUVTransform "{%s}" {\n  TilingU %g\n  TilingV %g\n }\n' % (k, gid(n + k), *(t if isinstance(t, tuple) else (t, t)))


def multi(n, gm, head, L):
    s = 'MatPBRMulti {\n SurfaceProperties "%s"\n%s DirtOpacity 0\n MudOpacity 0\n' % (gm, head)
    for k, l in enumerate(L, 1): s += (' Enabled_%d 1\n' % k if k > 1 else '') + ' Color_%d %s 1\n BCR_%d "%s"\n NMO_%d "%s"\n' % (k, ' '.join('%g' % c for c in l['color']), k, layer(l['tif'] + '_BCR'), k, layer(l.get('nmo', l['tif']) + '_NMO')) + (' MaskSharpness_%d %g\n MaskOffset_%d %g\n Mask_%d "%s"\n MaskUVScale_%d %g\n' % (k, l['s'], k, l.get('o', 0), k, DET[l['m']], k, l['ms']) if 'm' in l else '') + uv('UVTransform_%d' % k, n, l['t']) + ' DetNormal_%d %g\n Roughness_%d %g\n Metalness_%d 0\n' % (k, l.get('n', 1), k, l.get('r', 1), k)
    put(D + n + '.emat', s + '}'); meta(D + n + '.emat')


def meta(p):                                                   # tarp materials keep their GUIDs
    f = os.path.join(ADDON, p + '.meta'); put(p + '.meta', open(f, encoding='utf-8').read()) if os.path.exists(f) else cw.meta(p, 'EMATResourceClass')


def keep(p):
    f = os.path.join(ADDON, p + '.meta'); return re.search(r'Name "([^"]+)"', open(f, encoding='utf-8').read()).group(1) if os.path.exists(f) else ref(p)


Y, C = T + 'Bamiyan_TarpLayer_Synthetic', T + 'Bamiyan_TarpLayer_Canvas'
TARP = {                                                       # UV unit = 1 m. Bottom up: dyed cloth, bleached by the sun, dust, water stains and grime
    'Blue': [dict(tif=Y, t=2.6, color=(0.050, 0.175, 0.47)), dict(tif=Y, t=2.6, color=(0.30, 0.52, 0.80), r=1.25, m='brizolit', s=0.2, ms=0.55), dict(tif=SAND, nmo=Y, t=2.6, color=(0.80, 1.17, 1.72), m='rust', s=0.9, ms=0.42, o=-0.02), dict(tif=Y, t=2.6, color=(0.075, 0.12, 0.19), r=1.1, m='dirt2', s=0.7, ms=0.45)],
    'Gray': [dict(tif=C, t=2.6, color=(0.44, 0.42, 0.36)), dict(tif=C, t=2.6, color=(0.92, 0.88, 0.77), r=1.05, m='brizolit', s=0.2, ms=0.62), dict(tif=SAND, nmo=C, t=2.6, color=(0.90, 1.29, 1.84), m='rust', s=0.9, ms=0.37, o=-0.02), dict(tif=C, t=2.6, color=(0.21, 0.185, 0.14), r=1.0, m='dirt2', s=0.7, ms=0.51)]}
CORD = [dict(tif=ROPE, t=1, color=(1.05, 1.0, 0.94)), dict(tif=ROPE, t=1, color=(1.75, 1.78, 1.82)), dict(tif=SAND, nmo=ROPE, t=1, color=(0.80, 1.10, 1.50), n=0.8), dict(tif=ROPE, t=1, color=(0.40, 0.36, 0.31))]
WOODM, ENDM = [cw.ref('Prefabs/Structures/ClayCompounds/Data/ClayCompound_%s.emat' % k) for k in ('Wood', 'WoodEnd')]


def stage():
    import numpy as np
    from PIL import Image
    fabrics(); rope_mask()
    multi('Bamiyan_Canopy_Rope', cw.WOODG, ' MaskMap "%s"\n%s' % (ref(T + 'Bamiyan_CanopyRope_MASK.edds'), uv('GlobalMapsUVTransform', 'rope', (1, 0.0416667))), CORD)
    old = open(os.path.join(WORK, 'before', 'Bamiyan_TarpCanvas_Patch.emat'), encoding='utf-8').read(); old = re.sub(r'\n Color [^\n]+', '\n Color 0.62 0.56 0.45 1', old); old = old if 'SurfaceProperties' in old else old.replace('{\n', '{\n SurfaceProperties "%s"\n' % FABRIC, 1); put(D + 'Bamiyan_TarpCanvas_Patch.emat', re.sub(r'SurfaceProperties "[^"]+"', 'SurfaceProperties "%s"' % FABRIC, old)); meta(D + 'Bamiyan_TarpCanvas_Patch.emat')
    tarp = lambda k: [('Bamiyan_TarpCanvas_' + k, keep(D + 'Bamiyan_TarpCanvas_%s.emat' % k)), ('Bamiyan_TarpCanvas_Patch', keep(D + 'Bamiyan_TarpCanvas_Patch.emat'))]; metal, rope = ('Bamiyan_Metal', keep(D + 'Bamiyan_Metal.emat')), ('Bamiyan_Well_Rope', keep(D + 'Bamiyan_Canopy_Rope.emat'))
    for k in ('Blue', 'Gray'):
        n = 'Bamiyan_FuelCanopy_' + k; b = os.path.join(WORK, 'build', n, n)
        if not os.path.exists(b + '_Cloth.fbx'): continue
        for m in ('MASK', 'NMO'): Image.fromarray(np.load('%s_%s.npy' % (b, m))).save('%s_%s.tif' % (b, m), compression='tiff_lzw'); cw.texture('%s_%s.tif' % (b, m), T + n + '_' + m, m)
        multi('Bamiyan_TarpCanvas_' + k, FABRIC, ' UVSrcGlobalMaps "UV set 2"\n UVSrcGlobNormal "UV set 2"\n MaskMap "%s"\n GlobalNMOMap "%s"\n GlobalLayerGlobalAO 0.8\n' % (ref(T + n + '_MASK.edds'), ref(T + n + '_NMO.edds')), TARP[k])
        cw.xob_meta(P + n + '_Frame.xob', n + '_Frame', [('Bamiyan_PoplarBark', WOODM), metal, rope, ('Bamiyan_PoplarEnd', ENDM)], [('UTM_%s_Wood' % n, [cw.WOODG]), ('UTM_%s_Cloth' % n, [FABRIC])], 0, False); cw.xob_meta(P + n + '_Cloth.xob', n + '_Cloth', tarp(k) + [metal, rope], [], 0, False)
        for part in ('_Frame', '_Cloth'): f = os.path.join(EN, P + n + part + '.xob.meta'); t = open(f, encoding='utf-8').read().replace('   ExportSceneHierarchy 1\n', '   ExportSkinning 1\n' if part == '_Cloth' else ''); open(f, 'w', newline='\n', encoding='utf-8').write(t); shutil.copyfile(b + part + '.fbx', os.path.join(EN, P + n + part + '.fbx'))
        put('Prefabs/Props/Bamiyan/%s.et' % n, prefab(k, n))


def prefab(k, n):
    """the prefab keeps its IDs: rigid frame with the colliders, the roof hangs in it as a child that the wind moves"""
    old = open(os.path.join(WORK, 'before', n + '.et'), encoding='utf-8').read(); i = re.search(r'ID "([0-9A-F]+)"', old).group(1); a, b = re.findall(r'(?:MeshObject|RigidBody) "(\{[0-9A-F]+\})"', old); g = lambda x: '{%s}' % gid(n + x)
    return """GenericEntity {
 ID "%s"
 components {
  MeshObject "%s" {
   Object "%s"
  }
  RigidBody "%s" {
   LayerPreset "BuildingFireView"
   SimState Collision
   ModelGeometry 1
  }
  Hierarchy "%s" {
  }
 }
 {
  GenericEntity {
   ID "%s"
   components {
    MeshObject "%s" {
     Object "%s"
    }
    Hierarchy "%s" {
    }
    GZ_CanopyWindComponent "%s" {
    }
   }
   coords 0 0 0
  }
 }
}
""" % (i, a, ref(P + n + '_Frame.xob'), b, g('hier'), gid(n + 'cloth'), g('cmesh'), ref(P + n + '_Cloth.xob'), g('chier'), g('wind'))


def install(step):
    pick = dict(textures=('.tif', '.edds.meta'), materials=('.emat', '.emat.meta', '.xob.meta'), models=('.fbx',), prefabs=('.et',))[step]
    for r, _, F in os.walk(EN):
        for f in sorted(F, key=lambda f: not f.endswith('.meta')):      # metas first
            if not f.endswith(pick): continue
            a = os.path.join(r, f); b = os.path.join(ADDON, os.path.relpath(a, EN)); os.makedirs(os.path.dirname(b), exist_ok=True)
            if os.path.exists(b) and open(a, 'rb').read() == open(b, 'rb').read(): continue
            for _ in range(20):
                try: shutil.copyfile(a, b); break
                except OSError: time.sleep(1)
            else: raise SystemExit('locked: ' + b)
            print(step, os.path.relpath(b, ADDON))


if __name__ == '__main__':
    if argv[1:2] == ['install']: [install(x) for x in argv[2:]]
    else: stage(); print('staged')
