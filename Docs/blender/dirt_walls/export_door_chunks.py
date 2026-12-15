"""Dirt walls: a destroyed door leaf as 4-5 debris pieces that together are the whole leaf.

  blender -b --factory-startup --python-exit-code 1 -P export_door_chunks.py -- <work_dir>

Builds each leaf of export_gates.py again (gate_door.leaf), splits it by a few random cutting lines in the leaf plane
into convex pieces, and writes one FBX per piece (LOD chain and one convex collider) next to the walls' FBX:
DirtWall_01_Door_<Wood|WideL|WideR>_Chunk<i>.fbx. All pieces keep the leaf's own coordinate frame, so spawning them
all at the door's transform puts the leaf back together; the engine then throws them apart.

 - the timber is cut per plank and per piece with its own cutting plane (the same plane for the two neighbours, but a
   different one for every plank: shifted a little and turned a little), so the break runs ragged across the leaf; the
   cut edge is roughened and closed with end grain (across the grain) or side grain (along the grain)
 - the iron (hinge eyes, straps, nails, ring, plate) is not cut: every iron part goes with the piece it lies in
 - the collider of a piece is the convex prism of its outline, inset at the leaf's side edges, so no piece starts
   inside the frame posts

Adds "chunks" to <work_dir>/engine/export.json. Nothing is written into the addon here; write_wb.py does that.
"""
import hashlib
import json
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate_door

WORK = sys.argv[sys.argv.index("--") + 1]
OUT = f"{WORK}/engine"
PREFIX = "DirtWall_01"
LOD_RATIO = (1.0, 0.5, 0.22, 0.09, 0.035)
SECTION_LIMIT = 65000
Z0, Z1 = gate_door.Z0, gate_door.Z1
CHUNKS = {"Door_Wood": ("Wood", 4, 7101), "Door_WideL": ("WideL", 5, 7213), "Door_WideR": ("WideR", 5, 7329)}
WOOD_TILE = 1.4
EDGE_INSET = 0.03          # the colliders keep this far from the leaf's hinge and free edges
COLLIDER_SHRINK = 0.012    # and from each other
JITTER_SHIFT, JITTER_TURN, ROUGH = 0.03, 0.08, 0.012


def log(m):
    print(f"[CHUNKS] {m}", flush=True)


def mat(name):
    return bpy.data.materials.get(name) or bpy.data.materials.new(name)


# ---------------------------------------------------------------- the pieces: convex outlines in the leaf plane (x, z)
def area(poly):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1]))) / 2


def centroid(poly):
    return (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))


def clip(poly, p, n):
    """The part of the convex polygon where dot(q - p, n) <= 0."""
    out = []
    for a, b in zip(poly, poly[1:] + poly[:1]):
        da = (a[0] - p[0]) * n[0] + (a[1] - p[1]) * n[1]
        db = (b[0] - p[0]) * n[0] + (b[1] - p[1]) * n[1]
        if da <= 0:
            out.append(a)
        if (da < 0 < db) or (db < 0 < da):
            t = da / (da - db)
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


def make_cells(width, rnd, count):
    """Cells = (outline, planes): the planes (id, point, normal) cut the leaf box into `count` convex pieces."""
    cells = [([(0.0, Z0), (width, Z0), (width, Z1), (0.0, Z1)], [])]
    pid = 0
    while len(cells) < count:
        cells.sort(key=lambda c: -area(c[0]))
        poly, planes = cells[0]
        total = area(poly)
        for _ in range(200):
            cx, cz = centroid(poly)
            ang = rnd.choice((0.0, math.pi / 2)) + rnd.uniform(-0.55, 0.55)
            n = (math.cos(ang), math.sin(ang))
            p = (cx + rnd.uniform(-0.15, 0.15) * width, cz + rnd.uniform(-0.15, 0.15) * (Z1 - Z0))
            a, b = clip(poly, p, n), clip(poly, p, (-n[0], -n[1]))
            if len(a) >= 3 and len(b) >= 3 and min(area(a), area(b)) > 0.22 * total:
                cells[0] = (a, planes + [(pid, p, n)])
                cells.append((b, planes + [(pid, p, (-n[0], -n[1]))]))
                pid += 1
                break
        else:
            raise RuntimeError("no cut found")
    return cells


