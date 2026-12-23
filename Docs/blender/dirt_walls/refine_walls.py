"""Dirt walls, refinement: fewer triangles, joints that really run through, clean UV charts and maps.

  blender -b --factory-startup --python-exit-code 1 -P refine_walls.py -- <staging dir> canonical
  blender -b --factory-startup --python-exit-code 1 -P refine_walls.py -- <staging dir> <piece> [--states _Rubble,=] [--tris 13000]

Works from the clean sources (the meshes of the DirtWall_textured blends before their ends were bent, and the maps from
before blend_ends.py / damage_ends.py), writes <staging>/work_refine: DirtWall_<model>_{NMO,MASK,DIRT}.tif,
engine/DirtWall_01_<model>.fbx and export_<piece>.json. `=` in --states is the intact piece.

What it does, per model:
 1. Joint surface. A strip of scanned wall (ShortB) is the shared joint surface of all pieces; its back is its front
    turned round, so it fits whichever way a piece is laid. Every piece turns into it over half a metre, as geometry
    (blended distance fields), so two pieces have the SAME surface where they meet, relief and footing stones included.
    Past that plane a piece draws in and vanishes inside its neighbour. In a damaged state this only happens where the
    wall is still standing.
 2. Triangles. The result is decimated hard and the 7 mm relief is baked into the normal map from it.
 3. UVs. Few large charts. The front and back charts keep a fixed texture phase at both joint planes, so the tiling
    layers run on into the next piece; the phases meet inside the piece, on a cut that follows the places where the
    textures happen to agree (image quilting).
 4. Maps. Plate, dirt and wear masks are evaluated per texel, with the same values on both sides of a joint.
"""
import json
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import damage_common as dc
import refine_common as rc
import refine_rubble as rr

ARGS = sys.argv[sys.argv.index("--") + 1:]
STAGING, PIECE = ARGS[0], ARGS[1]


def option(name, default):
    return ARGS[ARGS.index(name) + 1] if name in ARGS else default


OUT = f"{STAGING}/work_refine"
TRIS_PER_M = int(option("--tris", 15000))     # of a standing wall; heaps and breaches get EXTRA on top
EXTRA_END, EXTRA_DAMAGE = 4000, 9000
CANON, CANON_X, CANON_HALF = "ShortB", -0.20, 0.80   # the calmest stretch of it (`canonical scan`)
BURIED = -0.32                                # m, below this the wall is only seen on a slope: charts of its own
PLATES_SHARE = 0.35
HEIGHT = 2.6
TILE = {"Mud": 2.0, "Plates": 1.0, "Broken": 1.3, "Stone": 2.0, "Straw": 1.0}
LODS = (1.0, 0.5, 0.25, 0.12, 0.05)
COLUMNS = ("XS", "XSB", "XSC", "XXS")
T0 = time.time()


def log(m):
    print(f"[REF] {time.time() - T0:6.1f} {m}", flush=True)


def arrays(me):
    me.calc_loop_triangles()
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    tri = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", tri)
    mat = np.empty(len(me.loop_triangles), np.int32)
    me.loop_triangles.foreach_get("material_index", mat)
    return co.reshape(-1, 3).astype(np.float64), tri.reshape(-1, 3), mat


def set_co(me, co):
    me.vertices.foreach_set("co", co.astype(np.float32).ravel())
    me.update()


def new_object(name, p, tri):
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(p))
    me.vertices.foreach_set("co", p.astype(np.float32).ravel())
    me.loops.add(len(tri) * 3)
    me.loops.foreach_set("vertex_index", tri.astype(np.int32).ravel())
    me.polygons.add(len(tri))
    me.polygons.foreach_set("loop_start", np.arange(len(tri), dtype=np.int32) * 3)
    me.update(calc_edges=True)
    me.polygons.foreach_set("use_smooth", np.ones(len(tri), bool))
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def activate(ob):
    bpy.context.view_layer.update()
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob


