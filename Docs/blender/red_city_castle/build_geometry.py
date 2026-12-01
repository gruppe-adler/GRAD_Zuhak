"""Builds the high-poly castle: Meshy shell + carved tunnel network + sculpt detail.

Everything happens on a signed distance field (openvdb + numpy), so the result is
one watertight surface. Run inside Blender with REF_Meshy_Castle loaded (metres):

    exec(compile(open(p).read(), p, "exec"), {"__file__": p, "__name__": "__main__"})

Result: object HI_Castle with a per-vertex colour "zone"
(R = mud walls, G = sandstone, B = carved interior, black = earth/ground).
"""
import bpy, math, os, time
import numpy as np
import openvdb as vdb

HERE = os.path.dirname(os.path.abspath(__file__))
_ns = {}
exec(open(os.path.join(HERE, "tunnel_plan.py")).read(), _ns)
NODES, EDGES, HALLS = _ns["NODES"], _ns["EDGES"], _ns["HALLS"]
exec(open(os.path.join(HERE, "zones.py")).read(), _ns)
zone_weights, value_noise, fbm, worley = _ns["zone_weights"], _ns["value_noise"], _ns["fbm"], _ns["worley"]

VS = 0.08            # voxel size
BAND = 6             # narrow band half width in voxels (0.48 m)
CHUNK = 128          # voxels per X slab
SHARPEN = 0.9        # unsharp mask strength on the distance field
STEP_RUN = 0.30      # stair tread depth

BOUND_MIN = np.array([-56.0, -20.5, -3.2])
FOOT_BOTTOM = -2.5     # the walls of the base continue down to here, below any terrain
FOOT_BELOW = 4.5       # only where the ground itself is lower than this (not under overhangs)
BOUND_MAX = np.array([56.0, 20.5, 23.2])


# ---------------------------------------------------------------- tunnels
class Passage:
    """Arched corridor or stair between two floor points."""

    def __init__(self, a, b, kind, width, height):
        self.a = np.array(NODES[a][0], np.float32)
        self.b = np.array(NODES[b][0], np.float32)
        self.stairs = kind == "stairs"
        self.w, self.h = width, height
        d = self.b[:2] - self.a[:2]
        self.length = float(np.hypot(*d))
        self.dir = d / self.length
        pad = width / 2 + 0.9
        self.lo = np.minimum(self.a, self.b) - [pad, pad, 1.0]
        self.hi = np.maximum(self.a, self.b) + [pad, pad, height + 0.9]

    def local(self, p):
        rel = p[:, :2] - self.a[:2]
        t = rel @ self.dir
        side = rel[:, 0] * -self.dir[1] + rel[:, 1] * self.dir[0]
        s = np.clip(t, 0, self.length)
        rise = self.b[2] - self.a[2]
        if self.stairs:
            steps = max(int(round(self.length / STEP_RUN)), 1)
            k = np.floor(s / self.length * steps + 0.5)
            floor = self.a[2] + rise * np.clip(k / steps, 0, 1)
        else:
            floor = self.a[2] + rise * s / self.length
        over = np.maximum(np.maximum(-t, t - self.length), 0)
        return side, over, p[:, 2] - floor

    def air(self, p, rough):
        """Signed distance of the void, negative inside."""
        side, over, up = self.local(p)
        r = self.w / 2
        spring = self.h - r * 0.8
        lateral = np.hypot(side, over)
        wall = lateral - r
        top = (np.hypot(lateral / r, np.maximum(up - spring, 0) / (r * 0.8)) - 1) * r * 0.8
        shape = np.where(up > spring, top, wall) - rough
        return np.maximum(shape, -up)

    def treads(self, p):
        """Solid under a flight of stairs, laid back in after carving: the round
        end of the corridor leading to it would otherwise scoop out the first
        steps and leave a ledge nobody can climb."""
        side, over, up = self.local(p)
        t = (p[:, :2] - self.a[:2]) @ self.dir
        inside = np.maximum(np.abs(side) - self.w * 0.5, np.maximum(-t, t - self.length))
        return np.maximum(inside, np.maximum(up, -up - 0.6))

    def slab(self, p):
        """Solid floor under the passage so it never ends over a hole."""
        side, over, up = self.local(p)
        return np.maximum(np.maximum(np.abs(side) - self.w * 0.45, over - 0.1), np.maximum(up, -up - 0.45))


