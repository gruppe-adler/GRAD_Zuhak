"""Rebuild & rig all 3 Bamiyan_Curtain_*.fbx doorway rug curtains with a NATURAL STRAIGHT-HANGING rest pose
(removing the awkward baked mid-air hourglass pinch!), subtle unique gravity pleats, fabric rod loops,
wooden lintel rod locked 100% to root bone, and 6-bone GZ_HangingClothComponent skinning across all 3 LODs.

Run headless:
  blender --background --factory-startup --python-exit-code 1 --python Docs/blender/rig_bamiyan_curtains.py
"""
import os
import math
import time
import shutil
import bpy
import bmesh
from mathutils import Vector

ADDON = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
ASSETS_DIR = os.path.join(ADDON, "Assets", "Props", "Bamiyan")
TEX_DIR = os.path.join(ASSETS_DIR, "Textures")
SCRATCH = os.path.join(os.path.expanduser("~"), ".gemini", "antigravity", "brain", "6c785114-7254-4a19-9998-b8728c631b9e", "scratch")
OUT_DIR = os.path.join(SCRATCH, "curtain_rig_renders")
os.makedirs(OUT_DIR, exist_ok=True)

# (stem, cloth_width, rod_half_len, height, pleat_phase, pleat_amp)
CURTAINS = [
    ("Bamiyan_Curtain_Hazara_Ochre", 1.32, 0.79, 2.16, 0.0,  0.024),
    ("Bamiyan_Curtain_Kilim_Red",    1.28, 0.78, 2.16, 1.3,  0.028),
    ("Bamiyan_Curtain_Kilim_Teal",   1.26, 0.77, 2.16, 2.5,  0.022),
]


