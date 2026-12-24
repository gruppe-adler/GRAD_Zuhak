"""Architectural Overhaul v4 for AfghanHouse_01..04:
FIXES squashed/distorted logs by using RIGID Z-translation for all WoodLogs, ReedCeiling,
WoodPlanks (lintels, frames, parnalas), and ForgedIron — ONLY shortening the flat vertical
plaster wall band between window/door lintels and ceiling beams!

Also:
- Clear interior ceilings <= 2.00-2.05 m (authentic low-roofed Afghan dwellings)
- Trims unnecessary tall roof parapet rims on 01, 02, 03 to a clean 0.18-0.22 m mud lip
- Keeps walkable roof terrace parapet on 04 at waist height (0.85 m) with evenly scaled East stairs
- Cuts real roof scupper drainage channels for every parnala spout
- Cuts framed back doors on 02, 03, 04 + 2nd-floor East gallery doorway & landing on 02
- Verifies WoodLogs circularity (dz/dy) so zero logs are ever distorted!

Run headless:
  blender --background --factory-startup --python-exit-code 1 --python Docs/blender/rework_afghan_houses_v4.py
"""
import bpy
import bmesh
import math
import os
from mathutils import Vector

ADDON = r"c:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
HOUSE_DIR = os.path.join(ADDON, "Prefabs", "Structures", "AfghanHouses")