def gpu():
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP"):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.get_devices()
        if any(d.type == kind for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == kind
            sc.cycles.device = "GPU"
            break
    sc.cycles.use_denoising = False
    sc.world = bpy.data.worlds.new("bake")
    sc.world.light_settings.distance = 0.12


def sources(piece):
    """(blend, folder of the untouched maps, {state: object name}) per blend file."""
    d, w = f"{STAGING}/work_damage", f"{STAGING}/work"
    if piece in ("Gate", "GateWide"):
        return [(f"{w}/DirtWall_textured.blend", f"{STAGING}/" + ("work_maps_orig" if piece == "Gate" else "work_gatewide"), [""])]
    if piece in COLUMNS:
        return [(f"{w}/DirtWall_textured.blend", f"{STAGING}/work_maps_orig", ["", "_Rubble"]),
                (f"{d}/DirtWall_textured_{piece}.blend", f"{d}/maps_orig", ["_Cracked", "_BreachedA", "_BreachedB"])]
    return [(f"{d}/DirtWall_textured_{piece}.blend", f"{d}/maps_orig", ["", "_Cracked", "_BreachedA", "_BreachedB", "_Rubble"])]


def body_span(co):
    x = co[(co[:, 2] > 0.3) & (co[:, 2] < 2.0), 0]
    return float(np.percentile(x, 0.5)), float(np.percentile(x, 99.5))


def append(blend, names):
    with bpy.data.libraries.load(blend, link=False) as (src, dst):
        missing = [n for n in names if n not in src.objects]
        assert not missing, (blend, missing)
        dst.objects = names
    for o in dst.objects:
        bpy.context.scene.collection.objects.link(o)
        o.hide_render = True
    return list(dst.objects)


# ---------------------------------------------------------------- the shared joint surface
CANON_FILE = f"{OUT}/canonical.npz"


def scan(co, tri):
    """Where is the source wall calm? Relief of the front and the deepest hole in its footing, over x."""
    g = rc.Grid(-1.45, 1.45, 0.90)
    a = rc.to_sdf(co, tri, g)
    f = g.y[(a < 0).argmax(1)]
    f = np.where((a < 0).any(1), f, 0)
    rel = f - rc.box(rc.box(f, 14), 14)
    zi = lambda z: int((z - rc.ZLO) / rc.H)
    for x in np.arange(-0.75, 0.76, 0.05):
        i, r = int(x / rc.H) - g.i0, int(0.2 / rc.H)
        up, foot = rel[i - r:i + r, zi(0.4):zi(2.4)], rel[i - r:i + r, zi(0.02):zi(0.35)]
        log(f"x {x:5.2f}  relief {up.std() * 1000:4.1f} mm, worst {np.abs(up).max() * 1000:4.0f}   footing {foot.std() * 1000:4.1f}, hole {foot.max() * 1000:4.0f}")


def build_canonical():
    ob, = append(f"{STAGING}/work/DirtWall_textured.blend", [f"DirtWall_{CANON}"])
    co, tri, _ = arrays(ob.data)
    if "scan" in ARGS:
        return scan(co, tri)
    co[:, 0] -= CANON_X
    grid = rc.Grid(-CANON_HALF, CANON_HALF, 0.90)
    a = rc.to_sdf(co, tri, grid)
    a = a[:, :, :]
    turned = a[::-1, ::-1]                                   # the grid is symmetric about the origin in x and y
    i_mid = -grid.i0
    assert grid.shape[0] == 2 * i_mid + 1, grid.shape
    front = 1 - rc.smooth((grid.y + 0.14) / 0.28)[None, :, None].astype(np.float32)
    a = a * front + turned * (1 - front)
    f, b, top = rc.skin(a, grid)
    np.savez(CANON_FILE, sdf=a, front=f, back=b, top=top)
    log(f"joint surface: {a.shape}, thickness at 1.5 m {np.nanmedian((b - f)[:, int((1.5 - rc.ZLO) / rc.H)]):.3f}, crown {np.median(top):.3f}")


class Canon:
    def __init__(self):
        z = np.load(CANON_FILE)
        self.sdf, self.front, self.back, self.top = z["sdf"], z["front"], z["back"], z["top"]
        self.grid = rc.Grid(-CANON_HALF, CANON_HALF, 0.90)

    def at(self, name, s):
        """Slices of an array over s (first axis), linearly between the voxels."""
        a = getattr(self, name)
        i = np.clip(s / rc.H - self.grid.i0, 0, a.shape[0] - 1.001)
        b = i.astype(int)
        w = (i - b).reshape(-1, *[1] * (a.ndim - 1)).astype(np.float32)
        return a[b] * (1 - w) + a[b + 1] * w

    def meshes(self, joints):
        """The textured source of the joint surface, laid at both joints, to bake its maps from."""
        ob, = append(f"{STAGING}/work/DirtWall_textured.blend", [f"DirtWall_{CANON}"])
        me = ob.data
        me.transform(Matrix.Translation((-CANON_X, 0, 0)))
        import bmesh
        out = []
        for plane, lo, hi in ((joints.left, -1.0, joints.body / 2 - joints.left), (joints.right, joints.body / 2 - joints.right, 1.0)):
            for turned in (False, True):
                m = me.copy()
                bm = bmesh.new()
                bm.from_mesh(m)
                a, b = (-hi, -lo) if turned else (lo, hi)
                bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().y > 0.03
                                           or not a - 0.05 < f.calc_center_median().x < b + 0.05], context="FACES")
                if turned:
                    bm.transform(Matrix.Rotation(math.pi, 4, "Z"))
                bm.transform(Matrix.Translation((plane, 0, 0)))
                bm.to_mesh(m)
                bm.free()
                o = bpy.data.objects.new("canon", m)
                bpy.context.scene.collection.objects.link(o)
                o.hide_render = True
                out.append(o)
        bpy.data.objects.remove(ob)
        return out


