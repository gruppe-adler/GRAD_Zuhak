"""Breakable windows for the Farewell Gate, modelled on the mosque windows (mosque_windows.py) and the vanilla church window.

    blender --background --factory-startup FarewellGate_01.blend --python export_windows.py

The four arched windows (x = +-8.21, y = +-1.46) are identical, so ONE set of models is exported and the gate prefab places it four times:
  Win_FarewellGate.fbx            wooden frame (bars from Gate_Wood) + UTM collider            -> Building, static
  Glass_FarewellGate.fbx          intact glass slab, 8 mm thick, arch shaped + UTM collider    -> DestructibleGlass_Base child
  Glass_FarewellGate_dst.fbx      the same glass shattered: jagged shards, some missing         -> shown by SCR_DestructionMultiPhaseComponent
Pivot of all three = bottom centre of the opening (Blender x = 8.21, y = window plane, z = 4.22); the frame and the glass share it.
Files go to GATE_FBX_OUT/Windows (staging) if set, else the prefab folder. Needs Gate_Wood in the blend (build_gate.py).
"""
import bpy, bmesh, json, math, os, random
from mathutils import Vector

NAME = "FarewellGate_01"
HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(os.environ.get("GATE_FBX_OUT") or os.path.join(ADDON, "Prefabs", "Structures", NAME), "Windows")
os.makedirs(OUT, exist_ok=True)

# window geometry, as in build_gate.py
PED_XC, Y_WALL = 8.21, 1.70
WIN_W, WIN_Z0, WIN_SPRING, WIN_R = 0.86, 4.22, 5.43, 0.43
WY = Y_WALL - 0.24
ORIGIN = Vector((PED_XC, WY, WIN_Z0))
GLASS_T = 0.008

FRAME_MAT, GLASS_MAT = f"{NAME}_WoodYellow", f"{NAME}_WinGlass"


def named_mat(name):
    return bpy.data.materials.get(name) or bpy.data.materials.new(name)


# ---- frame: the bars of window (+X, +Y), moved to the pivot ------------------------------------------------------------
wood = bpy.data.objects["Gate_Wood"]
bm = bmesh.new()
bm.from_mesh(wood.data)
total_faces = len(bm.faces)
drop = [f for f in bm.faces if not (f.calc_center_median().x > 7.5 and f.calc_center_median().y > 0.0)]
bmesh.ops.delete(bm, geom=drop, context="FACES")
for v in [v for v in bm.verts if not v.link_faces]:
    bm.verts.remove(v)
assert len(bm.faces) * 4 == total_faces, (len(bm.faces), total_faces)       # four identical windows
bmesh.ops.translate(bm, verts=bm.verts, vec=-ORIGIN)
bmesh.ops.triangulate(bm, faces=bm.faces[:])
frame_me = bpy.data.meshes.new(f"Win_{NAME}")
bm.to_mesh(frame_me)
bm.free()
frame_me.materials.append(named_mat(FRAME_MAT))
xs = [v.co.x for v in frame_me.vertices]
zs = [v.co.z for v in frame_me.vertices]
print("frame tris %d, x %.3f..%.3f, z %.3f..%.3f" % (len(frame_me.polygons), min(xs), max(xs), min(zs), max(zs)))


# ---- glass outline (local x, z), the same arch the old two-plane glass used ---------------------------------------------
def outline():
    pts = [(-WIN_W * 0.48, 0.02)]
    for i in range(17):
        a = -math.pi * 0.5 + math.pi * (i / 16)
        pts.append((WIN_R * 0.96 * math.sin(a), (WIN_SPRING - WIN_Z0) + WIN_R * 0.96 * math.cos(a)))
    pts.append((WIN_W * 0.48, 0.02))
    return pts


def planar_uv(bm_, uv, poly):
    xs_ = [p[0] for p in poly]
    zs_ = [p[1] for p in poly]
    w, h = max(xs_) - min(xs_), max(zs_) - min(zs_)
    for f in bm_.faces:
        for l in f.loops:
            l[uv].uv = ((l.vert.co.x - min(xs_)) / w, (l.vert.co.z - min(zs_)) / h)


def glass_slab(poly, name):
    bm_ = bmesh.new()
    uv = bm_.loops.layers.uv.verify()
    front = [bm_.verts.new((x, -GLASS_T / 2, z)) for x, z in poly]
    back = [bm_.verts.new((x, GLASS_T / 2, z)) for x, z in poly]
    bm_.faces.new(front)
    bm_.faces.new(back[::-1])
    for i in range(len(poly)):
        j = (i + 1) % len(poly)
        bm_.faces.new((front[i], front[j], back[j], back[i]))
    bmesh.ops.recalc_face_normals(bm_, faces=bm_.faces[:])
    planar_uv(bm_, uv, poly)
    bmesh.ops.triangulate(bm_, faces=bm_.faces[:])
    me = bpy.data.meshes.new(name)
    bm_.to_mesh(me)
    bm_.free()
    me.materials.append(named_mat(GLASS_MAT))
    return me


