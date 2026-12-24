"""Process 20 Tripo Studio hanging Afghan clothes & rugs into Enfusion-ready rigged,
destructible clothesline assets (2K BCR + NMO, LOD0/1/2, UBX_ FireGeo collider, 4-bone
GZ_HangingClothComponent armature, intact + torn .emat, .xob.meta, .et prefabs, and
2 populated clothesline showcase prefabs) + render verification sheets!

Run headless:
  blender --background --factory-startup --python-exit-code 1 --python Docs/blender/process_tripo_line20.py
"""
import bpy
import bmesh
import hashlib
import math
import os
import re
import numpy as np
from mathutils import Vector, Matrix

ADDON = r"c:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
RAW_DIR = r"C:\Users\nomisum\.gemini\antigravity\brain\6c785114-7254-4a19-9998-b8728c631b9e\scratch\tripo_line_raw"
OUT_RENDERS = r"C:\Users\nomisum\.gemini\antigravity\brain\6c785114-7254-4a19-9998-b8728c631b9e\scratch\tripo_line20_renders"
os.makedirs(OUT_RENDERS, exist_ok=True)

ASSETS_REL = "Assets/Props/Bamiyan"
TEX_REL = f"{ASSETS_REL}/Textures"
DATA_REL = f"{ASSETS_REL}/Data"
PREF_REL = "Prefabs/Props/Bamiyan"

TORN_A_REF = "{D7E91C428A5B3071}Assets/Props/Bamiyan/Textures/Bamiyan_Cloth_Torn_A.edds"
DETAIL_NMO_REF = "{20B3785DE6A3515C}Assets/Props/Bamiyan/Textures/Bamiyan_RugFabric_NMO.edds"
CLOTH_GM_REF = "{C4D82F195A73E061}Assets/Props/Bamiyan/Data/Bamiyan_Cloth.gamemat"

TMPL_BCR_META = os.path.join(ADDON, "Prefabs", "Rocks", "Cliffs", "_Layers", "CliffLayer_RockPorous_BCR.edds.meta")
TMPL_NMO_META = os.path.join(ADDON, "Prefabs", "Rocks", "Cliffs", "_Layers", "CliffLayer_RockPorous_NMO.edds.meta")

# (stem, target_height_m, wind_weight, stiffness, damping, top_offset_m)
ASSETS = [
    ("Bamiyan_Line_Perahan_White",     1.12, 1.15, 4.5, 1.7, 0.045),
    ("Bamiyan_Line_Perahan_Indigo",    1.12, 1.15, 4.5, 1.7, 0.045),
    ("Bamiyan_Line_Perahan_Olive",     1.10, 1.12, 4.6, 1.7, 0.045),
    ("Bamiyan_Line_Perahan_Slate",     1.12, 1.12, 4.6, 1.7, 0.045),
    ("Bamiyan_Line_Partug_Tan",        1.02, 1.10, 4.8, 1.8, 0.045),
    ("Bamiyan_Line_Partug_Navy",       1.02, 1.10, 4.8, 1.8, 0.045),
    ("Bamiyan_Line_Chapan_Striped",    1.22, 0.85, 5.8, 2.1, 0.045),
    ("Bamiyan_Line_Waskat_Brown",      0.74, 0.90, 6.2, 2.2, 0.045),
    ("Bamiyan_Line_Kuchi_Emerald",     1.22, 1.05, 4.8, 1.8, 0.045),
    ("Bamiyan_Line_Kuchi_Saffron",     1.20, 1.05, 4.8, 1.8, 0.045),
    ("Bamiyan_Line_Child_Terracotta",  0.76, 1.25, 4.2, 1.6, 0.045),
    ("Bamiyan_Line_Burqa_SkyBlue",     1.26, 1.35, 3.8, 1.5, 0.025),
    ("Bamiyan_Line_Kilim_Crimson",     1.08, 0.65, 6.8, 2.5, 0.020),
    ("Bamiyan_Line_Kilim_Ochre",       1.06, 0.65, 6.8, 2.5, 0.020),
    ("Bamiyan_Line_Kilim_Indigo",      1.12, 0.68, 6.6, 2.4, 0.020),
    ("Bamiyan_Line_Carpet_Brown",      1.04, 0.58, 7.2, 2.6, 0.020),
    ("Bamiyan_Line_Patu_Camel",        1.14, 0.80, 5.8, 2.1, 0.020),
    ("Bamiyan_Line_Patu_Charcoal",     1.14, 0.80, 5.8, 2.1, 0.020),
    ("Bamiyan_Line_Dupatta_Saffron",   1.18, 1.40, 3.6, 1.4, 0.020),
    ("Bamiyan_Line_Quilt_Patchwork",   1.06, 0.62, 7.0, 2.5, 0.020),
]