def build_straight_curtain_mesh(name, mat_cloth_name, cloth_w, rod_half, height, phase, amp, nx=26, nz=34):
    """Build a natural straight-hanging kilim doorway curtain with soft gravity pleats + rod loops + wooden rod.
    Zero mid-air hourglass pinch! Clean continuous [0..1] quad UVs."""
    mesh = bpy.data.meshes.new(name)
    mesh.materials.append(bpy.data.materials.new(mat_cloth_name))  # 0
    mesh.materials.append(bpy.data.materials.new("Bamiyan_Wood"))  # 1

    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # 1. Straight-hanging pleated rug panel (Z from -0.055 down to -height, Y from -cloth_w/2 to +cloth_w/2)
    z_top = -0.052
    z_bot = -height
    grid = []
    for iz in range(nz + 1):
        vz = iz / float(nz)  # 0 at top, 1 at bottom hem
        z = z_top + (z_bot - z_top) * vz
        # Gentle vertical pleats that grow softly downward under gravity (zero inward pinch!)
        pleat_env = math.sin(vz * math.pi * 0.85) ** 0.7 * 0.85 + 0.15
        row = []
        for ix in range(nx + 1):
            ux = ix / float(nx)  # 0..1 across width
            y = (ux - 0.5) * cloth_w
            # Natural vertical drape wave (3.5 soft pleats across width + subtle secondary ripple)
            x = (
                math.sin(ux * math.pi * 7.0 + phase) * amp * pleat_env
                + math.sin(ux * math.pi * 13.0 + phase * 1.7 + vz * 1.4) * (amp * 0.25) * vz
            )
            # Subtle organic bottom hem ripple (~1.2 cm)
            z_local = z + math.sin(ux * math.pi * 9.0 + phase) * 0.012 * (vz ** 2)
            row.append(bm.verts.new((x, y, z_local)))
        grid.append(row)

    cloth_faces = []
    for iz in range(nz):
        v0 = 1.0 - (iz / float(nz))
        v1 = 1.0 - ((iz + 1) / float(nz))
        for ix in range(nx):
            u0 = ix / float(nx)
            u1 = (ix + 1) / float(nx)
            f = bm.faces.new((grid[iz][ix], grid[iz][ix + 1], grid[iz + 1][ix + 1], grid[iz + 1][ix]))
            f.material_index = 0
            f.smooth = True
            f.loops[0][uv].uv = (u0, v0)
            f.loops[1][uv].uv = (u1, v0)
            f.loops[2][uv].uv = (u1, v1)
            f.loops[3][uv].uv = (u0, v1)
            cloth_faces.append(f)

    # 2. 7 woven fabric hanging loops wrapping cleanly around the wooden rod (Z = -0.055..+0.022)
    n_loops = 7
    loop_w = 0.044
    for li in range(n_loops):
        t_u = 0.05 + (li / float(n_loops - 1)) * 0.90
        yc = (t_u - 0.5) * cloth_w
        # Semicircular fabric strap wrapping over rod at Z=0 (radius 0.023m)
        prof = []
        for si in range(9):
            a = -0.25 * math.pi + (si / 8.0) * (1.5 * math.pi)
            px = math.cos(a) * 0.024
            pz = -0.010 + math.sin(a) * 0.032
            if si == 0:
                px, pz = 0.014, -0.056
            elif si == 8:
                px, pz = -0.014, -0.056
            prof.append((px, pz))
        rings = []
        for (px, pz) in prof:
            rings.append((bm.verts.new((px, yc - loop_w * 0.5, pz)), bm.verts.new((px, yc + loop_w * 0.5, pz))))
        for si in range(len(rings) - 1):
            f = bm.faces.new((rings[si][0], rings[si][1], rings[si + 1][1], rings[si + 1][0]))
            f.material_index = 0
            f.smooth = True
            for lp in f.loops:
                lp[uv].uv = (t_u, 0.98)
            cloth_faces.append(f)

    # Give the woven kilim panel + rod loops real 0.5 cm (0.005 m) physical thickness!
    bm.normal_update()
    bmesh.ops.solidify(bm, geom=cloth_faces, thickness=0.005)

    # 3. Rough-hewn wooden lintel rod along Y at Z = 0.0 (radius ~0.019m, slightly organic)
    rod_segs = 12
    rod_rings = 10
    r_verts = []
    for ri in range(rod_rings + 1):
        tr = ri / float(rod_rings)
        ry = -rod_half + tr * (2.0 * rod_half)
        ring = []
        for si in range(rod_segs):
            a = 2.0 * math.pi * si / rod_segs
            rad = 0.0185 + 0.0012 * math.sin(tr * 9.0 + a * 2.0)
            ring.append(bm.verts.new((math.cos(a) * rad, ry, math.sin(a) * rad)))
        r_verts.append(ring)
    for ri in range(rod_rings):
        v0 = (ri / float(rod_rings)) * 2.0
        v1 = ((ri + 1) / float(rod_rings)) * 2.0
        for si in range(rod_segs):
            sn = (si + 1) % rod_segs
            f = bm.faces.new((r_verts[ri][si], r_verts[ri][sn], r_verts[ri + 1][sn], r_verts[ri + 1][si]))
            f.material_index = 1
            f.smooth = True
            u0 = si / float(rod_segs)
            u1 = (si + 1) / float(rod_segs)
            f.loops[0][uv].uv = (u0, v0)
            f.loops[1][uv].uv = (u1, v0)
            f.loops[2][uv].uv = (u1, v1)
            f.loops[3][uv].uv = (u0, v1)
    # Rod end caps
    f0 = bm.faces.new(list(reversed(r_verts[0]))); f0.material_index = 1
    f1 = bm.faces.new(r_verts[-1]); f1.material_index = 1
    for f in (f0, f1):
        for lp in f.loops:
            lp[uv].uv = (lp.vert.co.x * 10.0 + 0.5, lp.vert.co.z * 10.0 + 0.5)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(mesh); bm.free()
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def build_curtain_armature(mesh_objs, height):
    arm_data = bpy.data.armatures.new("Armature")
    arm_obj = bpy.data.objects.new("Armature", arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='EDIT')

    eb = arm_data.edit_bones
    b_root = eb.new("root");    b_root.head = (0, 0, 0.0);         b_root.tail = (0, 0, -0.08)
    b_t1 = eb.new("torso_1");   b_t1.parent = b_root; b_t1.head = (0, 0, -0.08); b_t1.tail = (0, 0, -0.76)
    b_t2 = eb.new("torso_2");   b_t2.parent = b_t1;   b_t2.head = (0, 0, -0.76); b_t2.tail = (0, 0, -1.46)
    b_t3 = eb.new("torso_3");   b_t3.parent = b_t2;   b_t3.head = (0, 0, -1.46); b_t3.tail = (0, 0, -height)
    b_sl = eb.new("sleeve_L");  b_sl.parent = b_t2;   b_sl.head = (0, -0.42, -1.25); b_sl.tail = (0, -0.42, -height)
    b_sr = eb.new("sleeve_R");  b_sr.parent = b_t2;   b_sr.head = (0,  0.42, -1.25); b_sr.tail = (0,  0.42, -height)
    bpy.ops.object.mode_set(mode='OBJECT')

    bone_names = ["root", "torso_1", "torso_2", "torso_3", "sleeve_L", "sleeve_R"]
    centers = [-0.04, -0.52, -1.22, -1.92]
    sig = 0.45

    for obj in mesh_objs:
        obj.parent = arm_obj
        mod = obj.modifiers.new("Armature", 'ARMATURE')
        mod.object = arm_obj
        obj.vertex_groups.clear()
        vgs = {n: obj.vertex_groups.new(name=n) for n in bone_names}

        wood_verts = set()
        for p in obj.data.polygons:
            if p.material_index == 1:
                for vi in p.vertices:
                    wood_verts.add(vi)

        for v in obj.data.vertices:
            z = v.co.z
            y = v.co.y
            if v.index in wood_verts or z >= -0.068:
                vgs["root"].add([v.index], 1.0, 'REPLACE')
                continue

            ws = [math.exp(-0.5 * ((z - c) / sig) ** 2) for c in centers]
            if z > -0.20:
                t = max(0.0, min(1.0, (-0.068 - z) / 0.132))
                ws[0] += (1.0 - t) * 2.5

            w_sl = 0.0
            w_sr = 0.0
            if z < -1.10:
                zf = max(0.0, min(1.0, (-1.10 - z) / 0.85))
                if y < -0.18:
                    w_sl = 0.25 * zf * max(0.0, min(1.0, (-0.18 - y) / 0.45))
                elif y > 0.18:
                    w_sr = 0.25 * zf * max(0.0, min(1.0, (y - 0.18) / 0.45))

            ssum = sum(ws) + 1e-6
            sscale = 1.0 - (w_sl + w_sr)
            for name, w in zip(["root", "torso_1", "torso_2", "torso_3"], ws):
                wn = (w / ssum) * sscale
                if wn > 0.005:
                    vgs[name].add([v.index], wn, 'REPLACE')
            if w_sl > 0.005: vgs["sleeve_L"].add([v.index], w_sl, 'REPLACE')
            if w_sr > 0.005: vgs["sleeve_R"].add([v.index], w_sr, 'REPLACE')

    return arm_obj


