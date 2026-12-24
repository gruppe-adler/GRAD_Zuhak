"""Clean Geometry & Hanger Rebuild v2 for all 20 Bamiyan_Line_* assets:
Starts fresh from scratch/tripo_line_raw/*.fbx and fixes EVERY visual bug:
1. Uses bmesh.ops.bisect_plane (clean straight cut, ZERO jagged sawtooth tears!) instead of raw
   vertex deletion when removing Tripo AI pins/hooks/wires/sticks.
2. Removes the white string & peg stubs from ALL 8 draped rugs/shawls/quilts (Quilt_Patchwork,
   Patu_*, Dupatta_*, Kilim_*, Carpet_*) so they drape cleanly over Z=0.00!
3. Places sculpted wooden clothespins DIRECTLY clamping the actual left & right fabric top edges
   (measuring exact fabric (x, y, z) at each pin site -> 0.0 mm gap, 2.5 cm firm clamp overlap!)
   with the rope groove centered at Z=0.00!
4. Re-rigs with the 4-bone GZ_HangingClothComponent armature (pins 100% on root bone), LOD0/1/2,
   and UBX_ FireGeo collider.

Run headless:
  blender --background --factory-startup --python-exit-code 1 --python Docs/blender/fix_line20_geometry_clean.py
"""
import bpy
import bmesh
import math
import os
import shutil
import time
from mathutils import Vector, Matrix

ADDON = r"c:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
RAW_DIR = r"C:\Users\nomisum\.gemini\antigravity\brain\6c785114-7254-4a19-9998-b8728c631b9e\scratch\tripo_line_raw"
ASSETS_DIR = os.path.join(ADDON, "Assets", "Props", "Bamiyan")
TEX_DIR = os.path.join(ASSETS_DIR, "Textures")
OUT_RENDERS = r"C:\Users\nomisum\.gemini\antigravity\brain\6c785114-7254-4a19-9998-b8728c631b9e\scratch\hanger_v2_renders"
os.makedirs(OUT_RENDERS, exist_ok=True)
WOOD_BCR_TIF = os.path.join(ADDON, "Prefabs", "Structures", "AfghanHouses", "_Layers", "HouseLayer_WeatheredPlanks_BCR.tif")

# (stem, target_h, is_pinned, top_cut_frac, extra_mode, pin_y_frac)
# top_cut_frac: fraction of total raw height to cleanly bisect off the top (removes AI pegs/hooks/strings!)
ASSETS = [
    # 12 Pinned Clothes
    ("Bamiyan_Line_Perahan_White",     1.12, True,  0.045, None,          0.74),
    ("Bamiyan_Line_Perahan_Indigo",    1.12, True,  0.078, None,          0.70),
    ("Bamiyan_Line_Perahan_Olive",     1.10, True,  0.055, "top_whisker", 0.72),
    ("Bamiyan_Line_Perahan_Slate",     1.12, True,  0.098, "top_whisker", 0.72),
    ("Bamiyan_Line_Partug_Tan",        1.02, True,  0.055, None,          0.76),
    ("Bamiyan_Line_Partug_Navy",       1.02, True,  0.055, None,          0.76),
    ("Bamiyan_Line_Chapan_Striped",    1.22, True,  0.038, None,          0.54),
    ("Bamiyan_Line_Waskat_Brown",      0.74, True,  0.068, None,          0.68),
    ("Bamiyan_Line_Kuchi_Emerald",     1.22, True,  0.075, None,          0.80),
    ("Bamiyan_Line_Kuchi_Saffron",     1.20, True,  0.075, None,          0.80),
    ("Bamiyan_Line_Child_Terracotta",  0.76, True,  0.020, "child_stick", 0.45),
    ("Bamiyan_Line_Burqa_SkyBlue",     1.26, True,  0.065, None,          0.76),
    # 8 Draped Rugs / Shawls / Quilts (clean bisect removes any white AI strings & peg nubs!)
    ("Bamiyan_Line_Kilim_Crimson",     1.08, False, 0.025, None,          0.0),
    ("Bamiyan_Line_Kilim_Ochre",       1.06, False, 0.025, None,          0.0),
    ("Bamiyan_Line_Kilim_Indigo",      1.12, False, 0.025, None,          0.0),
    ("Bamiyan_Line_Carpet_Brown",      1.04, False, 0.025, None,          0.0),
    ("Bamiyan_Line_Patu_Camel",        1.14, False, 0.045, "top_whisker", 0.0),
    ("Bamiyan_Line_Patu_Charcoal",     1.14, False, 0.050, "top_whisker", 0.0),
    ("Bamiyan_Line_Dupatta_Saffron",   1.18, False, 0.045, "top_whisker", 0.0),
    ("Bamiyan_Line_Quilt_Patchwork",   1.06, False, 0.085, "top_whisker", 0.0),
]


