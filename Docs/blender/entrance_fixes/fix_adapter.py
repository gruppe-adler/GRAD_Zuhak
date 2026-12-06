"""TT_Adapter_Cave: dug soil at the dug end (socket 1), the cave rooms' rock at the cave end (socket 2).
- soil: the dug kit's own texture, tint and 2 m repeat, with the kit's UVs (u along from socket 1, v round the ring);
- rock: the cave rooms' layers at the rooms' texel scale and in the mix found at their mouths;
- a second UV set (along, angle round) carries a ragged mask: pure soil for the first 0.7 m, pure rock from 2.3 m.
No vertex of the collider moves; the visual mesh is only cut along the floor's and crown's middle.
    blender --factory-startup -b --python fix_adapter.py    -> staging"""
import bpy, os, re, sys, struct, zlib
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *

REL = 'Assets/Tunnels/TT/TT_Adapter_Cave'
EMAT = 'Assets/Tunnels/TT/Data/TT_Adapter_Cave_Blend.emat'
MASK = 'Assets/Tunnels/TT/Textures/TT_Adapter_Cave_MASK'
ROOM = 'Assets/Tunnels/Cave/Data/TT_Cave_Room_Grotto.emat'      # all cave rooms share this recipe
ROOM_UV_PER_M = 0.02689                                          # measured at the rooms' mouths
MASK_CONFS = ['2231C67ACC4BB0AC', '3B78A666261DD8B4', '9A79E1F659B378E7', '5CB64ED6EEBDE368', '64796311C22F7B3C', '0B025DFAF55852CD']
S0, SPAN = -0.3, 3.6                                             # the mask's u covers these metres along the piece
SIZE = 2048


def soil_layer():
    return ('{4633A465D4B012AE}Assets/Tunnels/TT/Support/Textures/TT_Sup_Wall_BCR.edds',
            '{6FBB352C15E3D3B9}Assets/Tunnels/TT/Support/Textures/TT_Sup_Wall_NMO.edds', '0.8 0.68 0.54', 24.0, '1')


def room_layers():
    """The room material's layer n -> (BCR, NMO, colour, tiling on this piece's UVs, roughness)"""
    text = open(src(ROOM), encoding='utf-8').read()
    out = {}
    for i in (1, 2, 4):                                          # chalk, flowstone, sediment (dripstone is ~5% at mouths)
        get = lambda key: re.search(r'^ %s_%d "?([^"\n]+?)"?$' % (key, i), text, re.M).group(1)
        tiling = float(re.search(r'UVTransform_%d MatUVTransform "[^"]+" \{\s*TilingU ([\d.]+)' % i, text).group(1))
        colour = ' '.join(get('Color').split()[:3])
        out[i] = (get('BCR'), get('NMO'), colour, tiling * ROOM_UV_PER_M / (UV_EARTH * 1.0), get('Roughness'))
    return out


def material():
    layers = [soil_layer()] + [room_layers()[i] for i in (1, 2, 4)]
    lines = ['MatPBRMulti {', ' DiffuseIBL 0 0 0 1', ' SpecularIBL 0 0 0 1', ' Ambient 0 0 0 1', ' DisableFog 1',
             ' UVSrcGlobalMaps "UV set 2"', ' MaskMap "{%s}%s.edds"' % (guid(MASK + '.edds'), MASK)]
    for n, (bcr, nmo, colour, tiling, rough) in enumerate(layers, 1):
        if n > 1:
            lines.append(' Enabled_%d 1' % n)
        lines += [' Color_%d %s 1' % (n, colour), ' BCR_%d "%s"' % (n, bcr), ' NMO_%d "%s"' % (n, nmo),
                  ' UVTransform_%d MatUVTransform "{%s}" {' % (n, guid('%s.uv%d' % (EMAT, n))),
                  '  TilingU %.3f' % tiling, '  TilingV %.3f' % tiling, ' }',
                  ' Roughness_%d %s' % (n, rough), ' Metalness_%d 0' % n]
    write_text(stage(EMAT), '\n'.join(lines + ['}', '']))
    write_text(stage(EMAT + '.meta'), resource_meta(EMAT, 'EMATResourceClass'))