def inside(poly, pt):
    sign = None
    for a, b in zip(poly, poly[1:] + poly[:1]):
        cross = (b[0] - a[0]) * (pt[1] - a[1]) - (b[1] - a[1]) * (pt[0] - a[0])
        if abs(cross) < 1e-9:
            continue
        if sign is None:
            sign = cross > 0
        elif sign != (cross > 0):
            return False
    return True


# ---------------------------------------------------------------- the mesh: loose parts, cut and capped
def hash01(*parts):
    h = hashlib.md5("|".join(str(p) for p in parts).encode()).digest()
    return int.from_bytes(h[:4], "little") / 2 ** 32


def islands(me):
    """Split a mesh into its loose parts: a bmesh each (UV, slots and smoothing kept)."""
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    parent = list(range(len(bm.verts)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for e in bm.edges:
        parent[find(e.verts[0].index)] = find(e.verts[1].index)
    groups = {}
    for f in bm.faces:
        groups.setdefault(find(f.verts[0].index), []).append(f)
    uv = bm.loops.layers.uv.get("UVMap")
    out = []
    for faces in groups.values():
        part = bmesh.new()
        uv_part = part.loops.layers.uv.new("UVMap")
        vmap = {}
        for f in faces:
            vs = []
            for v in f.verts:
                if v.index not in vmap:
                    vmap[v.index] = part.verts.new(v.co)
                vs.append(vmap[v.index])
            nf = part.faces.new(vs)
            nf.material_index = f.material_index
            nf.smooth = f.smooth
            for la, lb in zip(f.loops, nf.loops):
                lb[uv_part].uv = la[uv].uv
        part.verts.ensure_lookup_table()
        out.append(part)
    bm.free()
    return out


def cut_part(part, planes, tag, rnd_end):
    """A copy of the part cut by the planes of a cell; None if nothing is left."""
    bm = part.copy()
    for pid, p, n in planes:
        # one plane for both neighbours: the first cell's normal n0 is the plane's, the other cell's is -n0
        n0 = PLANE_FIRST[pid]
        sign = 1.0 if (abs(n[0] - n0[0]) < 1e-9 and abs(n[1] - n0[1]) < 1e-9) else -1.0
        shift = (hash01("shift", pid, tag) - 0.5) * 2 * JITTER_SHIFT
        turn = (hash01("turn", pid, tag) - 0.5) * 2 * JITTER_TURN
        c, s_ = math.cos(turn), math.sin(turn)
        rot = (n0[0] * c - n0[1] * s_, n0[0] * s_ + n0[1] * c)
        co = Vector((p[0] + n0[0] * shift, 0.0, p[1] + n0[1] * shift))
        no = Vector((rot[0] * sign, 0.0, rot[1] * sign))
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        res = bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-5, plane_co=co, plane_no=no, clear_outer=True)
        if not bm.faces:
            bm.free()
            return None
        cut_edges = [g for g in res["geom_cut"] if isinstance(g, bmesh.types.BMEdge) and g.is_boundary]
        if not cut_edges:
            continue
        # roughen the cut: the same displacement on both sides (it depends on the position and the plane only)
        axis = Vector((PLANE_FIRST[pid][0], 0.0, PLANE_FIRST[pid][1]))
        moved = set()
        for e in cut_edges:
            for v in e.verts:
                if v in moved:
                    continue
                moved.add(v)
                key = (round(v.co.x, 3), round(v.co.y, 3), round(v.co.z, 3))
                v.co += axis * ((hash01("rough", pid, tag, key) - 0.5) * 2 * ROUGH)
        try:
            made = bmesh.ops.edgenet_fill(bm, edges=cut_edges, mat_nr=0, use_smooth=False)["faces"]
        except RuntimeError:
            made = []
        if not made:
            made = bmesh.ops.holes_fill(bm, edges=cut_edges, sides=len(cut_edges))["faces"]
        along = abs(PLANE_FIRST[pid][1]) < 0.55           # a cut that runs along the grain shows side grain
        uv = bm.loops.layers.uv.get("UVMap")
        tx, tz = -rot[1], rot[0]
        ss = [v.co.x * tx + v.co.z * tz for f in made for v in f.verts]
        ys = [v.co.y for f in made for v in f.verts]
        s0, s1, y0, y1 = min(ss), max(ss), min(ys), max(ys)
        cell = rnd_end.random() < 0.5
        u1, v1 = rnd_end.random(), rnd_end.random()
        for f in made:
            f.material_index = 0 if along else 2
            f.smooth = False
            for loop in f.loops:
                st = loop.vert.co.x * tx + loop.vert.co.z * tz
                if along:
                    loop[uv].uv = (u1 + loop.vert.co.y / WOOD_TILE, v1 + st / WOOD_TILE)
                else:
                    u = (st - s0) / max(s1 - s0, 1e-4)
                    v = (loop.vert.co.y - y0) / max(y1 - y0, 1e-4)
                    loop[uv].uv = (min(0.995, max(0.005, u)), min(0.995, max(0.005, v)) * 0.5 + (0.5 if cell else 0.0))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    if not bm.faces:
        bm.free()
        return None
    return bm


def to_object(bm, name, materials):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in materials:
        me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def collider(name, poly, y0, y1):
    bm = bmesh.new()
    cx, cz = centroid(poly)
    shrunk = []
    for x, z in poly:
        d = math.hypot(x - cx, z - cz)
        k = max(0.0, 1 - COLLIDER_SHRINK / d) if d > 1e-6 else 1
        shrunk.append((cx + (x - cx) * k, cz + (z - cz) * k))
    lo = [bm.verts.new((x, y0, z)) for x, z in shrunk]
    hi = [bm.verts.new((x, y1, z)) for x, z in shrunk]
    bm.faces.new(lo[::-1])
    bm.faces.new(hi)
    n = len(shrunk)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat("Timber_col"))
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o["usage"] = "BuildingFireView"
    return o


