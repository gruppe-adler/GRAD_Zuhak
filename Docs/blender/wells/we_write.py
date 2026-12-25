"""Scans to layers, materials, metas and prefabs of the wells -> <staging>/engine (same tree as the addon).
  python we_write.py prep            height maps for we_build.py
  python we_write.py                 stage
  python we_write.py install textures | materials | models | prefabs      copies one step into the addon, in this order; wait for the .edds in between"""
import glob, os, re, shutil, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path[:0] = [os.path.join(HERE, '..', 'clay_houses')]
import ch_write as cw
WORK = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_wells'); cw.EN = EN = os.path.join(WORK, 'engine'); ADDON = cw.ADDON; D = 'Assets/Props/Bamiyan/Wells/'; put, ref, gid = cw.put, cw.ref, cw.gid
H, W_, C, CC = 'Prefabs/Structures/AfghanHouses/_Layers/HouseLayer_', 'Prefabs/Structures/DirtWall_01/_Layers/DirtWallLayer_', 'Prefabs/Rocks/Cliffs/_Layers/CliffLayer_', 'Prefabs/Structures/ClayCompounds/Data/'
STONE = '{D745FD8FC67DB26A}Common/Materials/Game/stone.gamemat'; WS, WM = D + 'WellLayer_FieldStone', 'Assets/Tunnels/Cave/Textures/Cave_Sediment'      # trodden mud: brown_mud_03, already in the addon
WOODM, ENDM = [cw.ref(CC + 'ClayCompound_%s.emat' % k) for k in ('Wood', 'WoodEnd')]; IRONM = '{D8DDAAAE78E2F36C}Prefabs/Structures/AfghanHouses/Data/AfghanHouse_ForgedIron.emat'


def layers():
    """the scans as BCR (roughness in alpha) and NMO"""
    import numpy as np
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None; S = os.path.join(WORK, 'src')
    for n, r, out in (('old_stone_wall', '4k', WS),):
        f = os.path.join(EN, out); os.makedirs(os.path.dirname(f), exist_ok=True)
        if not os.path.exists(f + '_NMO.tif'):
            im = lambda k, m: np.asarray(Image.open(glob.glob(os.path.join(S, '%s_%s_%s.*' % (n, k, r)))[0]).convert(m)); a, g, o, nr = im('Diffuse', 'RGB'), im('Rough', 'L'), im('AO', 'L'), im('nor_dx', 'RGB'); z = np.zeros_like(g)
            for x, k in ((np.dstack([a, g]), 'BCR'), (np.dstack([nr[..., :2], z, o]), 'NMO')): Image.fromarray(x, 'RGBA').save('%s_%s.tif' % (f, k), compression='tiff_lzw')
        for k in ('BCR', 'NMO') if not os.path.exists(f + '_NMO.edds.meta') else (): t = os.path.join(EN, out + '_%s.tif' % k); shutil.copyfile(t, t + '.x'); cw.texture(t + '.x', out + '_' + k, k); os.remove(t + '.x')