# ---------------------------------------------------------------- geometry
class Piece:
    """What the intact wall teaches about a piece; its damaged states are bent by the same field."""

    def __init__(self, name, canon, info):
        self.name, self.canon = name, canon
        self.body = info["body"]
        self.joints = rc.Joints(self.body, 0.05 if name == "XXS" else rc.JOINT)
        self.fields = self.intact = None

    def bend(self, co):
        """Low frequency part: bring thickness and crown of the wall to those of the joint surface near the ends."""
        g, f = self.grid, self.fields
        x, y, z = co.T
        clip = np.clip(x, 0, self.body)
        dF, dB = rc.bilinear(f["dF"], g, clip, z), rc.bilinear(f["dB"], g, clip, z)
        F, B = rc.bilinear(f["F"], g, clip, z), rc.bilinear(f["B"], g, clip, z)
        t = np.clip((y - F) / np.maximum(B - F, 0.1), 0, 1)
        near = 1 - rc.smooth((np.abs(y) - 0.75) / 0.2)               # clods lying in front stay where they are
        out = co.copy()
        out[:, 1] += ((1 - t) * dF + t * dB) * near
        out[:, 2] += np.interp(clip, g.x, f["dT"]) * rc.smooth((z - 1.0) / 1.4) * near
        return out

    def learn(self, co, tri):
        """Measure the intact wall."""
        g = self.grid = rc.Grid(-0.1, self.body + 0.1, 0.90)
        a = rc.to_sdf(co, tri, g)
        self.raw = a
        F, B, T = rc.skin(a, g)
        s, j = self.joints.s(g.x), self.joints
        w = 1 - rc.smooth((-j.outward(g.x) - j.flat) / (j.bend - j.flat))
        cF, cB, cT = self.canon.at("front", s), self.canon.at("back", s), self.canon.at("top", s)
        diff = lambda c, h: np.where(np.isfinite(c - h), np.clip(c - h, -0.12, 0.12), 0.0) * w[:, None]
        # past the ends of the source wall its own rounding must not count: use the value from further in
        safe = np.clip(g.x, 0.12, self.body - 0.12)
        idx = np.round(safe / rc.H).astype(int) - g.i0
        F, B, T = F[idx], B[idx], T[idx]
        self.fields = {"dF": diff(cF, F), "dB": diff(cB, B), "dT": np.clip(cT - T, -0.25, 0.25) * (1.0 if self.name == "XXS" else w),   # a stub is all joint: lower all of it
                       "F": np.nan_to_num(F, nan=-0.4), "B": np.nan_to_num(B, nan=0.4)}
        log(f"{self.name}: body {self.body:.3f}, faces moved up to {np.abs(self.fields['dF']).max():.3f} / "
            f"{np.abs(self.fields['dB']).max():.3f} m, crown {np.abs(self.fields['dT']).max():.3f} m")

    def damage_field(self, co, tri):
        """Per x, z: 1 where the wall of this state is no longer the intact wall."""
        a = rc.to_sdf(co, tri, self.grid)
        j = np.abs(self.grid.y) < 0.62
        e = np.abs(np.clip(a[:, j], -0.04, 0.04) - np.clip(self.raw[:, j], -0.04, 0.04)).max(1) > 0.012
        # single specks (a remeshed edge) are not damage
        e = rc.box(e.astype(float), 3) > 0.35
        e = rc.box(e.astype(float), 9) > 0.004
        out = rc.smooth(rc.box(rc.box(e.astype(float), 6), 6))
        k = int((2.2 - rc.ZLO) / rc.H)                      # above the crown both are air: what is gone below is gone there
        out[:, k:] = np.maximum.accumulate(out[:, k:], axis=1)
        return out

    def shared(self, x, y, z):
        """How much of the joint surface a place may take: none where the wall is damaged, none where straw or a stem
        stands out of it. At the joint plane itself the surface is always the shared one."""
        c = np.clip(x, 0, self.body)
        k = np.where(y > 0, rc.bilinear(self.stems[1], self.grid_f, x, z), rc.bilinear(self.stems[0], self.grid_f, x, z))
        out = 1 - k * rc.smooth((-self.joints.outward(x) - 0.04) / 0.05)
        if self.dmg is None:
            return out
        # a cracked wall still meets its neighbour: its cracks fade out just before the joint plane
        return out * (1 - rc.bilinear(self.dmg, self.grid, c, z) * rc.smooth((-self.joints.outward(x) - 0.03) / 0.10))

    def loose(self, x, z):
        """1 where a heap of rubble lies at the end of the wall: it may spill over the end, the wall itself may not."""
        d = rc.bilinear(self.dmg, self.grid, np.full(z.shape, np.clip(x, 0, self.body)), z)
        return rc.smooth((d - 0.5) / 0.4) * (1 - rc.smooth((z - 0.45) / 0.25))

    def fuse(self, co, tri, state, ruin=None):
        """The model as one clean surface, joints included."""
        j = self.joints
        dmg = self.dmg = self.damage_field(co, tri) if state else None
        bent = self.bend(co)
        spill = 0.30 if ruin else 0.05
        g = rc.Grid(min(co[:, 0].min(), 0) - spill, max(co[:, 0].max(), self.body) + spill, max(0.9, np.abs(co[:, 1]).max() + 0.05) if not ruin else rr.YMAX)
        a = rc.to_sdf(bent, tri, g)
        self.grid_f, self.stems = g, rc.proud(a, g)
        cj = -self.canon.grid.j0
        lo = -g.j0 - cj
        band = slice(lo, lo + 2 * cj + 1)
        yy, zz = np.meshgrid(g.y[band], g.z, indexing="ij")
        near = 1 - rc.smooth((np.abs(yy) - 0.72) / 0.12)
        for i, x in enumerate(g.x):
            inward = -float(j.outward(np.array(x)))
            if inward < j.fade * 1.6:
                both = [j.weight(np.full(len(g.z), x), np.full(len(g.z), sg), g.z) for sg in (-1.0, 1.0)]
                w = np.where(yy > 0, both[1][None], both[0][None]) * near
                w = w * self.shared(np.full(yy.size, x), yy.ravel(), zz.ravel()).reshape(yy.shape)
                w = w.astype(np.float32)
                c = self.canon.at("sdf", np.atleast_1d(j.s(np.array(x))))[0]
                a[i, band] = a[i, band] * (1 - w) + c * w
        rc.round_nose(a, g, j, None if dmg is None else lambda x: self.loose(x, g.z))
        beyond = np.maximum(-g.x, g.x - self.body)
        q = np.stack([yy.ravel() * 5.0, zz.ravel() * 3.0], 1)     # a free end is worn, not sawn off (up to 4 cm in)
        ragged = [0.04 * np.clip(0.5 + 0.7 * rc.noise(np.c_[q, np.full(len(q), 3.3 + 7 * e)])
                                 + 0.25 * rc.noise(np.c_[q * 4, np.full(len(q), 5.1 + 7 * e)]), 0, 1).reshape(yy.shape) for e in (0, 1)]
        for i in np.nonzero(beyond > -rc.BAND - 0.04)[0]:
            cut = beyond[i] + ragged[0 if g.x[i] < self.body / 2 else 1]
            if dmg is not None:
                cut -= self.loose(g.x[i], g.z)[None]
            cut -= (1 - near) * (1 - rc.smooth((zz - 0.45) / 0.25))
            a[i, band] = np.maximum(a[i, band], cut)
        if ruin:
            self.whole = np.clip(a, -0.06, 0.06)
            n, self.standing = rr.collapse(a, g, self.body, j.inset, ruin, sum(map(ord, self.name + ruin)) * 31)
            log(f"{self.name}{ruin}: {n} clods")
        p, t = rc.to_mesh(a, g)
        p, t, dropped = rc.clean_parts(p, t)
        return bent, p, t, dropped


def decimated(ob, budget):
    m = ob.modifiers.new("d", "DECIMATE")
    m.ratio = min(1.0, budget / len(ob.data.polygons))
    m.use_collapse_triangulate = True
    activate(ob)
    bpy.ops.object.modifier_apply(modifier=m.name)
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-4)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.polygons.foreach_set("use_smooth", np.ones(len(ob.data.polygons), bool))
    ob.data.set_sharp_from_angle(angle=math.radians(80))


def remove_needles(low, high):
    """Decimation leaves a few folded slivers that show as black needles: collapse every face that looks the other way
    than the surface it stands for. Returns how many are left."""
    import bmesh
    co, tri, _ = arrays(high.data)
    n = np.cross(co[tri[:, 1]] - co[tri[:, 0]], co[tri[:, 2]] - co[tri[:, 0]])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    tree = BVHTree.FromPolygons(co.tolist(), tri.tolist())
    bm = bmesh.new()
    bm.from_mesh(low.data)
    left = 0
    for turn in range(6):
        bm.normal_update()
        bad = []
        for f in bm.faces:
            # smooth reference: the mean direction of the surface around the middle of the face
            hits = [tree.find_nearest(f.calc_center_median())] + [tree.find_nearest(v.co) for v in f.verts]
            ref = sum((Vector(n[h[2]]) for h in hits), Vector())
            longest = max(e.calc_length() for e in f.edges)
            thin = 2 * f.calc_area() / max(longest, 1e-9)
            d = f.normal.dot(ref.normalized()) if ref.length > 0.5 else 1.0
            if d < -0.1 or (thin < 0.0015 and longest > 0.01 and d < 0.5):
                bad.append(f)
        left = len(bad)
        if not bad or turn == 5:
            break
        edges = {min(f.edges, key=lambda e: e.calc_length()) for f in bad}
        bmesh.ops.collapse(bm, edges=list(edges))
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-4)
        bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(low.data)
    bm.free()
    low.data.polygons.foreach_set("use_smooth", np.ones(len(low.data.polygons), bool))
    low.data.set_sharp_from_angle(angle=math.radians(80))
    return left


# ---------------------------------------------------------------- UVs
AXES = [(a, s) for a in range(3) for s in (1, -1)]