def guid(key: str) -> str:
    return hashlib.md5(("SP_TRIPO_LINE20_" + key).encode("utf-8")).hexdigest()[:16].upper()


def write_text(rel: str, text: str):
    dst = os.path.join(ADDON, *rel.split("/"))
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def write_edds_meta(tmpl_path: str, edds_rel: str):
    with open(tmpl_path, encoding="utf-8") as f:
        t = f.read()
    t = re.sub(r'Name "\{[0-9A-F]+\}[^"]*"', f'Name "{{{guid(edds_rel)}}}{edds_rel}"', t, count=1)
    write_text(edds_rel + ".meta", t)


def make_base_meta(rel: str) -> str:
    return f'''MetaFileClass {{
 Name "{{{guid(rel)}}}{rel}"
 Configurations {{
  BaseResourceClass PC {{
  }}
  BaseResourceClass XBOX_ONE : PC {{
  }}
  BaseResourceClass XBOX_SERIES : PC {{
  }}
  BaseResourceClass PS4 : PC {{
  }}
  BaseResourceClass PS5 : PC {{
  }}
  BaseResourceClass HEADLESS : PC {{
  }}
 }}
}}
'''


def save_np_tif(arr_rgba: np.ndarray, path: str, is_noncolor: bool = False):
    h, w, _ = arr_rgba.shape
    img = bpy.data.images.new("_tmp_save", width=w, height=h, alpha=True)
    if is_noncolor:
        img.colorspace_settings.name = 'Non-Color'
    img.pixels.foreach_set(arr_rgba.astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = 'TIFF'
    img.save()
    bpy.data.images.remove(img)


def img_to_np(img, target=2048):
    if img.size[0] != target or img.size[1] != target:
        img.scale(target, target)
    w, h = img.size[0], img.size[1]
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    return buf.reshape((h, w, 4))


def extract_and_pack_pbr(obj, stem):
    """Extract embedded Tripo PBR textures from the imported material and pack Enfusion BCR + NMO."""
    albedo_img = None
    rough_img = None
    norm_img = None

    for slot in obj.material_slots:
        m = slot.material
        if not m or not m.use_nodes:
            continue
        for n in m.node_tree.nodes:
            if n.type == 'TEX_IMAGE' and n.image:
                nm = n.image.name.lower()
                # Check connected socket on Principled BSDF
                targets = []
                for out_s in n.outputs:
                    for lk in out_s.links:
                        to_n = lk.to_node
                        if to_n.type == 'BSDF_PRINCIPLED':
                            targets.append(lk.to_socket.name.lower())
                        elif to_n.type == 'NORMAL_MAP':
                            targets.append('normal')
                        elif to_n.type in ('SEPARATE_COLOR', 'SEPARATE_RGB'):
                            targets.append('orm')
                if 'base color' in targets or 'albedo' in nm or 'diffuse' in nm or 'basecolor' in nm:
                    albedo_img = n.image
                elif 'normal' in targets or 'normal' in nm:
                    norm_img = n.image
                elif 'roughness' in targets or 'rough' in nm:
                    rough_img = n.image

    # Fallback: first image is usually albedo
    if albedo_img is None:
        for im in bpy.data.images:
            if im.size[0] >= 256:
                albedo_img = im
                break

    size = 2048
    if albedo_img:
        alb = img_to_np(albedo_img, size)
    else:
        alb = np.full((size, size, 4), 0.5, dtype=np.float32)

    if rough_img:
        rgh = img_to_np(rough_img, size)[:, :, 0]
        rgh = np.clip(rgh, 0.72, 0.96)
    else:
        rgh = np.full((size, size), 0.86, dtype=np.float32)

    bcr = np.empty((size, size, 4), dtype=np.float32)
    bcr[:, :, :3] = np.clip(alb[:, :, :3], 0.0, 1.0)
    bcr[:, :, 3] = rgh

    nmo = np.empty((size, size, 4), dtype=np.float32)
    if norm_img:
        nrm = img_to_np(norm_img, size)
        nmo[:, :, 0] = nrm[:, :, 0]
        nmo[:, :, 1] = 1.0 - nrm[:, :, 1]  # DirectX normal Y flip for Enfusion!
    else:
        nmo[:, :, 0] = 0.5
        nmo[:, :, 1] = 0.5
    nmo[:, :, 2] = 0.0   # Cloth metalness = 0
    nmo[:, :, 3] = 1.0   # AO = 1

    bcr_tif = os.path.join(ADDON, *TEX_REL.split("/"), f"{stem}_BCR.tif")
    nmo_tif = os.path.join(ADDON, *TEX_REL.split("/"), f"{stem}_NMO.tif")
    os.makedirs(os.path.dirname(bcr_tif), exist_ok=True)
    save_np_tif(bcr, bcr_tif, is_noncolor=False)
    save_np_tif(nmo, nmo_tif, is_noncolor=True)
    write_edds_meta(TMPL_BCR_META, f"{TEX_REL}/{stem}_BCR.edds")
    write_edds_meta(TMPL_NMO_META, f"{TEX_REL}/{stem}_NMO.edds")
    return bcr_tif


def clean_and_normalize_mesh(obj, target_h, top_offset):
    """Apply transforms, orient width along Blender Y (rope axis), normalize height,
    set z_max = top_offset, remove tiny detached islands, and triangulate."""
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bm = bmesh.new()
    bm.from_mesh(obj.data)

    # Remove tiny detached islands (< 5% of main island)
    visited = set()
    islands = []
    for v in bm.verts:
        if v in visited: continue
        isl = []
        st = [v]; visited.add(v)
        while st:
            cur = st.pop(); isl.append(cur)
            for e in cur.link_edges:
                nb = e.other_vert(cur)
                if nb not in visited:
                    visited.add(nb); st.append(nb)
        islands.append(isl)
    if len(islands) > 1:
        islands.sort(key=len, reverse=True)
        main_n = len(islands[0])
        del_v = [v for isl in islands[1:] if len(isl) < main_n * 0.05 for v in isl]
        if del_v:
            bmesh.ops.delete(bm, geom=del_v, context='VERTS')

    # Measure extents
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    dx, dy, dz = max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)

    # Rotate 90 deg around Z if width is along X instead of Y (rope runs along Blender Y!)
    if dx > dy:
        rot = Matrix.Rotation(math.radians(90.0), 4, 'Z')
        for v in bm.verts:
            v.co = rot @ v.co
        xs = [v.co.x for v in bm.verts]
        ys = [v.co.y for v in bm.verts]
        zs = [v.co.z for v in bm.verts]
        dx, dy, dz = max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)

    # Scale uniformly to target_h and place top edge at z_max = top_offset, centered in X/Y
    scale = target_h / max(dz, 0.01)
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    zmax = max(zs)
    for v in bm.verts:
        v.co.x = (v.co.x - cx) * scale
        v.co.y = (v.co.y - cy) * scale
        v.co.z = (v.co.z - zmax) * scale + top_offset

    # Strip any vertex color layers so Enfusion MatPBRBasic never darkens albedo!
    while bm.loops.layers.color:
        bm.loops.layers.color.remove(bm.loops.layers.color[0])

    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    # Smooth shading
    for p in obj.data.polygons:
        p.use_smooth = True

    zs = [v.co.z for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    xs = [v.co.x for v in obj.data.vertices]
    return (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))


