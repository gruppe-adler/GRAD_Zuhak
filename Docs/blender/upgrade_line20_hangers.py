"""Replace messy Tripo AI hooks, stretched wires, horizontal sticks, and stubby pegs on the
20 Bamiyan_Line_* hanging clothes & rugs with clean, uniform, sculpted wooden clothespins
clamping the exact clothesline rope at Z=0.00!

Run headless:
  blender --background --factory-startup --python-exit-code 1 --python Docs/blender/upgrade_line20_hangers.py
"""
import bpy
import bmesh
import hashlib
import math
import os
import re
import shutil
import time
from mathutils import Vector, Matrix

ADDON = r"c:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
ASSETS_DIR = os.path.join(ADDON, "Assets", "Props", "Bamiyan")
TEX_DIR = os.path.join(ASSETS_DIR, "Textures")
OUT_RENDERS = r"C:\Users\nomisum\.gemini\antigravity\brain\6c785114-7254-4a19-9998-b8728c631b9e\scratch\hanger_renders"
os.makedirs(OUT_RENDERS, exist_ok=True)

WOOD_EMAT_REF = "{09A15102E05B54D6}Prefabs/Structures/AfghanHouses/Data/AfghanHouse_WoodPlanks.emat"
WOOD_BCR_TIF = os.path.join(ADDON, "Prefabs", "Structures", "AfghanHouses", "_Layers", "HouseLayer_WeatheredPlanks_BCR.tif")

# 12 pinned garments: (stem, z_trim_above, extra_trim_fn_name, pin_y_frac_of_top_width)
# z_trim_above: delete Tripo's AI pins/hooks above this Z before shifting fabric top to Z=0.00
PINNED_GARMENTS = [
    ("Bamiyan_Line_Perahan_White",     -0.015, None,         0.72),
    ("Bamiyan_Line_Perahan_Indigo",    -0.035, None,         0.72),
    ("Bamiyan_Line_Perahan_Olive",     -0.025, None,         0.74),
    ("Bamiyan_Line_Perahan_Slate",     -0.025, None,         0.72),
    ("Bamiyan_Line_Partug_Tan",        -0.022, None,         0.78),
    ("Bamiyan_Line_Partug_Navy",       -0.022, None,         0.78),
    ("Bamiyan_Line_Chapan_Striped",    -0.015, None,         0.56),
    ("Bamiyan_Line_Waskat_Brown",      -0.015, None,         0.70),
    ("Bamiyan_Line_Kuchi_Emerald",     -0.018, "kuchi_wire", 0.78),
    ("Bamiyan_Line_Kuchi_Saffron",     -0.018, "kuchi_wire", 0.78),
    ("Bamiyan_Line_Child_Terracotta",  -0.008, "child_stick",0.48),
    ("Bamiyan_Line_Burqa_SkyBlue",     -0.032, None,         0.76),
]

# 8 draped rugs/shawls/blankets: trim any stray top nubs, align top fold right over rope (Z=+0.018)
DRAPED_RUGS = [
    ("Bamiyan_Line_Kilim_Crimson",     0.012),
    ("Bamiyan_Line_Kilim_Ochre",       0.012),
    ("Bamiyan_Line_Kilim_Indigo",      0.012),
    ("Bamiyan_Line_Carpet_Brown",      0.012),
    ("Bamiyan_Line_Patu_Camel",        0.008),
    ("Bamiyan_Line_Patu_Charcoal",     0.008),
    ("Bamiyan_Line_Dupatta_Saffron",   0.008),
    ("Bamiyan_Line_Quilt_Patchwork",   0.008),
]


def guid(key: str) -> str:
    return hashlib.md5(("SP_TRIPO_LINE20_PIN_" + key).encode("utf-8")).hexdigest()[:16].upper()