def make_ubx(name, half_w, height):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * 0.12, v.co.y * (half_w * 2.0), v.co.z * height - height * 0.5))
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    m = bpy.data.meshes.new(name)
    bm.to_mesh(m); bm.free()
    o = bpy.data.objects.new(name, m)
    bpy.context.scene.collection.objects.link(o)
    return o


def rebuild_all_3():
    for (stem, cw, rh, h, phase, amp) in CURTAINS:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        lod0 = build_straight_curtain_mesh(f"{stem}_LOD0", stem, cw, rh, h, phase, amp, nx=26, nz=34)
        lod1 = build_straight_curtain_mesh(f"{stem}_LOD1", stem, cw, rh, h, phase, amp, nx=14, nz=18)
        lod2 = build_straight_curtain_mesh(f"{stem}_LOD2", stem, cw, rh, h, phase, amp, nx=8,  nz=10)
        make_ubx(f"UBX_{stem}", cw * 0.5, h)
        build_curtain_armature([lod0, lod1, lod2], h)

        tmp_fbx = os.path.join(SCRATCH, f"{stem}_straight_rigged.fbx")
        dst_fbx = os.path.join(ASSETS_DIR, f"{stem}.fbx")
        bpy.ops.export_scene.fbx(
            filepath=tmp_fbx,
            use_selection=False,
            apply_scale_options='FBX_SCALE_ALL',
            axis_forward='-Z',
            axis_up='Y',
            add_leaf_bones=False,
            mesh_smooth_type='FACE',
            bake_anim=False,
        )
        for _ in range(5):
            try:
                shutil.copyfile(tmp_fbx, dst_fbx)
                break
            except OSError:
                time.sleep(0.4)
        print(f"REBUILT {stem}: LOD0={len(lod0.data.polygons)} straight natural drape + 6-bone rig")


