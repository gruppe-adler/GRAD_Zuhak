"""Dirt walls, step 1: shapes. Raw Tripo walls -> real size, no ground mat, and per wall intact / breached /
rubble. Tripo's surface is kept crisp, and its untouched mesh goes along as HIGH_<wall> for the normal bake.

  blender -b --factory-startup --python-exit-code 1 -P shape_dirt_walls.py -- <src_dir> <out_dir> [--only Long,XS]

src_dir holds DirtWall_{Long,Short,Low}_src.fbx (Tripo exports, kept outside the addon).
out_dir gets DirtWall_shapes.blend. Material slot 0 = outer face (Tripo UVs), slot 1 = broken earth.
Blender axes: X along the wall, Y through it, Z up, origin at ground level in the middle.
"""
import math
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, kdtree, noise
from mathutils.bvhtree import BVHTree

args = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT = args[0], args[1]
ONLY = args[args.index("--only") + 1].split(",") if "--only" in args else None

HEIGHT = 2.6           # m, the same for every wall so segments line up (crown height, not the highest straw)
# name: (source, height m). Round is the smooth-topped wall of the fourth reference.
WALLS = {name: (src, HEIGHT) for name, src in
         (("Long", "Long"), ("Short", "Short"), ("XS", "Post"), ("XSB", "Post"), ("XSC", "Post"), ("Round", "Low"), ("LongB", "Gully"), ("ShortB", "Pier"), ("XXS", "Post"))}
# freshly plastered walls are made, not generated: name -> length m. 10 cm lower and 5 cm thinner than the earth walls.
PLASTER = {"Plaster": 4.0, "PlasterS": 3.0}
PLASTER_HEIGHT, PLASTER_BODY = HEIGHT - 0.10, 0.80
WALLS.update({name: (None, PLASTER_HEIGHT) for name in PLASTER})
# the pillar is placed in runs, so it comes in three close relatives made from the same source: mirrored or turned
# round, started a little higher up (the courses land elsewhere), a few percent shorter or longer
VARIANTS = {"XSB": {"mirror": True, "cut_up": 0.04}, "XSC": {"turn": True, "cut_up": 0.08}}
# sources made from text have their own proportions: stretch them along the wall towards these lengths
LENGTHS = {"XS": 1.3, "XSB": 1.22, "XSC": 1.38, "LongB": 3.9, "ShortB": 3.0, "GateWide": 5.0}
# half of the pillar: this much is taken out of the middle of the source, both natural ends stay
SLICES = {"XXS": 0.85}
BURY = 1.50            # m of stone footing below ground, so slopes show masonry instead of a gap
BODY = 0.85            # m, thickness of the mud body; the same for every wall so segments butt together
VOXEL = 0.007          # m, the closed working mesh every cut is made on; 12 mm melted the cracks away
PRE_TRIS = 420000      # the closed mesh is thinned to this before the cuts; step 2 makes the LOD0
SILL = 0.10            # m left standing in the breach, low enough to walk over
# Gate: clear width between the posts. Vanilla leaves: MetalGate_04_small 1.36 x (0.07..2.48) m,
# MetalGate_USSR_02_small 1.29 x (0.10..2.54) m; both have their hinge at x = 0 and run towards +X.
GATE_CLEAR = 1.40
GATE_POST = 0.14
GATE_LINTEL = (2.56, 2.68)
# The vehicle gate: two timber posts, no lintel (open at the top, so tall cabs and tarps pass), two wooden leaves of
# 1.66 m. Cut from the long wall stretched to 5.0 m, so a 0.58 m pier of earth is left at each end.
GATE_WIDE_CLEAR = 3.40
GATE_WIDE_POST = 0.22


def log(m):
    print(f"[WALL] {m}", flush=True)


def material(name, rgb):
    m = bpy.data.materials.get(name)
    if not m:
        m = bpy.data.materials.new(name)
        m.diffuse_color = (*rgb, 1)
        m.use_nodes = True
        bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Base Color"].default_value = (*rgb, 1)
        bsdf.inputs["Roughness"].default_value = 0.95
    return m


def new_object(name, bm):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def activate(ob):
    bpy.context.view_layer.update()      # drop the slots of objects removed since the last call
    for o in bpy.context.view_layer.objects:
        if o:
            o.select_set(False)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)


def apply_modifier(ob, kind, **props):
    mod = ob.modifiers.new(kind, kind)
    for k, v in props.items():
        setattr(mod, k, v)
    activate(ob)
    bpy.ops.object.modifier_apply(modifier=mod.name)


def boolean(ob, other, op):
    """The manifold solver: both sides must be closed meshes, which the voxel remesh guarantees."""
    apply_modifier(ob, "BOOLEAN", operation=op, object=other, solver="MANIFOLD", material_mode="TRANSFER")


def duplicate(ob, name):
    d = ob.copy()
    d.data = ob.data.copy()
    d.name = d.data.name = name
    bpy.context.scene.collection.objects.link(d)
    return d


def remove(ob):
    me = ob.data
    bpy.data.objects.remove(ob)
    if me.users == 0:
        bpy.data.meshes.remove(me)


def islands(bm):
    seen, out = set(), []
    for v in bm.verts:
        if v in seen:
            continue
        seen.add(v)
        stack, part = [v], [v]
        while stack:
            x = stack.pop()
            for e in x.link_edges:
                y = e.other_vert(x)
                if y not in seen:
                    seen.add(y)
                    stack.append(y)
                    part.append(y)
        out.append(part)
    return sorted(out, key=len, reverse=True)


def keep_islands(ob, min_verts):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    drop = [v for part in islands(bm)[1:] if len(part) < min_verts for v in part]
    bmesh.ops.delete(bm, geom=drop, context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()


def bisect(bm, co, no, cap=True):
    """Keep the side the normal points to; cap the cut with slot 1."""
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    res = bmesh.ops.bisect_plane(bm, geom=geom, plane_co=co, plane_no=no, clear_inner=True)
    if cap:
        edges = [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge) and e.is_valid and e.is_boundary]
        if edges:
            filled = bmesh.ops.triangle_fill(bm, edges=edges, use_beauty=True)
            for f in filled["geom"]:
                if isinstance(f, bmesh.types.BMFace):
                    f.material_index = 1


