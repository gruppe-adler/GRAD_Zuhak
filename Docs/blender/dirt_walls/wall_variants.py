"""Dirt walls: four surface versions of every standing piece, so that copies of a piece in one wall do not look alike.

    blender --factory-startup -b --python-exit-code 1 --python wall_variants.py -- <maps_dir> <out_dir> LongL,LongR,...

Reads the piece's FBX from the addon and its first MASK and DIRT from <maps_dir> (DirtWall_<key>_MASK.tif), writes for version 0
DirtWall_<key>_MASK.tif / _DIRT.tif and for versions 1 to 3 DirtWall_<key>_V<n>_MASK.tif / _DIRT.tif. The relief map is shared.
What a version changes: the even clay patches, how much of the stone foot the earth covers, the straw, the dirt. All of it is
computed at the texel's place on the wall in metres, so it runs over the UV seams. Towards both ends the patches fade out: there a
piece runs into its neighbour, and anything drawn there would come back at every joint.
GZ_WallVariantComponent picks the version of a placed wall from its position.
"""
import os
import sys
import zlib

import bpy
import numpy as np

MAPS, OUT, KEYS = sys.argv[sys.argv.index("--") + 1:][:3]
WALLS = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../Prefabs/Structures/DirtWall_01"))
VERSIONS = 4
PATCH = (0.24, 0.42, 0.14, 0.32)    # share of the inner face with even clay
STONE = (0.60, -0.20, 0.95, 0.22)  # how high the stone foot stays bare (0 and less = under earth, 1 = as modelled)
STRAW = (0.8, 0.45, 0.6, 1.0)


def noise(p, seed):
    """Value noise, 0 to 1, one cell per unit."""
    i = np.floor(p).astype(np.int64)
    f = p - i
    f = f * f * (3 - 2 * f)
    out = np.zeros(p.shape[:-1])
    for c in range(8):
        d = np.array([c & 1, c >> 1 & 1, c >> 2 & 1])
        q = i + d
        h = (q[..., 0] * 374761393 + q[..., 1] * 668265263 + q[..., 2] * 2147483647 + seed * 1274126177) & 0xFFFFFFFF
        h = ((h ^ h >> 13) * 1274126177) & 0xFFFFFFFF
        h = ((h ^ h >> 16) & 0xFFFF) / 65535
        out += h * np.prod(np.where(d, f, 1 - f), axis=-1)
    return out


def layers(p, scale, seed, octaves=4):
    """Several sizes of noise on top of each other; `scale` = cells per metre in x, y, z."""
    total = weight = 0
    for o in range(octaves):
        a = 0.55 ** o
        total = total + a * noise(p * np.array(scale) * 2 ** o + o * 17.3, seed + o)
        weight += a
    return total / weight


def step(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def image(path):
    img = bpy.data.images.load(path)
    img.colorspace_settings.name = "Non-Color"
    img.alpha_mode = "CHANNEL_PACKED"
    a = np.empty(img.size[0] * img.size[1] * 4, np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(img.size[1], img.size[0], 4)


def save(path, data):
    img = bpy.data.images.new("out", data.shape[1], data.shape[0], alpha=True)
    img.colorspace_settings.name = "Non-Color"
    img.alpha_mode = "CHANNEL_PACKED"
    img.pixels.foreach_set(np.clip(data, 0, 1).astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = "TIFF"
    img.save()


def positions(ob, size, bleed=6):
    """Place on the wall (metres) of every texel, and which texels are used."""
    me = ob.data
    me.calc_loop_triangles()
    tri = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("loops", tri)
    vert = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", vert)
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    m = np.array(ob.matrix_world)
    co = co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers[0].data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)[tri].reshape(-1, 3, 2) * size
    pos = np.zeros((size, size, 3), np.float32)
    used = np.zeros((size, size), bool)
    for p, w in zip(uv, co[vert[tri]].reshape(-1, 3, 3)):
        lo = np.clip(np.floor(p.min(axis=0)).astype(int) - 1, 0, size - 1)
        hi = np.clip(np.ceil(p.max(axis=0)).astype(int) + 1, 0, size - 1)
        d = (p[1, 1] - p[2, 1]) * (p[0, 0] - p[2, 0]) + (p[2, 0] - p[1, 0]) * (p[0, 1] - p[2, 1])
        if abs(d) < 1e-9:
            continue
        xs, ys = np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1))
        a, b = xs + 0.5 - p[2, 0], ys + 0.5 - p[2, 1]
        l0 = ((p[1, 1] - p[2, 1]) * a + (p[2, 0] - p[1, 0]) * b) / d
        l1 = ((p[2, 1] - p[0, 1]) * a + (p[0, 0] - p[2, 0]) * b) / d
        l2 = 1 - l0 - l1
        ok = (l0 >= -0.02) & (l1 >= -0.02) & (l2 >= -0.02)
        pos[ys[ok], xs[ok]] = np.outer(l0[ok], w[0]) + np.outer(l1[ok], w[1]) + np.outer(l2[ok], w[2])
        used[ys[ok], xs[ok]] = True
    for _ in range(bleed):
        for axis, s in ((0, 1), (0, -1), (1, 1), (1, -1)):
            grow = ~used & np.roll(used, s, axis)
            pos[grow] = np.roll(pos, s, axis)[grow]
            used |= grow
    return pos, used