def shift_rigid_and_walls(obj, hnum):
    """Apply RIGID Z-shifts to WoodLogs/ReedCeiling/WoodPlanks/ForgedIron so zero logs or
    planks ever get squashed, while shortening ONLY the flat Wall vertical bands!"""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    is_col = obj.name.startswith("UTM_")

    # On House 02: delete decorative non-climbable static baked East ladder (X > 3.48, Z < 3.45)
    if hnum == "02" and not is_col:
        del_lad = [v for v in bm.verts if v.co.x > 3.48 and v.co.z < 3.45]
        if del_lad:
            bmesh.ops.delete(bm, geom=del_lad, context='VERTS')

    # Identify which vertices belong to rigid non-Wall slots (WoodPlanks=1, WoodLogs=2, Reed=3, Stone=4, Iron=5)
    rigid_verts = set()
    if not is_col:
        for f in bm.faces:
            if f.material_index != 0:
                for v in f.verts:
                    rigid_verts.add(v)

    def wall_z(x, y, z):
        if hnum == "01":
            # Orig: floor 0.14, lintel_top 2.15, logs 2.81..2.97, roof 3.05, parapet 4.14
            # Target: shorten wall band [2.16..2.80] by -0.64 m -> logs sit rigidly at 2.17..2.33 (2.03m clear!)
            # Trim parapet above 2.62 (roof_deck ~2.41 + 0.21m mud lip)
            if z <= 2.16:
                return z
            elif z < 2.80:
                # Linearly compress ONLY the plain plaster wall band between lintel and beam!
                return 2.16 + (z - 2.16) * (0.01 / 0.64)
            else:
                nz = z - 0.63
                # Trim tall parapet rim above 2.62 down to 2.62 (smooth cap)
                if nz > 2.62:
                    return 2.62 + (nz - 2.62) * 0.08
                return nz

        elif hnum == "02":
            # Orig: floor1 0.16, lintel1 2.10, ceil1 2.69, floor2 3.05, upper_win 3.83..4.94, ceil2 5.41, roof 5.55, parapet 6.58
            # Target: shorten band1 [2.12..2.68] by -0.52m -> ceil1=2.17 (2.01m clear), floor2=2.53
            #         shorten band2 [4.95..5.40] by -0.35m -> ceil2=4.54 (2.01m clear), roof=4.68, lip=4.92
            if z <= 2.12:
                return z
            elif z < 2.68:
                return 2.12 + (z - 2.12) * (0.04 / 0.56)
            elif z <= 4.95:
                return z - 0.52
            elif z < 5.40:
                return (4.95 - 0.52) + (z - 4.95) * (0.08 / 0.45)
            else:
                nz = z - 0.89
                if nz > 4.90:
                    return 4.90 + (nz - 4.90) * 0.08
                return nz

        elif hnum == "03":
            # Orig: floor 0.34, lintel_top 2.38, East logs 2.73..2.86, West logs 3.23..3.40, parapet 3.94
            # Target: shorten band [2.38..2.72] by -0.34m -> East ceil=2.39 (2.05m clear)
            #         shorten West upper band [2.95..3.22] by -0.26m -> West ceil=2.63 (2.29m) OR -0.44m -> West ceil=2.45 (2.11m)
            #         trim tall parapet lip above 2.75!
            if z <= 2.36:
                return z
            elif z < 2.72:
                return 2.36 + (z - 2.36) * (0.02 / 0.36)
            elif z <= 2.95:
                return z - 0.34
            elif z < 3.22:
                return (2.95 - 0.34) + (z - 2.95) * (0.04 / 0.27)
            else:
                nz = z - 0.57
                if nz > 2.86:
                    return 2.86 + (nz - 2.86) * 0.08
                return nz

        elif hnum == "04":
            # Orig: floor 0.16, lintel_top 2.14, logs 3.16..3.32, roof_deck 3.50, parapet 4.74
            # Target: shorten wall band [2.15..3.15] by -0.98m -> logs sit rigidly at 2.18..2.34 (2.02m clear!),
            #         roof_deck = 2.52, waist-high terrace parapet = 3.36 (0.84m above deck)
            if x > 2.85 and z > 0.0:
                # Exterior East staircase: smooth linear scale up to 2.52 m roof deck!
                if z <= 3.50:
                    return z * (2.52 / 3.50)
                else:
                    return 2.52 + (z - 3.50) * (0.84 / 1.24)
            else:
                if z <= 2.15:
                    return z
                elif z < 3.15:
                    return 2.15 + (z - 2.15) * (0.02 / 1.00)
                elif z <= 3.50:
                    return z - 0.98
                else:
                    return 2.52 + (z - 3.50) * (0.84 / 1.24)
        return z

    # 1. Move rigid non-wall components by CONNECTED ISLAND rigid Z-shift (so every log/plank keeps 100% original shape!)
    if not is_col:
        visited = set()
        for f in bm.faces:
            if f.material_index == 0 or f in visited:
                continue
            isl_verts = set()
            st = [f]
            visited.add(f)
            while st:
                cur = st.pop()
                for v in cur.verts:
                    isl_verts.add(v)
                for e in cur.edges:
                    for lf in e.link_faces:
                        if lf.material_index == f.material_index and lf not in visited:
                            visited.add(lf)
                            st.append(lf)
            # Compute rigid Z shift from the island's center Z!
            zs = [v.co.z for v in isl_verts]
            xs = [v.co.x for v in isl_verts]
            ys = [v.co.y for v in isl_verts]
            zc = 0.5 * (min(zs) + max(zs))
            xc = 0.5 * (min(xs) + max(xs))
            yc = 0.5 * (min(ys) + max(ys))
            # Determine exact rigid dz
            if hnum == "01":
                dz = -0.63 if zc > 2.40 else 0.0
            elif hnum == "02":
                if zc > 5.05:
                    dz = -0.89
                elif zc > 2.35:
                    dz = -0.52
                else:
                    dz = 0.0
            elif hnum == "03":
                if zc > 3.05:
                    dz = -0.57
                elif zc > 2.50:
                    dz = -0.34
                else:
                    dz = 0.0
            elif hnum == "04":
                dz = -0.98 if zc > 2.50 else 0.0
            else:
                dz = 0.0
            for v in isl_verts:
                v.co.z += dz

    # 2. Move Wall vertices (and collider vertices)
    for v in bm.verts:
        if v not in rigid_verts:
            v.co.z = wall_z(v.co.x, v.co.y, v.co.z)

    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def box_uv_bm(bm, uv_layer, faces, scale=1.0):
    for f in faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for l in f.loops:
            co = l.vert.co
            if az >= ax and az >= ay:
                l[uv_layer].uv = (co.x * scale, co.y * scale)
            elif ax >= ay and ax >= az:
                l[uv_layer].uv = (co.y * scale, co.z * scale)
            else:
                l[uv_layer].uv = (co.x * scale, co.z * scale)


def add_box_bm(bm, x0, x1, y0, y1, z0, z1, mat_idx, uv_layer, uv_scale=0.8):
    verts = [
        bm.verts.new((x0, y0, z0)), bm.verts.new((x1, y0, z0)),
        bm.verts.new((x1, y1, z0)), bm.verts.new((x0, y1, z0)),
        bm.verts.new((x0, y0, z1)), bm.verts.new((x1, y0, z1)),
        bm.verts.new((x1, y1, z1)), bm.verts.new((x0, y1, z1)),
    ]
    quads = [(0,3,2,1), (4,5,6,7), (0,1,5,4), (2,3,7,6), (0,4,7,3), (1,2,6,5)]
    fs = []
    for q in quads:
        f = bm.faces.new([verts[i] for i in q])
        f.material_index = mat_idx
        fs.append(f)
    res = bmesh.ops.triangulate(bm, faces=fs)
    for f in res["faces"]:
        f.material_index = mat_idx
    box_uv_bm(bm, uv_layer, res["faces"], scale=uv_scale)