def layer_image(name, size):
    """A layer's colour, small, rows from the top."""
    img = bpy.data.images.load(f"{STAGING}/tex/DirtWallLayer_{name}_BCR.tif", check_existing=True)
    img = img.copy()
    img.scale(size, size)
    a = np.empty(size * size * 4, np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    return a.reshape(size, size, 4)[::-1, :, :3]


def unwrap(ob, joints, plates_at, rough=None):
    me = ob.data
    co, tri, _ = arrays(me)
    n = len(tri)
    fn = np.cross(co[tri[:, 1]] - co[tri[:, 0]], co[tri[:, 2]] - co[tri[:, 0]])
    area = np.linalg.norm(fn, axis=1) / 2
    fn /= np.maximum(2 * area, 1e-12)[:, None]
    ctr = co[tri].mean(1)
    # neighbours over edges
    e = np.sort(tri[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2), axis=1)
    owner = np.repeat(np.arange(n), 3)
    key = e[:, 0].astype(np.int64) * len(co) + e[:, 1]
    o = np.argsort(key, kind="stable")
    same = np.nonzero(key[o][1:] == key[o][:-1])[0]
    fa, fb, ek = owner[o[same]], owner[o[same + 1]], e[o[same]]
    length = np.linalg.norm(co[ek[:, 0]] - co[ek[:, 1]], axis=1)
    sm = fn * area[:, None]
    for _ in range(5):
        acc = sm.copy()
        np.add.at(acc, fa, sm[fb])
        np.add.at(acc, fb, sm[fa])
        sm = acc / 4
    sm /= np.maximum(np.linalg.norm(sm, axis=1, keepdims=True), 1e-12)
    dirs = np.array([[s if a == k else 0 for k in range(3)] for a, s in AXES], float)
    bias = np.array([1.0, 1.0, 1.25, 1.25, 0.95, 0.95])          # the faces of the wall take what they can
    side = np.argmax((sm @ dirs.T) * bias, 1)
    own = fn @ dirs.T
    poor = own[np.arange(n), side] < 0.34
    side[poor] = np.argmax(own[poor], 1)
    deep = ctr[:, 2] < BURIED
    # small patches join the neighbour they share most border with
    for limit in (12, 40, 90):
        link = (side[fa] == side[fb]) & (deep[fa] == deep[fb])
        lab = rc.components(n, np.stack([fa[link], fb[link], fb[link]], 1))
        count = np.bincount(lab, minlength=n)
        small = count[lab] < limit
        rim = {}
        for i, j, l in zip(fa[~link], fb[~link], length[~link]):
            if deep[i] != deep[j]:
                continue
            for p, q in ((i, j), (j, i)):
                if small[p]:
                    d = rim.setdefault(lab[p], {})
                    d[side[q]] = d.get(side[q], 0) + l
        new = side.copy()
        faces_of = {}
        for f in np.nonzero(small)[0]:
            faces_of.setdefault(lab[f], []).append(f)
        for l, d in rim.items():
            fs = np.array(faces_of[l])
            for best in sorted(d, key=d.get, reverse=True):
                fit = own[fs, best]
                # rubble: rather one more seam, which the grit hides, than streaks down the side of a clod
                mean, least = (0.62, 0.40) if rough is not None and rough[fs].mean() > 0.5 else (0.25, 0.03)
                if (fit * area[fs]).sum() / max(area[fs].sum(), 1e-12) > mean and np.quantile(fit, 0.15) > least:
                    new[fs] = best
                    break
        side = new
    # the two phases of the faces of the wall: cut where the textures agree
    part = np.zeros(n, int)
    mud, plate = layer_image("Mud", 512), layer_image("Plates", 512)

    def colour(p, plane, back):
        u = (plane - p[:, 0]) if back else (p[:, 0] - plane)
        v = -p[:, 2]
        out = []
        for img, period in ((mud, TILE["Mud"]), (plate, TILE["Plates"])):
            k = img.shape[0]
            out.append(img[(v / period * k).astype(int) % k, (u / period * k).astype(int) % k])
        w = plates_at(p)[:, None]
        return out[0] * (1 - w) + out[1] * w

    mid, reach = joints.body / 2, 0.40 * (joints.right - joints.left)
    cuts = leaks = 0
    for sd, back in ((AXES.index((1, -1)), False), (AXES.index((1, 1)), True)):
        mine = side == sd
        part[mine] = np.where(ctr[mine, 0] < mid, 1, 2)
        inner = mine[fa] & mine[fb]
        m = (co[ek[:, 0]] + co[ek[:, 1]]) / 2
        diff = np.zeros(len(ek))
        for t in (0.0, 0.5, 1.0):
            q = co[ek[:, 0]] * (1 - t) + co[ek[:, 1]] * t
            diff += np.abs(colour(q, joints.left, back) - colour(q, joints.right, back)).sum(1) / 3
        wrong = ~(mine[fa] | mine[fb]) | (np.abs(m[:, 0] - mid) > reach)
        cost = length * np.where(inner, 0.02 + diff * 2 + 1.5 * diff ** 2 * 4, 0.02)
        ok = ~wrong
        verts = np.unique(ek[ok])
        if not len(verts):
            continue
        near = np.abs(co[verts, 0] - mid) < reach
        verts = verts[near]
        # from the crown to the underside of the wall: the cut has to reach the rim of the chart at both ends
        ends = []
        for cap in ((2, 1), (2, -1)):
            f = side == AXES.index(cap)
            lk = f[fa] & f[fb]
            lb = rc.components(n, np.stack([fa[lk], fb[lk], fb[lk]], 1))
            main = np.argmax(np.bincount(lb[f], area[f], n)) if f.any() else -1
            ends.append(np.intersect1d(verts, tri[f & (lb == main)]).tolist())
        path = rc.cheapest_cut(co, ek[ok], cost[ok], *ends) if all(ends) else []
        if not path:
            continue                                         # a gateway: the two halves do not touch
        cuts += 1
        on = {(min(a, b), max(a, b)) for a, b in zip(path, path[1:])}
        open_ = inner & np.array([(int(a), int(b)) not in on for a, b in ek])
        lab = rc.components(n, np.stack([fa[open_], fb[open_], fb[open_]], 1))
        line = co[path]
        order = np.argsort(line[:, 2])
        cut_x = np.interp(ctr[:, 2], line[order, 2], line[order, 0])
        for l in np.unique(lab[mine]):
            fs = mine & (lab == l)
            if ctr[fs, 0].min() < mid - reach and ctr[fs, 0].max() > mid + reach:
                part[fs] = np.where(ctr[fs, 0] < cut_x[fs], 1, 2)       # leaked round the cut: split it along the same line
                leaks += 1
            else:
                part[fs] = 1 if ((ctr[fs, 0] - cut_x[fs]) * area[fs]).sum() < 0 else 2
    # charts
    group = side * 8 + part * 2 + deep
    link = group[fa] == group[fb]
    lab = rc.components(n, np.stack([fa[link], fb[link], fb[link]], 1))
    corner = co[tri]
    ax, sg = np.array([a for a, _ in AXES])[side], np.array([s for _, s in AXES])[side]
    u = np.where(ax[:, None] == 0, corner[..., 1] * sg[:, None], np.where(ax[:, None] == 1, -corner[..., 0] * sg[:, None], corner[..., 0]))
    v = np.where((ax == 2)[:, None], corner[..., 1] * sg[:, None], corner[..., 2])
    uv = np.stack([u, v], -1)                                # metres, v up
    charts, faces = [], []
    big = 0
    for l in np.unique(lab):
        fs = np.nonzero(lab == l)[0]
        t = uv[fs]
        lo, hi = t.reshape(-1, 2).min(0), t.reshape(-1, 2).max(0)
        fixed = None
        if part[fs[0]] and not deep[fs[0]] and area[fs].sum() > 0.12:
            plane = joints.left if part[fs[0]] == 1 else joints.right
            origin = -plane if AXES[side[fs[0]]] == (1, 1) else plane
            # corner of the chart (with its margin cell) in atlas metres, from the left and from the top
            fixed = (rc.U0 + (lo[0] - origin) - rc.CELL, rc.V0 - hi[1] - rc.CELL)
            big += 1
        local = np.stack([t[..., 0] - lo[0], hi[1] - t[..., 1]], -1)
        charts.append({"mask": rc.rasterise(local, rc.CELL), "fixed": fixed})
        faces.append((fs, local, fixed))
    start = max(4.6, math.sqrt(sum(c["mask"].sum() for c in charts) * rc.CELL ** 2 / 0.93))
    atlas, place, fill = rc.pack(charts, start)
    out = np.zeros((n, 3, 2))
    for i, (fs, local, fixed) in enumerate(faces):
        cu, cv = np.array(place[i]) * rc.CELL
        if fixed is not None:                                # the grid is coarse, the phase must be exact
            cu += (fixed[0] - cu + 1.0) % 2.0 - 1.0
            cv += (fixed[1] - cv + 1.0) % 2.0 - 1.0
        out[fs, :, 0] = (local[..., 0] + rc.CELL + cu) / atlas
        out[fs, :, 1] = 1 - (local[..., 1] + rc.CELL + cv) / atlas
    assert out.min() >= -1e-4 and out.max() <= 1 + 1e-4, (out.min(), out.max())
    layer = me.uv_layers.new(name="UVMap")
    layer.data.foreach_set("uv", out.astype(np.float32).ravel())
    log(f"{ob.name}: {len(charts)} charts ({big} with fixed phase, {cuts} cuts, {leaks} leaks), atlas {atlas:.2f} m, {fill * 100:.0f} % full")
    return atlas


# ---------------------------------------------------------------- maps
def raster(tri_uv, values, size, bleed=6):
    """Per corner values painted into the UV square; rows from the bottom like Blender's images."""
    img = np.zeros((size, size, values.shape[2]), np.float32)
    filled = np.zeros((size, size), bool)
    t = tri_uv * size
    los = np.clip(np.floor(t.min(1)).astype(int) - 1, 0, size - 1)
    his = np.clip(np.ceil(t.max(1)).astype(int) + 1, 0, size - 1)
    d_all = (t[:, 1, 1] - t[:, 2, 1]) * (t[:, 0, 0] - t[:, 2, 0]) + (t[:, 2, 0] - t[:, 1, 0]) * (t[:, 0, 1] - t[:, 2, 1])
    for p, w, lo, hi, d in zip(t, values, los, his, d_all):
        if abs(d) < 1e-9:
            continue
        xs = np.arange(lo[0], hi[0] + 1)[None, :] + 0.5
        ys = np.arange(lo[1], hi[1] + 1)[:, None] + 0.5
        l0 = ((p[1, 1] - p[2, 1]) * (xs - p[2, 0]) + (p[2, 0] - p[1, 0]) * (ys - p[2, 1])) / d
        l1 = ((p[2, 1] - p[0, 1]) * (xs - p[2, 0]) + (p[0, 0] - p[2, 0]) * (ys - p[2, 1])) / d
        l2 = 1 - l0 - l1
        inside = (l0 >= -0.02) & (l1 >= -0.02) & (l2 >= -0.02)
        block = img[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1]
        block[inside] = l0[inside][:, None] * w[0] + l1[inside][:, None] * w[1] + l2[inside][:, None] * w[2]
        filled[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1] |= inside
    grow(img, filled, bleed)
    return img, filled


def grow(img, filled, steps):
    for _ in range(steps):
        for axis, step in ((0, 1), (0, -1), (1, 1), (1, -1)):
            g = ~filled & np.roll(filled, step, axis)
            img[g] = np.roll(img, step, axis)[g]
            filled |= g


def grow_all(img, filled):
    """Every empty texel takes the nearest colour, so no mip level can see a black gap."""
    known = filled.copy()
    grow(img, known, 14)
    img[~known] = img[filled].mean(0)
    return img


def emitter(name, path, flag):
    """Shows a map as light. `flag` = the channel that is replaced by 1, to tell a hit from a miss."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    t, sep, com, em, out = (N("ShaderNode" + k) for k in ("TexImage", "SeparateColor", "CombineColor", "Emission", "OutputMaterial"))
    t.image = bpy.data.images.load(path, check_existing=True)
    t.image.colorspace_settings.name = "Non-Color"
    t.image.alpha_mode = "CHANNEL_PACKED"
    L(t.outputs["Color"], sep.inputs[0])
    for i in range(3):
        if i == flag:
            com.inputs[i].default_value = 1.0
        else:
            L(sep.outputs[i], com.inputs[i])
    L(com.outputs[0], em.inputs[0])
    L(em.outputs[0], out.inputs[0])
    return mat


def wear(p, n):
    """Per point dirt: damp foot, rain streaks from the crown, grimy patches (as weathering() in texture_dirt_walls)."""
    side = 1 - rc.smooth((np.abs(n[:, 2]) - 0.5) / 0.35)
    ragged = rc.noise(p * 2.3) * 0.22 + rc.noise(p * 7.0) * 0.10
    foot = 1 - rc.smooth((p[:, 2] + ragged - 0.12) / 0.5)
    column = rc.noise(p * (6.5, 6.5, 0.55)) * 0.8 + rc.noise(p * (17, 17, 1.4)) * 0.35
    streak = rc.smooth((column - 0.08) / 0.42) * rc.smooth((p[:, 2] + ragged * 2 - 0.7) / (HEIGHT - 0.7)) * side
    patch = rc.smooth((rc.noise(p * 1.1) + rc.noise(p * 4.0) * 0.4 - 0.12) / 0.48)
    return np.clip(foot * 0.85 + streak * 0.6 + patch * 0.3, 0, 1)


def plate_noise(p):
    return rc.noise(p * 0.9 + 0.37) + 0.3 * rc.noise(p * 3.0 + 0.11) + 0.12 * rc.noise(p * 11.0)


def _threshold():
    r = np.random.default_rng(5)
    return float(np.quantile(plate_noise(r.uniform((0, -0.45, 0), (40, 0.45, 2.6), (60000, 3))), 1 - PLATES_SHARE))


PLATE_T = _threshold()


def plates_of(q):
    return np.clip((plate_noise(q) - PLATE_T) / 0.05 + 0.5, 0, 1)


def _calm_plates():
    """Shift of the plate pattern of the joint strip: some plates, off its middle, so joints do not read as plated bands."""
    r = np.random.default_rng(11)
    q = r.uniform((-0.2, -0.45, 0.3), (0.2, -0.35, 2.4), (1500, 3))
    best = None
    for shift in r.uniform(5, 200, (300, 3)):
        w = plates_of(q + shift)
        inner = w[np.abs(q[:, 0]) < 0.06].mean()
        score = abs(w.mean() - 0.18) + 0.5 * inner
        if best is None or score < best[0]:
            best = (score, shift)
    return best[1]


CANON_PLATES = _calm_plates()


def save(path, data):
    size = data.shape[0]
    img = bpy.data.images.new("out", size, size, alpha=True)
    img.colorspace_settings.name = "Non-Color"
    img.alpha_mode = "CHANNEL_PACKED"
    img.pixels.foreach_set(np.clip(data, 0, 1).astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = "TIFF"
    img.save()
    bpy.data.images.remove(img)


def halve(a, k):
    s = a.shape[0] // k
    return a.reshape(s, k, s, k, -1).mean(axis=(1, 3))


def bake_maps(ob, high, bent, canon_objects, key, folder, piece, broken, seed, size, mask_size, ruin=None):
    me = ob.data
    sc = bpy.context.scene
    joints = piece.joints
    target = bpy.data.materials.new("bake")
    target.use_nodes = True
    node = target.node_tree.nodes.new("ShaderNodeTexImage")
    target.node_tree.nodes.active = node
    me.materials.clear()
    me.materials.append(target)
    hidden = [o for o in sc.objects if o not in (ob,)]

    def bake(kind, srcs, px, samples, cage, reach):
        img = bpy.data.images.new("b", px, px, float_buffer=True)
        img.colorspace_settings.name = "Non-Color"
        node.image = img
        sc.cycles.samples = samples
        for o in hidden:
            o.hide_render = o not in srcs
        ob.hide_render = False
        activate(ob)
        for o in srcs:
            o.select_set(True)
        bpy.ops.object.bake(type=kind, use_selected_to_active=True, cage_extrusion=cage, max_ray_distance=reach, margin=6, normal_space="TANGENT")
        a = np.empty(px * px * 4, np.float32)
        img.pixels.foreach_get(a)
        bpy.data.images.remove(img)
        return a.reshape(px, px, 4)

    def show(objs, path, flag):
        m = emitter("show", path, flag)
        for o in objs:
            o.data.materials.clear()
            o.data.materials.append(m)

    normal = bake("NORMAL", [high], size, 4, 0.02, 0.05)
    ao = bake("AO", [high], size, 24, 0.02, 0.05)[..., 0]
    maps = {}
    for tag, objs, src in (("H", [bent], f"{folder}/DirtWall_{piece.name if ruin else key}"), ("C", canon_objects, f"{STAGING}/work_maps_orig/DirtWall_{CANON}")):
        show(objs, f"{src}_NMO.tif", 2)
        maps[tag + "N"] = bake("EMIT", objs, size, 1, 0.05, 0.12)
        show(objs, f"{src}_MASK.tif", 0)
        maps[tag + "M"] = bake("EMIT", objs, mask_size, 1, 0.05, 0.12)
    log(f"{key}: baked")

    # where is every texel, which way does it look, what is it made of
    co, tri, _ = arrays(me)
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers[0].data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 3, 2).astype(np.float64)
    vn = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("normal", vn)
    values = np.concatenate([co[tri], vn.reshape(-1, 3)[tri], np.repeat(broken.astype(float)[:, None, None], 3, 1)], 2)
    info, filled = raster(uv, values, size)

    def split(info, filled):
        flat = info[filled]
        p, n = flat[:, :3].astype(np.float64), flat[:, 3:6].astype(np.float64)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        w = joints.weight(p[:, 0], p[:, 1], p[:, 2])
        w *= 1 - rc.smooth((np.abs(p[:, 1]) - 0.72) / 0.12)
        w *= piece.shared(p[:, 0], p[:, 1], p[:, 2]) * (flat[:, 6] < 0.5)
        return p, n, w.astype(np.float32), flat[:, 6]

    # normals: the relief of the fused surface, plus the finer grain of the scans carried over from their own maps
    p, n, w, _ = split(info, filled)
    miss = normal[..., :3].sum(2) < 0.2
    normal[miss] = (0.5, 0.5, 1, 1)
    base = np.clip(normal[..., :3][filled] * 2 - 1, -1, 1)
    grain = np.zeros((len(p), 2), np.float32)
    total = np.zeros(len(p), np.float32)
    for tag, share in (("H", 1 - w), ("C", w)):
        m = maps[tag + "N"][filled]
        hit = (m[:, 2] > 0.9) * share
        grain += np.stack([m[:, 0] * 2 - 1, -(m[:, 1] * 2 - 1)], 1) * hit[:, None]        # the maps are DirectX
        total += hit
    grain *= np.clip(total, 0, 1)[:, None]
    z = np.maximum(base[:, 2], 0.15)
    slope = base[:, :2] / z[:, None] + grain
    nn = np.concatenate([slope, np.ones((len(slope), 1))], 1)
    nn /= np.linalg.norm(nn, axis=1, keepdims=True)
    ao = np.clip(ao, 0.25, 1.0)
    ao[miss] = 1.0
    nmo = np.zeros((size, size, 4), np.float32)
    flat = np.zeros((len(p), 4), np.float32)
    flat[:, 0], flat[:, 1], flat[:, 3] = nn[:, 0] * 0.5 + 0.5, 0.5 - nn[:, 1] * 0.5, ao[filled]

    # masks
    k = size // mask_size
    if k > 1:
        info2, filled2 = raster(uv, values, mask_size)
        small_ao = halve(ao[..., None], k)[..., 0]
    else:
        info2, filled2, small_ao = info, filled, ao
    p, n, w, br = split(info2, filled2)
    cx, cy, cz = joints.canonical(p[:, 0], p[:, 1], p[:, 2])
    pc = np.stack([cx, cy, cz], 1)
    nc = n.copy()
    own = p + (seed % 97, seed % 53, seed % 31)
    solid = br < 0.5
    plates = (plates_of(own) * (1 - w) + plates_of(pc + CANON_PLATES) * w) * solid
    mh, mc = maps["HM"][filled2], maps["CM"][filled2]
    wh, wc = (mh[:, 0] > 0.9) * (1 - w), (mc[:, 0] > 0.9) * w
    total = np.maximum(wh + wc, 1e-3)
    stone, straw = ((mh[:, i] * wh + mc[:, i] * wc) / total for i in (1, 2))
    mask = np.zeros((mask_size, mask_size, 4), np.float32)
    mask[..., 3] = 1
    px_m = mask_size / ob["atlas_m"]
    # straw that covers a whole hand's breadth on the face of the wall is a stone the scan's colour was misread on
    tmp = np.zeros((mask_size, mask_size))
    tmp[filled2] = straw
    r = max(1, int(0.022 * px_m))
    wide = np.clip((rc.box(tmp, r)[filled2] - 0.42) / 0.15, 0, 1) * (np.abs(n[:, 2]) < 0.6) * (p[:, 2] < 1.9) * solid
    stone = np.maximum(stone, straw * wide)
    straw = straw * (1 - wide)
    # stone belongs to the footing; higher up only single pebbles, no grey sheets
    tmp[...] = 0
    tmp[filled2] = stone
    r = max(1, int(0.07 * px_m))
    core = np.clip((rc.box(tmp, r) - 0.5) / 0.2, 0, 1)       # a pebble fills less than half of 14 x 14 cm
    thin, far = max(1, int(0.008 * px_m)), int(0.13 * px_m)
    for ax in (0, 1):                                        # nor is it a narrow strip a quarter of a metre long
        core = np.maximum(core, np.clip((rc.run(rc.run(tmp, thin, 1 - ax), far, ax) - 0.45) / 0.15, 0, 1))
    sheet = np.clip(rc.box(core, r)[filled2] * 8, 0, 1)      # with its rim
    foot = 1 - rc.smooth((p[:, 2] + 0.10 * rc.noise(p * 5.0) - 0.34) / 0.16)
    stone = stone * np.maximum(foot, (1 - sheet) * rc.smooth((stone - 0.35) / 0.3))
    if ruin:                                                 # fresh earth, not what the scan had there before
        stone, straw = stone * solid, straw * solid
    mask[..., 0][filled2], mask[..., 1][filled2], mask[..., 2][filled2] = plates, stone, straw
    dirt = (wear(own, n) * (1 - w) + wear(pc, nc) * w) * solid * 0.75
    dirt = np.clip(dirt + np.clip((0.90 - small_ao[filled2]) * 1.2, 0, 0.6), 0, 1) * (1 - np.clip(straw * 1.6, 0, 1))
    dmap = np.zeros((mask_size, mask_size, 1), np.float32)
    dmap[..., 0][filled2] = dirt
    flat[:, 3] = np.maximum(flat[:, 3], 0.0)
    nmo[filled] = flat
    grow_all(nmo, filled)
    grow_all(mask, filled2)
    grow_all(dmap, filled2)
    save(f"{OUT}/DirtWall_{key}_NMO.tif", nmo)
    save(f"{OUT}/DirtWall_{key}_MASK.tif", mask)
    save(f"{OUT}/DirtWall_{key}_DIRT.tif", np.concatenate([np.repeat(dmap, 3, 2), np.ones_like(dmap)], 2))


# ---------------------------------------------------------------- one piece
def deviation(low, high):
    """How far the game mesh is from the full surface: median, 99 %, worst (m), over points of the full surface."""
    co, tri, _ = arrays(low.data)
    tree = BVHTree.FromPolygons(co.tolist(), tri.tolist())
    hi, _, _ = arrays(high.data)
    hi = hi[hi[:, 2] > -0.3]
    pick = hi[np.random.default_rng(1).choice(len(hi), min(20000, len(hi)), replace=False)]
    d = np.array([tree.find_nearest(Vector(q))[3] for q in pick])
    return [round(float(v) * 1000, 1) for v in (np.median(d), np.quantile(d, 0.99), d.max())]


def assign_slots(me, name, slots, broken):
    """The slots the model already has in Workbench (a removed slot would stop it in a dialog)."""
    x = np.array([p.center.x for p in me.polygons])
    index = np.zeros(len(x), np.int32)
    for flag, kind in ((False, "Mud"), (True, "Broken")):
        ids = [i for i, s in enumerate(slots) if s.rstrip("0123456789") == kind]
        faces = np.nonzero(broken == flag)[0]
        assert ids or not len(faces), (name, kind)
        faces = faces[np.argsort(x[faces], kind="stable")]
        for i, chunk in zip(ids, np.array_split(faces, max(1, len(ids)))):
            assert len(chunk), (name, slots[i], "is empty")
            index[chunk] = i
    me.materials.clear()
    for s in slots:
        me.materials.append(bpy.data.materials.get(f"{name}_{s}") or bpy.data.materials.new(f"{name}_{s}"))
    me.polygons.foreach_set("material_index", index)


def gate_timber(low, name, slots):
    """The lintel as it is in the installed gate model (gate_frame.py made it), joined to the new wall."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=f"{STAGING}/work/engine/{name}.fbx")
    new = [o for o in bpy.data.objects if o not in before]
    lod = next(o for o in new if o.name.split(".")[0].endswith("_LOD0"))
    lod.data.transform(lod.matrix_world)
    lod.parent = None
    lod.matrix_world.identity()
    kinds = [m.name.split(".")[0].rsplit("_", 1)[1] for m in lod.data.materials]
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(lod.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not kinds[f.material_index].startswith("Timber")], context="FACES")
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(lod.data)
    bm.free()
    assert len(lod.data.uv_layers) == 1
    m = lod.modifiers.new("d", "DECIMATE")
    m.ratio = 0.4                                   # 25k triangles for three beams: mostly flat sides
    activate(lod)
    bpy.ops.object.modifier_apply(modifier=m.name)
    lod.data.uv_layers[0].name = "UVMap"
    for i, k in enumerate(kinds):
        if k in slots:
            lod.data.materials[i] = low.data.materials[slots.index(k)]
    log(f"{name}: {len(lod.data.polygons)} triangles of timber")
    activate(low)
    lod.select_set(True)
    bpy.ops.object.join()
    assert len(low.data.materials) == len(slots), [m.name for m in low.data.materials]
    for o in new:
        if o != lod:
            bpy.data.objects.remove(o)
    for me in list(bpy.data.meshes):                 # or the new collider would be called ..._Timber00.001
        if not me.users:
            bpy.data.meshes.remove(me)