def render_rest_and_wind():
    stem = "Bamiyan_Curtain_Hazara_Ochre"
    for mode in ("rest", "wind"):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=os.path.join(ASSETS_DIR, f"{stem}.fbx"))
        arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
        lod0 = [o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith("_LOD0")][0]
        for o in list(bpy.data.objects):
            if o.type == 'MESH' and o != lod0:
                bpy.data.objects.remove(o, do_unlink=True)

        if mode == "wind":
            bpy.context.view_layer.objects.active = arm
            bpy.ops.object.mode_set(mode='POSE')
            pb = arm.pose.bones
            pb["torso_1"].rotation_mode = 'XYZ'; pb["torso_1"].rotation_euler = (0.0, math.radians(10.0), 0.0)
            pb["torso_2"].rotation_mode = 'XYZ'; pb["torso_2"].rotation_euler = (0.0, math.radians(16.0), math.radians(4.0))
            pb["torso_3"].rotation_mode = 'XYZ'; pb["torso_3"].rotation_euler = (0.0, math.radians(18.0), math.radians(-5.0))
            pb["sleeve_L"].rotation_mode = 'XYZ'; pb["sleeve_L"].rotation_euler = (0.0, math.radians(12.0), math.radians(5.0))
            pb["sleeve_R"].rotation_mode = 'XYZ'; pb["sleeve_R"].rotation_euler = (0.0, math.radians(-8.0), math.radians(-5.0))
            bpy.ops.object.mode_set(mode='OBJECT')

        mat0 = bpy.data.materials.new("Curtain"); mat0.use_nodes = True
        t0 = mat0.node_tree.nodes.new("ShaderNodeTexImage")
        t0.image = bpy.data.images.load(os.path.join(TEX_DIR, f"{stem}_BCR.tif"))
        mat0.node_tree.links.new(t0.outputs['Color'], mat0.node_tree.nodes["Principled BSDF"].inputs['Base Color'])
        mat0.node_tree.nodes["Principled BSDF"].inputs['Roughness'].default_value = 0.88
        lod0.data.materials[0] = mat0

        mat1 = bpy.data.materials.new("Wood"); mat1.use_nodes = True
        mat1.node_tree.nodes["Principled BSDF"].inputs['Base Color'].default_value = (0.28, 0.20, 0.14, 1.0)
        lod0.data.materials[1] = mat1

        sun_data = bpy.data.lights.new("Sun", 'SUN'); sun_data.energy = 3.5
        sun = bpy.data.objects.new("Sun", sun_data); bpy.context.collection.objects.link(sun)
        sun.rotation_euler = (math.radians(52), math.radians(15), math.radians(-35))

        scene = bpy.context.scene
        scene.world = bpy.data.worlds.new("W"); scene.world.use_nodes = True
        scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.72, 0.76, 0.80, 1.0)
        scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.9

        cam_data = bpy.data.cameras.new("Cam"); cam_data.lens = 50
        cam = bpy.data.objects.new("Cam", cam_data); bpy.context.collection.objects.link(cam)
        if mode == "rest":
            # 35 cm edge-on close-up showing the 0.5 cm woven kilim thickness along the side & bottom hem!
            cam.location = Vector((0.35, -0.95, -1.75))
            cam.rotation_euler = (Vector((0.0, -0.58, -1.85)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
        else:
            cam.location = Vector((2.6, -1.1, -1.05))
            cam.rotation_euler = (Vector((0.0, 0.0, -1.08)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
        scene.camera = cam

        scene.render.engine = 'BLENDER_EEVEE'
        scene.render.resolution_x = 900; scene.render.resolution_y = 900
        scene.render.image_settings.file_format = 'PNG'
        scene.render.filepath = os.path.join(OUT_DIR, f"curtain_straight_{mode}.png")
        bpy.ops.render.render(write_still=True)
    print("CURTAIN_STRAIGHT_DONE")


if __name__ == "__main__":
    rebuild_all_3()
    render_rest_and_wind()
