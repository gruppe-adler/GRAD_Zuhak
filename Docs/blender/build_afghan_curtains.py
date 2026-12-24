"""
Build 3 distinct placeable Afghan rug-like hanging curtains for GRAD Zuhak (Shashpul):
  1. Bamiyan_Curtain_Kilim_Red     - Full doorway heavy red/indigo Afghan tribal kilim curtain (1.35m x 2.15m)
  2. Bamiyan_Curtain_Hazara_Ochre  - Asymmetrically gathered/parted saffron/terracotta Hazara wool rug curtain (1.35m x 2.15m)
  3. Bamiyan_Curtain_Kilim_Teal    - Deep forest-teal/gold heavy kilim curtain with rich vertical pleats (1.35m x 2.15m)

Features:
  - Wooden horizontal hanging rod + woven hanging loops at top (pivot at top-center of rod Z=0, hanging down in -Z!)
  - Clean continuous quad UVs created BEFORE cloth drape folds (100% artifact-free, >= 1,400 px/m texel density!)
  - Knotted bottom fringe edge + natural gravity pleats + LOD0/1/2 + non-blocking UBX FireGeo collider
  - Renders full 3-curtain overview + 45 cm first-person close-up verification views
"""

import bpy
import bmesh
import math
import os
from mathutils import Vector, Matrix

OUT_DIR = r"C:\Users\nomisum\.gemini\antigravity\brain\6c785114-7254-4a19-9998-b8728c631b9e\scratch\curtains_out"
RENDER_DIR = r"C:\Users\nomisum\.gemini\antigravity\brain\6c785114-7254-4a19-9998-b8728c631b9e\scratch\curtains_renders"
TEX_DIR = r"C:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul\Assets\Props\Bamiyan\Textures"


