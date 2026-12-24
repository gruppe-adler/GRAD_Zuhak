"""
Split, clean, UV-preserving decimate, and rig all 6 authentic ethnic garments from the Tripo
reference FBX into game-ready Enfusion assets:
  1. Bamiyan_Cloth_Perahan_Cream  (6 bones: root + torso_1..3 + sleeve_L/R)
  2. Bamiyan_Cloth_Shawl_Brown    (4 bones: root + torso_1..3)
  3. Bamiyan_Cloth_Dress_Kuchi    (6 bones: root + torso_1..3 + sleeve_L/R)
  4. Bamiyan_Cloth_Rug_Red        (4 bones: root + torso_1..3)
  5. Bamiyan_Cloth_Dupatta_Blue   (4 bones: root + torso_1..3)
  6. Bamiyan_Cloth_Shawl_Striped  (4 bones: root + torso_1..3)

Preserves original 4K Tripo UVs (ZERO cage-baking, ZERO black ray-miss triangles), scales to
real-world human proportions, aligns pivot (0,0,0) to the clothespin-rope grip line, removes
inter-garment rope stubs, generates LOD0/LOD1/LOD2 + UBX FireGeo collider, and renders
lineup + 40 cm close-up verification views.
"""

import bpy
import bmesh
import math
import os
import numpy as np
from mathutils import Vector, Matrix

TRIPO_FBX = r"C:\Users\nomisum\Downloads\ethnic clothing 3d model\tripo_convert_5d0b02fc-bdac-47cd-956b-25965498be1e.fbx"
FBM_DIR = r"C:\Users\nomisum\Downloads\ethnic clothing 3d model\tripo_convert_5d0b02fc-bdac-47cd-956b-25965498be1e.fbm"
OUT_DIR = r"C:\Users\nomisum\.gemini\antigravity\brain\6c785114-7254-4a19-9998-b8728c631b9e\scratch\tripo_out"
RENDER_DIR = r"C:\Users\nomisum\.gemini\antigravity\brain\6c785114-7254-4a19-9998-b8728c631b9e\scratch\tripo_renders"

# Real-world scale factor (0.285m Tripo shirt height -> ~0.98m real-world perahan height)
SCALE = 3.45

# Exact X slices in Tripo world space (tightened to eliminate neighbor slivers!)
SPECS = [
    dict(name="Bamiyan_Cloth_Perahan_Cream", x0=-0.465, x1=-0.254, has_sleeves=True,  sl_y=0.22),
    dict(name="Bamiyan_Cloth_Shawl_Brown",   x0=-0.244, x1=-0.092, has_sleeves=False, sl_y=0.0),
    dict(name="Bamiyan_Cloth_Dress_Kuchi",   x0=-0.084, x1= 0.102, has_sleeves=True,  sl_y=0.20),
    dict(name="Bamiyan_Cloth_Rug_Red",       x0= 0.108, x1= 0.268, has_sleeves=False, sl_y=0.0),
    dict(name="Bamiyan_Cloth_Dupatta_Blue",  x0= 0.278, x1= 0.372, has_sleeves=False, sl_y=0.0),
    dict(name="Bamiyan_Cloth_Shawl_Striped", x0= 0.379, x1= 0.468, has_sleeves=False, sl_y=0.0),
]