def extent(ob):
    cos = [v.co for v in ob.data.vertices]
    lo = Vector([min(c[i] for c in cos) for i in range(3)])
    hi = Vector([max(c[i] for c in cos) for i in range(3)])
    return lo, hi


# ---------------------------------------------------------------- intact walls

def tripo_weights(ob):
    """Where stone and straw sit, read from the Tripo colour under each corner. The colour itself is not used."""
    me = ob.data
    n = len(me.loops)
    uv = np.empty(n * 2, np.float32)
    me.uv_layers[0].data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2) % 1.0
    vert = np.empty(n, np.int32)
    me.loops.foreach_get("vertex_index", vert)
    bsdf = next(x for x in me.materials[0].node_tree.nodes if x.type == "BSDF_PRINCIPLED")
    img = bsdf.inputs["Base Color"].links[0].from_node.image
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)
    rgb = px[(uv[:, 1] * (h - 1)).astype(np.int32), (uv[:, 0] * (w - 1)).astype(np.int32), :3]
    hi, lo = rgb.max(axis=1), rgb.min(axis=1)
    sat = (hi - lo) / np.maximum(hi, 1e-4)
    z = np.array([v.co.z for v in me.vertices], np.float32)[vert]
    # grey reads as stone; the base courses get a looser limit because they are dusted with earth
    stone = np.clip((np.where(z < 0.38, 0.335, 0.29) - sat) / 0.035, 0, 1)
    # straw is the brightest few percent; the limit follows each model's own exposure
    straw = np.clip((hi - np.percentile(hi, 96)) / 0.025, 0, 1) * np.clip((sat - 0.27) / 0.04, 0, 1)
    count = np.maximum(np.bincount(vert, minlength=len(me.vertices)), 1)
    out = [np.bincount(vert, weights=v, minlength=len(me.vertices)) / count for v in (stone, straw)]
    log(f"  stone {100 * (stone > 0.5).mean():.1f} %, straw {100 * (straw > 0.5).mean():.1f} % of the surface corners")
    return out


def close(ob):
    """One closed skin, fine enough to keep Tripo's cracks and ledges; stone/straw weights follow by nearest point."""
    stone, straw = tripo_weights(ob)
    tree = kdtree.KDTree(len(ob.data.vertices))
    for i, v in enumerate(ob.data.vertices):
        tree.insert(v.co, i)
    tree.balance()
    apply_modifier(ob, "REMESH", mode="VOXEL", voxel_size=VOXEL)
    keep_islands(ob, 300)
    near = [tree.find(v.co)[1] for v in ob.data.vertices]
    for name, data in (("stone", stone), ("straw", straw)):
        attr = ob.data.attributes.new(name, "FLOAT", "POINT")
        attr.data.foreach_set("value", np.clip((data[near] - 0.5) * 2.5 + 0.5, 0, 1).astype(np.float32))
    ob.data.materials.clear()
    ob.data.materials.append(material("Outer", (0.40, 0.29, 0.18)))
    ob.data.materials.append(material("Broken", (0.23, 0.15, 0.085)))


def thin_out(ob, tris):
    have = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    if have > tris:
        apply_modifier(ob, "DECIMATE", ratio=tris / have, use_collapse_triangulate=True)