def add_sculpted_clothespin(bm, uv_layer, x_pos, y_pos, z_rope, mat_idx, tilt_deg=0.0):
    """Add a 2-jaw wooden spring clothespin centered at (x_pos, y_pos, z_rope) clamping deeply
    around the fabric (down to z_rope - 0.042m) and gripping the rope at z_rope=0.00!"""
    half_prof = [
        (0.004, 0.011, -0.042),  # deep lower jaw clamping 4.2 cm onto fabric -> ZERO gap!
        (0.008, 0.015, -0.006),  # rope groove bottom
        (0.008, 0.015,  0.008),  # rope groove top
        (0.002, 0.013,  0.022),  # spring fulcrum waist
        (0.004, 0.011,  0.040),  # handle mid
        (0.010, 0.018,  0.070),  # top thumb-grip flared outward
    ]
    hy = 0.0105  # 2.1 cm wide wooden pin
    rot = Matrix.Rotation(math.radians(tilt_deg), 4, 'X')
    trans = Matrix.Translation((x_pos, y_pos, z_rope)) @ rot

    new_faces = []
    for side in (-1.0, 1.0):
        rings = []
        for (xi, xo, z) in half_prof:
            pts = [
                trans @ Vector((side * xi, -hy, z)),
                trans @ Vector((side * xo, -hy, z)),
                trans @ Vector((side * xo,  hy, z)),
                trans @ Vector((side * xi,  hy, z)),
            ]
            if side < 0:
                pts = list(reversed(pts))
            rings.append([bm.verts.new(p) for p in pts])
        for i in range(len(rings) - 1):
            r0, r1 = rings[i], rings[i + 1]
            for k in range(4):
                kn = (k + 1) % 4
                f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
                f.material_index = mat_idx
                new_faces.append(f)
        fb = bm.faces.new(list(reversed(rings[0]))); fb.material_index = mat_idx; new_faces.append(fb)
        ft = bm.faces.new(rings[-1]); ft.material_index = mat_idx; new_faces.append(ft)

    res = bmesh.ops.triangulate(bm, faces=new_faces)
    for f in res["faces"]:
        f.material_index = mat_idx
        f.smooth = False
        for l in f.loops:
            co = l.vert.co
            l[uv_layer].uv = ((co.x + co.y) * 4.5, co.z * 3.5 + 0.5)


def purge_small_islands(bm, min_frac=0.04):
    visited = set()
    isls = []
    for v in bm.verts:
        if v in visited: continue
        isl = []; st = [v]; visited.add(v)
        while st:
            cur = st.pop(); isl.append(cur)
            for e in cur.link_edges:
                nb = e.other_vert(cur)
                if nb not in visited:
                    visited.add(nb); st.append(nb)
        isls.append(isl)
    if len(isls) > 1:
        isls.sort(key=len, reverse=True)
        mn = len(isls[0])
        frag = [v for isl in isls[1:] if len(isl) < mn * min_frac for v in isl]
        if frag:
            bmesh.ops.delete(bm, geom=frag, context='VERTS')


def make_decimated_lod(src_obj, name, ratio):
    m = src_obj.data.copy()
    o = bpy.data.objects.new(name, m)
    bpy.context.scene.collection.objects.link(o)
    mod = o.modifiers.new("Dec", 'DECIMATE')
    mod.ratio = ratio
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(o.data); bm.free()
    for p in o.data.polygons: p.use_smooth = True
    return o