def add_4bone_rig(lods, z_min, stem):
    """Attach the exact 4-bone GZ_HangingClothComponent skeleton (root, torso_1, torso_2, torso_3)
    with smooth normalized vertical skinning weights!"""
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
        if prev:
            b.parent = prev
            b.use_connect = True
        prev = b
    bpy.ops.object.mode_set(mode='OBJECT')

    for obj in lods:
        obj.parent = arm_obj
        mod = obj.modifiers.new("Armature", 'ARMATURE')
        mod.object = arm_obj
        vgs = [obj.vertex_groups.new(name=bn) for bn in bnames]
        # Smooth Gaussian-like vertical weights along Z
        centers = [0.0, -0.25 * h, -0.58 * h, -0.92 * h]
        sig = 0.24 * h
        for v in obj.data.vertices:
            z = v.co.z
            if z >= -0.04:
                vgs[0].add([v.index], 1.0, 'REPLACE')
            else:
                ws = [math.exp(-0.5 * ((z - c) / sig) ** 2) for c in centers]
                s = sum(ws) + 1e-6
                for gi, w in enumerate(ws):
                    if w / s > 0.01:
                        vgs[gi].add([v.index], w / s, 'REPLACE')
    return arm_obj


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
    bm.to_mesh(o.data)
    bm.free()
    for p in o.data.polygons:
        p.use_smooth = True
    return o