# ---- the mask ----------------------------------------------------------------------------------------------------------

def value_noise(x, y, z, seed):
    rng = np.random.default_rng(seed)
    table = rng.random(4096)
    xi, yi, zi = (np.floor(a).astype(np.int64) for a in (x, y, z))
    xf, yf, zf = (a - np.floor(a) for a in (x, y, z))
    fx, fy, fz = (a * a * (3 - 2 * a) for a in (xf, yf, zf))
    at = lambda i, j, k: table[(((i * 73856093) ^ (j * 19349663) ^ (k * 83492791)) & 4095)]
    lerp = lambda a, b, t: a + (b - a) * t
    x00 = lerp(at(xi, yi, zi), at(xi + 1, yi, zi), fx)
    x10 = lerp(at(xi, yi + 1, zi), at(xi + 1, yi + 1, zi), fx)
    x01 = lerp(at(xi, yi, zi + 1), at(xi + 1, yi, zi + 1), fx)
    x11 = lerp(at(xi, yi + 1, zi + 1), at(xi + 1, yi + 1, zi + 1), fx)
    return lerp(lerp(x00, x10, fy), lerp(x01, x11, fy), fz)


def fbm(s, v, scale, seed, octaves=4):
    """Noise in metres on the tube's wall, round in v (no seam)"""
    radius = 6.8 / (2 * np.pi)
    a = v * 2 * np.pi
    total, amp, norm = 0, 1.0, 0
    for o in range(octaves):
        f = 2 ** o / scale
        total = total + amp * value_noise(s * f + 11.3, np.cos(a) * radius * f + 37.1, np.sin(a) * radius * f + 5.7, seed + o)
        norm += amp
        amp *= 0.55
    return total / norm


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def cover(noise, where, share):
    """A soft patch mask covering about `share` of the places `where` is true"""
    cut = np.quantile(noise[where], 1 - share)
    return smooth((noise - cut) / 0.05 + 0.5)


def png(path, rgb):
    h, w, _ = rgb.shape
    raw = b''.join(b'\x00' + rgb[y].tobytes() for y in range(h))
    chunk = lambda tag, data: struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) +
                chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def mask():
    u = (np.arange(SIZE) + 0.5) / SIZE
    v = 1 - (np.arange(SIZE) + 0.5) / SIZE                      # first row = top of the UV square
    U, V = np.meshgrid(u, v)
    s = S0 + U * SPAN
    floorness = smooth((0.16 - np.minimum(V, 1 - V)) / 0.1)
    edge = 1.45 + 1.7 * (fbm(s, V, 0.8, 3) - 0.5) + 0.5 * (fbm(s, V, 0.16, 17) - 0.5) + 0.14 * (fbm(s, V, 0.045, 53, 3) - 0.5) + 0.25 * floorness
    edge = np.clip(edge, 0.78, 2.22)
    rock = smooth((s - edge) / 0.09 + 0.5)
    inside = rock > 0.5
    flow = cover(fbm(s * 0.6, V, 0.7, 29), inside, 0.17) * rock * (1 - 0.8 * floorness)
    # sediment fades in ahead of the rock: where it reaches the edge it lies against the soil, with no pale rim between
    sediment = cover(fbm(s, V, 0.5, 41) + 0.35 * floorness, inside, 0.09) * smooth((s - edge + 0.1) / 0.09 + 0.5)
    rgb = (np.stack([rock, flow, sediment], axis=-1) * 255 + 0.5).astype(np.uint8)
    png(stage(MASK + '.png'), rgb)
    confs = {p: '{%s}Configs/System/ResourceTypes/%s/TextureMask.conf' % (i, p) for p, i in zip(PLATFORMS, MASK_CONFS)}
    write_text(stage(MASK + '.edds.meta'), resource_meta(MASK + '.edds', 'PNGResourceClass', confs))
    col = lambda m: float(rgb[:, (S0 + u * SPAN > m[0]) & (S0 + u * SPAN < m[1]), 0].mean() / 255)
    print('AD mask: rock share along the piece: <0.7 m %.3f, 1.2-1.8 m %.3f, >2.3 m %.3f' % (col((-0.3, 0.7)), col((1.2, 1.8)), col((2.3, 3.3))))
    far = (S0 + U * SPAN > 2.3)
    print('AD mask: at the cave end flowstone %.3f sediment %.3f' % ((rgb[..., 1][far] / 255).mean(), (rgb[..., 2][far] / 255).mean()))