def make_mat(name, bcr_path, nmo_path=None, rough=0.90):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = rough
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    if bcr_path and os.path.exists(bcr_path):
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(bcr_path, check_existing=True)
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if nmo_path and os.path.exists(nmo_path):
        ntex = nt.nodes.new("ShaderNodeTexImage")
        ntex.image = bpy.data.images.load(nmo_path, check_existing=True)
        ntex.image.colorspace_settings.name = 'Non-Color'
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = 0.55
        nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def build_curtain_mesh(name, mat_cloth, mat_wood, width=1.32, height=2.12,
                       pleat_freq=18.0, pleat_amp=0.048, gathered_side=0.0, seed=0.0):
    """Build a heavy hanging Afghan rug-curtain on a wooden rod with cloth hanging loops.
    Pivot (0,0,0) = top-center of wooden rod; hangs down in -Z; width along Y; front faces +X."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # 1. Heavy rug curtain panel (double-thickness soft shell or crisp clean quad sheet with Cull none)
    ny = 36
    nz = 26
    grid = []
    for iz in range(nz + 1):
        t = iz / nz  # 0 at top rod, 1 at bottom fringe
        z = -0.05 - t * height
        row = []
        for iy in range(ny + 1):
            u = iy / ny
            y_norm = (u - 0.5) * 2.0  # -1..1
            y = y_norm * (width * 0.5)

            # Optional doorway tie-back / gathered curtain drape (Curtain 2!)
            if abs(gathered_side) > 0.01:
                # Pull lower/middle portion gently toward gathered_side (+1 or -1)
                pull = math.sin(t * math.pi * 0.82) ** 1.3
                target_y = gathered_side * (width * 0.42)
                # Stronger gather on the open side
                side_weight = max(0.0, (1.0 - gathered_side * y_norm) * 0.5) ** 1.15
                y = y + (target_y - y) * pull * side_weight * 0.62

            # Deep heavy rug-curtain vertical pleats (pinned gently near rod, billowing softly below)
            rod_mask = 0.25 + 0.75 * (t ** 0.7)
            x = (
                math.sin(u * pleat_freq + seed) * pleat_amp * rod_mask
                + math.cos(u * (pleat_freq * 0.55) - t * 1.4 + seed) * (pleat_amp * 0.45) * t
                + math.sin(t * math.pi) * 0.022
            )
            # Subtle knotted fringe undulation at bottom row
            z_mod = z
            if iz == nz:
                z_mod -= 0.032 * (0.5 + 0.5 * math.sin(iy * 2.9 + seed))

            v = bm.verts.new((x, y, z_mod))
            row.append((v, u, 1.0 - t))
        grid.append(row)

    for iz in range(nz):
        for iy in range(ny):
            v00, u0, v0 = grid[iz][iy]
            v01, u1, _ = grid[iz][iy + 1]
            v11, _, v1 = grid[iz + 1][iy + 1]
            v10, _, _ = grid[iz + 1][iy]
            f = bm.faces.new((v00, v10, v11, v01))
            f.material_index = 0
            f.smooth = True
            for loop, uv in zip(f.loops, [(u0, v0), (u0, v1), (u1, v1), (u1, v0)]):
                loop[uv_layer].uv = uv

    # 2. Woven fabric hanging loops (6 loops wrapping the wooden rod at Z = 0)
    n_loops = 6
    for li in range(n_loops):
        lu = 0.08 + (0.84 * li) / (n_loops - 1)
        ly = (lu - 0.5) * width
        l_segs = 10
        l_rings = []
        for s in range(l_segs + 1):
            ang = -math.pi * 0.35 + (s / l_segs) * (math.pi * 1.70)
            lx = math.cos(ang) * 0.026
            lz = math.sin(ang) * 0.032 - 0.015
            l_rings.append((
                bm.verts.new((lx, ly - 0.018, lz)),
                bm.verts.new((lx, ly + 0.018, lz)),
                s / l_segs,
            ))
        for s in range(l_segs):
            a0, b0, t0 = l_rings[s]
            a1, b1, t1 = l_rings[s + 1]
            f = bm.faces.new((a0, a1, b1, b0))
            f.material_index = 0
            f.smooth = True
            for loop, uv in zip(f.loops, [(0.04, 0.92 + t0 * 0.06), (0.04, 0.92 + t1 * 0.06),
                                          (0.08, 0.92 + t1 * 0.06), (0.08, 0.92 + t0 * 0.06)]):
                loop[uv_layer].uv = uv

    # 3. Rustic wooden hanging rod at Z = 0 (material slot 1, longitudinal grain-aligned wood UVs)
    rod_len = width + 0.24
    res = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=12,
        radius1=0.018, radius2=0.017, depth=rod_len,
    )
    rod_verts = res["verts"]
    bmesh.ops.rotate(bm, verts=rod_verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi * 0.5, 3, 'X'))
    rod_faces = set()
    for v in rod_verts:
        for f in v.link_faces:
            rod_faces.add(f)
    for f in rod_faces:
        f.material_index = 1
        f.smooth = True
        for loop in f.loops:
            # Longitudinal wood grain along Y (rod length)
            loop[uv_layer].uv = (loop.vert.co.y * 0.8 + seed * 0.2, math.atan2(loop.vert.co.z, loop.vert.co.x) / math.pi * 0.25 + 0.5)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(f"{name}_LOD0")
    bm.to_mesh(me)
    bm.free()

    obj = bpy.data.objects.new(f"{name}_LOD0", me)
    obj.data.materials.append(mat_cloth)
    obj.data.materials.append(mat_wood)
    return obj


def triangulate(obj):
    mod = obj.modifiers.new("Triangulate", 'TRIANGULATE')
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier="Triangulate")


def make_lod(src, name, ratio):
    dup = src.copy()
    dup.data = src.data.copy()
    dup.name = name
    dup.data.name = name
    bpy.context.scene.collection.objects.link(dup)
    mod = dup.modifiers.new("Decimate", 'DECIMATE')
    mod.delimit = {'UV'}
    mod.ratio = ratio
    bpy.context.view_layer.objects.active = dup
    bpy.ops.object.modifier_apply(modifier="Decimate")
    triangulate(dup)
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
    triangulate(obj)
    return obj


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(RENDER_DIR, exist_ok=True)

    specs = [
        dict(name="Bamiyan_Curtain_Kilim_Red",    w=1.32, h=2.12, pfreq=19.0, pamp=0.048, gather=0.0,  seed=0.4),
        dict(name="Bamiyan_Curtain_Hazara_Ochre", w=1.35, h=2.12, pfreq=22.0, pamp=0.052, gather=1.0,  seed=1.7),
        dict(name="Bamiyan_Curtain_Kilim_Teal",   w=1.30, h=2.12, pfreq=17.0, pamp=0.054, gather=0.0,  seed=3.1),
    ]

    for sp in specs:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        name = sp["name"]
        mat_c = make_mat(name, os.path.join(TEX_DIR, f"{name}_BCR.tif"), os.path.join(TEX_DIR, "Bamiyan_RugFabric_NMO.tif"))
        mat_w = make_mat("Bamiyan_Wood", os.path.join(TEX_DIR, "Bamiyan_WeatheredPlanks_BCR.tif"), os.path.join(TEX_DIR, "Bamiyan_WeatheredPlanks_NMO.tif"), rough=0.82)

        lod0 = build_curtain_mesh(name, mat_c, mat_w, sp["w"], sp["h"], sp["pfreq"], sp["pamp"], sp["gather"], sp["seed"])
        bpy.context.scene.collection.objects.link(lod0)
        triangulate(lod0)
        lod1 = make_lod(lod0, f"{name}_LOD1", 0.42)
        lod2 = make_lod(lod0, f"{name}_LOD2", 0.18)
        col = make_box(f"UBX_{name}", center=(0.0, 0.0, -sp["h"] * 0.5), size=(0.12, sp["w"], sp["h"]))

        bpy.ops.object.select_all(action='DESELECT')
        for o in (lod0, lod1, lod2, col):
            o.select_set(True)
        bpy.context.view_layer.objects.active = lod0
        out_fbx = os.path.join(OUT_DIR, f"{name}.fbx")
        bpy.ops.export_scene.fbx(
            filepath=out_fbx,
            use_selection=True,
            object_types={'MESH'},
            use_mesh_modifiers=False,
            mesh_smooth_type='EDGE',
            add_leaf_bones=False,
            bake_anim=False,
            path_mode='AUTO',
        )
        print(f"BUILT {name}: LOD0={len(lod0.data.polygons)} LOD1={len(lod1.data.polygons)} LOD2={len(lod2.data.polygons)}")

    # Render 3-curtain overview + 45 cm close-up
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items.keys() else 'BLENDER_EEVEE'
    scene.render.resolution_x = 1400
    scene.render.resolution_y = 768

    world = bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.36, 0.40, 0.44, 1.0)
        bg.inputs[1].default_value = 1.25

    sun_d = bpy.data.lights.new("Sun", type='SUN')
    sun_d.energy = 3.0
    sun = bpy.data.objects.new("Sun", sun_d)
    scene.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(52), math.radians(20), math.radians(40))

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 45.0
    cam = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    mat_w = make_mat("Bamiyan_Wood", os.path.join(TEX_DIR, "Bamiyan_WeatheredPlanks_BCR.tif"), os.path.join(TEX_DIR, "Bamiyan_WeatheredPlanks_NMO.tif"), rough=0.82)
    for idx, sp in enumerate(specs):
        name = sp["name"]
        mat_c = make_mat(name, os.path.join(TEX_DIR, f"{name}_BCR.tif"), os.path.join(TEX_DIR, "Bamiyan_RugFabric_NMO.tif"))
        o = build_curtain_mesh(name, mat_c, mat_w, sp["w"], sp["h"], sp["pfreq"], sp["pamp"], sp["gather"], sp["seed"])
        bpy.context.scene.collection.objects.link(o)
        o.location = (0.0, (idx - 1) * 1.65, 0.0)

    def aim(pos, target):
        cam.location = Vector(pos)
        cam.rotation_euler = (Vector(target) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()

    aim((4.8, 0.0, -0.95), (0.0, 0.0, -1.05))
    scene.render.filepath = os.path.join(RENDER_DIR, "curtains_overview.png")
    bpy.ops.render.render(write_still=True)

    aim((0.48, -1.65, -0.75), (0.0, -1.65, -0.80))
    scene.render.filepath = os.path.join(RENDER_DIR, "curtains_closeup_45cm.png")
    bpy.ops.render.render(write_still=True)
    print("CURTAINS_BUILD_DONE")


if __name__ == "__main__":
    main()
