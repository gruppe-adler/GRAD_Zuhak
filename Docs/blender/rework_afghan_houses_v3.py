"""Full Architectural Overhaul v3 for AfghanHouse_01..04:
1. Lower ALL interior ceilings to <= 2.00 m clear height (authentic low-roofed Afghan dwellings)
   while keeping doorway openings walkable (~1.90-1.95 m clear).
2. Trim tall unnecessary roof parapet rims on non-walkable roofs (Houses 01, 02, 03) down to a
   realistic 0.16-0.22 m mud-roof lip; keep House 04's walkable roof terrace parapet at waist height (0.85 m).
3. Cut real drainage scupper channels through parapets for every parnala rain spout and extend
   the wooden trough cleanly onto the roof deck so water visibly drains.
4. Cut framed back doorways (with timber lintels, jambs, and stone thresholds) through LOD0/1/2 + UTM
   on Houses 02, 03, and 04 for realistic CQB / compound flow.
5. On House 02: remove the non-functional static baked East ladder and cut a real upper East gallery
   doorway + timber landing platform so a climbable Enfusion ladder gives direct access to the gallery room!

Run headless:
  blender --background --factory-startup --python-exit-code 1 --python Docs/blender/rework_afghan_houses_v3.py
"""
import bpy
import bmesh
import math
import os
from mathutils import Vector

ADDON = r"c:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
HOUSE_DIR = os.path.join(ADDON, "Prefabs", "Structures", "AfghanHouses")


def smoothstep(a, b, x):
    if x <= a: return 0.0
    if x >= b: return 1.0
    t = (x - a) / (b - a)
    return t * t * (3.0 - 2.0 * t)


def remap_z_v3(hnum, x, y, z):
    """Lower ceilings to <= 2.00 m clear AND trim unnecessary tall parapet rims."""
    if hnum == "01":
        # Orig: floor 0.14, door_top 2.10, ceil_logs 2.81..2.97, roof_deck 3.05, parapet 4.14
        # Target: floor 0.14, door_top 1.94, ceil_logs 2.14..2.28 (2.00 m clear), roof_deck 2.34, low lip 2.54
        if z <= 1.10:
            return z
        elif z <= 2.12:
            # Gentle compression of upper door/window zone by -0.16 m
            return z - 0.16 * smoothstep(1.10, 2.12, z)
        elif z <= 3.08:
            # Compress ceiling/beam band down to 2.14..2.36
            t = (z - 2.12) / (3.08 - 2.12)
            return 1.96 + t * 0.40
        else:
            # Trim tall 1.06 m parapet rim down to a 0.20 m mud roof lip!
            t = min(1.0, (z - 3.08) / 1.06)
            return 2.36 + t * 0.20

    elif hnum == "02":
        # Two-story: Orig floor1=0.16, ceil1=2.69, floor2=3.05, ceil2=5.41, roof=5.55, parapet=6.58
        # Target: floor1=0.16, ceil1=2.16 (2.00m), floor2=2.44, ceil2=4.44 (2.00m), roof=4.62, low lip=4.86
        if z <= 1.10:
            return z
        elif z <= 2.10:
            return z - 0.14 * smoothstep(1.10, 2.10, z)
        elif z <= 3.05:
            t = (z - 2.10) / (3.05 - 2.10)
            return 1.96 + t * 0.48  # floor2 lands at 2.44!
        elif z <= 4.90:
            t = (z - 3.05) / (4.90 - 3.05)
            return 2.44 + t * 1.72  # upper window top at 4.16
        elif z <= 5.55:
            t = (z - 4.90) / (5.55 - 4.90)
            return 4.16 + t * 0.46  # roof deck at 4.62 (ceil2 ~ 4.44 -> 2.00m clear!)
        else:
            # Trim tall upper parapet down to 0.24 m mud lip
            t = min(1.0, (z - 5.55) / 1.03)
            return 4.62 + t * 0.24

    elif hnum == "03":
        # Two-room stepped: Orig floor=0.34, door_top=2.30, East ceil=2.86, West ceil=3.40, parapet=3.94
        # Target: floor=0.34, door_top=2.16, East ceil=2.34 (2.00m), West ceil=2.42 (~2.00m clear), low lip=2.70
        if z <= 1.20:
            return z
        elif z <= 2.30:
            return z - 0.14 * smoothstep(1.20, 2.30, z)
        elif z <= 3.45:
            t = (z - 2.30) / (3.45 - 2.30)
            return 2.16 + t * 0.36  # East roof ~2.34, West roof ~2.52
        else:
            # Trim parapet rim down to 0.18 m lip
            t = min(1.0, (z - 3.45) / 0.50)
            return 2.52 + t * 0.18

    elif hnum == "04":
        # Walkable terrace house: Orig floor=0.16, door_top=2.12, ceil=3.16..3.36, roof_deck=3.50, parapet=4.74
        # Target: floor=0.16, door_top=1.96, ceil=2.16 (2.00m clear!), roof_deck=2.42, terrace parapet=3.26 (0.84m waist-high!)
        if x > 2.85 and z > 0.0:
            # Exterior East staircase: smooth linear scale up to 2.42 m roof deck!
            if z <= 3.50:
                return z * (2.42 / 3.50)
            else:
                return 2.42 + (z - 3.50) * (0.84 / 1.24)
        else:
            if z <= 1.10:
                return z
            elif z <= 2.12:
                return z - 0.16 * smoothstep(1.10, 2.12, z)
            elif z <= 3.50:
                t = (z - 2.12) / (3.50 - 2.12)
                return 1.96 + t * 0.46  # ceil ~ 2.16, roof_deck = 2.42!
            else:
                t = (z - 3.50) / 1.24
                return 2.42 + t * 0.84  # realistic 0.84 m waist-high terrace parapet!
    return z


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
        # Roll back if solver nuked the mesh!
        print(f"    WARNING: {solver} boolean dropped polys {old_polys} -> {len(obj.data.polygons)}, retrying...")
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