# ---- shattered glass: Voronoi shards around an impact point (as in mosque_windows.py) ------------------------------------
def clip(poly, a, b, c):
    out = []
    for i in range(len(poly)):
        p, q = poly[i], poly[(i + 1) % len(poly)]
        fp, fq = a * p[0] + b * p[1] - c, a * q[0] + b * q[1] - c
        if fp <= 0:
            out.append(p)
        if (fp < 0 < fq) or (fq < 0 < fp):
            t = fp / (fp - fq)
            out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return out


def shards(poly, seed, n=16, keep=0.62):
    rnd = random.Random(seed)
    xs_ = [p[0] for p in poly]
    zs_ = [p[1] for p in poly]
    cx, cz = rnd.uniform(-0.1, 0.1) * (max(xs_) - min(xs_)), (min(zs_) + max(zs_)) / 2 + rnd.uniform(-0.1, 0.1)
    seeds = [(cx, cz)] + [(cx + rnd.gauss(0, 0.28 * (max(xs_) - min(xs_))), cz + rnd.gauss(0, 0.28 * (max(zs_) - min(zs_)))) for _ in range(n - 1)]
    cells = []
    for i, s in enumerate(seeds):
        cell = list(poly)
        for j, t in enumerate(seeds):
            if i == j:
                continue
            a, b = t[0] - s[0], t[1] - s[1]
            c = (t[0] ** 2 + t[1] ** 2 - s[0] ** 2 - s[1] ** 2) / 2
            cell = clip(cell, a, b, c)
            if len(cell) < 3:
                break
        if len(cell) >= 3:
            cells.append(cell)
    rnd.shuffle(cells)
    return cells[: max(4, int(len(cells) * keep))]


def glass_dst(poly, name, seed):
    bm_ = bmesh.new()
    uv = bm_.loops.layers.uv.verify()
    rnd = random.Random(seed)
    zs_ = [p[1] for p in poly]
    h = max(zs_) - min(zs_)
    for cell in shards(poly, seed):
        cxm = sum(p[0] for p in cell) / len(cell)
        czm = sum(p[1] for p in cell) / len(cell)
        sag = max(0.0, (max(zs_) - czm) / h) * rnd.uniform(0.0, 0.02)             # upper shards hang a little lower
        tilt = rnd.uniform(-0.015, 0.015)
        pts = [(cxm + (x - cxm) * 0.96, czm + (z - czm) * 0.96) for x, z in cell]  # shrink 4 %: crack gaps
        front = [bm_.verts.new((x, -GLASS_T / 2 + tilt * (z - czm), z - sag)) for x, z in pts]
        back = [bm_.verts.new((x, GLASS_T / 2 + tilt * (z - czm), z - sag)) for x, z in pts]
        try:
            bm_.faces.new(front)
            bm_.faces.new(back[::-1])
            for i in range(len(pts)):
                j = (i + 1) % len(pts)
                bm_.faces.new((front[i], front[j], back[j], back[i]))
        except ValueError:
            pass
    bmesh.ops.recalc_face_normals(bm_, faces=bm_.faces[:])
    planar_uv(bm_, uv, poly)
    bmesh.ops.triangulate(bm_, faces=bm_.faces[:])
    me = bpy.data.meshes.new(name)
    bm_.to_mesh(me)
    bm_.free()
    me.materials.append(named_mat(GLASS_MAT))
    return me


poly = outline()
parts = {
    f"Win_{NAME}": frame_me,
    f"Glass_{NAME}": glass_slab(poly, "Glass_FarewellGate"),
    f"Glass_{NAME}_dst": glass_dst(poly, "Glass_FarewellGate_dst", 31),
}

report = {}
exported = {}
for base, me in parts.items():
    lod = bpy.data.objects.new(base + "_LOD0", me)
    col_me = me.copy()
    col = bpy.data.objects.new("UTM_" + base, col_me)
    for o in (lod, col):
        bpy.context.collection.objects.link(o)
    for m in (lod.data, col.data):
        for a in list(m.color_attributes):
            m.color_attributes.remove(a)
    bpy.ops.object.select_all(action="DESELECT")
    for o in (lod, col):
        o.select_set(True)
    bpy.context.view_layer.objects.active = lod
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, base + ".fbx"), use_selection=True, object_types={"MESH"},
                             use_mesh_modifiers=True, mesh_smooth_type="FACE", add_leaf_bones=False, bake_anim=False)
    report[base] = len(me.polygons)
    exported[base] = (lod, col)
    print("exported", base, len(me.polygons), "tris")

json.dump({"tris": report, "pivot_blender": list(ORIGIN), "frame_material": FRAME_MAT, "glass_material": GLASS_MAT},
          open(os.path.join(OUT, "windows_report.json"), "w"), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "_scratch", "windows_export.blend"), copy=True)