def rope_layer():
    """rope of three strands, 1024 x 2048: twice round (u) and four lays along (v), so every edge closes on itself. The strands are worked out as relief,
    the fibres come from a scan of cut reed (thatch_roof_angled), squeezed to a tenth across and pulled out along the rope"""
    import numpy as np
    from PIL import Image
    out = os.path.join(EN, D + 'WellLayer_Rope'); src = os.path.join(WORK, 'src', 'thatch_roof_angled_%s_4k.%s')
    if os.path.exists(out + '_NMO.edds.meta') and os.path.getmtime(out + '_NMO.edds.meta') > os.path.getmtime(__file__): return
    Image.MAX_IMAGE_PIXELS = None; W, H = 1024, 2048; RR = 0.0115; LX, LY = 2 * 2 * np.pi * RR, 4 * 13.2 * RR; u, v = np.meshgrid((np.arange(W) + 0.5) / W, 1 - (np.arange(H) + 0.5) / H); fr = lambda x: x - np.floor(x); rng = np.random.RandomState(3)
    sg = 6 * u + 12 * v; sid = np.floor(sg).astype(int) % 6; x = 2 * fr(sg) - 1; ph = x * np.pi / 3; a, c = 0.464, 0.536; rho = c * np.cos(ph) + np.sqrt(np.maximum(a * a - (c * np.sin(ph)) ** 2, 0)); lobe = (np.maximum(rho, 0.76) - 1) * RR      # three round strands laid together, pressed into each other
    f = lambda k, m: np.asarray(Image.open(src % k).convert(m) if m else Image.open(src % k)).astype(np.float32); col, dsp, rgh = f(('Diffuse', 'jpg'), 'RGB') / 255, f(('Displacement', 'png'), None), f(('Rough', 'jpg'), 'L') / 255; dsp = dsp if dsp.ndim == 2 else dsp[..., 0]; lo, hi = np.percentile(dsp, [2, 98]); dsp = np.clip((dsp - lo) / (hi - lo), 0, 1)
    box = lambda A, w, h: np.asarray(Image.fromarray((A * 255).clip(0, 255).astype(np.uint8)).resize((w, h), Image.BOX)).astype(np.float32) / 255; w0 = 512; col, dsp, rgh = box(col, w0, H), box(dsp, w0, H), box(rgh, w0, H)      # one sheet of the scan = half the width, the whole length
    ox, oy = rng.randint(0, w0, 6)[sid], rng.randint(0, H, 6)[sid]; X = (np.round(u * W + 40 * x + ox - 0 * v).astype(int)) % w0; Y = (np.round((1 - v) * H).astype(int) + oy) % H; col, dsp, rgh = col[Y, X], dsp[Y, X], rgh[Y, X]
    wob = 0.18 * np.sin(2 * np.pi * (3 * v + 2 * u + sid * 0.37)) + 0.12 * np.sin(2 * np.pi * (7 * v - u + sid * 0.61)); yn = 48 * u - 8 * v + wob + 0.6 * x + sid * 0.31; y = 2 * fr(yn) - 1; yarn = np.sqrt(1 - 0.92 * y * y); hh = lobe + 0.00034 * yarn + 0.00030 * (dsp - 0.5)      # yarns of the strand, each a little twist of fibres
    g = lambda A, ax, d: (np.roll(A, -1, ax) - np.roll(A, 1, ax)) / (2 * d); sx, sy = g(hh, 1, LX / W), -g(hh, 0, LY / H); k = 1.7 / np.maximum(1.7, np.hypot(sx, sy)); nx, ny = -sx * k, -sy * k; nl = np.sqrt(nx * nx + ny * ny + 1); nx, ny = nx / nl, ny / nl
    groove = np.clip((np.abs(x) - 0.70) / 0.30, 0, 1) ** 1.5; yg = np.clip((np.abs(y) - 0.72) / 0.28, 0, 1); ao = np.clip(1 - 0.70 * groove - 0.22 * yg - 0.18 * (0.5 - dsp).clip(0, 1) * 2, 0, 1)
    lum = col.mean(2, keepdims=True); hue = col / np.maximum(lum, 1e-3); base = np.array([0.560, 0.470, 0.345]); L = (lum / lum.mean()) ** 0.75; tone = (np.array([1.0, 0.95, 1.04, 0.92, 0.98, 1.03])[sid] * (1 + 0.05 * np.sin(2 * np.pi * (v + sid / 6))))[..., None]; c_ = base * L * (0.55 + 0.45 * hue) * tone * (1 - 0.50 * groove - 0.16 * yg)[..., None]      # old hemp: grey-brown, dirt in the grooves
    ro = np.clip(0.86 + 0.25 * (rgh - rgh.mean()) + 0.06 * groove, 0.6, 1); b = lambda A: (np.clip(A, 0, 1) * 255 + 0.5).astype(np.uint8); os.makedirs(os.path.dirname(out), exist_ok=True)
    for A, k in ((np.dstack([b(c_), b(ro)]), 'BCR'), (np.dstack([b(nx * 0.5 + 0.5), b(1 - (ny * 0.5 + 0.5)), b(0 * nx), b(ao)]), 'NMO')): Image.fromarray(A, 'RGBA').save(out + '_%s.x.tif' % k, compression='tiff_lzw'); cw.texture(out + '_%s.x.tif' % k, D + 'WellLayer_Rope_' + k, k); os.remove(out + '_%s.x.tif' % k)
    print('rope layer', c_.mean((0, 1)).round(3), 'steepest', float(np.hypot(sx, sy).max().round(2)))