def activate(o):
    bpy.context.view_layer.update()
    for x in bpy.context.view_layer.objects:
        if x:
            x.select_set(False)
    o.select_set(True)
    bpy.context.view_layer.objects.active = o


def copy(src, name):
    o = src.copy()
    o.data = src.data.copy()
    o.name = o.data.name = name
    bpy.context.scene.collection.objects.link(o)
    return o


def export_fbx(name, src, slot_count, cols):
    lods = []
    for i, ratio in enumerate(LOD_RATIO):
        o = copy(src, f"{name}_LOD{i}")
        if ratio < 1:
            m = o.modifiers.new("m", "DECIMATE")
            m.ratio = ratio
            m.use_collapse_triangulate = True
            activate(o)
            bpy.ops.object.modifier_apply(modifier=m.name)
        lods.append(o)
    for o in lods:
        per = [0] * slot_count
        for p in o.data.polygons:
            per[p.material_index] += 1
        assert max(per) <= SECTION_LIMIT, (o.name, per)
    for x in bpy.context.view_layer.objects:
        if x:
            x.select_set(False)
    for o in lods + cols:
        o.select_set(True)
    bpy.context.view_layer.objects.active = lods[0]
    bpy.ops.export_scene.fbx(filepath=f"{OUT}/{name}.fbx", use_selection=True, object_types={"MESH"},
                             use_mesh_modifiers=True, mesh_smooth_type="EDGE", add_leaf_bones=False,
                             bake_anim=False, path_mode="AUTO", use_custom_props=True)
    tris = [len(o.data.polygons) for o in lods]
    for o in lods + cols:
        bpy.data.objects.remove(o)
    return tris


PLANE_FIRST = {}