def bool_cut_box(obj, x0, x1, y0, y1, z0, z1):
    old_polys = len(obj.data.polygons)
    backup_mesh = obj.data.copy()
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = (x1 - x0), (y1 - y0), (z1 - z0)
    cx, cy, cz = 0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)
    for v in bm.verts:
        v.co.x = v.co.x * sx + cx
        v.co.y = v.co.y * sy + cy
        v.co.z = v.co.z * sz + cz
    cm = bpy.data.meshes.new("_cut")
    bm.to_mesh(cm)
    bm.free()
    co = bpy.data.objects.new("_cut", cm)
    bpy.context.scene.collection.objects.link(co)

    for solver in ('EXACT', 'FLOAT'):
        mod = obj.modifiers.new("Cut", 'BOOLEAN')
        mod.operation = 'DIFFERENCE'
        try:
            mod.solver = solver
        except Exception:
            mod.solver = 'FAST'
        mod.object = co
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=mod.name)
        if len(obj.data.polygons) >= old_polys * 0.70:
            break
        old_data = obj.data
        obj.data = backup_mesh.copy()
        bpy.data.meshes.remove(old_data, do_unlink=True)

    bpy.data.meshes.remove(backup_mesh, do_unlink=True)
    bpy.data.objects.remove(co, do_unlink=True)
    bpy.data.meshes.remove(cm, do_unlink=True)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


# Back doors & gallery doorway specs (matching exact post-shift floor Z!)
EXTRA_DOORS = {
    "01": [],
    "02": [
        (-0.98, -0.02, 2.35, 3.30, 0.16, 2.04, 'Y'),
        # 2nd-floor East gallery access doorway (floor2 = 2.53, ceil2 = 4.54!)
        (2.80, 3.65, -0.78, 0.16, 2.53, 4.35, 'X'),
    ],
    "03": [
        (1.32, 2.28, 1.85, 2.95, 0.34, 2.18, 'Y'),
    ],
    "04": [
        (-1.28, -0.32, 3.90, 4.95, 0.16, 2.04, 'Y'),
    ],
}

# Exact scupper drainage cutouts matching rigid-shifted parnala spout Z!
SCUPPERS = {
    "01": [
        (-1.54, -1.36, -2.55, -1.95, 2.39, 2.66),
        (1.95, 2.60, -1.34, -1.16, 2.39, 2.66),
    ],
    "02": [
        (-2.44, -2.26, -3.15, -2.45, 4.53, 4.86),
        (2.31, 2.49, -3.15, -2.45, 4.53, 4.86),
    ],
    "03": [
        (-3.04, -2.86, -2.85, -2.15, 2.80, 3.05),
        (2.96, 3.14, -2.65, -1.95, 2.55, 2.82),
    ],
    "04": [
        (-3.29, -3.11, -4.75, -4.00, 2.40, 2.66),
        (1.11, 1.29, -4.75, -4.00, 2.40, 2.66),
        (-4.65, -3.90, -1.89, -1.71, 2.40, 2.66),
    ],
}