def make_ubx_collider(name, bounds):
    x0, x1, y0, y1, z0, z1 = bounds
    # Tight FireGeo bounding box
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
    bm.to_mesh(m)
    bm.free()
    o = bpy.data.objects.new(name, m)
    bpy.context.scene.collection.objects.link(o)
    return o


def write_enfusion_files(stem, wind_w, stiff, damp):
    bcr_r = f"{{{guid(f'{TEX_REL}/{stem}_BCR.edds')}}}{TEX_REL}/{stem}_BCR.edds"
    nmo_r = f"{{{guid(f'{TEX_REL}/{stem}_NMO.edds')}}}{TEX_REL}/{stem}_NMO.edds"

    # 1. Intact .emat + .emat.meta
    emat_rel = f"{DATA_REL}/{stem}.emat"
    emat_body = f'''MatPBRBasic {{
 Color 1 1 1 1
 RoughnessScale 1.05
 CavityFromAO 1
 Cull none
 BCRMap "{bcr_r}"
 NMOMap "{nmo_r}"
 DetailNormalPower 0.30
 DetailNormalMap "{DETAIL_NMO_REF}"
 DetailNormalMapUVTransform MatUVTransform "{{{guid(emat_rel + ":duv")}}}" {{
  TilingU 16
  TilingV 16
 }}
}}
'''
    write_text(emat_rel, emat_body)
    write_text(emat_rel + ".meta", make_base_meta(emat_rel))

    # 2. Torn .emat + .emat.meta (AlphaTest 0.5 with Bamiyan_Cloth_Torn_A.edds)
    torn_rel = f"{DATA_REL}/{stem}_Torn.emat"
    torn_body = f'''MatPBRBasic {{
 Color 1 1 1 1
 RoughnessScale 1.05
 CavityFromAO 1
 Cull none
 AlphaTest 0.5
 BCRMap "{bcr_r}"
 NMOMap "{nmo_r}"
 OpacityMap "{TORN_A_REF}"
 DetailNormalPower 0.30
 DetailNormalMap "{DETAIL_NMO_REF}"
 DetailNormalMapUVTransform MatUVTransform "{{{guid(torn_rel + ":duv")}}}" {{
  TilingU 16
  TilingV 16
 }}
}}
'''
    write_text(torn_rel, torn_body)
    write_text(torn_rel + ".meta", make_base_meta(torn_rel))

    # 3. .xob.meta (ExportSkinning 1, FireGeo Bamiyan_Cloth.gamemat)
    xob_rel = f"{ASSETS_REL}/{stem}.xob"
    emat_ref = f"{{{guid(emat_rel)}}}{emat_rel}"
    torn_ref = f"{{{guid(torn_rel)}}}{torn_rel}"
    xob_meta = f'''MetaFileClass {{
 Name "{{{guid(xob_rel)}}}{xob_rel}"
 Configurations {{
  FBXResourceClass PC {{
   ExportSkinning 1
   MaterialAssigns {{
    MaterialAssignClass "{{{guid(xob_rel + ":ma0")}}}" {{
     SourceMaterial "{stem}"
     AssignedMaterial "{emat_ref}"
    }}
   }}
   MeshParams {{
    MeshParam {stem} {{
    }}
   }}
   GeometryParams {{
    GeometryParam UBX_{stem} {{
     LayerPreset "FireGeo"
     SurfaceProperties {{
      "{CLOTH_GM_REF}"
     }}
     Mass 0
     Margin 0
    }}
   }}
   Common TXOCommonClass "{{{guid(xob_rel + ":pc")}}}" : "{{0877E7C4BB2B2C9A}}Configs/System/ResourceTypes/PC/MeshObjectCommon.conf" {{
   }}
   ApplicationVendor "Blender Foundation"
   ApplicationName "Blender (stable FBX IO)"
   ApplicationVersion "5.3.1"
  }}
  FBXResourceClass XBOX_ONE : PC {{
   Common TXOCommonClass "{{{guid(xob_rel + ":xo")}}}" : "{{9D5B6207F7628CE2}}Configs/System/ResourceTypes/XBOX_ONE/MeshObjectCommon.conf" {{
   }}
  }}
  FBXResourceClass XBOX_SERIES : PC {{
   Common TXOCommonClass "{{{guid(xob_rel + ":xs")}}}" : "{{DD9F02115C764647}}Configs/System/ResourceTypes/XBOX_SERIES/MeshObjectCommon.conf" {{
   }}
  }}
  FBXResourceClass PS4 : PC {{
   Common TXOCommonClass "{{{guid(xob_rel + ":p4")}}}" : "{{53EC476BC921D99A}}Configs/System/ResourceTypes/PS4/MeshObjectCommon.conf" {{
   }}
  }}
  FBXResourceClass PS5 : PC {{
   Common TXOCommonClass "{{{guid(xob_rel + ":p5")}}}" : "{{F62AA8E7B8EA9D26}}Configs/System/ResourceTypes/PS5/MeshObjectCommon.conf" {{
   }}
  }}
  FBXResourceClass HEADLESS : PC {{
   Common TXOCommonClass "{{{guid(xob_rel + ":hl")}}}" : "{{3A5B3356978039E8}}Configs/System/ResourceTypes/HEADLESS/MeshObjectCommon.conf" {{
   }}
  }}
  FBXResourceClass Xbox : PC {{
   Common TXOCommonClass "{{{guid(xob_rel + ":xb")}}}" {{
   }}
  }}
 }}
}}
'''
    write_text(xob_rel + ".meta", xob_meta)

    # 4. .et + .et.meta prefab (compatible with GZ_ClotheslineComponent & GZ_HangingClothComponent!)
    et_rel = f"{PREF_REL}/{stem}.et"
    xob_ref = f"{{{guid(xob_rel)}}}{xob_rel}"
    et_body = f'''GenericEntity {{
 ID "{guid(et_rel + ":root")}"
 components {{
  Hierarchy "{{{guid(et_rel + ":hier")}}}" {{
  }}
  MeshObject "{{{guid(et_rel + ":mesh")}}}" {{
   Object "{xob_ref}"
  }}
  RigidBody "{{{guid(et_rel + ":rb")}}}" {{
   LayerPreset "FireGeo"
   SimState Collision
   ModelGeometry 1
  }}
  GZ_HangingClothComponent "{{{guid(et_rel + ":cloth")}}}" {{
   m_fRopeU -1
   m_fWindWeight {wind_w}
   m_fStiffness {stiff}
   m_fDamping {damp}
   m_sTornMaterial "{torn_ref}"
   m_sTornBackMaterial "{torn_ref}"
   m_sFallenMaterial "{emat_ref}"
   m_fTearHealthRatio 0.65
  }}
  GZ_HangingClothDestructionComponent "{{{guid(et_rel + ":dmg")}}}" {{
   "Additional hit zones" {{
    SCR_HitZone Default {{
     ColliderNames {{
      "UBX_{stem}"
     }}
     MaxHealth 220
     DamageReduction 0
     DamageThreshold 0
    }}
   }}
  }}
  RplComponent "{{{guid(et_rel + ":rpl")}}}" {{
  }}
 }}
}}
'''
    write_text(et_rel, et_body)
    write_text(et_rel + ".meta", make_base_meta(et_rel))


