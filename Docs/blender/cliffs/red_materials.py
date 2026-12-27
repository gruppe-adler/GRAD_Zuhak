"""Red cliffs: new materials and their own masks, staged for the Workbench.   python red_materials.py <geometry .npz folder> <mask folder> <staging folder> <cliff> ...
Layers: 1 wall rock (CliffBlocks), 2 dust (Sand), 3 violet-red ribs and blocks (the wall rock again, tinted, other size), 4 orange-brown beds (SandstonePale). Colours after photos of Shahr-e Zuhak.
The mask is a file of its own, <cliff>_MASK_Red: the tan and grey variants go on using <cliff>_MASK."""
import sys, os, re, hashlib, numpy as np, cv2, tifffile
geo, masks, out = sys.argv[1:4]; ROOT = 'Prefabs/Rocks/Cliffs'
VALUES = {'Color_1': '0.80 0.61 0.61 1', 'Color_2': '0.96 0.64 0.64 1', 'Color_3': '0.66 0.45 0.58 1', 'Color_4': '0.80 0.58 0.52 1', 'DetNormal_1': '0.8', 'DetNormal_3': '0.9'}
TILE = {1: 5.0, 3: 4.1}                    # metres per repeat
for c in sys.argv[4:]:
    d = np.load(f'{geo}/{c}.npz'); P, U = d['P'], d['U']; a3 = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1).sum() / 2; e, f = U[:, 1] - U[:, 0], U[:, 2] - U[:, 0]; m_uv = float(np.sqrt(a3 / (abs(e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]).sum() / 2)))
    src = f'{ROOT}/{c}/Data/{c}.emat'; t = open(src, encoding='utf8', newline='').read(); guid = hashlib.md5((c + '_MASK_Red').encode()).hexdigest()[:16].upper(); name = f'{ROOT}/{c}/{c}_MASK_Red.edds'

    def put(pat, val):
        global t
        t, n = re.subn(pat, lambda m: m[1] + val, t); assert n == 1, (c, pat, n)
    old = float(re.search(r'UVTransform_1 MatUVTransform (?:"[^"]*" )?\{[^}]*?TilingU ([\d.]+)', t)[1])
    for k, v in VALUES.items(): put(r'(?m)^(\s*%s )[^\r\n]+' % k, v)
    for k in ('BCR', 'NMO'): put(r'(?m)^(\s*%s_3 )"[^"]+"' % k, re.search(r'(?m)^\s*%s_1 ("[^"]+")' % k, t)[1])
    for i, s in TILE.items():
        for ax in 'UV': put(r'(UVTransform_%d MatUVTransform (?:"[^"]*" )?\{[^}]*?Tiling%s )[\d.]+' % (i, ax), f'{m_uv / s:.1f}')
    put(r'(MaskMap )"[^"]+"', f'"{{{guid}}}{name}"')
    os.makedirs(f'{out}/{ROOT}/{c}/Data', exist_ok=True); open(f'{out}/{src}', 'w', encoding='utf8', newline='').write(t)
    q = open(f'{ROOT}/{c}/{c}_MASK.edds.meta', encoding='utf8', newline='').read(); q, n = re.subn(r'Name "[^"]+"', f'Name "{{{guid}}}{name}"', q); assert n == 1; open(f'{out}/{name}.meta', 'w', encoding='utf8', newline='').write(q)
    tifffile.imwrite(f'{out}/{name[:-5]}.tif', cv2.resize(tifffile.imread(f'{masks}/{c}_MASK.tif'), (2048, 2048), interpolation=cv2.INTER_AREA), photometric='rgb', compression='lzw'); print(f'{c}: 1 UV unit {m_uv:.1f} m, wall repeat was {m_uv / old:.2f} m')