# ---- the mesh ----------------------------------------------------------------------------------------------------------

def mesh():
    rel = REL + '.fbx'
    objs = load_fbx(bpy, src(rel))
    floor, out = opening(bpy, '1')
    inward = -out
    lat = out.cross(Vector((0, 0, 1)))
    o = next(o for o in objs if o.type == 'MESH' and o.name.endswith('_LOD0'))
    earth = [m.name for m in o.data.materials].index('TT_Earth')
    cut = split_mirror_lines(bpy, o, floor, lat, lambda p: p.material_index == earth)
    me, M = o.data, o.matrix_world
    R = M.to_3x3().normalized()
    V = [M @ v.co for v in me.vertices]
    first = me.uv_layers[0].name
    me.uv_layers.new(name='UVMask', do_init=False)
    uv, um = me.uv_layers[first].data, me.uv_layers['UVMask'].data
    tube, boxed = 0, 0
    for p in me.polygons:
        c = sum((V[v] for v in p.vertices), Vector()) / len(p.vertices)
        uf, zf = (c - floor).dot(lat), c.z - floor.z
        dist, _ = ring_at(uf, zf)
        n = (R @ p.normal)
        on_tube = -0.22 < dist < 0.22 and abs(n.dot(out)) <= 0.8
        for li in p.loop_indices:
            q = V[me.loops[li].vertex_index] - floor
            s, across = q.dot(inward), q.dot(lat)
            _, vk = ring_at(across, q.z)
            vk = corner_v(across, vk, uf, zf)
            turn = vk / (2 * HALF_V)
            um[li].uv = ((s - S0) / SPAN, turn if uf >= 0 else 1 - turn)
            if p.material_index != earth:
                continue
            if on_tube:
                uv[li].uv = (s * UV_EARTH, vk * UV_EARTH)
            else:                                               # end rings and flanges: flat projection at the same scale
                ax = max(range(3), key=lambda k: abs(n[k]))
                a, b = [k for k in range(3) if k != ax]
                w = V[me.loops[li].vertex_index]
                uv[li].uv = (w[a] * UV_EARTH, w[b] * UV_EARTH)
        if p.material_index == earth:
            tube += on_tube
            boxed += not on_tube
    tris = {}
    for p in me.polygons:
        k = me.materials[p.material_index].name
        tris[k] = tris.get(k, 0) + len(p.vertices) - 2
    print('AD mesh: %d faces cut at the mirror lines; tube UVs on %d faces, flat on %d; UV sets %s; triangles %s' %
          (cut, tube, boxed, [u.name for u in me.uv_layers], tris))
    export_fbx(bpy, stage(rel))
    meta_rel = REL + '.xob.meta'
    meta = open(src(meta_rel), encoding='utf-8').read()
    new = 'AssignedMaterial "{%s}%s"' % (guid(EMAT), EMAT)
    if new not in meta:
        meta, n = re.subn(r'(SourceMaterial "TT_Earth"\s+)AssignedMaterial "[^"]+"', lambda m: m.group(1) + new, meta)
        assert n == 1
    write_text(stage(meta_rel), meta)


material()
mask()
mesh()