# Back doors & gallery doorway specs: (x0, x1, y0, y1, z0, z1, axis)
# axis='Y' means doorway cuts a North/South wall; axis='X' means East/West wall
EXTRA_DOORS = {
    "01": [],
    "02": [
        # Ground-floor North back door (clear of NE basement trapdoor at X[1.1..2.25])
        (-0.98, -0.02, 2.35, 3.30, 0.16, 2.04, 'Y'),
        # 2nd-floor East gallery access doorway right where the climbable ladder lands!
        (2.80, 3.65, -0.78, 0.16, 2.44, 4.26, 'X'),
    ],
    "03": [
        # North back door in East room
        (1.32, 2.28, 1.85, 2.95, 0.34, 2.18, 'Y'),
    ],
    "04": [
        # North back door (clear of NW hearth at -2.4 and East basement stair hatch at X[1.1..2.35])
        (-1.28, -0.32, 3.90, 4.95, 0.16, 2.04, 'Y'),
    ],
}

# Scupper drainage cutouts for every parnala spout (post-remap Z ranges!)
# (x0, x1, y0, y1, z0, z1) cutting through the parapet wall right behind each wooden spout
SCUPPERS = {
    "01": [
        (-1.54, -1.36, -2.55, -1.95, 2.33, 2.58),
        (1.95, 2.60, -1.34, -1.16, 2.33, 2.58),
    ],
    "02": [
        (-2.44, -2.26, -3.15, -2.45, 4.58, 4.90),
        (2.31, 2.49, -3.15, -2.45, 4.58, 4.90),
    ],
    "03": [
        (-3.04, -2.86, -2.85, -2.15, 2.48, 2.75),
        (2.96, 3.14, -2.65, -1.95, 2.32, 2.65),
    ],
    "04": [
        (-3.29, -3.11, -4.75, -4.00, 2.40, 2.66),
        (1.11, 1.29, -4.75, -4.00, 2.40, 2.66),
        (-4.65, -3.90, -1.89, -1.71, 2.40, 2.66),
    ],
}