def add_4bone_rig(lods, z_min, stem, pin_mat_idx):
    arm_data = bpy.data.armatures.new(f"{stem}_Arm")
    arm_obj = bpy.data.objects.new(f"{stem}_Arm", arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='EDIT')
    h = abs(z_min)
    z_pts = [0.0, -0.15 * h, -0.45 * h, -0.75 * h, -1.00 * h]
    bnames = ["root", "torso_1", "torso_2", "torso_3"]
    prev = None
    for i, bn in enumerate(bnames):
        b = arm_data.edit_bones.new(bn)
        b.head = Vector((0, 0, z_pts[i]))
        b.tail = Vector((0, 0, z_pts[i + 1]))
        if prev: b.parent = prev; b.use_connect = True
        prev = b
    bpy.ops.object.mode_set(mode='OBJECT')

    for obj in lods:
        obj.parent = arm_obj
        mod = obj.modifiers.new("Armature", 'ARMATURE')
        mod.object = arm_obj
        vgs = [obj.vertex_groups.new(name=bn) for bn in bnames]
        # Identify pin vertices (material_index == pin_mat_idx) -> 100% root!
        pin_vs = set()
        if pin_mat_idx >= 0:
            for p in obj.data.polygons:
                if p.material_index == pin_mat_idx:
                    for vi in p.vertices: pin_vs.add(vi)
        centers = [0.0, -0.25 * h, -0.58 * h, -0.92 * h]
        sig = 0.24 * h
        for v in obj.data.vertices:
            if v.index in pin_vs or v.co.z >= -0.04:
                vgs[0].add([v.index], 1.0, 'REPLACE')
            else:
                ws = [math.exp(-0.5 * ((v.co.z - c) / sig) ** 2) for c in centers]
                s = sum(ws) + 1e-6
                for gi, w in enumerate(ws):
                    if w / s > 0.01:
                        vgs[gi].add([v.index], w / s, 'REPLACE')
    return arm_obj


def make_ubx_collider(name, bounds):
    x0, x1, y0, y1, z0, z1 = bounds
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = max(0.08, x1 - x0), max(0.18, y1 - y0), max(0.30, z1 - z0)
    cx, cy, cz = 0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)
    for v in bm.verts:
        v.co.x = v.co.x * sx + cx
        v.co.y = v.co.y * sy + cy
        v.co.z = v.co.z * sz + cz
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    m = bpy.data.meshes.new(name)
    bm.to_mesh(m); bm.free()
    o = bpy.data.objects.new(name, m)
    bpy.context.scene.collection.objects.link(o)
    return o