def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def extract_garment_slice(src_obj, x0, x1, name):
    """Duplicate source mesh, keep only faces inside [x0, x1], trim protruding rope stubs,
    center pivot at the clothespin rope grip line, scale to real-world size, and rotate +90 deg Z
    so garment width runs along Blender +Y (Enfusion +Z rope axis)."""
    dup = src_obj.copy()
    dup.data = src_obj.data.copy()
    dup.name = f"{name}_LOD0"
    dup.data.name = f"{name}_LOD0"
    bpy.context.scene.collection.objects.link(dup)

    # Apply source world transform to vertices
    bm = bmesh.new()
    bm.from_mesh(dup.data)
    mw = dup.matrix_world
    bmesh.ops.transform(bm, matrix=mw, verts=bm.verts)
    dup.matrix_world = Matrix.Identity(4)

    # 1. Delete vertices outside [x0, x1]
    to_del = [v for v in bm.verts if v.co.x < x0 or v.co.x > x1]
    bmesh.ops.delete(bm, geom=to_del, context='VERTS')

    # 2. Measure body X bounds (below rope zone z < 0.29) and exact clothespin-rope Z height
    body_xs = [v.co.x for v in bm.verts if v.co.z < 0.29]
    if not body_xs:
        bm.free()
        return None
    bx0 = min(body_xs)
    bx1 = max(body_xs)
    z_max = max(v.co.z for v in bm.verts)
    # Clothespins protrude ~0.024 Tripo units above the rope line -> rope sits right at z_max - 0.024
    z_rope = z_max - 0.024

    # 3. Trim horizontal rope stubs sticking out past the garment shoulders/edges near z_rope
    #    Also trim any thin rope bridge above the neckline (y near 0, z near z_rope)
    top_xs = [v.co.x for v in bm.verts if (z_rope - 0.035) < v.co.z < (z_rope - 0.008)]
    tx0 = min(top_xs) if top_xs else bx0
    tx1 = max(top_xs) if top_xs else bx1
    stub_del = [
        v for v in bm.verts
        if abs(v.co.z - z_rope) < 0.015 and (v.co.x < tx0 - 0.003 or v.co.x > tx1 + 0.003)
    ]
    if stub_del:
        bmesh.ops.delete(bm, geom=stub_del, context='VERTS')

    # Keep only the main connected garment mesh (removes any tiny floating cut fragments)
    # Use simple BFS over faces/verts to find largest island
    visited = set()
    best_island = []
    for v in bm.verts:
        if v in visited:
            continue
        island = []
        stack = [v]
        visited.add(v)
        while stack:
            cur = stack.pop()
            island.append(cur)
            for e in cur.link_edges:
                nb = e.other_vert(cur)
                if nb not in visited:
                    visited.add(nb)
                    stack.append(nb)
        if len(island) > len(best_island):
            best_island = island
    keep_set = set(best_island)
    frag_del = [v for v in bm.verts if v not in keep_set]
    if frag_del:
        bmesh.ops.delete(bm, geom=frag_del, context='VERTS')

    # 4. Compute garment center X/Y and transform:
    #    - translate (-cx, -cy, -z_rope) so (0,0,0) is right on the rope grip line
    #    - scale by SCALE to real-world meters
    #    - rotate +90 deg around Z so garment width runs along Blender +Y (Enfusion +Z rope axis)
    #      and front faces Blender +X (Enfusion +X)
    cx = 0.5 * (bx0 + bx1)
    ys = [v.co.y for v in bm.verts]
    cy = float(np.median(ys))

    m_trans = Matrix.Translation((-cx, -cy, -z_rope))
    m_scale = Matrix.Scale(SCALE, 4)
    m_rot = Matrix.Rotation(math.pi * 0.5, 4, 'Z')
    xform = m_rot @ m_scale @ m_trans
    bmesh.ops.transform(bm, matrix=xform, verts=bm.verts)

    bm.to_mesh(dup.data)
    bm.free()
    dup.data.update()
    return dup


def decimate_preserving_uv(obj, target_tris):
    cur_tris = len(obj.data.polygons)
    if cur_tris > target_tris:
        ratio = max(0.0005, min(1.0, target_tris / float(cur_tris)))
        mod = obj.modifiers.new("Decimate", 'DECIMATE')
        mod.decimate_type = 'COLLAPSE'
        mod.delimit = {'UV'}
        mod.ratio = ratio
        mod.use_collapse_triangulate = True
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier="Decimate")
    # Smooth shading for soft organic cloth folds (no faceted triangles)
    for p in obj.data.polygons:
        p.use_smooth = True
    obj.data.update()


def make_lod(src, name, target_tris):
    dup = src.copy()
    dup.data = src.data.copy()
    dup.name = name
    dup.data.name = name
    bpy.context.scene.collection.objects.link(dup)
    decimate_preserving_uv(dup, target_tris)
    return dup


def make_box(name, center, size):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x = v.co.x * size[0] + center[0]
        v.co.y = v.co.y * size[1] + center[1]
        v.co.z = v.co.z * size[2] + center[2]
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    mod = obj.modifiers.new("Triangulate", 'TRIANGULATE')
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier="Triangulate")
    return obj