os.makedirs(OUT, exist_ok=True)
for key in KEYS.split(","):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=f"{WALLS}/DirtWall_01_{key}.fbx")
    ob = next(o for o in bpy.data.objects if o.name.endswith("_LOD0"))
    mask, dirt = image(f"{MAPS}/DirtWall_{key}_MASK.tif"), image(f"{MAPS}/DirtWall_{key}_DIRT.tif")
    assert mask.shape == dirt.shape
    pos, used = positions(ob, mask.shape[0])
    P = pos[used].astype(np.float64)                                            # only the texels in use, as a list
    M, D = mask[used], dirt[used]
    x, z = P[:, 0], P[:, 2]
    length = float(np.percentile(x, 99.5))
    inner = step(np.minimum(x, length - x), 0.12, min(0.38, length * 0.3))      # 0 at the ends, 1 inside
    face, foot = (z > 0.4) & (z < 2.1), (z > 0) & (z < 0.45)
    core = face & (inner > 0.6)
    report = []
    for v in range(VERSIONS):
        seed = zlib.crc32(f"{key}{v}".encode()) % 99991
        n = layers(P, (1.1, 1.1, 1.5), seed)
        cut = np.quantile(n[core], 1 - PATCH[v])
        patch = step(n, cut - 0.015, cut + 0.025) * inner

        height = 0.75 * STONE[v] + (layers(P, (1.6, 1.6, 0.5), seed + 50, 3) - 0.5) * 0.9       # earth line over the stones, metres
        bare = np.where(z < -0.05, 1, 1 - step(z, height - 0.05, height + 0.05))                # what a slope uncovers stays stone
        straw = STRAW[v] * step(layers(P, (2.2, 2.2, 2.2), seed + 90, 2), 0.35, 0.55)
        m = M.copy()
        m[:, 1] = M[:, 1] * bare
        m[:, 2] = M[:, 2] * straw
        m[:, 0] = patch * (1 - m[:, 1])

        run = layers(P * np.array([1, 1, 0.12]), (7, 7, 1.5), seed + 130, 3)                    # narrow runs down the wall
        run = step(run, 0.55, 0.75) * step(z, 0.7 + n * 1.2, 2.5) * 0.45 * inner
        fade = 0.25 + 0.75 * step(layers(P, (1.7, 1.7, 1.3), seed + 170, 3), 0.38, 0.62)
        above = step(z, 0.05, 0.6)                                              # the damp foot stays as it is
        s = D.copy()
        s[:, :3] = np.maximum(D[:, :3] * (1 - above * (1 - fade))[:, None], run[:, None])
        out, d = mask.copy(), dirt.copy()
        out[used], d[used] = m, s

        tail = f"_V{v}" if v else ""
        save(f"{OUT}/DirtWall_{key}{tail}_MASK.tif", out)
        save(f"{OUT}/DirtWall_{key}{tail}_DIRT.tif", d)
        report.append("%.2f/%.2f/%.2f" % (m[face, 0].mean(), m[foot, 1].mean(), s[face, 0].mean()))
    print("[VARIANTS]", key, "length %.2f" % length, "clay/stone/dirt", *report, "before %.2f/%.2f/%.2f" % (
        M[face, 0].mean(), M[foot, 1].mean(), D[face, 0].mean()), flush=True)