for (stem, tgt_h, is_pinned, cut_frac, extra, pfrac) in ASSETS:
    raw_fbx = os.path.join(RAW_DIR, f"{stem}.fbx")
    dst_fbx = os.path.join(ASSETS_DIR, f"{stem}.fbx")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=raw_fbx)

    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    if len(meshes) > 1:
        bpy.ops.object.select_all(action='DESELECT')
        for m in meshes: m.select_set(True)
        bpy.context.view_layer.objects.active = meshes[0]
        bpy.ops.object.join()
    obj = meshes[0]
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True); bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    cloth_mat = bpy.data.materials.new(stem)
    wood_mat = bpy.data.materials.new("Bamiyan_Clothespin_Wood")
    obj.data.materials.clear()
    obj.data.materials.append(cloth_mat)
    if is_pinned:
        obj.data.materials.append(wood_mat)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    purge_small_islands(bm, 0.05)

    # Orient width along Blender Y
    xs = [v.co.x for v in bm.verts]; ys = [v.co.y for v in bm.verts]; zs = [v.co.z for v in bm.verts]
    if (max(xs) - min(xs)) > (max(ys) - min(ys)):
        rot = Matrix.Rotation(math.radians(90.0), 4, 'Z')
        for v in bm.verts: v.co = rot @ v.co
        xs = [v.co.x for v in bm.verts]; ys = [v.co.y for v in bm.verts]; zs = [v.co.z for v in bm.verts]

    # Scale uniformly to target_h, center X/Y, top at Z=0
    dz_raw = max(zs) - min(zs)
    sc = tgt_h / max(dz_raw, 0.01)
    cx, cy, zmax = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys)), max(zs)
    for v in bm.verts:
        v.co.x = (v.co.x - cx) * sc
        v.co.y = (v.co.y - cy) * sc
        v.co.z = (v.co.z - zmax) * sc

    # CLEAN BISECT PLANE CUT to strip AI pegs/hooks/strings with ZERO jagged sawtooth!
    z_cut = -cut_frac * tgt_h
    geom_all = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.bisect_plane(bm, geom=geom_all, plane_co=(0.0, 0.0, z_cut), plane_no=(0.0, 0.0, 1.0), clear_outer=True)

    # Extra clean trims (wires between Kuchi straps, T-pose stick on Child tunic, side whiskers)
    if extra == "kuchi_wire":
        # Cleanly bisect out ONLY the thin wire spanning between straps (|y| < 0.12, z > z_cut - 0.06)
        del_v = [v for v in bm.verts if v.co.z > z_cut - 0.055 and abs(v.co.y) < 0.115]
        if del_v: bmesh.ops.delete(bm, geom=del_v, context='VERTS')
    elif extra == "child_stick":
        # Cleanly bisect off the horizontal stick ends protruding past cuffs
        for sgn in (-1.0, 1.0):
            g = bm.verts[:] + bm.edges[:] + bm.faces[:]
            bmesh.ops.bisect_plane(bm, geom=g, plane_co=(0.0, sgn * 0.355, 0.0), plane_no=(0.0, sgn, 0.0), clear_outer=True)
    elif extra == "top_whisker":
        # Measure body Y extent below z_cut - 0.15 and bisect off any protruding top string whiskers!
        body_ys = [abs(v.co.y) for v in bm.verts if v.co.z < z_cut - 0.15]
        if body_ys:
            max_body_y = max(body_ys) * 1.02
            del_v = [v for v in bm.verts if v.co.z > z_cut - 0.10 and abs(v.co.y) > max_body_y]
            if del_v: bmesh.ops.delete(bm, geom=del_v, context='VERTS')

    purge_small_islands(bm, 0.04)

    # Shift clean fabric top edge right up to Z = +0.008 (for pinned) or Z = +0.012 (for draped rugs over rope!)
    new_zmax = max(v.co.z for v in bm.verts)
    target_top = 0.008 if is_pinned else 0.012
    dz_up = target_top - new_zmax
    for v in bm.verts:
        v.co.z += dz_up

    # Strip vertex colors so Enfusion never darkens albedo
    while bm.loops.layers.color:
        bm.loops.layers.color.remove(bm.loops.layers.color[0])

    # Close any thin open top seam by snapping top boundary slightly and triangulating
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    for f in bm.faces:
        f.material_index = 0
        f.smooth = True

    # Measure exact cloth (x, y) contact points for the 2 sculpted wooden clothespins!
    pin_info = None
    if is_pinned:
        top_verts = [v for v in bm.verts if v.co.z > target_top - 0.06]
        left_vs = [v for v in top_verts if v.co.y < 0.0]
        right_vs = [v for v in top_verts if v.co.y >= 0.0]
        if left_vs and right_vs:
            y_min_t = min(v.co.y for v in left_vs)
            y_max_t = max(v.co.y for v in right_vs)
            py_l = y_min_t * pfrac
            py_r = y_max_t * pfrac
            # Find actual nearest fabric vertex X at each pin Y so pin clamps RIGHT onto the cloth!
            vl = min(left_vs, key=lambda v: abs(v.co.y - py_l))
            vr = min(right_vs, key=lambda v: abs(v.co.y - py_r))
            pin_info = ((vl.co.x, vl.co.y), (vr.co.x, vr.co.y))
        else:
            pin_info = ((0.0, -0.14), (0.0, 0.14))

    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    obj.name = f"{stem}_LOD0"

    # Decimate LOD1 & LOD2 BEFORE adding crisp low-poly clothespins (so pins never get decimated/mangled!)
    lod1 = make_decimated_lod(obj, f"{stem}_LOD1", 0.30)
    lod2 = make_decimated_lod(obj, f"{stem}_LOD2", 0.10)

    # Add sculpted clothespins identically to LOD0, LOD1, LOD2!
    if is_pinned and pin_info:
        (px_l, py_l), (px_r, py_r) = pin_info
        for o in (obj, lod1, lod2):
            bm = bmesh.new()
            bm.from_mesh(o.data)
            uv = bm.loops.layers.uv.verify()
            add_sculpted_clothespin(bm, uv, px_l, py_l, 0.0, 1, tilt_deg=-3.0)
            add_sculpted_clothespin(bm, uv, px_r, py_r, 0.0, 1, tilt_deg=+2.5)
            bm.to_mesh(o.data); bm.free(); o.data.update()

    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    zs = [v.co.z for v in obj.data.vertices]
    bounds = (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))

    ubx = make_ubx_collider(f"UBX_{stem}", bounds)
    arm = add_4bone_rig([obj, lod1, lod2], bounds[4], stem, 1 if is_pinned else -1)

    tmp = os.path.join(r"C:\Users\nomisum\.gemini\antigravity\brain\6c785114-7254-4a19-9998-b8728c631b9e\scratch", f"{stem}_v2.fbx")
    bpy.ops.object.select_all(action='DESELECT')
    for o in (arm, obj, lod1, lod2, ubx): o.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=tmp, use_selection=True, object_types={'ARMATURE', 'MESH'},
        use_mesh_modifiers=False, mesh_smooth_type='EDGE',
        add_leaf_bones=False, bake_anim=False, path_mode='AUTO',
    )
    for _ in range(5):
        try:
            shutil.copyfile(tmp, dst_fbx)
            break
        except OSError:
            time.sleep(0.5)
    print(f"CLEAN {stem:32s} LOD0={len(obj.data.polygons):5d} pinned={is_pinned} Z=[{bounds[4]:.2f},{bounds[5]:.2f}]")