class Hall:
    def __init__(self, name, size):
        self.c = np.array(NODES[name][0], np.float32)
        self.sx, self.sy, self.h = size
        pad = np.array([self.sx / 2 + 0.9, self.sy / 2 + 0.9, 0])
        self.lo = self.c - pad - [0, 0, 1.0]
        self.hi = self.c + pad + [0, 0, self.h + 0.9]

    def air(self, p, rough):
        x, y, up = (p - self.c).T
        plan = ((np.abs(x) / (self.sx / 2)) ** 4 + (np.abs(y) / (self.sy / 2)) ** 4) ** 0.25
        spring = self.h * 0.6
        dome = np.maximum(up - spring, 0) / (self.h - spring)
        d = (np.hypot(plan, dome) - 1) * min(self.sx / 2, self.sy / 2, self.h - spring)
        return np.maximum(d - rough, -up)

    def slab(self, p):
        x, y, up = (p - self.c).T
        return np.maximum(np.maximum(np.abs(x) - self.sx * 0.45, np.abs(y) - self.sy * 0.45), np.maximum(up, -up - 0.45))


def voids():
    out = [Passage(*e) for e in EDGES]
    out += [Hall(n, s) for n, s in HALLS.items()]
    return out


# ---------------------------------------------------------------- field helpers
def blur(a, passes):
    """Cheap gaussian: repeated 3-point average along each axis (in place copy)."""
    out = a.copy()
    for _ in range(passes):
        for ax in range(3):
            lo = [slice(None)] * 3
            mid = [slice(None)] * 3
            hi = [slice(None)] * 3
            lo[ax], mid[ax], hi[ax] = slice(0, -2), slice(1, -1), slice(2, None)
            tmp = out.copy()
            tmp[tuple(mid)] = 0.25 * out[tuple(lo)] + 0.5 * out[tuple(mid)] + 0.25 * out[tuple(hi)]
            out = tmp
    return out


def source_grid():
    me = bpy.data.objects["REF_Meshy_Castle"].data
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    me.calc_loop_triangles()
    tr = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", tr)
    return vdb.FloatGrid.createLevelSetFromPolygons(
        co.reshape(-1, 3).astype(np.float64), triangles=tr.reshape(-1, 3).astype(np.uint32),
        transform=vdb.createLinearTransform(voxelSize=VS), halfWidth=BAND)