bpy.ops.wm.read_factory_settings(use_empty=True)
os.makedirs(OUT, exist_ok=True)
report = json.load(open(f"{OUT}/export.json"))
report["chunks"] = {}
for key, (leaf_key, count, seed) in CHUNKS.items():
    rnd = random.Random(seed)
    width = gate_door.LEAVES[leaf_key]["width"]
    leaf, bounds = gate_door.leaf(leaf_key, f"{PREFIX}_{key}", flip_y=(leaf_key == "WideR"))
    y0, y1 = bounds[0][1], bounds[1][1]
    materials = [m for m in leaf.data.materials]
    cells = make_cells(width, rnd, count)
    PLANE_FIRST.clear()                      # the plane ids restart at 0 for every door
    for poly, planes in cells:
        for pid, p, n in planes:
            PLANE_FIRST.setdefault(pid, n)
    parts = islands(leaf.data)
    bpy.data.objects.remove(leaf)
    log(f"{key}: {len(parts)} loose parts, {len(cells)} pieces, areas {[round(area(c[0]), 2) for c in cells]}")
    leaf_area = sum(area(c[0]) for c in cells)
    pieces = [[] for _ in cells]
    for idx, part in enumerate(parts):
        slots = {f.material_index for f in part.faces}
        if slots == {1}:                       # iron: whole, with the piece it lies in
            pts = [v.co for v in part.verts]
            mid = (sum(v.x for v in pts) / len(pts), sum(v.z for v in pts) / len(pts))
            at = next((i for i, c in enumerate(cells) if inside(c[0], mid)), None)
            if at is None:
                at = min(range(len(cells)), key=lambda i: math.dist(centroid(cells[i][0]), mid))
            pieces[at].append(part.copy())
            continue
        for i, (poly, planes) in enumerate(cells):
            cut = cut_part(part, planes, idx, random.Random(f"{seed}:{idx}:{i}"))
            if cut:
                pieces[i].append(cut)
    for part in parts:
        part.free()

    report["chunks"][key] = {}
    for i, ((poly, planes), bms) in enumerate(zip(cells, pieces)):
        name = f"{PREFIX}_{key}_Chunk{i}"
        objs = [to_object(bm, f"{name}_p{n}", materials) for n, bm in enumerate(bms)]
        for x in bpy.context.view_layer.objects:
            if x:
                x.select_set(False)
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.object.join()
        o = objs[0]
        o.name = o.data.name = name
        used = sorted({p.material_index for p in o.data.polygons})
        slot_names = ["Timber", "Iron", "TimberEnd"]
        remap = {old: new for new, old in enumerate(used)}
        indices = [remap[p.material_index] for p in o.data.polygons]
        o.data.materials.clear()                      # clearing the slots throws every face back to slot 0 ...
        for old in used:
            o.data.materials.append(mat(f"{name}_{slot_names[old]}"))
        o.data.polygons.foreach_set("material_index", indices)       # ... so the indices are set afterwards
        assert {p.material_index for p in o.data.polygons} == set(range(len(used))), name
        col = o.data.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
        col.data.foreach_set("color", [1.0] * (len(o.data.loops) * 4))
        o.data.polygons.foreach_set("use_smooth", [p.use_smooth for p in o.data.polygons])
        box = clip(poly, (EDGE_INSET, 0), (-1, 0))
        box = clip(box, (width - EDGE_INSET, 0), (1, 0))
        box = clip(box, (0, Z0 + 0.02), (0, -1))
        box = clip(box, (0, Z1 - 0.02), (0, 1))
        assert len(box) >= 3, (key, i)
        # The piece's origin goes to the middle of its collider: the engine puts the centre of mass of a body at the
        # origin of the model, so a piece whose origin stayed on the leaf's hinge corner tumbled round that corner,
        # stood on its edge and sank into the ground. write_wb.py spawns the pieces at this offset from the leaf.
        cx, cz = centroid(box)
        cy = (y0 + y1) / 2
        o.data.transform(Matrix.Translation(Vector((-cx, -cy, -cz))))
        col_obj = collider(f"UCX_{name}_Timber00", [(x - cx, z - cz) for x, z in box], y0 - cy, y1 - cy)
        tris = export_fbx(name, o, len(used), [col_obj])
        share = area(poly) / leaf_area
        log(f"{name}: slots {[slot_names[u] for u in used]}, LODs {tris}, share {share:.2f}")
        report["chunks"][key][f"{key}_Chunk{i}"] = {"slots": [slot_names[u] for u in used], "colliders": {},
                                                  "timber_boxes": 1, "lod_tris": tris, "share": round(share, 4),
                                                  "door": key,
                                                  # in the engine's axes (x, up, thin axis) in the leaf's frame
                                                  "offset": [round(cx, 4), round(cz, 4), round(-cy, 4)]}
        bpy.data.objects.remove(o)

# flat registry for write_wb: key -> model entry
flat = {}
for key, entries in report["chunks"].items():
    flat.update(entries)
report["chunks"] = flat
json.dump(report, open(f"{OUT}/export.json", "w"), indent=1)
log("done")