def seal(ob):
    """The manifold solver silently does nothing on a mesh with a single bad edge: drop the faces around any and
    fill the holes until there is none."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    before = sum(not e.is_manifold for e in bm.edges)
    for _ in range(10):
        bad = [e for e in bm.edges if not e.is_manifold]
        if not bad:
            break
        verts = {v for e in bad for v in e.verts}
        bmesh.ops.delete(bm, geom=list({f for v in verts for f in v.link_faces}), context="FACES_ONLY")
        bmesh.ops.delete(bm, geom=[e for e in bm.edges if not e.link_faces], context="EDGES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_edges], context="VERTS")
        bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
        bmesh.ops.triangulate(bm, faces=bm.faces)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    left = sum(not e.is_manifold for e in bm.edges)
    assert not left, f"{ob.name}: {left} non-manifold edges left"
    if before:
        log(f"  sealed {before} bad edges")
    bm.to_mesh(ob.data)
    bm.free()


def cut(ob, cutter):
    """A difference that has to take something away."""
    def volume():
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        v = bm.calc_volume()
        bm.free()
        return v
    before = volume()
    boolean(ob, cutter, "DIFFERENCE")
    after = volume()
    assert after < before - 0.05, f"{ob.name}: the cut removed nothing ({before:.2f} -> {after:.2f} m3)"


def mark_thin(ob):
    """Straw tufts are the only thin things on a wall: flag what has another surface within 2 cm behind it."""
    me = ob.data
    tree = BVHTree.FromPolygons([v.co for v in me.vertices], [p.vertices[:] for p in me.polygons])
    normals = [v.normal for v in me.vertices]
    thin = np.zeros(len(me.vertices), np.float32)
    for i, v in enumerate(me.vertices):
        if v.co.z > 0.3 and tree.ray_cast(v.co - normals[i] * 0.002, -normals[i], 0.018)[0] is not None:
            thin[i] = 1.0
    me.attributes.new("thin", "FLOAT", "POINT").data.foreach_set("value", thin)
    log(f"  thin (straw) verts {100 * thin.mean():.1f} %")


def add_footing(wall):
    """A buried rubble-stone footing under the wall's own outline: stones bulging, mud in the joints."""
    low = [v.co for v in wall.data.vertices if v.co.z < 0.10]
    xs = sorted(c.x for c in low)
    x0, x1 = xs[len(xs) // 400], xs[-1 - len(xs) // 400]
    n = max(6, int((x1 - x0) / 0.14))
    step = (x1 - x0) / n
    near, far = [], []
    for i in range(n + 1):
        x = x0 + i * step
        ys = sorted(c.y for c in low if abs(c.x - x) <= step) or [-BODY / 2, BODY / 2]
        near.append(ys[len(ys) // 25])
        far.append(ys[-1 - len(ys) // 25])

    def smooth(a):
        return [sum(a[max(0, i - 2):i + 3]) / len(a[max(0, i - 2):i + 3]) for i in range(len(a))]

    near, far = smooth(near), smooth(far)
    outline = [(x0 + i * step, near[i] - 0.01) for i in range(n + 1)]
    outline += [(x0 + i * step, far[i] + 0.01) for i in reversed(range(n + 1))]
    bm = bmesh.new()
    face = bm.faces.new([bm.verts.new((x, y, -BURY)) for x, y in outline])
    ext = bmesh.ops.extrude_face_region(bm, geom=[face])
    bmesh.ops.translate(bm, verts=[v for v in ext["geom"] if isinstance(v, bmesh.types.BMVert)], vec=(0, 0, BURY + 0.02))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    foot = new_object("footing", bm)
    apply_modifier(foot, "REMESH", mode="VOXEL", voxel_size=0.03)

    bm = bmesh.new()
    bm.from_mesh(foot.data)
    bm.normal_update()
    moves, stone = [], []
    for v in bm.verts:
        p = v.co
        warp = Vector((noise.noise(p * 3.0), noise.noise(p * 3.0 + Vector((5, 1, 2))), noise.noise(p * 3.0 + Vector((2, 7, 3)))))
        q = Vector((p.x / 0.30, p.y / 0.30, p.z / 0.20)) + warp * 0.35
        d = noise.voronoi(q, distance_metric="DISTANCE", exponent=2.5)[0]
        edge = d[1] - d[0]
        bulge = min(1.0, edge / 0.14) * 0.055 - 0.022 + noise.noise(p * 19.0) * 0.008    # flat faces, sharp joints
        w = max(0.0, min(1.0, -p.z / 0.04))     # the top stays flat inside the wall
        moves.append(v.normal * bulge * w)
        stone.append(max(0.0, min(1.0, (edge - 0.07) / 0.08)))
    mid = (sum(near) + sum(far)) / (2 * len(near))
    for v, d in zip(bm.verts, moves):
        v.co += d
        v.co.y += math.copysign(0.09 * max(0.0, min(1.0, -v.co.z / 0.6)), v.co.y - mid)     # batter
    bm.to_mesh(foot.data)
    bm.free()
    attr = foot.data.attributes.new("stone", "FLOAT", "POINT")
    attr.data.foreach_set("value", np.array(stone, np.float32))
    foot.data.attributes.new("straw", "FLOAT", "POINT")
    apply_modifier(foot, "DECIMATE", ratio=min(1.0, 14000 / (len(foot.data.polygons) * 2)))
    foot.data.materials.append(bpy.data.materials["Outer"])
    foot.data.materials.append(bpy.data.materials["Broken"])
    boolean(wall, foot, "UNION")
    remove(foot)


def outline(ob, plane):
    """Front and back face and the crown of a half, measured on its cut: per 10 cm of height."""
    cut = [v.co for v in ob.data.vertices if abs(v.co.x - plane) < 1e-4]
    bins = np.arange(0.0, 3.3, 0.1)
    front, back = np.full(len(bins), np.nan), np.full(len(bins), np.nan)
    for i, z in enumerate(bins):
        ys = [c.y for c in cut if abs(c.z - z - 0.05) < 0.05]
        if ys:
            front[i], back[i] = min(ys), max(ys)
    ok = np.isfinite(front)
    centres = bins + 0.05
    return (np.interp(centres, centres[ok], front[ok]), np.interp(centres, centres[ok], back[ok]), centres,
            max(c.z for c in cut))


def meet(left, right, plane_l, plane_r, reach=0.2):
    """Draw both halves towards the mean of their two cuts, fading out over `reach` metres, so that the join has no
    step and no groove."""
    fl, bl, z, top_l = outline(left, plane_l)
    fr, br, _, top_r = outline(right, plane_r)
    front, back, top = (fl + fr) / 2, (bl + br) / 2, (top_l + top_r) / 2
    for ob, plane, own_f, own_b, own_top in ((left, plane_l, fl, bl, top_l), (right, plane_r, fr, br, top_r)):
        for v in ob.data.vertices:
            t = abs(v.co.x - plane) / reach
            if t >= 1.0:
                continue
            w = 1.0 - t * t * (3 - 2 * t)
            if v.co.y < 0:
                v.co.y += (np.interp(v.co.z, z, front - own_f)) * w
            else:
                v.co.y += (np.interp(v.co.z, z, back - own_b)) * w
            if v.co.z > 1.2:
                v.co.z *= 1.0 + (top / own_top - 1.0) * w * min(1.0, (v.co.z - 1.2) / 1.0)
        ob.data.update()


def splice(high, keep):
    """Take a slice out of the middle of the source so that `keep` metres are left, and close the gap (the two
    halves overlap by 2 cm; the voxel remesh of the working mesh unites them)."""
    lo, hi = extent(high)
    drop = (hi.x - lo.x) - keep
    x0, x1 = (lo.x + hi.x) / 2 - drop / 2, (lo.x + hi.x) / 2 + drop / 2
    halves = []
    for name, co, no in (("left", x0, -1.0), ("right", x1, 1.0)):
        half = duplicate(high, name)
        bm = bmesh.new()
        bm.from_mesh(half.data)
        bisect(bm, (co, 0, 0), (no, 0, 0))
        bm.to_mesh(half.data)
        bm.free()
        halves.append(half)
    halves[1].data.transform(Matrix.Translation((-drop - 0.02, 0, 0)))       # 2 cm into the left half
    meet(halves[0], halves[1], x0, x0 - 0.02)
    join(halves[0], halves[1:])
    halves[0].data.transform(Matrix.Translation((drop / 2, 0, 0)))      # centred again
    log(f"  slice of {drop:.2f} m taken out of the middle, {keep:.2f} m left")
    return halves[0]


# Tripo's "Gully" has a course line: a horizontal slit about 0.55 m below the crown and vertical joints above it, the
# same on every piece, so a run of them reads as a pattern. Crevices deeper than this (m) below the local surface are
# filled up to it, in the high mesh, so the game mesh and the normal bake lose them together.
CREVICE_CAP = {"Gully": 0.010}


def cap_crevices(ob, cap, z0=1.5, cell=0.04, reach=3, face=0.28):
    """Fill narrow crevices of the wall faces above z0: where the surface lies deeper than `cap` under the median of
    its surroundings (cells of 4 cm, 7 x 7 of them), it is brought up to nearly that depth."""
    me = ob.data
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    moved = 0
    for side in (-1.0, 1.0):
        pick = np.nonzero((co[:, 2] > z0 - 0.2) & (co[:, 1] * side > face))[0]
        if not len(pick):
            continue
        d = co[pick, 1] * side                                    # how far out the surface is
        x0 = co[pick, 0].min()
        ix = ((co[pick, 0] - x0) / cell).astype(int)
        iz = ((co[pick, 2] - (z0 - 0.2)) / cell).astype(int)
        grid = np.full((iz.max() + 1, ix.max() + 1), np.nan)
        order = np.lexsort((ix, iz))
        key = iz * (ix.max() + 1) + ix
        for k in np.unique(key):
            grid[k // (ix.max() + 1), k % (ix.max() + 1)] = np.percentile(d[key == k], 80)
        padded = np.pad(grid, reach, constant_values=np.nan)
        stack = [padded[a:a + grid.shape[0], b:b + grid.shape[1]] for a in range(2 * reach + 1) for b in range(2 * reach + 1)]
        ref = np.nanmedian(np.stack(stack), axis=0)
        depth = ref[iz, ix] - d
        fill = np.where(np.isnan(depth), 0.0, depth) > cap
        gain = (depth[fill] - cap) * 0.9
        co[pick[fill], 1] += side * gain
        moved += int(fill.sum())
        # the course line is a long ledge with overhanging flaps, not just a slit: the row of cells with the deepest
        # average relief and a hand's width round it lose most of their relief, so no dark line runs along the wall
        rows = np.nanmean(ref - grid, axis=1)
        zrow = z0 - 0.2 + (np.arange(len(rows)) + 0.5) * cell
        rows[(zrow < 1.3) | (zrow > 2.3)] = 0.0                    # the crown's own rounding is not the course line
        log("  deepest rows: " + ", ".join(f"{zrow[i]:.2f} m {rows[i] * 100:.1f} cm" for i in np.argsort(rows)[::-1][:4]))
        row = int(np.nanargmax(rows))
        zc = zrow[row]
        t = np.clip((np.abs(co[pick, 2] - zc) - 0.035) / 0.04, 0.0, 1.0)
        weight = 1.0 - t * t * (3 - 2 * t)                       # 1 within 3.5 cm of the line, 0 beyond 7.5 cm
        level = ref[iz, ix]
        flat = ~np.isnan(level)
        d_now = co[pick, 1] * side
        d_new = np.where(flat, level + (d_now - level) * (1.0 - 0.8 * weight), d_now)
        co[pick, 1] = side * d_new
        log(f"  side {side:+.0f}: course line at z = {zc:.2f} m (mean relief {rows[row] * 100:.1f} cm), "
            f"{int((weight > 0.5).sum())} points flattened")
    me.vertices.foreach_set("co", co.ravel())
    me.update()
    log(f"crevices capped at {cap * 100:.1f} cm: {moved} points moved")


def load(source, height, keep=None, variant=None):
    """(low, high): the closed working mesh, and Tripo's untouched surface in the same place for the bake."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=f"{SRC}/DirtWall_{source}_src.fbx")
    new = [o for o in bpy.data.objects if o not in before]
    high = next(o for o in new if o.type == "MESH")
    high.data.transform(Matrix.Rotation(math.pi / 2, 4, "Z") @ high.matrix_world)
    high.parent = None
    high.matrix_world.identity()
    for o in new:
        if o != high:
            bpy.data.objects.remove(o)

    lo, hi = extent(high)
    if hi.x - lo.x < hi.y - lo.y:
        high.data.transform(Matrix.Rotation(math.pi / 2, 4, "Z"))
        lo, hi = extent(high)
    h = hi.z - lo.z
    # the wall body's footprint, measured where there is neither mat nor top
    band = [v.co for v in high.data.vertices if lo.z + 0.35 * h < v.co.z < lo.z + 0.7 * h]
    ys = sorted(c.y for c in band)
    y0, y1 = ys[len(ys) // 50], ys[-len(ys) // 50]
    mat_z = sorted(v.co.z for v in high.data.vertices if v.co.y < y0 - 0.08 * (y1 - y0) or v.co.y > y1 + 0.08 * (y1 - y0))
    # just above the mat, so Tripo's footing stones survive; without a mat only the very bottom goes
    flat = mat_z and mat_z[len(mat_z) // 2] < lo.z + 0.12 * h
    cut = (mat_z[len(mat_z) // 2] if flat else lo.z) + 0.012 * h + (variant or {}).get("cut_up", 0.0) * h
    log(f"{source}: ground mat cut at {(cut - lo.z) / h:.3f} of the height")
    s = height / (hi.z - cut)
    log(f"{source}: body {(y1 - y0) * s:.2f} m thick at true proportions, set to {BODY} m")
    high.data.transform(Matrix.Diagonal((s, BODY / (y1 - y0), s, 1))
                        @ Matrix.Translation((-(lo.x + hi.x) / 2, -(y0 + y1) / 2, -cut)))

    if variant and variant.get("mirror"):
        high.data.transform(Matrix.Diagonal((-1, 1, 1, 1)))
        high.data.flip_normals()
    if variant and variant.get("turn"):
        high.data.transform(Matrix.Rotation(math.pi, 4, "Z"))
    if source in CREVICE_CAP:
        cap_crevices(high, CREVICE_CAP[source])
    if keep:
        pieces = splice(high, keep)
        high.data = pieces.data
        pieces.data = bpy.data.meshes.new("unused")
        remove(pieces)
    low = duplicate(high, "low")
    bm = bmesh.new()
    bm.from_mesh(low.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, 0), plane_no=(0, 0, 1), clear_inner=True)
    # the mat's leftovers beyond the stones
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if abs(v.co.y) > BODY / 2 + 0.2 and v.co.z < 0.12], context="VERTS")
    bmesh.ops.delete(bm, geom=[v for part in islands(bm)[1:] if max(x.co.z for x in part) < 0.05 or len(part) < 40
                               for v in part], context="VERTS")
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(low.data)
    bm.free()
    close(low)
    add_footing(low)
    return low, high


def make_plaster(name, height):
    """(low, high) of a new plaster wall: a rounded box with the slow waviness of hand-trowelled render, a slightly
    domed crown, and the same rubble footing as the earth walls."""
    length = PLASTER[name]
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * length, v.co.y * PLASTER_BODY, (v.co.z + 0.5) * (height + 0.04) - 0.04))
    edges = [e for e in bm.edges if not all(v.co.z < 0 for v in e.verts)]
    bmesh.ops.bevel(bm, geom=edges, offset=0.045, segments=3, affect="EDGES")
    high = new_object(f"HIGH_{name}", bm)
    apply_modifier(high, "REMESH", mode="VOXEL", voxel_size=0.012)
    bm = bmesh.new()
    bm.from_mesh(high.data)
    bm.normal_update()
    off = Vector((len(name) * 3.7, 1.3, 8.1))
    for v in bm.verts:
        p = v.co
        n = v.normal
        wave = 0.011 * noise.noise(p * 0.55 + off) + 0.006 * noise.noise(p * 1.7 + off) + 0.0022 * noise.noise(p * 6.5 + off)
        sweep = 0.0009 * noise.noise(p * 9.0 + off)                                         # the hand's unevenness
        v.co += n * (wave + sweep) * min(1.0, max(0.0, p.z / 0.3 + 0.2))
        if p.z > height - 0.14:                                                              # a slightly domed crown
            v.co.z += 0.03 * max(0.0, 1.0 - (2 * p.y / PLASTER_BODY) ** 2) * min(1.0, (p.z - (height - 0.14)) / 0.14)
    bm.to_mesh(high.data)
    bm.free()
    high.data.materials.clear()
    low = duplicate(high, "low")
    bm = bmesh.new()
    bm.from_mesh(low.data)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, 0), plane_no=(0, 0, 1),
                           clear_inner=True)
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(low.data)
    bm.free()
    apply_modifier(low, "REMESH", mode="VOXEL", voxel_size=0.02)
    keep_islands(low, 300)
    for attr in ("stone", "straw"):
        low.data.attributes.new(attr, "FLOAT", "POINT")
    low.data.materials.clear()
    low.data.materials.append(material("Outer", (0.40, 0.29, 0.18)))
    low.data.materials.append(material("Broken", (0.23, 0.15, 0.085)))
    add_footing(low)
    return low, high


def crown_height(ob):
    """Median over the length of the highest point in each slice."""
    lo, hi = extent(ob)
    tops = [0.0] * 24
    for v in ob.data.vertices:
        i = int((v.co.x - lo.x) / (hi.x - lo.x + 1e-6) * 24)
        tops[i] = max(tops[i], v.co.z)
    return sorted(tops[2:-2])[10]


def level(obs, height):
    """Stretch the part above ground so the crown of the first sits exactly at the common height."""
    k = height / crown_height(obs[0])
    for ob in obs:
        for v in ob.data.vertices:
            if v.co.z > 0:
                v.co.z *= k


# ---------------------------------------------------------------- damage

def jagged(ob, voxel, amp, freq):
    """Remesh a cutter and tear its surface into lumps."""
    apply_modifier(ob, "REMESH", mode="VOXEL", voxel_size=voxel)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.normal_update()
    moves = []
    for v in bm.verts:
        p = v.co * freq
        cell = noise.voronoi(p * 1.7, distance_metric="DISTANCE", exponent=2.5)[0]
        d = (noise.noise(p) * 1.0 + noise.noise(p * 2.6) * 0.35 + (0.5 - cell[0]) * 0.9) * amp
        moves.append((v, v.normal * d))
    for v, d in moves:
        v.co += d
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.materials.clear()
    ob.data.materials.append(material("Broken", (0.23, 0.15, 0.085)))


def prism(profile, y0, y1, name):
    bm = bmesh.new()
    a = [bm.verts.new((x, y0, z)) for x, z in profile]
    b = [bm.verts.new((x, y1, z)) for x, z in profile]
    n = len(profile)
    bm.faces.new(a)
    bm.faces.new(b[::-1])
    for i in range(n):
        bm.faces.new((a[i], b[i], b[(i + 1) % n], a[(i + 1) % n]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return new_object(name, bm)


def breach_cutter(name, height, rnd):
    """A V-shaped hole, wide enough at the bottom for a soldier with kit."""
    if name == "XXS":                      # too short for a doorway: the top breaks off in a ragged line
        line = [(-0.5 + i * 0.2, 0.55 + 1.1 * abs(i - 2.5) ** 2 / 6.25 + rnd.uniform(-0.12, 0.12)) for i in range(6)]
        return prism(line + [(0.6, height + 0.8), (-0.6, height + 0.8)], -1.3, 1.3, "cutter"), 0.0
    if name in ("XS", "XSB", "XSC"):
        cx, bottom, top = 0.40, 0.95, 1.05
    else:
        cx, bottom, top = rnd.uniform(-0.25, 0.25), 1.25, 2.15
    steps = 6
    left, right = [], []
    for i in range(steps + 1):
        t = i / steps
        z = SILL + t * (height + 0.5 - SILL)
        w = bottom + (top - bottom) * t ** 1.6
        left.append((cx - w / 2 + rnd.uniform(-0.12, 0.10), z))
        right.append((cx + w / 2 + rnd.uniform(-0.10, 0.12), z))
    return prism(left + right[::-1], -1.3, 1.3, "cutter"), cx


def rubble_cutter(lo, hi, height, rnd):
    """Everything above a torn line: stumps at the ends, almost nothing in the middle."""
    n = 9
    length = hi.x - lo.x
    line = []
    for i in range(n):
        t = i / (n - 1)
        edge = abs(t - 0.5) * 2
        z = 0.16 + (0.46 * height - 0.16) * edge ** 3 + rnd.uniform(-0.08, 0.16)
        line.append((lo.x - 0.3 + t * (length + 0.6), max(0.14, z)))
    profile = line + [(hi.x + 0.3, height + 0.8), (lo.x - 0.3, height + 0.8)]
    return prism(profile, -1.3, 1.3, "cutter")


def heap(cx, rx, ry, h, rnd, name):
    """A low mound of broken earth under the clods."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1.0)
    off = Vector((rnd.random() * 9, rnd.random() * 9, rnd.random() * 9))
    for v in bm.verts:
        d = 1 + 0.25 * noise.noise(v.co * 1.8 + off)
        v.co = Vector((v.co.x * rx * d + cx, v.co.y * ry * d, v.co.z * h * d - 0.03))
    ob = new_object(name, bm)
    jagged(ob, 0.028, 0.045, 5.5)
    ob.data.materials.append(bpy.data.materials["Broken"])   # two slots, like the wall it is joined to
    for p in ob.data.polygons:
        p.material_index = 1
    return ob


def join(target, others):
    activate(target)
    for o in others:
        o.select_set(True)
    bpy.ops.object.join()


def grounded_only(ob):
    """Drop whatever a cut left hanging: every remaining piece of wall has to reach the ground."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    drop = [v for part in islands(bm) if min(v.co.z for v in part) > 0.02 for v in part]
    bmesh.ops.delete(bm, geom=drop, context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()


def is_inside(point, tree):
    """Ray parity against a closed mesh."""
    direction = Vector((0.5774, 0.5771, 0.5775))
    hits, origin = 0, point.copy()
    while True:
        hit = tree.ray_cast(origin, direction)[0]
        if hit is None:
            return hits % 2 == 1
        hits += 1
        origin = hit + direction * 1e-4


def settle(ob):
    """Nothing may hang in the air: a loose piece is dropped until it bites into something that reaches the
    ground; one buried entirely inside another solid is removed."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    parts = islands(bm)

    def solid(part, drop=0.0):
        index = {v: i for i, v in enumerate(part)}
        faces = {f for v in part for f in v.link_faces}
        co = [v.co - Vector((0, 0, drop)) for v in part]
        lo = [min(c[k] for c in co) for k in range(3)]
        hi = [max(c[k] for c in co) for k in range(3)]
        return BVHTree.FromPolygons(co, [[index[v] for v in f.verts] for f in faces]), lo, hi

    def near(a, b):
        return all(a[1][k] <= b[2][k] and b[1][k] <= a[2][k] for k in range(3))

    def touches(a, held):
        return any(near(a, b) and a[0].overlap(b[0]) for b in held)

    info = [solid(p) for p in parts]
    held = [s for s in info if s[1][2] < 0.005]
    loose = [i for i, s in enumerate(info) if s[1][2] >= 0.005]
    grew = True
    while grew:
        grew = False
        for i in loose[:]:
            if touches(info[i], held):
                held.append(info[i])
                loose.remove(i)
                grew = True
    doomed, dropped = [], 0
    for i in sorted(loose, key=lambda i: info[i][1][2]):
        part, state = parts[i], info[i]
        sample = [v.co for v in part[::max(1, len(part) // 24)]]
        if any(near(state, b) and all(is_inside(p, b[0]) for p in sample) for b in held):
            doomed.extend(part)
            continue
        drop = 0.0
        while not touches(state, held) and state[1][2] > -0.02:
            drop += 0.01
            state = solid(part, drop)
        if touches(solid(part, drop + 0.015), held):    # bedded in, unless that sinks it right inside
            drop += 0.015
        for v in part:
            v.co.z -= drop
        held.append(solid(part))
        dropped += 1
    log(f"  {ob.name}: {dropped} loose pieces dropped into contact, {len(doomed)} buried verts removed")
    bmesh.ops.delete(bm, geom=doomed, context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()


class Pile:
    """A height map of what debris can rest on; every clod is dropped until it touches, then bedded in."""
    CELL = 0.04
    CAP = 0.45      # debris leans against standing wall, it never perches on top of it

    def __init__(self, solids, x0, x1, y1=3.5):
        self.x0, self.y0 = x0 - 2.0, -y1
        nx, ny = int((x1 - x0 + 4.0) / self.CELL) + 1, int(2 * y1 / self.CELL) + 1
        self.h = np.zeros((nx, ny), np.float32)
        for ob in solids:
            tree = BVHTree.FromPolygons([v.co for v in ob.data.vertices], [p.vertices[:] for p in ob.data.polygons])
            for i in range(nx):
                for j in range(ny):
                    hit = tree.ray_cast((self.x0 + i * self.CELL, self.y0 + j * self.CELL, 8.0), (0, 0, -1))[0]
                    if hit:
                        self.h[i, j] = max(self.h[i, j], min(hit.z, self.CAP))

    def drop(self, ob, x, y, rnd, tilt=0.4, sink=0.28):
        ob.data.transform(Matrix.Rotation(rnd.uniform(0, 6.283), 4, "Z")
                          @ Matrix.Rotation(rnd.uniform(-tilt, tilt), 4, "X")
                          @ Matrix.Rotation(rnd.uniform(-tilt, tilt), 4, "Y"))
        co = np.array([v.co for v in ob.data.vertices], np.float64)
        co -= (co.max(axis=0) + co.min(axis=0)) / 2
        co[:, :2] += (x, y)
        z = co[:, 2] - co[:, 2].min()
        i = np.clip(((co[:, 0] - self.x0) / self.CELL).round().astype(int), 0, self.h.shape[0] - 1)
        j = np.clip(((co[:, 1] - self.y0) / self.CELL).round().astype(int), 0, self.h.shape[1] - 1)
        low = z < np.median(z)
        z -= np.percentile(z[low] - self.h[i[low], j[low]], 10) + sink * np.ptp(co[:, 2])
        co[:, 2] = z
        ob.data.vertices.foreach_set("co", co.astype(np.float32).ravel())
        ob.data.update()
        np.maximum.at(self.h, (i, j), np.minimum(z, self.CAP).astype(np.float32))
        return ob


def soften(ob, rounds=14):
    """Blown earth has no crisp arrises: round everything on and around the broken faces, then grain it."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    zone = {v for f in bm.faces if f.material_index == 1 for v in f.verts}
    for _ in range(3):
        zone |= {e.other_vert(v) for v in zone for e in v.link_edges}
    zone = [v for v in zone if v.co.z > -0.05]
    for _ in range(rounds):
        bmesh.ops.smooth_vert(bm, verts=zone, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.normal_update()
    def lumps(p):
        """Rounded knobs about a hand across, then grain: torn earth, not a wet slide."""
        cell = noise.voronoi(p * 7.5 + Vector((noise.noise(p * 3.0), 0, noise.noise(p * 3.0 + Vector((4, 1, 7))))),
                             distance_metric="DISTANCE", exponent=2.5)[0]
        return ((0.42 - cell[0]) * 0.05 + noise.noise(p * 5.0) * 0.022 + noise.noise(p * 17.0) * 0.010
                + noise.noise(p * 41.0) * 0.004)

    moves = [(v, v.normal * lumps(v.co)) for v in zone]
    for v, d in moves:
        v.co += d
    bm.to_mesh(ob.data)
    bm.free()


def clod(size, rnd, slab=False, pebble=False):
    """One rounded, rough piece of earth about `size` across. A slab keeps a flatter side of wall face."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4 if size > 0.28 else 3 if size > 0.12 else 2, radius=0.5)
    off = Vector((rnd.random() * 20, rnd.random() * 20, rnd.random() * 20))
    squash = Vector((1.0, rnd.uniform(0.7, 1.0), rnd.uniform(0.5, 0.8)))
    for v in bm.verts:
        n = v.co.normalized()
        cell = noise.voronoi(n * 2.1 + off, distance_metric="DISTANCE", exponent=2.5)[0][0]
        r = 1 + 0.38 * noise.noise(n * 1.3 + off) + 0.16 * noise.noise(n * 3.4 + off) + 0.20 * (0.45 - cell)
        r += 0.07 * noise.noise(n * 9.0 + off) + (0.04 * noise.noise(n * 21.0 + off) if size > 0.12 else 0)
        v.co = Vector((n.x * squash.x, n.y * squash.y, n.z * squash.z)) * 0.5 * r * size
    face = []
    if slab:
        cut = 0.11 * size
        for v in bm.verts:
            if v.co.z > cut:
                v.co.z = cut + (v.co.z - cut) * 0.15
                face.append(v)
    face = set(face)
    ob = new_object("clod", bm)
    ob.data.materials.append(bpy.data.materials["Outer"])
    ob.data.materials.append(bpy.data.materials["Broken"])
    flat = {v.index for v in ob.data.vertices if slab and v.co.z > 0.105 * size}
    for p in ob.data.polygons:
        p.material_index = 0 if flat and all(i in flat for i in p.vertices) else 1
    if pebble:
        attr = ob.data.attributes.new("stone", "FLOAT", "POINT")
        attr.data.foreach_set("value", np.ones(len(ob.data.vertices), np.float32))
    return ob


def side_of(i):
    return 1 if i % 2 else -1


def breached(wall, name, height, rnd):
    out = duplicate(wall, f"DirtWall_{name}_Breached")
    cutter, cx = breach_cutter(name, height, rnd)
    jagged(cutter, 0.045, 0.085, 3.2)
    cut(out, cutter)
    keep_islands(out, 2500)
    remove(cutter)
    grounded_only(out)
    soften(out, 22)

    mound = heap(cx, 0.75, 0.95, 0.13, rnd, "heap")
    lo, hi = extent(wall)
    pile = Pile((out, mound), lo.x, hi.x)
    used = [mound]
    # big lumps and slabs beside the path, then finer stuff; kept close so slopes do not show gaps under them
    for i in range(9):
        x = cx + rnd.choice((-1, 1)) * rnd.uniform(0.55, 1.1)
        used.append(pile.drop(clod(rnd.uniform(0.28, 0.48), rnd, slab=i % 3 == 0), x,
                              side_of(i) * rnd.uniform(0.55, 1.3), rnd))
    for i in range(34):
        x, y = cx + rnd.gauss(0, 0.55), side_of(i) * min(1.5, abs(rnd.gauss(0, 0.75)))
        used.append(pile.drop(clod(rnd.uniform(0.11, 0.22), rnd), x, y, rnd))
    for i in range(70):
        x, y = cx + rnd.gauss(0, 0.65), side_of(i) * min(1.7, abs(rnd.gauss(0, 0.9)))
        used.append(pile.drop(clod(rnd.uniform(0.045, 0.09), rnd, pebble=i % 7 == 0), x, y, rnd, 1.2, 0.35))
    join(out, used)
    settle(out)
    return out


def rubble(wall, name, height, rnd):
    out = duplicate(wall, f"DirtWall_{name}_Rubble")
    lo, hi = extent(wall)
    cutter = rubble_cutter(lo, hi, height, rnd)
    jagged(cutter, 0.06, 0.11, 2.6)
    cut(out, cutter)
    keep_islands(out, 1300)
    remove(cutter)
    grounded_only(out)
    soften(out, 22)

    length = hi.x - lo.x
    mound = heap(0, length * 0.46, 0.95, 0.36, rnd, "heap")
    pile = Pile((out, mound), lo.x, hi.x)
    used = [mound]
    for i in range(max(5, int(length * 3.2))):
        x, y = rnd.uniform(lo.x, hi.x) * 0.9, side_of(i) * min(1.1, abs(rnd.gauss(0, 0.5)))
        used.append(pile.drop(clod(rnd.uniform(0.28, 0.52), rnd, slab=i % 3 == 0), x, y, rnd))
    for i in range(int(length * 13)):
        x, y = rnd.uniform(lo.x, hi.x) * 0.95, side_of(i) * min(1.4, abs(rnd.gauss(0, 0.65)))
        used.append(pile.drop(clod(rnd.uniform(0.11, 0.24), rnd), x, y, rnd))
    for i in range(int(length * 24)):
        x, y = rnd.uniform(lo.x, hi.x), side_of(i) * min(1.7, abs(rnd.gauss(0, 0.85)))
        used.append(pile.drop(clod(rnd.uniform(0.045, 0.09), rnd, pebble=i % 7 == 0), x, y, rnd, 1.2, 0.35))
    join(out, used)
    settle(out)
    return out


# ---------------------------------------------------------------- gate

def timber(name, x0, x1, y0, y1, z0, z1, rnd):
    """A roughly squared beam: eased edges, slightly uneven."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, verts=bm.verts, vec=(x1 - x0, y1 - y0, z1 - z0))
    bmesh.ops.translate(bm, verts=bm.verts, vec=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.014, segments=2, affect="EDGES", profile=0.6)
    long = max(range(3), key=lambda i: (x1 - x0, y1 - y0, z1 - z0)[i])
    for i in range(1, 12):
        lo, hi = (x0, y0, z0)[long], (x1, y1, z1)[long]
        co, no = [0, 0, 0], [0, 0, 0]
        co[long], no[long] = lo + (hi - lo) * i / 12, 1
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=no)
    off = Vector((rnd.random() * 9, rnd.random() * 9, rnd.random() * 9))
    bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * (noise.noise(v.co * 3.5 + off) * 0.008)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    ob = new_object(name, bm)
    ob.data.materials.append(material("Timber", (0.10, 0.065, 0.04)))
    return ob


JAMB_RADIUS = 0.45     # m: how far from the doorway the piers are rounded
JAMB_FLOOR = 0.60      # share of the pier thickness left at the jamb (the timber post, 0.22 m, has to stay inside)
JAMB_DIP = 0.07        # m the pier top sinks towards the jamb


def round_jambs(ob, half):
    """The doorway is cut with a prism, which leaves two flat, sharp piers. Round them like the wall ends: in plan a
    quarter circle from the full thickness down to JAMB_FLOOR at the jamb, and the top sinks a little."""
    me = ob.data
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    d = (np.abs(co[:, 0]) - half) / JAMB_RADIUS                 # 0 at the jamb, 1 from JAMB_RADIUS away
    t = np.clip(d, 0.0, 1.0)
    p = np.sqrt(1.0 - (1.0 - t) ** 2)
    outside = np.abs(co[:, 0]) > half - 0.15                    # the piers, not anything on the far side of the doorway
    co[outside, 1] *= (JAMB_FLOOR + (1.0 - JAMB_FLOOR) * p)[outside]
    up = np.clip((co[:, 2] - 1.5) / 1.0, 0.0, 1.0)
    co[outside, 2] -= (JAMB_DIP * (1.0 - p) * up * up * (3 - 2 * up))[outside]
    me.vertices.foreach_set("co", co.ravel())
    me.update()


def gate(wall, rnd, name="DirtWall_Gate", clear=GATE_CLEAR, post=GATE_POST, lintel=True):
    """The wall with a doorway cut through it, timber posts and a lintel (placeholders: gate_frame.py replaces them).
    Without a lintel (the vehicle gate) only the doorway is cut, the posts come with the frame model. Doors are
    prefab children."""
    out = duplicate(wall, name)
    half = clear / 2 + post
    cutter = prism([(-half, 0.025), (half, 0.025), (half, 3.6), (-half, 3.6)], -1.3, 1.3, "cutter")
    jagged(cutter, 0.04, 0.018, 3.0)
    cutter.data.materials[0] = wall.data.materials[0]   # plastered reveals, not broken earth
    cut(out, cutter)
    keep_islands(out, 1500)
    remove(cutter)
    round_jambs(out, half)
    if not lintel:
        return out
    inner = clear / 2
    low, high = GATE_LINTEL
    parts = [timber("post_l", -half - 0.02, -inner, -0.12, 0.12, -0.2, low, rnd),
             timber("post_r", inner, half + 0.02, -0.12, 0.12, -0.2, low, rnd),
             timber("lintel", -half - 0.24, half + 0.24, -0.16, 0.16, low, high, rnd)]
    join(out, parts)
    return out


# ---------------------------------------------------------------- run

def prepare(name, source, height):
    if name in PLASTER:
        base, high = make_plaster(name, height)
    else:
        base, high = load(source, height, SLICES.get(name), VARIANTS.get(name))
    if name in LENGTHS:
        lo, hi = extent(base)
        k = max(0.75, min(1.3, LENGTHS[name] / (hi.x - lo.x)))
        log(f"{name}: {hi.x - lo.x:.2f} m long from the source, stretched by {k:.2f}")
        for ob in (base, high):
            ob.data.transform(Matrix.Diagonal((k, 1, 1, 1)))
    level((base, high), height)
    thin_out(base, PRE_TRIS)
    seal(base)
    keep_islands(base, 2000)           # loose crumbs would hang in the air beside the wall
    mark_thin(base)
    high.name = high.data.name = f"HIGH_{name}"
    high.hide_render = True
    return base, high


bpy.ops.wm.read_factory_settings(use_empty=True)
made = {}
for row, (name, (source, height)) in enumerate(WALLS.items()):
    if ONLY and name not in ONLY:
        continue
    rnd = random.Random(sum(map(ord, name)) * 7919)
    base, _ = prepare(name, source, height)
    base.name = base.data.name = f"DirtWall_{name}"
    lo, hi = extent(base)
    log(f"{name}: length {hi.x - lo.x:.2f} m, crown {crown_height(base):.2f} m, highest {hi.z:.2f} m, thickness {hi.y - lo.y:.2f} m")
    b = breached(base, name, height, rnd)
    r = rubble(base, name, height, rnd)
    made[name] = (base, b, r)
    for col, ob in enumerate((base, b, r)):
        ob.location = (col * 6.0, -row * 6.0, 0)
        log(f"{ob.name}: {len(ob.data.polygons)} tris")

if not ONLY or "Gate" in ONLY:
    rnd = random.Random(4211)
    base, _ = prepare("Gate", "Short", HEIGHT)
    g = gate(base, rnd)
    remove(base)
    g.location = (0, -len(WALLS) * 6.0, 0)
    log(f"{g.name}: {len(g.data.polygons)} tris, clear opening {GATE_CLEAR} m")

if not ONLY or "GateWide" in ONLY:
    rnd = random.Random(8803)
    base, _ = prepare("GateWide", "Long", HEIGHT)
    xs = sorted(v.co.x for v in base.data.vertices if 0.3 < v.co.z < 2.0)
    centre = (xs[int(len(xs) * 0.005)] + xs[int(len(xs) * 0.995)]) / 2      # the wall body (as export_dirt_walls measures it)
    base.data.transform(Matrix.Translation((-centre, 0, 0)))                # the doorway is cut at x = 0: equal piers
    g = gate(base, rnd, "DirtWall_GateWide", GATE_WIDE_CLEAR, GATE_WIDE_POST, lintel=False)
    remove(base)
    g.location = (0, -(len(WALLS) + 1) * 6.0, 0)
    log(f"{g.name}: {len(g.data.polygons)} tris, clear opening {GATE_WIDE_CLEAR} m")

bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=f"{OUT}/DirtWall_shapes.blend")
log("saved")