def sculpt(p, n, w, carved):
    """Displacement in metres along the surface; positive adds material."""
    mud, rock, ground = w[:, 0], w[:, 1], w[:, 2]
    x, y, z = p.T
    steep = np.clip(1.0 - np.abs(n[:, 2]) * 1.25, 0, 1)
    disp = (fbm(p * 1.7, 3, 11) - 0.5) * 0.07

    # sandstone: stacked ledges of uneven thickness with undercut joints
    bend = np.stack([value_noise(p * 0.7, 6), value_noise(p * 0.7, 7), value_noise(p * 0.7, 8)], 1) - 0.5
    q = p + bend * 1.3
    warp = (value_noise(p * [0.12, 0.12, 0.05], 5) - 0.5) * 3.2 + (value_noise(p * 0.45, 9) - 0.5) * 0.9
    for period, amp, seed in ((1.55, 0.17, 21), (0.52, 0.055, 22)):
        t = (z + warp + x * 0.06 + value_noise(p * [0.2, 0.2, 0.7], seed + 40) * period) / period
        layer = np.floor(t)
        frac = t - layer
        bulge = value_noise(np.stack([layer * 7.31, layer * 3.17, layer * 0.0], 1) + q * [0.45, 0.45, 0.0], seed) - 0.5
        joint = np.exp(-(np.minimum(frac, 1 - frac) / 0.08) ** 2)
        broken = np.clip((value_noise(p * 0.6, seed + 60) - 0.35) * 3.0, 0, 1)
        disp += rock * steep * (bulge * amp * 2.0 - joint * broken * amp * 0.9)
    # sandstone: wandering cracks and blocky weathering
    crack = np.abs(value_noise(q * [0.5, 0.5, 0.2], 23) - 0.5)
    seen = np.clip((value_noise(p * 0.35, 24) - 0.45) * 4.0, 0, 1)
    disp -= rock * steep * seen * np.exp(-(crack / 0.025) ** 2) * 0.18
    d, rnd = worley(q * [0.75, 0.75, 1.15], 25)
    disp += rock * (rnd - 0.5) * 0.15 * np.clip(1.3 - d, 0, 1)

    # mud walls: rain flutes running down, deeper towards the wall head
    gate = np.clip((value_noise(p * [0.16, 0.16, 0.10], 31) - 0.42) * 5.0, 0, 1)
    wig = (value_noise(p * [0.4, 0.4, 0.35], 32) - 0.5) * 0.55
    flute = np.abs(value_noise(np.stack([x * 1.35 + wig, y * 1.35 + wig, z * 0.09], 1), 33) - 0.5)
    disp -= mud * steep * gate * np.exp(-(flute / 0.055) ** 2) * 0.17
    # mud walls: broad slumps and repaired patches
    disp += mud * (fbm(p * 0.55, 2, 34) - 0.5) * 0.16
    # mud walls: pits and putlog sized holes
    d, rnd = worley(p / 0.55, 41)
    radius = np.where(rnd < 0.14, 0.16 + rnd * 0.9, 0.0) * 0.55
    pit = np.clip(1.0 - (d * 0.55) / np.maximum(radius, 1e-4), 0, 1)
    disp -= mud * steep * np.sqrt(pit) * 0.17 * (radius > 0)

    # earth: rain rills down the slopes and scattered stones
    rill = np.abs(value_noise(np.stack([x * 0.9 + wig * 2, y * 0.22, z * 0.3], 1), 51) - 0.5)
    flat_enough = np.clip(np.abs(n[:, 2]) * 1.6 - 0.3, 0, 1)
    disp -= ground * (1 - np.abs(n[:, 2])) * np.exp(-(rill / 0.05) ** 2) * 0.12
    disp += ground * (fbm(p * 0.8, 2, 52) - 0.5) * 0.12
    lumpy = p + (np.stack([value_noise(p * 4.5, 55), value_noise(p * 4.5, 56), value_noise(p * 4.5, 57)], 1) - 0.5) * 0.28
    patch = np.clip((value_noise(p * 0.3, 58) - 0.28) * 3.0, 0, 1)
    for cell, share, seed in ((0.85, 0.13, 53), (0.45, 0.24, 54), (0.26, 0.26, 59)):
        d, rnd = worley(lumpy / cell, seed)
        radius = np.where(rnd < share, 0.2 + rnd * 1.6, 0.0) * cell
        stone = np.clip((1.0 - (d * cell) / np.maximum(radius, 1e-4)) * 3.0, 0, 1)
        disp += ground * flat_enough * patch * stone * radius * 0.5 * (radius > 0)

    # slopes: crumbled, gravelly crust instead of a smooth skin
    d, rnd = worley(lumpy / np.array([0.5, 0.5, 0.4], np.float32), 60)
    disp += ground * patch * (rnd - 0.5) * 0.075 * np.clip((1.2 - d) * 2.0, 0, 1)

    # earth outcrops around the cave mouths: broken into blocks instead of round blobs
    jag = p + (np.stack([value_noise(p * 1.1, 63), value_noise(p * 1.1, 64), value_noise(p * 1.1, 65)], 1) - 0.5) * 0.8
    face = ground * steep
    for cell, amp, seed in (([1.5, 1.5, 1.1], 0.24, 66), ([0.55, 0.55, 0.4], 0.09, 67)):
        d, rnd = worley(jag / np.array(cell, np.float32), seed)
        disp += face * (rnd - 0.5) * amp * np.clip((1.25 - d) * 1.8, 0, 1)
    seam = np.abs(value_noise(jag * [0.7, 0.7, 0.45], 68) - 0.5)
    disp -= face * np.exp(-(seam / 0.024) ** 2) * 0.14
    # mud walls: crumbled facets, so the surface breaks instead of drooping
    for cell, amp, seed in (([0.8, 0.8, 0.55], 0.11, 70), ([0.34, 0.34, 0.27], 0.065, 73)):
        d, rnd = worley(jag / np.array(cell, np.float32), seed)
        disp += mud * (rnd - 0.5) * amp * np.clip((1.2 - d) * 2.2, 0, 1)
    # mud walls: rammed earth courses with weathered joints, showing in patches
    t = (z + (value_noise(p * [0.5, 0.5, 0.2], 74) - 0.5) * 0.35) / 0.62
    frac = t - np.floor(t)
    joint = np.exp(-(np.minimum(frac, 1 - frac) / 0.085) ** 2)
    shown = np.clip((value_noise(p * [0.22, 0.22, 0.3], 75) - 0.45) * 5.0, 0, 1)
    disp -= mud * steep * shown * joint * 0.085
    # mud walls: pitted earth, thick in some stretches and nearly smooth in others
    pitted = np.clip((value_noise(p * 0.45, 76) - 0.36) * 3.5, 0, 1)
    d, rnd = worley(p / 0.3, 69)
    disp -= mud * pitted * np.clip(1.6 - d * 3.4, 0, 1) * (rnd < 0.42) * 0.095

    # carved interiors: tool-hewn scallops, floors stay smooth enough to walk
    d, _ = worley(p / 0.42, 61)
    hewn = (np.clip(d, 0, 1) - 0.5) * 0.07
    floor = n[:, 2] > 0.75
    return np.where(carved, np.where(floor, (fbm(p * 2.3, 2, 62) - 0.5) * 0.035, hewn), disp)