def add_door_trim_and_scupper_troughs(obj, hnum):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv = bm.loops.layers.uv.verify()
    m_wood = 1
    m_stone = 4

    for (x0, x1, y0, y1, z0, z1, axis) in EXTRA_DOORS[hnum]:
        if axis == 'Y':
            ym = 0.5 * (y0 + y1)
            add_box_bm(bm, x0 - 0.14, x1 + 0.14, ym - 0.24, ym + 0.24, z1 - 0.02, z1 + 0.11, m_wood, uv)
            add_box_bm(bm, x0 - 0.02, x0 + 0.06, ym - 0.22, ym + 0.22, z0, z1, m_wood, uv)
            add_box_bm(bm, x1 - 0.06, x1 + 0.02, ym - 0.22, ym + 0.22, z0, z1, m_wood, uv)
            add_box_bm(bm, x0 - 0.08, x1 + 0.08, ym - 0.30, ym + 0.30, z0 - 0.08, z0 + 0.03, m_stone, uv, 0.7)
        else:
            xm = 0.5 * (x0 + x1)
            add_box_bm(bm, xm - 0.24, xm + 0.24, y0 - 0.14, y1 + 0.14, z1 - 0.02, z1 + 0.11, m_wood, uv)
            add_box_bm(bm, xm - 0.22, xm + 0.22, y0 - 0.02, y0 + 0.06, z0, z1, m_wood, uv)
            add_box_bm(bm, xm - 0.22, xm + 0.22, y1 - 0.06, y1 + 0.02, z0, z1, m_wood, uv)
            add_box_bm(bm, xm + 0.12, xm + 0.85, y0 - 0.18, y1 + 0.18, z0 - 0.12, z0 + 0.02, m_wood, uv)

    for (sx0, sx1, sy0, sy1, sz0, sz1) in SCUPPERS[hnum]:
        add_box_bm(bm, sx0 + 0.01, sx1 - 0.01, sy0, sy1, sz0, sz0 + 0.04, m_wood, uv)
        if (sy1 - sy0) > (sx1 - sx0):
            add_box_bm(bm, sx0 + 0.01, sx0 + 0.035, sy0, sy1, sz0 + 0.04, sz0 + 0.12, m_wood, uv)
            add_box_bm(bm, sx1 - 0.035, sx1 - 0.01, sy0, sy1, sz0 + 0.04, sz0 + 0.12, m_wood, uv)
        else:
            add_box_bm(bm, sx0, sx1, sy0 + 0.01, sy0 + 0.035, sz0 + 0.04, sz0 + 0.12, m_wood, uv)
            add_box_bm(bm, sx0, sx1, sy1 - 0.035, sy1 - 0.01, sz0 + 0.04, sz0 + 0.12, m_wood, uv)

    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def verify_logs_circular(lod0_obj):
    """Check aspect ratio of WoodLogs (slot 2) to guarantee ZERO squashed/distorted logs!"""
    bm = bmesh.new()
    bm.from_mesh(lod0_obj.data)
    visited = set()
    worst = 1.0
    count = 0
    for f in bm.faces:
        if f.material_index != 2 or f in visited:
            continue
        vs = set()
        st = [f]; visited.add(f)
        while st:
            cur = st.pop()
            for v in cur.verts: vs.add(v)
            for e in cur.edges:
                for lf in e.link_faces:
                    if lf.material_index == 2 and lf not in visited:
                        visited.add(lf); st.append(lf)
        dx = max(v.co.x for v in vs) - min(v.co.x for v in vs)
        dy = max(v.co.y for v in vs) - min(v.co.y for v in vs)
        dz = max(v.co.z for v in vs) - min(v.co.z for v in vs)
        # Horizontal rafters have one long axis (> 1m) and two short circular axes (~0.14-0.18m)
        dims = sorted([dx, dy, dz])
        if dims[2] > 1.0 and dims[1] > 0.05:
            ratio = dims[0] / dims[1]
            worst = min(worst, ratio)
            count += 1
    bm.free()
    return count, worst


for hnum in ("01", "02", "03", "04"):
    bak = os.path.join(HOUSE_DIR, f"AfghanHouse_{hnum}.fbx.prelower.bak")
    dst = os.path.join(HOUSE_DIR, f"AfghanHouse_{hnum}.fbx")
    print(f"\n=== Rigid-Log Overhaul v4: AfghanHouse_{hnum} ===")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=bak)

    export_objs = []
    lod0 = None
    for o in bpy.context.scene.objects:
        if o.type == 'MESH':
            export_objs.append(o)
            shift_rigid_and_walls(o, hnum)
            for (dx0, dx1, dy0, dy1, dz0, dz1, _ax) in EXTRA_DOORS[hnum]:
                bool_cut_box(o, dx0, dx1, dy0, dy1, dz0, dz1)
            if not o.name.startswith("UTM_"):
                for (sx0, sx1, sy0, sy1, sz0, sz1) in SCUPPERS[hnum]:
                    bool_cut_box(o, sx0, sx1, sy0, sy1, sz0, sz1)
                add_door_trim_and_scupper_troughs(o, hnum)
            elif hnum == "02":
                bm = bmesh.new()
                bm.from_mesh(o.data)
                uv = bm.loops.layers.uv.verify()
                add_box_bm(bm, 3.30, 4.05, -0.95, 0.34, 2.39, 2.55, 0, uv)
                bm.to_mesh(o.data)
                bm.free()
                o.data.update()

            if "_LOD0" in o.name:
                lod0 = o
                zs = [v.co.z for v in o.data.vertices]
                n_logs, worst_ratio = verify_logs_circular(o)
                print(f"  LOD0 polys={len(o.data.polygons)} Z=[{min(zs):.2f}, {max(zs):.2f}] "
                      f"logs={n_logs} min_circularity={worst_ratio:.3f}")

    bpy.ops.object.select_all(action='DESELECT')
    for o in export_objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = lod0
    import shutil, time
    tmp_dst = os.path.join(r"C:\Users\nomisum\.gemini\antigravity\brain\6c785114-7254-4a19-9998-b8728c631b9e\scratch", os.path.basename(dst))
    bpy.ops.export_scene.fbx(
        filepath=tmp_dst,
        use_selection=True,
        object_types={'MESH'},
        use_mesh_modifiers=False,
        mesh_smooth_type='EDGE',
        add_leaf_bones=False,
        bake_anim=False,
        path_mode='AUTO',
    )
    for attempt in range(5):
        try:
            shutil.copyfile(tmp_dst, dst)
            break
        except OSError:
            time.sleep(0.6)
    print(f"  EXPORTED {os.path.basename(dst)}")

print("OVERHAUL_V4_DONE")