def prep():
    """height maps of the scans, 2048 px, for the builder"""
    import numpy as np
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None; S = os.path.join(WORK, 'src')
    a = np.asarray(Image.open(os.path.join(ADDON, W_ + 'Plates_NMO.tif')))[..., 3].astype(np.float32); np.save(os.path.join(S, 'plates.npy'), np.asarray(Image.fromarray(a).resize((2048, 2048), Image.BOX))); print('plates', np.percentile(a, [0, 1, 5, 25, 50, 100]))
    for n, r in (('old_stone_wall', '4k'), ('brown_mud_03', '2k')): a = np.asarray(Image.open(os.path.join(S, '%s_Displacement_%s.png' % (n, r)))).astype(np.float32); a = a if a.ndim == 2 else a[..., 0]; np.save(os.path.join(S, n + '.npy'), np.asarray(Image.fromarray(a).resize((2048, 2048), Image.BOX)))


def layer(p):
    try: return cw.guid_of(p)
    except StopIteration: return ref(p + '.edds')


def multi(n, atlas, L, gm):
    s = 'MatPBRMulti {\n SurfaceProperties "%s"\n UVSrcGlobalMaps "UV set 2"\n UVSrcGlobNormal "UV set 2"\n MaskMap "%s"\n GlobalNMOMap "%s"\n GlobalLayerGlobalAO 0.8\n DirtOpacity 0\n' % (gm, ref(D + atlas + '_MASK.edds'), ref(D + atlas + '_NMO.edds'))
    s += ' DisableFog 1\n' * ('Shaft' in n)                    # under ground: no haze between the eye and the wall
    for k, l in enumerate(L, 1): s += (' Enabled_%d 1\n' % k if k > 1 else '') + ' Color_%d %s 1\n BCR_%d "%s"\n NMO_%d "%s"\n UVTransform_%d MatUVTransform "{%s}" {\n  TilingU %g\n  TilingV %g\n }\n Roughness_%d %g\n Metalness_%d 0\n' % (k, ' '.join('%g' % c for c in l['color']), k, layer(l['tif'] + '_BCR'), k, layer(l.get('nmo', l['tif']) + '_NMO'), k, gid(n + str(k)), l['tile'], l['tile'], k, l.get('rough', 1), k)
    put(D + n + '.emat', s + '}')


L = lambda tif, tile, color, rough=1, **k: dict(tif=tif, tile=tile, color=color, rough=rough, **k)
GROUND = [L(C + 'Sand', 1, (0.72, 0.68, 0.60)), L(WM, 1, (1.9, 1.55, 1.15)), L(WM, 1, (0.85, 0.66, 0.47), 0.6), L(C + 'Sand', 0.3, (0.12, 0.095, 0.07), 0.2)]
MUD = [L(WM, 1, (1.0, 0.82, 0.62)), L(WM, 1, (1.6, 1.30, 0.97))] + GROUND[2:]      # no sand around the wells; the first layer is also what Bamiyan_Karez_Head_Terrain fades from
STONES = [L(WS, 1, (1.05, 0.93, 0.78)), L(W_ + 'Mud', 1.7, (0.80, 0.68, 0.52)), L(WS, 1, (0.36, 0.31, 0.25), 0.45), L(W_ + 'Mud', 1.7, (0.24, 0.20, 0.145), 0.7)]
TS = 'Assets/Tunnels/TT/Support/Textures/TT_Sup_'
MAT = {                                                        # name -> atlas, four layers from the bottom up, what bullets hit. Stone: UV unit = one sheet of the scan; ground: 1.5 m
    'Bamiyan_Well_01_Stone': ('Bamiyan_Well_Pulley_01', STONES, STONE),
    'Bamiyan_Well_01_Ground': ('Bamiyan_Well_Pulley_01', MUD, cw.DIRT),
    'Bamiyan_Well_02_Clay': ('Bamiyan_Well_Pulley_02', [L(H + 'ClayPlaster', 2, (0.90, 0.80, 0.66), nmo=C + 'Sand'), L(W_ + 'Broken', 2.6, (0.86, 0.70, 0.52)), L(H + 'ClayPlaster', 2, (0.30, 0.24, 0.175), 0.55, nmo=C + 'Sand'), L(W_ + 'Broken', 1.6, (0.52, 0.42, 0.30))], cw.DIRT),
    'Bamiyan_Well_02_Ground': ('Bamiyan_Well_Pulley_02', MUD, cw.DIRT),
    'Bamiyan_Karez_Head_Stone': ('TT_Bamiyan_Karez_Wellhead_Entrance', STONES, STONE),
    'Bamiyan_Karez_Head_Shaft': ('TT_Bamiyan_Karez_Wellhead_Entrance', [L(TS + 'Wall', 1.6, (0.80, 0.68, 0.54)), L(W_ + 'Broken', 1.5, (0.80, 0.68, 0.54)), L(TS + 'Wall', 1.6, (0.44, 0.35, 0.26), 0.75), L(WM, 1.3, (0.50, 0.40, 0.29), 0.5)], cw.DIRT),
    'Bamiyan_Karez_Head_Ground': ('TT_Bamiyan_Karez_Wellhead_Entrance', MUD, cw.DIRT)}