def rig_garment(objs, name, height, has_sleeves=False, sl_y=0.22):
    arm_data = bpy.data.armatures.new(f"{name}_Armature")
    arm_obj = bpy.data.objects.new("Armature", arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm_data.edit_bones

    def make_bone(bname, head, tail, parent=None):
        b = eb.new(bname)
        b.head = Vector(head)
        b.tail = Vector(tail)
        b.roll = 0.0
        if parent:
            b.parent = parent
            b.use_connect = False
        return b

    z1 = -height * 0.11
    z2 = -height * 0.40
    z3 = -height * 0.70
    z4 = -height * 1.00

    b_root = make_bone("root", (0, 0, 0), (0, 0, z1))
    b_t1 = make_bone("torso_1", (0, 0, z1), (0, 0, z2), b_root)
    b_t2 = make_bone("torso_2", (0, 0, z2), (0, 0, z3), b_t1)
    b_t3 = make_bone("torso_3", (0, 0, z3), (0, 0, z4), b_t2)

    bone_names = ["root", "torso_1", "torso_2", "torso_3"]
    if has_sleeves:
        make_bone("sleeve_L", (0, -sl_y, -0.07), (0, -(sl_y + 0.11), -height * 0.58), b_root)
        make_bone("sleeve_R", (0,  sl_y, -0.07), (0,  (sl_y + 0.11), -height * 0.58), b_root)
        bone_names.extend(["sleeve_L", "sleeve_R"])

    bpy.ops.object.mode_set(mode='OBJECT')

    for obj in objs:
        vgs = {bn: obj.vertex_groups.new(name=bn) for bn in bone_names}
        for v in obj.data.vertices:
            y, z = v.co.y, v.co.z
            if z >= -0.045:
                vgs["root"].add([v.index], 1.0, 'REPLACE')
                continue

            d = -z
            t = max(0.0, min(1.0, d / height))
            w_root = 1.0 - smoothstep(0.05, 0.20, t)
            w_t1 = smoothstep(0.05, 0.20, t) * (1.0 - smoothstep(0.32, 0.50, t))
            w_t2 = smoothstep(0.32, 0.50, t) * (1.0 - smoothstep(0.62, 0.80, t))
            w_t3 = smoothstep(0.62, 0.80, t)

            if has_sleeves:
                sb = smoothstep(sl_y - 0.02, sl_y + 0.04, abs(y)) * smoothstep(-0.04, -0.14, z) * (1.0 - smoothstep(-height * 0.62, -height * 0.74, z))
                ts = 1.0 - sb
                weights = {
                    "root": w_root * ts + sb * (1.0 - smoothstep(0.05, 0.22, t)),
                    "torso_1": w_t1 * ts,
                    "torso_2": w_t2 * ts,
                    "torso_3": w_t3 * ts,
                    "sleeve_L": (sb * smoothstep(0.05, 0.22, t)) if y < 0 else 0.0,
                    "sleeve_R": (sb * smoothstep(0.05, 0.22, t)) if y >= 0 else 0.0,
                }
            else:
                weights = {"root": w_root, "torso_1": w_t1, "torso_2": w_t2, "torso_3": w_t3}

            top4 = sorted(((bn, w) for bn, w in weights.items() if w > 1e-4), key=lambda kv: -kv[1])[:4]
            tot = sum(w for _, w in top4)
            if tot <= 1e-5:
                vgs["root"].add([v.index], 1.0, 'REPLACE')
            else:
                for bn, w in top4:
                    vgs[bn].add([v.index], w / tot, 'REPLACE')

        obj.parent = arm_obj
        mod = obj.modifiers.new("Armature", 'ARMATURE')
        mod.object = arm_obj

    return arm_obj


def export_fbx(objs, path):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.fbx(
        filepath=path,
        use_selection=True,
        object_types={'ARMATURE', 'MESH'},
        use_mesh_modifiers=False,
        mesh_smooth_type='EDGE',
        add_leaf_bones=False,
        bake_anim=False,
        path_mode='AUTO',
    )


def make_preview_mat(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.88
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bc = nt.nodes.new("ShaderNodeTexImage")
    bc.image = bpy.data.images.load(os.path.join(FBM_DIR, "ethnic_clothing_3d_model_basecolor.jpg"), check_existing=True)
    nt.links.new(bc.outputs["Color"], bsdf.inputs["Base Color"])

    nm = nt.nodes.new("ShaderNodeTexImage")
    nm.image = bpy.data.images.load(os.path.join(FBM_DIR, "ethnic_clothing_3d_model_normal.jpg"), check_existing=True)
    nm.image.colorspace_settings.name = 'Non-Color'
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 0.75
    nt.links.new(nm.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(RENDER_DIR, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)

    print("Importing Tripo FBX...")
    bpy.ops.import_scene.fbx(filepath=TRIPO_FBX)
    src = [o for o in bpy.context.scene.objects if o.type == 'MESH'][0]

    preview_lod0s = []

    for spec in SPECS:
        name = spec["name"]
        lod0 = extract_garment_slice(src, spec["x0"], spec["x1"], name)
        if not lod0:
            print(f"SKIP {name}: empty")
            continue

        # Assign clean named material matching Enfusion .xob.meta SourceMaterial
        mat = make_preview_mat(name)
        lod0.data.materials.clear()
        lod0.data.materials.append(mat)

        # UV-preserving collapse decimate with UV seam delimiting + smooth shading
        decimate_preserving_uv(lod0, 11000)
        lod1 = make_lod(lod0, f"{name}_LOD1", 3200)
        lod2 = make_lod(lod0, f"{name}_LOD2", 950)

        zs = [v.co.z for v in lod0.data.vertices]
        ys = [v.co.y for v in lod0.data.vertices]
        height = max(0.55, -min(zs))
        width = max(0.28, max(ys) - min(ys))

        fire_col = make_box(f"UBX_{name}", center=(0.0, 0.0, -height * 0.48), size=(0.10, width * 0.92, height * 0.92))
        arm = rig_garment([lod0, lod1, lod2], name, height, has_sleeves=spec["has_sleeves"], sl_y=spec["sl_y"])

        out_fbx = os.path.join(OUT_DIR, f"{name}.fbx")
        export_fbx([arm, lod0, lod1, lod2, fire_col], out_fbx)
        print(f"EXPORTED {name}: w={width:.2f}m h={height:.2f}m | LOD0={len(lod0.data.polygons)} LOD1={len(lod1.data.polygons)} LOD2={len(lod2.data.polygons)}")

        # Keep clean copy of LOD0 for verification render
        p_copy = lod0.copy()
        p_copy.data = lod0.data.copy()
        p_copy.parent = None
        p_copy.modifiers.clear()
        bpy.context.scene.collection.objects.link(p_copy)
        preview_lod0s.append(p_copy)

        # Clean up working objects to keep memory low
        for o in (lod0, lod1, lod2, fire_col, arm):
            bpy.data.objects.remove(o, do_unlink=True)

    # Remove huge 4.94M-tri source before rendering
    bpy.data.objects.remove(src, do_unlink=True)

    # Render full 6-garment lineup + 45 cm first-person close-up
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items.keys() else 'BLENDER_EEVEE'
    scene.render.resolution_x = 1400
    scene.render.resolution_y = 768

    world = bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.36, 0.42, 0.48, 1.0)
        bg.inputs[1].default_value = 1.25

    sun_d = bpy.data.lights.new("Sun", type='SUN')
    sun_d.energy = 3.0
    sun = bpy.data.objects.new("Sun", sun_d)
    scene.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(50), math.radians(20), math.radians(38))

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 45.0
    cam = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    # Lineup along Y
    y_pos = -1.95
    for p in preview_lod0s:
        p.location = (0.0, y_pos, 0.0)
        y_pos += 0.78

    # Reference rope
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=0.006, radius2=0.006, depth=5.2)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi * 0.5, 3, 'X'))
    rme = bpy.data.meshes.new("Rope")
    bm.to_mesh(rme)
    bm.free()
    robj = bpy.data.objects.new("Rope", rme)
    scene.collection.objects.link(robj)

    def aim(pos, target):
        cam.location = Vector(pos)
        cam.rotation_euler = (Vector(target) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()

    # 1. Full 6-garment lineup
    aim((4.8, 0.0, -0.38), (0.0, 0.0, -0.46))
    scene.render.filepath = os.path.join(RENDER_DIR, "tripo_clean_lineup.png")
    bpy.ops.render.render(write_still=True)

    # 2. First-person 45cm close-up on Perahan top (collar, pins, folds)
    aim((0.48, -1.95, -0.10), (0.0, -1.95, -0.16))
    scene.render.filepath = os.path.join(RENDER_DIR, "tripo_closeup_perahan_45cm.png")
    bpy.ops.render.render(write_still=True)

    # 3. First-person 45cm close-up on Kuchi Dress (embroidery, pins, shoulders)
    aim((0.48, -0.39, -0.12), (0.0, -0.39, -0.18))
    scene.render.filepath = os.path.join(RENDER_DIR, "tripo_closeup_dress_45cm.png")
    bpy.ops.render.render(write_still=True)

    print("TRIPO_SPLIT_DONE")


if __name__ == "__main__":
    main()