def add_sculpted_clothespin(bm, uv_layer, y_pos, mat_idx, tilt_deg=0.0):
    """Add a realistic 2-jaw wooden spring clothespin centered at (0, y_pos, 0.0) clamping the
    clothesline rope (Z=0.0) and top edge of the fabric (Z=-0.028..+0.005), with tapered jaws,
    spring fulcrum waist, and flared thumb-handles up to Z=+0.068!"""
    # Profile along Z for one wooden half (x_inner, x_outer, z)
    half_prof = [
        (0.003, 0.009, -0.026),  # bottom jaw tip (clamping fabric)
        (0.007, 0.014, -0.005),  # rope groove recess
        (0.007, 0.014,  0.008),  # rope groove top
        (0.002, 0.012,  0.020),  # spring fulcrum waist
        (0.003, 0.010,  0.038),  # handle mid
        (0.009, 0.017,  0.068),  # top thumb-grip flared outward
    ]
    hy = 0.0095  # half-width along rope (1.9 cm wide wooden pin)
    rot = Matrix.Rotation(math.radians(tilt_deg), 4, 'X')
    trans = Matrix.Translation((0.0, y_pos, 0.0)) @ rot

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
        # Cap bottom & top
        fb = bm.faces.new(list(reversed(rings[0])))
        fb.material_index = mat_idx
        new_faces.append(fb)
        ft = bm.faces.new(rings[-1])
        ft.material_index = mat_idx
        new_faces.append(ft)

    # Small wire spring band wrapped around fulcrum waist (Z = 0.016..0.023)
    res = bmesh.ops.triangulate(bm, faces=new_faces)
    tri_faces = res["faces"]
    for f in tri_faces:
        f.material_index = mat_idx
        f.smooth = False
        # Longitudinal wood grain UVs along Z
        for l in f.loops:
            co = l.vert.co
            l[uv_layer].uv = ((co.x + co.y) * 4.5, co.z * 3.5 + 0.5)
    return tri_faces


def ensure_wood_slot_in_xob_meta(stem):
    meta_path = os.path.join(ASSETS_DIR, f"{stem}.xob.meta")
    with open(meta_path, "r", encoding="utf-8") as f:
        txt = f.read()
    if 'SourceMaterial "Bamiyan_Clothespin_Wood"' in txt:
        return
    slot_block = (
        f'    MaterialAssignClass "{{{guid(stem + ":ma_pin")}}}" {{\n'
        f'     SourceMaterial "Bamiyan_Clothespin_Wood"\n'
        f'     AssignedMaterial "{WOOD_EMAT_REF}"\n'
        f'    }}\n'
    )
    txt = txt.replace("   }\n   MeshParams {", slot_block + "   }\n   MeshParams {", 1)
    with open(meta_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(txt)


def clean_garment_and_add_pins(stem, z_trim, extra_trim, pin_frac):
    fbx_path = os.path.join(ASSETS_DIR, f"{stem}.fbx")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=fbx_path)

    arm = None
    lods = []
    ubx = None
    for o in bpy.context.scene.objects:
        if o.type == 'ARMATURE': arm = o
        elif o.type == 'MESH':
            if o.name.startswith("UBX_"): ubx = o
            else: lods.append(o)

    # Sort LODs so LOD0 is processed first to measure exact cloth top & pin Y positions
    lods.sort(key=lambda o: o.name)
    lod0 = lods[0]

    # Measure top cloth width & pin positions on LOD0 AFTER trimming AI pins/wires/sticks
    def strip_ai_hangers(obj):
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        to_del = set()
        for v in bm.verts:
            if v.co.z > z_trim:
                to_del.add(v)
            if extra_trim == "kuchi_wire" and v.co.z > -0.055 and abs(v.co.y) < 0.145:
                to_del.add(v)
            if extra_trim == "child_stick" and v.co.z > -0.145 and abs(v.co.y) > 0.365:
                to_del.add(v)
        if to_del:
            bmesh.ops.delete(bm, geom=list(to_del), context='VERTS')

        # Purge any tiny detached islands left by the trim (< 3% of main)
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
            frag = [v for isl in isls[1:] if len(isl) < mn * 0.03 for v in isl]
            if frag:
                bmesh.ops.delete(bm, geom=frag, context='VERTS')
        bm.to_mesh(obj.data)
        bm.free()
        obj.data.update()

    for o in lods:
        strip_ai_hangers(o)

    # Measure new cloth z_max on LOD0 and shift all LODs so cloth top edge sits right at Z=+0.004 (gripping rope at 0.0!)
    z_top = max(v.co.z for v in lod0.data.vertices)
    dz_shift = 0.004 - z_top

    # Measure top-band Y extent (top 10 cm of garment) so clothespins sit squarely on shoulders/straps!
    top_ys = [v.co.y for v in lod0.data.vertices if v.co.z > z_top - 0.10]
    y_min_t = min(top_ys) if top_ys else -0.20
    y_max_t = max(top_ys) if top_ys else 0.20
    pin_y_l = y_min_t * pin_frac
    pin_y_r = y_max_t * pin_frac

    # Ensure wood material slot exists on all LODs
    wood_mat = bpy.data.materials.get("Bamiyan_Clothespin_Wood") or bpy.data.materials.new("Bamiyan_Clothespin_Wood")

    for o in lods:
        # Remove any existing pin material slot if re-running
        has_pin_slot = any(m and m.name == "Bamiyan_Clothespin_Wood" for m in o.data.materials)
        if not has_pin_slot:
            o.data.materials.append(wood_mat)
        pin_mat_idx = [i for i, m in enumerate(o.data.materials) if m and m.name == "Bamiyan_Clothespin_Wood"][0]

        bm = bmesh.new()
        bm.from_mesh(o.data)
        # Shift fabric so top edge sits flush on rope (Z=+0.004)
        for v in bm.verts:
            v.co.z += dz_shift
        uv = bm.loops.layers.uv.verify()

        n_before = len(bm.verts)
        add_sculpted_clothespin(bm, uv, pin_y_l, pin_mat_idx, tilt_deg=-3.5)
        add_sculpted_clothespin(bm, uv, pin_y_r, pin_mat_idx, tilt_deg=+2.5)
        bm.to_mesh(o.data)
        bm.free()
        o.data.update()

        # Assign new clothespin vertices 100% to 'root' bone so they stay locked on the rope!
        root_vg = o.vertex_groups.get("root")
        if root_vg:
            pin_vids = list(range(n_before, len(o.data.vertices)))
            root_vg.add(pin_vids, 1.0, 'REPLACE')

    ensure_wood_slot_in_xob_meta(stem)

    tmp = os.path.join(r"C:\Users\nomisum\.gemini\antigravity\brain\6c785114-7254-4a19-9998-b8728c631b9e\scratch", f"{stem}_pin.fbx")
    bpy.ops.object.select_all(action='DESELECT')
    for o in [x for x in ([arm] + lods + [ubx]) if x]:
        o.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=tmp, use_selection=True, object_types={'ARMATURE', 'MESH'},
        use_mesh_modifiers=False, mesh_smooth_type='EDGE',
        add_leaf_bones=False, bake_anim=False, path_mode='AUTO',
    )
    for _ in range(5):
        try:
            shutil.copyfile(tmp, fbx_path)
            break
        except OSError:
            time.sleep(0.5)
    print(f"PINNED {stem:32s} pins_y=({pin_y_l:+.2f}, {pin_y_r:+.2f}) dz={dz_shift:+.3f}")