HEAD = {}
MODEL = {                                                      # name -> folder of the xob, slots, colliders
    'Bamiyan_Well_Pulley_01': ('Assets/Props/Bamiyan/', dict(Well_FieldStone='Bamiyan_Well_01_Stone', Well_ShaftStone='Bamiyan_Well_01_Stone', Well_MortarMud='Bamiyan_Well_01_Ground', Well_PoplarTimber=WOODM, Well_PulleyWood=WOODM, Well_ForgedIron=IRONM, Well_HempRope='Bamiyan_Well_Rope', Well_WoodEnd=ENDM, Well_Terrain='Bamiyan_Karez_Head_Terrain'), [('Stone', STONE), ('Ground', cw.DIRT), ('Wood', cw.WOODG)]),
    'Bamiyan_Well_Pulley_02': ('Assets/Props/Bamiyan/', dict(Well_Mudbrick='Bamiyan_Well_02_Clay', Well_ClayPlaster='Bamiyan_Well_02_Clay', Well_FieldStone='Bamiyan_Well_02_Ground', Well_PoplarTimber=WOODM, Well_DrumWood=WOODM, Well_ForgedIron=IRONM, Well_HempRope='Bamiyan_Well_Rope', Well_ReedThatch='Bamiyan_Well_Straw', Well_WoodEnd=ENDM, Well_Terrain='Bamiyan_Karez_Head_Terrain'), [('Clay', cw.DIRT), ('Ground', cw.DIRT), ('Wood', cw.WOODG)]),
    'TT_Bamiyan_Karez_Wellhead_Entrance': ('Assets/Props/Bamiyan/', dict(Well_Sandstone='Bamiyan_Karez_Head_Stone', Well_Poplar=WOODM, Well_Wood=WOODM, Well_Rope='Bamiyan_Well_Rope', Well_Iron=IRONM, TT_Earth='{C0BEF3FC2CDDDC10}Assets/Tunnels/TT/Data/TT_Earth.emat', Well_Sandstone_Shaft='Bamiyan_Karez_Head_Shaft', Well_Sandstone_Floor='Bamiyan_Karez_Head_Ground', Well_WoodEnd=ENDM, Well_Terrain='Bamiyan_Karez_Head_Terrain'), [('Stone', STONE), ('Ground', cw.DIRT), ('Wood', cw.WOODG)])}
LIGHTS = {                                                     # probes of the Karez wellhead by ID: centre, size, priority (the lowest wins). They fade over 0.4 m and overlap by 0.8 m; none may come within 0.6 m of the surface: a box that peeks out darkens the terrain
    '7718AB3586BB54F5': ('0 -2 0', '3.1 2.8 3.1', 7), 'B019B1BB8B9B073F': ('0 -3.35 0', '3.1 1.5 3.1', 6), '2C94B7D0B5400E7C': ('0 -4.95 -1.6', '3.2 3.3 6.4', 5)}


PREFAB = {'Bamiyan_Well_Pulley_01': ('Prefabs/Props/Bamiyan/Bamiyan_Well_Pulley_01.et', [('0.645 0.020 -1.117', 28)]), 'Bamiyan_Well_Pulley_02': ('Prefabs/Props/Bamiyan/Bamiyan_Well_Pulley_02.et', [('1.05 0.014 -0.72', 70)]),      # x, height, blender's y
          'TT_Bamiyan_Karez_Wellhead_Entrance': ('Prefabs/Tunnels/Entries/Bamiyan_Karez_Wellhead_Entrance.et', [('1.117 0.6 -0.645', 140)])}


