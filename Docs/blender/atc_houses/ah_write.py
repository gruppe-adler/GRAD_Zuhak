"""Our surfaces for the houses, walls and mosques of Arma Terrain Core (a dependency, nothing of it is copied here): materials with the dependency's own paths and GUIDs, which
replace the originals for every house that is already placed. What the houses bring stays: shape, both UV sets and the masks painted for each wall.
  python ah_write.py maps                                        weathering maps (needs the decoded models and ah_open.py's bakes, see README.md)
  python ah_write.py                                             materials and prefabs -> <staging>/engine
  python ah_write.py install textures | materials | prefabs      one step into the addon, in this order (wait for the .edds before the materials)
  python ah_write.py rebuild .tif | .emat | .et                  has the running Workbench build them, one at a time"""
import hashlib, json, os, re, shutil, sys
import numpy as np
from PIL import Image
sys.dont_write_bytecode = True; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); from ah_spec import *
ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..')); W = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_atc_houses'); EN = os.path.join(W, 'engine'); TEX = 'Assets/Structures/TerrainCoreHouses/Data/'
gid = lambda s: hashlib.sha1(('atchouses:' + s).encode()).hexdigest()[:16].upper(); ref = lambda p: '{%s}%s' % (gid(p), p); PLAT = ('XBOX_ONE', 'XBOX_SERIES', 'PS4', 'PS5', 'HEADLESS', 'Xbox')
ATC = {v.lower(): '%s%s' % (k, v) for k, v in json.load(open(os.path.join(HERE, 'atc_guids.json'))).items()}
lin = lambda c: np.where(np.asarray(c, float) / 255 <= 0.04045, np.asarray(c, float) / 255 / 12.92, ((np.asarray(c, float) / 255 + 0.055) / 1.055) ** 2.4)


def put(p, t): f = os.path.join(EN, p); os.makedirs(os.path.dirname(f), exist_ok=True); open(f, 'w', newline='\n', encoding='utf-8').write(t)


def meta(p, name, cls): put(p + '.meta', 'MetaFileClass {\n Name "%s"\n Configurations {\n  %s PC {\n  }\n%s }\n}' % (name, cls, ''.join('  %s %s : PC {\n  }\n' % (cls, x) for x in PLAT)))


def pic(k, kind):
    """a layer: ours by its .edds.meta (the GUID Workbench uses), the game's and the dependency's by the lists in ah_spec.py and atc_guids.json"""
    if k in GAME: return '{%s}%s' % GAME[k]
    if k in GPIC: b, n, p, _ = GPIC[k]; return '{%s}%s%s_%s.edds' % (b if kind == 'BCR' else n, SH, p, kind) if not (kind == 'NMO' and n == '543B8FCED4B5AB77') else '{%s}%sRoof/ST_Roof_Rust_02_NMO.edds' % (n, SH)
    if k in OWNPIC: return ATC[OWNPIC[k][0 if kind == 'BCR' else 1].lower()]
    p = LAYER[k][2 if kind == 'NMO' and len(LAYER[k]) > 2 else 0]
    return re.search(r'Name "([^"]+)"', open(next(f for f in (os.path.join(r, p + '_%s.edds.meta' % kind) for r in (ADDON, EN)) if os.path.exists(f)), encoding='utf-8').read()).group(1)


def tint(k, want):
    """the factor that brings the layer's mean colour to the wanted one (sRGB 0..255). Never above 1: the engine cuts colours there"""
    f = lin(want) / np.array(LAYER[k][1] if k in LAYER else GPIC[k][3] if k in GPIC else OWNPIC[k][2]); over = f.max()
    if over > 1.08 and want != (255, 255, 255): print('   too bright for', k, want, 'x%.2f' % over)
    return np.minimum(f, 1.0)


# The game merges a file with a dependency's path into the original: whatever is not written here keeps the ORIGINAL's value (AO_3 0 turned the cracked mud of House_L_1 black).
# So every setting is written, with the engine's neutral value where nothing else is wanted. UserOpacity 1 would hide dust and bare patches on every house that does not set its own value.
NEUTRAL = dict(RoughnessScale=1, MetalnessScale=1, AOScale=1, SpecularMul=1, NormalPower=1, Color='1 1 1 1')
RARE = dict(DielectricReflectance=0.04, DiffuseIBL='1 1 1 1', CavityFromAO=1, TopDownProjectionAngleEnd=90)          # only where the original has set them
NEUTRAL_MULTI = dict(OverlayBlackPower=0.8, OverlayWhitePower=0.8, MCROpacityBlend=0, GlobalAOPower=1, MudAO=1, MudUserOpacity=0, DirtUserOpacity=0, MaskRedScale=1, MaskGreenScale=1, MaskBlueScale=1, UVSrcGlobalMaps='"UV set 1"', UVSrcGlobNormal='"UV set 1"')