# Process all 20 Tripo FBXs!
bcr_paths = {}
for (stem, tgt_h, wind_w, stiff, damp, top_off) in ASSETS:
    raw_fbx = os.path.join(RAW_DIR, f"{stem}.fbx")
    assert os.path.isfile(raw_fbx), f"Missing {raw_fbx}"

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=raw_fbx)
    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    assert meshes, f"No mesh in {stem}"
    if len(meshes) > 1:
        bpy.ops.object.select_all(action='DESELECT')
        for m in meshes: m.select_set(True)
        bpy.context.view_layer.objects.active = meshes[0]
        bpy.ops.object.join()
    obj = meshes[0]

    # Extract & pack 2K Enfusion BCR + NMO first!
    bcr_paths[stem] = extract_and_pack_pbr(obj, stem)

    # Assign single clean Enfusion material slot named <stem>
    mat = bpy.data.materials.new(stem)
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.material_index = 0

    bounds = clean_and_normalize_mesh(obj, tgt_h, top_off)
    obj.name = f"{stem}_LOD0"

    # Build LOD1 (~30%), LOD2 (~10%), and UBX_ collider
    lod1 = make_decimated_lod(obj, f"{stem}_LOD1", 0.30)
    lod2 = make_decimated_lod(obj, f"{stem}_LOD2", 0.10)
    ubx = make_ubx_collider(f"UBX_{stem}", bounds)
    arm = add_4bone_rig([obj, lod1, lod2], bounds[4], stem)

    # Write .emat, .xob.meta, .et FIRST (Workbench-safe order!)
    write_enfusion_files(stem, wind_w, stiff, damp)

    # Export rigged FBX LAST!
    dst_fbx = os.path.join(ADDON, *ASSETS_REL.split("/"), f"{stem}.fbx")
    bpy.ops.object.select_all(action='DESELECT')
    for o in (arm, obj, lod1, lod2, ubx):
        o.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=dst_fbx,
        use_selection=True,
        object_types={'ARMATURE', 'MESH'},
        use_mesh_modifiers=False,
        mesh_smooth_type='EDGE',
        add_leaf_bones=False,
        bake_anim=False,
        path_mode='AUTO',
    )
    print(f"OK {stem:32s} LOD0={len(obj.data.polygons):5d} LOD1={len(lod1.data.polygons):4d} LOD2={len(lod2.data.polygons):4d} H={bounds[5]-bounds[4]:.2f}m W={bounds[3]-bounds[2]:.2f}m")