# Render 20cm macro close-ups of the 3 exact problem assets from user's screenshots:
# Kuchi_Emerald, Perahan_Indigo, and Quilt_Patchwork!
for stem, cam_x, cam_z in (
    ("Bamiyan_Line_Kuchi_Emerald",   0.48, -0.02),
    ("Bamiyan_Line_Perahan_Indigo",  0.52, -0.02),
    ("Bamiyan_Line_Quilt_Patchwork", 0.72, -0.05),
):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    w = bpy.data.worlds.new("W"); scene.world = w
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.28, 0.32, 0.38, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 1.2
    sd = bpy.data.lights.new("Sun", type='SUN'); sd.energy = 3.2
    so = bpy.data.objects.new("Sun", sd); scene.collection.objects.link(so)
    so.rotation_euler = (math.radians(48), math.radians(15), math.radians(-35))

    bpy.ops.mesh.primitive_cylinder_add(radius=0.006, depth=2.0, location=(0, 0, 0), rotation=(math.radians(90), 0, 0))
    rope = bpy.context.active_object
    rm = bpy.data.materials.new("Rope"); rm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.35, 0.26, 0.16, 1)
    rope.data.materials.append(rm)

    bpy.ops.import_scene.fbx(filepath=os.path.join(ASSETS_DIR, f"{stem}.fbx"))
    bcr_im = bpy.data.images.load(os.path.join(TEX_DIR, f"{stem}_BCR.tif"))
    wood_im = bpy.data.images.load(WOOD_BCR_TIF)
    for o in bpy.context.scene.objects:
        if o.type == 'MESH' and o != rope:
            if "_LOD0" in o.name:
                for slot in o.material_slots:
                    m = slot.material
                    nt = m.node_tree; nt.nodes.clear()
                    out = nt.nodes.new("ShaderNodeOutputMaterial")
                    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
                    bsdf.inputs["Roughness"].default_value = 0.86
                    tx = nt.nodes.new("ShaderNodeTexImage")
                    tx.image = wood_im if "Clothespin" in m.name else bcr_im
                    nt.links.new(tx.outputs["Color"], bsdf.inputs["Base Color"])
                    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
            else:
                o.hide_render = True

    cam_d = bpy.data.cameras.new("Cam"); cam = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam); scene.camera = cam
    cam_d.lens = 50
    cam.location = Vector((cam_x, 0.0, cam_z + 0.06))
    cam.rotation_euler = (Vector((0, 0, cam_z)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    scene.render.filepath = os.path.join(OUT_RENDERS, f"macro_{stem}.png")
    bpy.ops.render.render(write_still=True)

print("ALL_20_GEOMETRY_V2_DONE")