def full(t, q=''):
    b = os.path.join(W, 'base', q); b = open(b, encoding='utf-8').read() if q and os.path.exists(b) else ''; d = dict(NEUTRAL, **{k: v for k, v in RARE.items() if '\n %s ' % k in b})
    if t.startswith('MatPBRMulti'):
        d.update(NEUTRAL_MULTI); d['GlobalMCRMap'] = '"%s"' % ref(TEX + 'TCH_Flat_MCR.edds')
        for i in (2, 3, 4):
            if ' Enabled_%d ' % i not in t: d['Enabled_%d' % i] = 0
            else: d['MaskUVScale_%d' % i] = 1; d['Mask_%d' % i] = '"%s"' % ref(TEX + 'TCH_White_VFX.edds')
    have = set(re.findall(r'^ (\w+) ', t, re.M)); add = ''.join(' %s %s\n' % x for x in d.items() if x[0] not in have); return re.sub(r'\n\}\s*$', lambda m: '\n' + add + '}\n', t)


def multi(path, s):
    n = path; f = lambda c: ' '.join('%.3g' % x for x in c); d = s['d']
    uv = lambda k, size, o=(0, 0), rot=0: ' %s MatUVTransform "{%s}" {\n  TilingU %.3f\n  TilingV %.3f\n  OffsetU %g\n  OffsetV %g\n%s }\n' % ((k, gid(n + k)) + ((1 / (size * d),) * 2 if not isinstance(size, tuple) else size) + tuple(o) + ('  Rotation %g\n' % rot,))
    t = 'MatPBRMulti {\n SurfaceProperties "%s"\n' % GM[s.get('gm', 'dirt')]; m = s.get('maps')
    if m: t += ' GlobalMCRMap "%s"\n' % ref(TEX + 'TCH_%s_MCR.edds' % m)
    fl = ref(TEX + 'TCH_Flat_VFX.edds')
    if m or s.get('mask') or s.get('flat'): t += ('' if s.get('uv0') else ' UVSrcGlobalMaps "UV set 2"\n') + ' MaskMap "%s"\n' % (ATC[s['mask'].lower()] if s.get('mask') else fl if s.get('flat') else ref(TEX + 'TCH_%s_VFX.edds' % m))
    t += ' VFXMap "%s"\n' % (ref(TEX + 'TCH_%s_VFX.edds' % m) if m else s['vfx'] if 'vfx' in s else fl)
    for c, v in zip(('Red', 'Green', 'Blue'), s.get('scale', (1, 1, 1))): t += ' Mask%sScale %g\n' % (c, v)
    if m and s.get('relief', 1): t += ('' if s.get('uv0') else ' UVSrcGlobNormal "UV set 2"\n') + ' NormalPower 1\n GlobalNMOMap "%s"\n GlobalLayerGlobalAO 0.7\n' % ref(TEX + 'TCH_%s_NMO.edds' % m)
    elif s.get('relief'): k, size, p = s['relief']; t += ' NormalPower %g\n GlobalNMOMap "%s"\n' % (p, pic(k, 'NMO')) + uv('GlobalNMOUVTransform', size)
    if s.get('mud'): k, want, size, mask, op, nrm = s['mud'][:6]; rel = (s['mud'] + (k,))[6]; t += ' MudOpacity %g\n MudColor %s 1\n MudRoughness 1\n MudMetalness 0\n MudDetNormal %g\n MudBCRMap "%s"\n MudNMOMap "%s"\n%s' % (op, f(tint(k, want)), nrm, pic(k, 'BCR'), pic(rel, 'NMO'), ' MudMaskMap "%s"\n' % pic(mask, '') if mask else '') + uv('MudUVTransform', size, (0, 0) if isinstance(size, tuple) else (0.31, 0.17))
    else: t += ' MudOpacity 0\n'
    k, want, size, mask, op, sharp = s['dirt']; t += ' DirtOpacity %g\n DirtLayerSharpness %g\n DirtColor %s 1\n DirtRoughness 1\n DirtBCRMap "%s"\n DirtMaskMap "%s"\n' % (op, sharp, f(tint(k, want)), pic(k, 'BCR'), pic(mask, '')) + uv('DirtUVTransform', size)
    for i in range(len(s['layers']), 0, -1):
        l = s['layers'][i - 1]
        if not l: continue
        k, want, size = l[:3]; size = size * GROW[k] if k in GROW else size; x = l[-1] if isinstance(l[-1], dict) else {}; t += (' Enabled_%d 1\n' % i if i > 1 else '') + ' Color_%d %s 1\n BCR_%d "%s"\n NMO_%d "%s"\n' % (i, f(tint(k, want)), i, pic(k, 'BCR'), i, pic(x.get('nmo', k), 'NMO'))
        if i > 1: mask, sharp, off, ms = l[3:7]; t += ' MaskSharpness_%d %g\n MaskOffset_%d %g\n' % (i, sharp, i, off) + (' Mask_%d "%s"\n MaskUVScale_%d %g\n' % (i, pic(mask, ''), i, ms) if mask else '')
        t += uv('UVTransform_%d' % i, size, x.get('at', (0.37 * (i - 1), 0.21 * (i - 1))), x.get('rot', 0)) + ' DetNormal_%d %g\n Roughness_%d %g\n Metalness_%d %g\n AO_%d %g\n' % (i, x.get('nrm', 1), i, x.get('rough', 1), i, x.get('metal', 0), i, x.get('ao', 1))
    return full(t + '}\n', path)