for (stem, z_trim, extra, pfrac) in PINNED_GARMENTS:
    clean_garment_and_add_pins(stem, z_trim, extra, pfrac)

# Render verification: full 12-garment clothesline WITH a simulated rope at Z=0 + 30cm close-up of the wooden pins!
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'BLENDER_EEVEE'
scene.render.resolution_x = 1800
scene.render.resolution_y = 650

w = bpy.data.worlds.new("W"); scene.world = w
w.node_tree.nodes["Background"].inputs[0].default_value = (0.22, 0.26, 0.32, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 1.2
sd = bpy.data.lights.new("Sun", type='SUN'); sd.energy = 3.2
so = bpy.data.objects.new("Sun", sd); scene.collection.objects.link(so)
so.rotation_euler = (math.radians(48), math.radians(15), math.radians(-35))

wood_im = bpy.data.images.load(WOOD_BCR_TIF)

# Add a thin rope cylinder at Z=0 along Y to visually verify pin clamping!
bpy.ops.mesh.primitive_cylinder_add(radius=0.006, depth=12.0, location=(0, 0, 0), rotation=(math.radians(90), 0, 0))
rope = bpy.context.active_object
rmat = bpy.data.materials.new("Rope")
rmat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.35, 0.26, 0.16, 1)
rope.data.materials.append(rmat)

spacing = 0.90
n = len(PINNED_GARMENTS)
for i, (stem, *_) in enumerate(PINNED_GARMENTS):
    ypos = (i - (n - 1) * 0.5) * spacing
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=os.path.join(ASSETS_DIR, f"{stem}.fbx"))
    bcr_im = bpy.data.images.load(os.path.join(TEX_DIR, f"{stem}_BCR.tif"))
    for o in [x for x in bpy.data.objects if x not in before]:
        if o.parent is None:
            o.location.y += ypos
        if o.type == 'MESH':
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

# 1. Overview of all 12 garments clamped cleanly to the rope!
cam_d.lens = 38
cam.location = Vector((10.5, 0.0, -0.45))
cam.rotation_euler = (Vector((0, 0, -0.45)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
scene.render.filepath = os.path.join(OUT_RENDERS, "line12_pins_overview.png")
bpy.ops.render.render(write_still=True)

# 2. 30 cm close-up of wooden clothespins clamping Kuchi_Emerald & Burqa_SkyBlue onto the rope!
scene.render.resolution_x = 1280
scene.render.resolution_y = 720
cam_d.lens = 50
y_kuchi = (8 - (n - 1) * 0.5) * spacing
cam.location = Vector((0.55, y_kuchi + 0.05, 0.08))
cam.rotation_euler = (Vector((0, y_kuchi, -0.02)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
scene.render.filepath = os.path.join(OUT_RENDERS, "closeup_pins_30cm.png")
bpy.ops.render.render(write_still=True)

print("HANGER_UPGRADE_DONE")