def add_door_trim_and_scupper_troughs(obj, hnum):
    """Add wooden lintels/jambs + stone thresholds to the new back/gallery doors,
    and extend wooden parnala drainage troughs cleanly through the scupper openings onto the roof."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv = bm.loops.layers.uv.verify()
    m_wood = 1   # AfghanHouse_WoodPlanks
    m_stone = 4  # AfghanHouse_InteriorStone

    for (x0, x1, y0, y1, z0, z1, axis) in EXTRA_DOORS[hnum]:
        if axis == 'Y':
            ym = 0.5 * (y0 + y1)
            # Timber lintel + side jambs + stone threshold
            add_box_bm(bm, x0 - 0.14, x1 + 0.14, ym - 0.24, ym + 0.24, z1 - 0.02, z1 + 0.11, m_wood, uv)
            add_box_bm(bm, x0 - 0.02, x0 + 0.06, ym - 0.22, ym + 0.22, z0, z1, m_wood, uv)
            add_box_bm(bm, x1 - 0.06, x1 + 0.02, ym - 0.22, ym + 0.22, z0, z1, m_wood, uv)
            add_box_bm(bm, x0 - 0.08, x1 + 0.08, ym - 0.30, ym + 0.30, z0 - 0.08, z0 + 0.03, m_stone, uv, 0.7)
        else:
            xm = 0.5 * (x0 + x1)
            add_box_bm(bm, xm - 0.24, xm + 0.24, y0 - 0.14, y1 + 0.14, z1 - 0.02, z1 + 0.11, m_wood, uv)
            add_box_bm(bm, xm - 0.22, xm + 0.22, y0 - 0.02, y0 + 0.06, z0, z1, m_wood, uv)
            add_box_bm(bm, xm - 0.22, xm + 0.22, y1 - 0.06, y1 + 0.02, z0, z1, m_wood, uv)
            # Small exterior wooden landing platform right outside the 2nd-floor gallery doorway!
            add_box_bm(bm, xm + 0.12, xm + 0.85, y0 - 0.18, y1 + 0.18, z0 - 0.12, z0 + 0.02, m_wood, uv)

    # Extend wooden scupper trough floor + side walls through every parapet cutout!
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


for hnum in ("01", "02", "03", "04"):
    bak = os.path.join(HOUSE_DIR, f"AfghanHouse_{hnum}.fbx.prelower.bak")
    dst = os.path.join(HOUSE_DIR, f"AfghanHouse_{hnum}.fbx")
    print(f"\n=== Overhaul v3: AfghanHouse_{hnum} ===")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=bak)

    export_objs = []
    lod0 = None
    for o in bpy.context.scene.objects:
        if o.type == 'MESH':
            export_objs.append(o)
            bm = bmesh.new()
            bm.from_mesh(o.data)
            # On House 02: delete decorative non-climbable static baked East ladder (X > 3.50, Z < 3.45)
            # because we're replacing it with a real climbable Enfusion ladder + gallery doorway!
            if hnum == "02" and not o.name.startswith("UTM_"):
                del_lad = [v for v in bm.verts if v.co.x > 3.48 and v.co.z < 3.45]
                if del_lad:
                    bmesh.ops.delete(bm, geom=del_lad, context='VERTS')
            for v in bm.verts:
                v.co.z = remap_z_v3(hnum, v.co.x, v.co.y, v.co.z)
            bmesh.ops.triangulate(bm, faces=bm.faces[:])
            bm.to_mesh(o.data)
            bm.free()
            o.data.update()

            # Cut back doors & gallery access doorway in BOTH visual LODs and UTM collider!
            for (dx0, dx1, dy0, dy1, dz0, dz1, _ax) in EXTRA_DOORS[hnum]:
                bool_cut_box(o, dx0, dx1, dy0, dy1, dz0, dz1)

            # Cut roof drainage scuppers in visual LODs (keeps roof drain visually connected!)
            if not o.name.startswith("UTM_"):
                for (sx0, sx1, sy0, sy1, sz0, sz1) in SCUPPERS[hnum]:
                    bool_cut_box(o, sx0, sx1, sy0, sy1, sz0, sz1)
                add_door_trim_and_scupper_troughs(o, hnum)
            elif hnum == "02":
                # Add landing platform to UTM collider so player stands safely at top of gallery ladder!
                bm = bmesh.new()
                bm.from_mesh(o.data)
                uv = bm.loops.layers.uv.verify()
                add_box_bm(bm, 3.30, 4.05, -0.95, 0.34, 2.30, 2.46, 0, uv)
                bm.to_mesh(o.data)
                bm.free()
                o.data.update()

            if "_LOD0" in o.name:
                lod0 = o
                zs = [v.co.z for v in o.data.vertices]
                print(f"  LOD0 polys={len(o.data.polygons)} Z=[{min(zs):.2f}, {max(zs):.2f}]")

    bpy.ops.object.select_all(action='DESELECT')
    for o in export_objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = lod0
    bpy.ops.export_scene.fbx(
        filepath=dst,
        use_selection=True,
        object_types={'MESH'},
        use_mesh_modifiers=False,
        mesh_smooth_type='EDGE',
        add_leaf_bones=False,
        bake_anim=False,
        path_mode='AUTO',
    )
    print(f"  EXPORTED {os.path.basename(dst)}")

print("OVERHAUL_V3_DONE")