# Write 2 ready-to-place populated Clothesline showcase prefabs!
SHOWCASES = [
    ("Bamiyan_Clothesline_Clothes_02", 6.2, [
        ("Bamiyan_Line_Perahan_White", 0.10),
        ("Bamiyan_Line_Kuchi_Emerald", 0.24),
        ("Bamiyan_Line_Partug_Tan", 0.38),
        ("Bamiyan_Line_Chapan_Striped", 0.52),
        ("Bamiyan_Line_Child_Terracotta", 0.65),
        ("Bamiyan_Line_Perahan_Indigo", 0.77),
        ("Bamiyan_Line_Burqa_SkyBlue", 0.90),
    ]),
    ("Bamiyan_Clothesline_Rugs_03", 6.0, [
        ("Bamiyan_Line_Kilim_Crimson", 0.12),
        ("Bamiyan_Line_Patu_Camel", 0.28),
        ("Bamiyan_Line_Kilim_Indigo", 0.44),
        ("Bamiyan_Line_Quilt_Patchwork", 0.60),
        ("Bamiyan_Line_Kilim_Ochre", 0.76),
        ("Bamiyan_Line_Carpet_Brown", 0.90),
    ]),
]

ROPE_MAT_REF = "{E8B3A2914C7D5012}Assets/Props/Bamiyan/Data/Bamiyan_Clothesline_Rope.emat"
for sc_name, span, items in SHOWCASES:
    et_rel = f"{PREF_REL}/{sc_name}.et"
    ch = []
    for idx, (st, u) in enumerate(items):
        p_rel = f"{PREF_REL}/{st}.et"
        p_ref = f"{{{guid(p_rel)}}}{p_rel}"
        z_pos = u * span
        sag = -0.32 * 4.0 * u * (1.0 - u)
        ch.append(
            f'  GenericEntity : "{p_ref}" {{\n'
            f'   ID "{guid(et_rel + f":c{idx}")}"\n'
            f'   coords 0 {sag:.3f} {z_pos:.3f}\n'
            f'  }}'
        )
    body = f'''GenericEntity {{
 ID "{guid(et_rel + ":root")}"
 components {{
  Hierarchy "{{{guid(et_rel + ":hier")}}}" {{
  }}
  GZ_ClotheslineComponent "{{{guid(et_rel + ":line")}}}" {{
   m_vEndOffset 0 0 {span:.1f}
   m_fRopeSag 0.32
   m_sRopeMaterial "{ROPE_MAT_REF}"
  }}
 }}
 {{
{chr(10).join(ch)}
 }}
}}
'''
    write_text(et_rel, body)
    write_text(et_rel + ".meta", make_base_meta(et_rel))
    print(f"SHOWCASE {et_rel}")