def footing(field, axes):
    """Fill every column below its lowest ground surface, so the castle stands on
    a solid foot instead of ending in a ragged open shell."""
    z = axes[2]
    solid = field < 0
    has = solid.any(2)
    first = np.where(has, solid.argmax(2), 0)
    own = has & (z[first] < FOOT_BELOW)
    foot = own.astype(np.float32)
    # smooth outline, so the side of the foot is a clean wall and not a staircase of voxels
    for ax in (0, 1):
        for _ in range(24):
            lo = [slice(None)] * 2
            mid = [slice(None)] * 2
            hi = [slice(None)] * 2
            lo[ax], mid[ax], hi[ax] = slice(0, -2), slice(1, -1), slice(2, None)
            t = foot.copy()
            t[tuple(mid)] = 0.25 * foot[tuple(lo)] + 0.5 * foot[tuple(mid)] + 0.25 * foot[tuple(hi)]
            foot = t
    outline = (0.5 - foot) * 0.9                       # metres, negative inside the footprint
    # notches in the rim (no ground of their own) are filled too, but never higher than the
    # lowest ground next to them: a default height there left needles standing on the rim
    near = np.where(own, z[first], 1e3).astype(np.float32)
    for _ in range(9):
        for ax in (0, 1):
            near = np.minimum(near, np.minimum(np.roll(near, 1, ax), np.roll(near, -1, ax)))
    top = np.where(own, z[first] + 0.12, np.where(near < 1e3, near, FOOT_BOTTOM)).astype(np.float32)
    below = z[None, None, :] - top[:, :, None]         # negative below the ground surface
    under = FOOT_BOTTOM - z[None, None, :]             # negative above the bottom of the foot
    shape = np.maximum(np.maximum(outline[:, :, None], below), under)
    return np.minimum(field, np.clip(shape, -BAND * VS, BAND * VS)).astype(np.float32)


def process_slab(grid, ix0, nx, origin, shape, shapes, out):
    pad = 12
    size = (nx + 2 * pad, shape[1], shape[2])
    start = (int(origin[0] + ix0 - pad), int(origin[1]), int(origin[2]))
    f = np.empty(size, np.float32)
    grid.copyToArray(f, ijk=start)

    axes = [(np.arange(size[i], dtype=np.float32) + start[i]) * VS for i in range(3)]
    air = np.full(size, 9.0, np.float32)
    steps = np.full(size, 9.0, np.float32)
    for s in shapes:
        idx = [np.where((axes[i] >= s.lo[i]) & (axes[i] <= s.hi[i]))[0] for i in range(3)]
        if any(len(v) == 0 for v in idx):
            continue
        sl = tuple(slice(v[0], v[-1] + 1) for v in idx)
        gx, gy, gz = np.meshgrid(*[axes[i][sl[i]] for i in range(3)], indexing="ij")
        pts = np.stack([gx.ravel(), gy.ravel(), gz.ravel()], 1)
        del gx, gy, gz
        rough = (value_noise(pts * 1.1, 71) - 0.5) * 0.22 + (value_noise(pts * 2.9, 72) - 0.5) * 0.07
        slab = s.slab(pts).reshape(f[sl].shape).astype(np.float32)
        f[sl] = np.minimum(f[sl], np.clip(slab, -BAND * VS, BAND * VS))
        a = s.air(pts, rough).reshape(f[sl].shape).astype(np.float32)
        air[sl] = np.minimum(air[sl], a)
        if getattr(s, "stairs", False):
            t = s.treads(pts).reshape(f[sl].shape).astype(np.float32)
            steps[sl] = np.minimum(steps[sl], t)

    carved = np.maximum(f, np.clip(-air, -BAND * VS, BAND * VS))
    carved = np.minimum(carved, np.clip(steps, -BAND * VS, BAND * VS))
    del steps
    carved = footing(carved, axes)
    # one light pass removes the voxel sized speckle of the generated mesh,
    # the unsharp mask then works on the larger edges only
    base = blur(carved, 2)
    soft = blur(base, 6)
    sharp = base + SHARPEN * (base - soft)
    # keep the sign far from the surface exactly as before
    sharp = np.where(np.abs(carved) > BAND * VS * 0.8, carved, sharp)
    del f

    near = np.nonzero(np.abs(sharp) < 0.40)
    p = np.stack([axes[i][near[i]] for i in range(3)], 1)
    grad = np.empty((len(p), 3), np.float32)
    smooth = blur(soft, 4)
    for ax in range(3):
        hi = list(near)
        lo = list(near)
        hi[ax] = np.minimum(near[ax] + 2, size[ax] - 1)
        lo[ax] = np.maximum(near[ax] - 2, 0)
        grad[:, ax] = smooth[tuple(hi)] - smooth[tuple(lo)]
    del smooth, soft, base, carved
    grad /= np.maximum(np.linalg.norm(grad, axis=1, keepdims=True), 1e-6)
    is_carved = air[near] < 0.2
    for k in range(0, len(p), 1_500_000):
        sl = slice(k, k + 1_500_000)
        w = zone_weights(p[sl], grad[sl])
        disp = sculpt(p[sl], grad[sl], w, is_carved[sl])
        sharp[tuple(c[sl] for c in near)] -= np.clip(disp, -0.34, 0.34).astype(np.float32)

    core = sharp[pad:pad + nx]
    out.copyFromArray(np.clip(core, -BAND * VS, BAND * VS), ijk=(int(origin[0] + ix0), int(origin[1]), int(origin[2])), tolerance=0.0)