def basic(s, q=''): return full('MatPBRBasic {\n SurfaceProperties "%s"\n Color %s 1\n%s BCRMap "%s"\n%s MetalnessScale 0\n}\n' % (GM[s.get('gm', 'dirt')], ' '.join('%.3g' % x for x in s['color']), ' RoughnessScale %g\n' % s['rough'] if 'rough' in s else '', ATC[s['atlas'].lower()], ' NMOMap "%s"\n' % ATC[s['nmo'].lower()] if 'nmo' in s else ''), q)



def switches(q, t):
    """how the original is drawn stays: two-sided sheets, own shadow edges, no light from interior probes"""
    f = os.path.join(W, 'base', q)
    if not os.path.exists(f): print('   no original at hand for', q); return t
    k = [x for x in re.findall(r'^ ((?:Cull|DisableInteriorProbes|DisableUserAphaInShadow) .+?)\s*$', open(f, encoding='utf-8').read(), re.M) if '\n ' + x.split()[0] + ' ' not in t]
    return re.sub(r'^(\w+ \{\n)', lambda m: m[1] + ''.join(' %s\n' % x for x in k), t, count=1)


def stage():
    shutil.rmtree(EN, ignore_errors=True) if '--fresh' in sys.argv else None; L = []
    for p, s in MAT.items():
        name = ATC[p.lower()]; q = name[18:]; put(q, switches(q, multi(q, s) if 'layers' in s else basic(s, q))); meta(q, name, 'EMATResourceClass'); L.append(q)
    from PIL import Image as I; os.makedirs(os.path.join(EN, TEX), exist_ok=True); I.new('RGBA', (16, 16), (128, 128, 0, 255)).save(os.path.join(EN, TEX, 'TCH_Flat_VFX.tif')); I.new('RGBA', (16, 16), (128, 128, 128, 128)).save(os.path.join(EN, TEX, 'TCH_Flat_MCR.tif')); I.new('RGBA', (16, 16), (255, 255, 255, 255)).save(os.path.join(EN, TEX, 'TCH_White_VFX.tif'))
    for m in list(MAPS) + ['Flat', 'White']:
        for kind, like in (('VFX', 'Mask'), ('MCR', 'MCRMap'), ('NMO', 'NType'))[:{'Flat': 2, 'White': 1}.get(m, 3)]: n = TEX + 'TCH_%s_%s' % (m, kind); t = open(os.path.join(ADDON, TPL[kind]), encoding='utf-8').read(); put(n + '.edds.meta', re.sub(r'Name "[^"]+"', 'Name "%s"' % ref(n + '.edds'), t, count=1))
    for p, (slot, mat) in list(PREFABS.items()) + list(ASK.items()):
        t = open(os.path.join(W, 'atc', p), encoding='utf-8').read(); t, n = re.subn(r'(  MeshObject "\{\w+\}" \{\n   Object "[^"]+"\n)', lambda m: m[1] + '   Materials {\n    MaterialAssignClass "{%s}" {\n     SourceMaterial "%s"\n     AssignedMaterial "%s"\n    }\n   }\n' % (gid(p + slot), slot, ATC[mat.lower()]), t, count=1); assert n == 1, p
        if p in PREFABS: put(p, t); meta(p, ATC[p.lower()], 'EntityTemplateResourceClass'); continue
        o = os.path.join(W, 'engine_ask', p); os.makedirs(os.path.dirname(o), exist_ok=True); open(o, 'w', newline='\n', encoding='utf-8').write(t)          # not installed: needs a yes first
        put_ = open(os.path.join(EN, next(iter(PREFABS)) + '.meta'), encoding='utf-8').read(); open(o + '.meta', 'w', newline='\n', encoding='utf-8').write(re.sub(r'Name "[^"]+"', 'Name "%s"' % ATC[p.lower()], put_, count=1))
    print(len(L), 'materials staged,', len(MAPS), 'sets of maps'); return L