def run():
    old = json.load(open(f"{STAGING}/work/engine/export.json"))
    states = option("--states", None)
    states = None if states is None else ["" if s == "=" else s for s in states.split(",")]
    os.makedirs(f"{OUT}/engine", exist_ok=True)
    gpu()
    canon = Canon()
    piece = None
    report = {"models": {}, "variants": {}}
    path = f"{OUT}/export_{PIECE}.json"
    if states and os.path.exists(path):
        report = json.load(open(path))
    E = dc.borrow("export_dirt_walls.py", {"SECTION_LIMIT", "COLLIDER_TRIS", "KINDS", "modifier", "new_object", "copy", "mat",
                                           "islands", "clean_trimesh", "export_fbx", "colliders"},
                  extra={"OUT": f"{OUT}/engine", "LOD_RATIO": LODS, "activate": activate, "log": log})
    for blend, folder, available in sources(PIECE):
        objs = {s: o for s, o in zip(available, append(blend, [f"DirtWall_{PIECE}{s}" for s in available]))}
        for state in available:
            src = objs[state]
            src.data.transform(src.matrix_world)            # the gate lintel is a placeholder here, see gate_timber()
            src.matrix_world.identity()
        if "" in objs:
            co, tri, mat = arrays(objs[""].data)
            lo, hi = (side_info["xlo"], side_info["xhi"]) if side_info else body_span(co)
            piece = Piece(PIECE, canon, {"body": hi - lo})
            origin = lo
            piece.learn(co - (lo, 0, 0), tri[mat != 2])
            whole = objs[""].copy()                          # breaches and rubble are made from the intact wall
            whole.data = objs[""].data.copy()
            bpy.context.scene.collection.objects.link(whole)
            whole_folder = folder
        for state in available:
            if states is not None and state not in states:
                continue
            key = PIECE + state
            ruin = state if state in rr.HEAP else None
            src = objs[state]
            own_folder = folder
            if ruin:
                src = whole.copy()
                src.data = whole.data.copy()
                bpy.context.scene.collection.objects.link(src)
                own_folder = whole_folder
            co, tri, mat = arrays(src.data)
            tri, mat = tri[mat != 2], mat[mat != 2]
            co = co - (origin, 0, 0)
            bent_co, p, t, dropped = piece.fuse(co, tri, "" if ruin else state, ruin)
            set_co(src.data, bent_co)
            high = new_object("high", p, t)
            log(f"{key}: fused surface {len(t)} tris, {dropped} crumbs and pockets removed")
            low = new_object(f"DirtWall_{key}", rc.fair(p, t), t)
            damaged = state not in ("", "_Cracked")
            budget = int(piece.body * TRIS_PER_M) + EXTRA_END + (EXTRA_DAMAGE if damaged else 2000 if state else 0)
            decimated(low, budget)
            needles = remove_needles(low, high)
            dev = deviation(low, high)
            # broken earth or skin: from the nearest face of the source; the joint surface is skin
            tree = BVHTree.FromPolygons(bent_co.tolist(), tri.tolist())
            lco, ltri, _ = arrays(low.data)
            ctr = lco[ltri].mean(1)
            broken = np.array([mat[tree.find_nearest(Vector(c))[2]] == 1 for c in ctr])
            w = piece.joints.weight(ctr[:, 0], ctr[:, 1], ctr[:, 2]) * (np.abs(ctr[:, 1]) < 0.78)
            w = w * piece.shared(ctr[:, 0], ctr[:, 1], ctr[:, 2])
            broken &= w < 0.5
            if ruin:                                         # whatever is not the old face of the wall is broken earth
                g = piece.grid_f
                i = [np.clip(np.round(ctr[:, n] / rc.H).astype(int) - o, 0, s - 1) for n, o, s in zip(range(3), (g.i0, g.j0, g.k0), g.shape)]
                broken = (np.abs(piece.whole[tuple(i)]) > 0.016) | ~piece.standing[tuple(i)]
                broken &= ctr[:, 2] > -0.45
            slots = old["models"][key]["slots"]
            if "Broken" in slots and not broken.any():      # keep the slot in use: a few faces under the wall
                broken[np.argsort(ctr[:, 2])[:4]] = True
            if "Broken" not in slots:
                broken[:] = False
            seed = sum(map(ord, PIECE.rstrip("LR"))) * 7919
            shift = np.array((seed % 97, seed % 53, seed % 31), float)

            def plates_at(q):
                ww = piece.joints.weight(q[:, 0], q[:, 1], q[:, 2])
                c = np.stack(piece.joints.canonical(q[:, 0], q[:, 1], q[:, 2]), 1)
                return plates_of(q + shift) * (1 - ww) + plates_of(c + CANON_PLATES) * ww

            atlas = unwrap(low, piece.joints, plates_at, broken if ruin else None)
            low["atlas_m"] = atlas
            sizes = {"NMO": bpy.data.images.load(f"{folder}/DirtWall_{key}_NMO.tif").size[0],
                     "MASK": bpy.data.images.load(f"{folder}/DirtWall_{key}_MASK.tif").size[0]}
            cobj = canon.meshes(piece.joints)
            bake_maps(low, high, src, cobj, key, own_folder, piece, broken, seed, sizes["NMO"], sizes["MASK"], ruin)
            name = f"DirtWall_01_{key}"
            assign_slots(low.data, name, slots, broken)
            col = low.data.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
            col.data.foreach_set("color", [1.0] * (len(low.data.loops) * 4))
            for o in cobj + [high, src]:
                bpy.data.objects.remove(o)
            timber = {i for i, s in enumerate(slots) if s.startswith("Timber")}
            if timber:
                gate_timber(low, name, slots)
            todo = [(name, low, "models", key)]
            if key == "XXS":
                turned = E.copy(low, name + "F")
                turned.data.transform(Matrix.Translation((piece.body, 0, 0)) @ Matrix.Rotation(math.pi, 4, "Z"))
                for i, s in enumerate(slots):
                    turned.data.materials[i] = E.mat(f"{name}F_{s}")
                todo.append((name + "F", turned, "variants", "XXSF"))
            for fbx, o, section, k in todo:
                cols, stats, boxes = E.colliders(o, fbx, timber)
                tris, lo_, hi_ = E.export_fbx(fbx, o, len(slots), cols)
                report[section][k] = {"atlas_m": round(atlas, 5), "slots": slots, "lod_tris": tris, "colliders": stats,
                                      "timber_boxes": boxes, "min": lo_, "max": hi_, "nmo": sizes["NMO"], "mask": sizes["MASK"],
                                      "deviation_mm": dev}
                if section == "variants":
                    report[section][k]["base"] = PIECE
                if state == "" or PIECE not in COLUMNS:
                    report[section][k]["body_m"] = round(piece.body, 3)
                log(f"{k}: LODs {tris} (was {old[section][k]['lod_tris'][0]}), off by {dev} mm, {needles} needles, x {lo_[0]}..{hi_[0]}")
            for o in [x for x in bpy.data.objects if x not in objs.values() and x != whole]:
                bpy.data.objects.remove(o)
            json.dump(report, open(path, "w"), indent=1)
    log("done")


bpy.ops.wm.read_factory_settings(use_empty=True)
if PIECE == "canonical":
    build_canonical()
else:
    info_file = f"{STAGING}/work_damage/shapes/{PIECE}.json"
    # a column keeps the ends its intact model was measured with; its damaged states share that frame
    side_info = json.load(open(info_file)) if PIECE not in COLUMNS and os.path.exists(info_file) else None
    run()