def build(x_range=None, name="HI_Castle"):
    t0 = time.time()
    grid = source_grid()
    print("level set", round(time.time() - t0, 1), "s")
    lo, hi = BOUND_MIN.copy(), BOUND_MAX.copy()
    if x_range:
        lo[0], hi[0] = x_range
    origin = np.floor(lo / VS).astype(int)
    shape = tuple(np.ceil((hi - lo) / VS).astype(int))
    out = vdb.FloatGrid(BAND * VS)
    out.transform = vdb.createLinearTransform(voxelSize=VS)
    shapes = voids()
    for ix0 in range(0, shape[0], CHUNK):
        process_slab(grid, ix0, min(CHUNK, shape[0] - ix0), origin, shape, shapes, out)
        print("slab", ix0 // CHUNK + 1, "/", math.ceil(shape[0] / CHUNK), round(time.time() - t0, 1), "s", flush=True)
    pts, tris, quads = out.convertToPolygons(isovalue=0.0, adaptivity=0.0)
    print("surface", len(pts), "verts", len(quads), "quads", len(tris), "tris", round(time.time() - t0, 1), "s")
    make_object(name, np.asarray(pts, np.float32), np.asarray(tris), np.asarray(quads), shapes)
    print("done", round(time.time() - t0, 1), "s")


def make_object(name, pts, tris, quads, shapes):
    old = bpy.data.objects.get(name)
    if old:
        me_old = old.data
        bpy.data.objects.remove(old)
        bpy.data.meshes.remove(me_old)
    me = bpy.data.meshes.new(name)
    nq, nt = len(quads), len(tris)
    me.vertices.add(len(pts))
    me.vertices.foreach_set("co", pts.ravel())
    loops = np.concatenate([quads.ravel(), tris.ravel() if nt else np.empty(0, np.int64)]).astype(np.int32)
    me.loops.add(len(loops))
    me.loops.foreach_set("vertex_index", loops)
    me.polygons.add(nq + nt)
    starts = np.concatenate([np.arange(nq) * 4, nq * 4 + np.arange(nt) * 3]).astype(np.int32)
    me.polygons.foreach_set("loop_start", starts)
    me.update(calc_edges=True)
    me.validate()
    colour_zones(me, shapes)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def colour_zones(me, shapes):
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    nor = np.empty(n * 3, np.float32)
    me.vertices.foreach_get("normal", nor)
    nor = nor.reshape(-1, 3)
    carved = np.zeros(n, bool)
    for s in shapes:
        sel = np.nonzero(np.all((co >= s.lo) & (co <= s.hi), 1))[0]
        if len(sel):
            carved[sel] |= s.air(co[sel], 0.0) < 0.3
    rgba = np.zeros((n, 4), np.float32)
    rgba[:, 3] = 1
    for k in range(0, n, 1_000_000):
        sl = slice(k, k + 1_000_000)
        w = zone_weights(co[sl], nor[sl])
        rgba[sl, 0] = w[:, 0]
        rgba[sl, 1] = w[:, 1]
    rgba[carved, :3] = (0, 0, 1)
    attr = me.color_attributes.new("zone", "FLOAT_COLOR", "POINT")
    attr.data.foreach_set("color", rgba.ravel())


if __name__ == "__main__":
    build()