def one(m):
    """the three weathering maps of one house (runs in its own process)"""
    import ah_maps, zlib
    s = MAPS[m]; L = os.path.join(ADDON, 'Prefabs/Structures/'); pat = 0.55 * ah_maps.scan(L + 'DirtWall_01/_Layers/DirtWallLayer_Broken_BCR.tif', 2) + 0.45 * ah_maps.scan(L + 'Mosque_01/_Layers/MosqueV5Layer_Concrete_BCR.tif', 2); own = {}
    for q in MAPS.values():
        for h, k in q['parts']: own.setdefault(h, set()).add(k)
    extra = [[int(k) for k in np.unique(np.load(os.path.join(W, 'mesh', h + '_lod0.npz'))['M']) if int(k) not in own[h]] for h, _ in s['parts']]
    r = ah_maps.make('TCH_' + m, [(os.path.join(W, 'mesh', h + '_lod0.npz'), k, os.path.join(W, 'open', '%s_%d.npy' % (h, k))) for h, k in s['parts']], extra, os.path.join(EN, TEX), pat, paint=[(os.path.join(W, 'atc', f[:-5] + '.png'), c, col) for f, c, col in s['paint']], seed=zlib.crc32(m.encode()) % 1000, **s['opt'])
    return m + ' ' + ' '.join('%s %.2f' % x for x in r.items())


def maps(only=()):
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(5) as ex:
        for r in ex.map(one, [m for m in MAPS if not only or m in only]): print(r, flush=True)


def rebuild(ext):
    """asks the running Workbench for each of our files, one after the other (python ah_write.py rebuild .tif | .emat | .et)"""
    import socket, struct, time
    s_ = lambda t: struct.pack('<i', len(t.encode())) + t.encode()
    for r, _, F in os.walk(EN):
        for f in sorted(F):
            if not f.endswith(ext): continue
            p = os.path.relpath(os.path.join(r, f), EN).replace('\\', '/'); out = os.path.join(ADDON, p[:-4] + '.edds')
            if ext == '.tif' and os.path.exists(out) and os.path.getmtime(out) > os.path.getmtime(os.path.join(ADDON, p)): continue
            with socket.create_connection(('127.0.0.1', 5775), timeout=60) as s:
                s.sendall(struct.pack('<i', 1) + s_('EnfusionMCP') + s_('JsonRPC') + s_(json.dumps(dict(APIFunc='EMCP_WB_Resources', action='rebuild', path=p, buildRuntime=True)))); s.shutdown(socket.SHUT_WR); b = b''
                while c := s.recv(65536): b += c
            n = struct.unpack_from('<i', b)[0]; st = b[4:4 + n].decode(); time.sleep(0.4); print(st, p, '' if ext != '.tif' or os.path.exists(out) else 'NOT BUILT YET', flush=True)
            if st != 'Ok': raise SystemExit(1)


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['maps']: maps(a[1:])
    elif a[:1] == ['rebuild']: rebuild(a[1])
    elif a[:1] == ['install']:
        L = stage(); n = 0; ext = {'textures': ('.tif', '.edds.meta'), 'materials': ('.emat', '.emat.meta'), 'prefabs': ('.et', '.et.meta')}[a[1]]
        for r, _, F in os.walk(EN):
            for f in sorted(F, key=lambda x: not x.endswith('.meta')):                  # metas first: a running Workbench imports what has none under a new GUID
                if not f.endswith(ext): continue
                o = os.path.join(ADDON, os.path.relpath(r, EN), f); os.makedirs(os.path.dirname(o), exist_ok=True); shutil.copyfile(os.path.join(r, f), o); n += 1
        print('installed', n, 'files')
    else: stage()