# Render 2 contact-sheet lineup renders (10 clothes + 10 rugs/shawls) + 1 close-up (45cm)!
def render_batch(batch_items, out_png, cam_dist=7.2):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x = 1800
    scene.render.resolution_y = 650
    w = bpy.data.worlds.new("W"); scene.world = w
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.20, 0.24, 0.30, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 1.15
    sd = bpy.data.lights.new("Sun", type='SUN'); sd.energy = 3.2
    so = bpy.data.objects.new("Sun", sd); scene.collection.objects.link(so)
    so.rotation_euler = (math.radians(50), math.radians(15), math.radians(-35))

    n = len(batch_items)
    spacing = 0.92
    for i, (stem, *_) in enumerate(batch_items):
        ypos = (i - (n - 1) * 0.5) * spacing
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=os.path.join(ADDON, *ASSETS_REL.split("/"), f"{stem}.fbx"))
        im = bpy.data.images.load(bcr_paths[stem])
        for o in [x for x in bpy.data.objects if x not in before]:
            if o.parent is None:
                o.location.y += ypos
            if o.type == 'MESH':
                if "_LOD0" in o.name:
                    m = o.data.materials[0]
                    nt = m.node_tree; nt.nodes.clear()
                    out = nt.nodes.new("ShaderNodeOutputMaterial")
                    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
                    bsdf.inputs["Roughness"].default_value = 0.86
                    tx = nt.nodes.new("ShaderNodeTexImage"); tx.image = im
                    nt.links.new(tx.outputs["Color"], bsdf.inputs["Base Color"])
                    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
                else:
                    o.hide_render = True
    cam_d = bpy.data.cameras.new("Cam"); cam = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam); scene.camera = cam
    cam_d.lens = 40
    cam.location = Vector((cam_dist, 0.0, -0.55))
    cam.rotation_euler = (Vector((0, 0, -0.55)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    scene.render.filepath = out_png
    bpy.ops.render.render(write_still=True)

    # Also render a 45 cm first-person close-up of item #2 in the batch!
    if "clothes" in out_png:
        scene.render.resolution_x = 1280
        scene.render.resolution_y = 720
        cam_d.lens = 42
        y_focus = (6 - (n - 1) * 0.5) * spacing  # Chapan_Striped
        cam.location = Vector((0.85, y_focus, -0.45))
        cam.rotation_euler = (Vector((0, y_focus, -0.45)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = os.path.join(OUT_RENDERS, "closeup_chapan_45cm.png")
        bpy.ops.render.render(write_still=True)

render_batch(ASSETS[:10], os.path.join(OUT_RENDERS, "lineup_01_10_clothes.png"), cam_dist=9.8)
render_batch(ASSETS[10:], os.path.join(OUT_RENDERS, "lineup_11_20_rugs.png"), cam_dist=9.8)
print("ALL_20_TRIPO_LINE_ASSETS_DONE")