def install(step):
    """one step into the addon; only what differs, again and again while Workbench holds a file"""
    pick = dict(textures=lambda f: f.endswith(('.tif', '.edds.meta')), materials=lambda f: f.endswith(('.emat', '.emat.meta', '.xob.meta', '.et.meta')), models=lambda f: f.endswith('.fbx'), prefabs=lambda f: f.endswith('.et'))[step]; n = 0
    for r, _, F in os.walk(EN):
        for f in sorted(F, key=lambda f: f.endswith('.meta') is False):      # metas first
            if not pick(f): continue
            a = os.path.join(r, f); b = os.path.join(ADDON, os.path.relpath(a, EN)); os.makedirs(os.path.dirname(b), exist_ok=True)
            if os.path.exists(b) and open(a, 'rb').read() == open(b, 'rb').read(): continue
            for t in range(20):
                try: shutil.copyfile(a, b); break
                except OSError: time.sleep(1)
            else: raise SystemExit('locked: ' + b)
            n += 1; print(step, os.path.relpath(b, ADDON))
    print(step, n, 'files')


def stage(only=None):
    layers(); rope_layer(); put(D + 'Bamiyan_Well_Rope.emat', cw.basic(D + 'WellLayer_Rope', (1.0, 1.0, 1.0), cw.WOODG)); cw.meta(D + 'Bamiyan_Well_Rope.emat', 'EMATResourceClass')
    for n, (a, l, gm) in MAT.items(): multi(n, a, l, gm)
    put(D + 'Bamiyan_Well_Straw.emat', cw.basic(CC + 'ClayLayer_Rush', (1.15, 0.92, 0.62), cw.WOODG)); [cw.meta(D + n + '.emat', 'EMATResourceClass') for n in list(MAT) + ['Bamiyan_Well_Straw']]
    e = D + 'Bamiyan_Karez_Head_Terrain.emat'; cw.meta(e, 'EMATResourceClass'); put(e, 'MatTerrainObject : "{003244BB00581E06}Common/Materials/default_MatTerrainObj_TerrShadows.emat" {\n Color %s 1\n BCRMap "%s"\n NMOMap "%s"\n MetalnessScale 0\n ClutterThresholdAngle 20\n UseOnTerrainHeightmapShadows 0\n FallbackColor %s 1\n MaterialBlendUseVertexColor R\n MaterialBlendUseTerrainDistance 0\n MaterialBlendUseHeightMap 0\n MaterialBlendExponent 1\n}' % (' '.join('%g' % x for x in MUD[0]['color']), layer(WM + '_BCR'), layer(WM + '_NMO'), ' '.join('%g' % x for x in MUD[0]['color'])))      # vertex colour 1 = the mud of the trodden ground, 0 = the terrain below. Height map blending has to be off: within 10 m it squeezes the fade into 10 cm right at the mud. The fallback is only seen in previews without terrain
    w = D + 'Bamiyan_Well_Water.xob'; t = open(os.path.join(ADDON, 'Assets/Tunnels/Cave/TT_Cave_WaterPlane.xob.meta'), encoding='utf-8').read(); t = re.sub(r'Name "[^"]+"', 'Name "%s"' % ref(w), t, count=1).replace('TT_Cave_WaterPlane', 'Bamiyan_Well_Water'); ids = {}      # round water of the wells: the cave's plane as a disc, same materials
    put(w + '.meta', re.sub(r'(Class) "\{(\w{16})\}"', lambda m: '%s "{%s}"' % (m[1], ids.setdefault(m[2], gid('water' + m[2]))), t)); shutil.copyfile(os.path.join(WORK, 'build', 'Bamiyan_Well_Water.fbx'), os.path.join(EN, w[:-4] + '.fbx'))
    e = 'Prefabs/Props/Bamiyan/Bamiyan_Well_Water.et'; put(e, 'GenericEntity {\n ID "%s"\n components {\n  MeshObject "{%s}" {\n   Object "%s"\n  }\n  Hierarchy "{%s}" {\n  }\n }\n}' % (gid(e + 'id'), gid(e + 'mesh'), ref(w), gid(e + 'h'))); cw.meta(e, 'EntityTemplateResourceClass')
    for n, (d, sl, col) in MODEL.items():
        if only and n != only: continue
        b = os.path.join(WORK, 'build', n, n)
        if not os.path.exists(b + '.fbx'): continue
        import numpy as np; from PIL import Image
        for k in ('MASK', 'NMO'): Image.fromarray(np.load('%s_%s.npy' % (b, k))).save('%s_%s.tif' % (b, k), compression='tiff_lzw'); cw.texture('%s_%s.tif' % (b, k), D + n + '_' + k, k)
        old = re.search(r'Name "([^"]+)"', open(os.path.join(WORK, 'before', n + '.xob.meta'), encoding='utf-8').read()).group(1); r0 = cw.ref; cw.ref = lambda p: old if p.endswith('.xob') else r0(p); cw.xob_meta(d + n + '.xob', n, [(k, v if v[0] == '{' else r0(D + v + '.emat')) for k, v in sl.items()], [('UTM_%s_%s' % (n, c), [g]) for c, g in col], 0, False); cw.ref = r0; shutil.copyfile(b + '.fbx', os.path.join(EN, d, n + '.fbx'))
        if n != 'TT_Bamiyan_Karez_Wellhead_Entrance':          # keep ExportSceneHierarchy 1 on the Karez wellhead so socket bone "1" exports for GZ_TunnelCatalog
            m = os.path.join(EN, d, n + '.xob.meta'); t = open(m, encoding='utf-8').read().replace('   ExportSceneHierarchy 1\n', ''); open(m, 'w', newline='\n', encoding='utf-8').write(t)
        et, kids = PREFAB[n]; t = open(os.path.join(WORK, 'before', os.path.basename(et)), encoding='utf-8').read(); i = t.index(' {\n  GenericEntity') if ' {\n  GenericEntity' in t else t.rindex(' }\n}'); i = t.index('\n {\n') + 4      # the buckets go first into the list of children
        t = re.sub(r'  GenericEntity : "\{D0B44EB8DBEDDA97\}.*?\n  \}\n', '', t, flags=re.S); t = t[:i] + ''.join('  GenericEntity : "{D0B44EB8DBEDDA97}Prefabs/Props/Civilian/Bucket_02.et" {\n   ID "%s"\n   coords %s\n   angles 0 %g 0\n   scale 0.88\n  }\n' % (gid(n + 'bucket%d' % k), c, a) for k, (c, a) in enumerate(kids)) + t[i:]
        if n.startswith('TT_Bamiyan_Karez'):
            for q, (c, z, p) in LIGHTS.items():
                i = t.index('ID "%s"' % q); j = t.find('GameEnvironmentProbeEntity', i); j = len(t) if j < 0 else j; e = t[i:j]; e, a = re.subn(r'coords [^\n]+', 'coords %s\n   Priority %d' % (c, p), e, count=1); e, b_ = re.subn(r'(      )Size [^\n]+\n     \}', r'\1Size %s\n     }\n     BoxLerp 0.40' % z, e); assert a == b_ == 1; t = t[:i] + e + t[j:]
        t = re.sub(r'"\{9A4B2E1F7C08D314\}[^"]+"', '"%s"' % ref('Prefabs/Props/Bamiyan/Bamiyan_Well_Water.et'), t); t = re.sub(r'scale 0\.(78|96)\b', lambda m: 'scale %s' % {'78': 1.22, '96': 1.5}[m[1]], t); put(et, t); r0 = cw.ref; g = re.search(r'Name "([^"]+)"', open(os.path.join(WORK, 'before', os.path.basename(et) + '.meta'), encoding='utf-8').read()).group(1); cw.ref = lambda p: g; cw.meta(et, 'EntityTemplateResourceClass'); cw.ref = r0      # the first version named a class Workbench does not know: the prefabs never built


if sys.argv[1:] == ['prep']: prep()
if sys.argv[1:2] == ['install']: [install(x) for x in sys.argv[2:]]
if __name__ == '__main__' and (len(sys.argv) == 1 or sys.argv[1] in MODEL): stage(*sys.argv[1:]); print('staged')
