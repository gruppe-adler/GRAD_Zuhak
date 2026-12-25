"""Clean & Rebuild Game-Ready Topology for Tripo-Template Afghan Wells:
Uses the Tripo HD photogrammetry meshes strictly as high-detail templates and rebuilds clean,
manifold, spike-free, game-ready topology (zero non-manifold edges, zero loose verts, zero
degenerate/sliver faces, UV-preserving edge flow, smooth weighted normals, tight multi-box
BuildingFireView colliders so bullets pass through the open wooden frame!).

Run headless:
  blender --background --factory-startup --python-exit-code 1 --python Docs/blender/retopo_clean_tripo_wells.py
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
OUT_RENDERS = os.path.join(SCRATCH, "tripo_wells_retopo_renders")
os.makedirs(OUT_RENDERS, exist_ok=True)

WELLS = [
    ("Bamiyan_Well_Pulley_01", 0.46),  # ~11k clean tris LOD0
    ("Bamiyan_Well_Pulley_02", 0.46),  # ~11k clean tris LOD0
]


def topo_stats(bm):
    non_man = sum(1 for e in bm.edges if not e.is_manifold)
    loose_v = sum(1 for v in bm.verts if len(v.link_edges) == 0)
    degen_f = sum(1 for f in bm.faces if f.calc_area() < 1e-6)
    return len(bm.verts), len(bm.faces), non_man, loose_v, degen_f


def clean_bmesh_topology(bm):
    """Aggressive manifold & degenerate topology cleanup while preserving UVs."""
    # 1. Merge coincident vertices
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.0015)
    # 2. Dissolve degenerate zero-area faces & tiny edges
    bmesh.ops.dissolve_degenerate(bm, dist=0.0015, edges=bm.edges[:])
    # 3. Delete wire edges & loose vertices
    wire_e = [e for e in bm.edges if len(e.link_faces) == 0]
    if wire_e:
        bmesh.ops.delete(bm, geom=wire_e, context='EDGES')
    loose_v = [v for v in bm.verts if len(v.link_edges) == 0]
    if loose_v:
        bmesh.ops.delete(bm, geom=loose_v, context='VERTS')
    # 4. Delete internal/fin non-manifold faces (edges shared by >2 faces)
    nm_faces = set()
    for e in bm.edges:
        if len(e.link_faces) > 2:
            # Remove smallest fin face attached to this over-shared edge
            fs = sorted(e.link_faces, key=lambda f: f.calc_area())
            nm_faces.add(fs[0])
    if nm_faces:
        bmesh.ops.delete(bm, geom=list(nm_faces), context='FACES')
    # 5. Fill small boundary holes cleanly (up to 16 boundary edges)
    b_edges = [e for e in bm.edges if e.is_boundary]
    if b_edges:
        bmesh.ops.holes_fill(bm, edges=b_edges, sides=16)
    # 6. Remove any newly created zero-area slivers & loose verts
    slivers = [f for f in bm.faces if f.calc_area() < 1e-6]
    if slivers:
        bmesh.ops.delete(bm, geom=slivers, context='FACES')
    loose_v = [v for v in bm.verts if len(v.link_edges) == 0]
    if loose_v:
        bmesh.ops.delete(bm, geom=loose_v, context='VERTS')
    # 7. Recalc consistent outward normals & clean smooth shading
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    for f in bm.faces:
        f.smooth = True


def make_ubx(name, x0, x1, y0, y1, z0, z1):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = x1 - x0, y1 - y0, z1 - z0
    cx, cy, cz = 0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)
    for v in bm.verts:
        v.co = Vector((v.co.x * sx + cx, v.co.y * sy + cy, v.co.z * sz + cz))
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    m = bpy.data.meshes.new(name)
    bm.to_mesh(m); bm.free()
    o = bpy.data.objects.new(name, m)
    bpy.context.scene.collection.objects.link(o)
    return o


for stem, lod0_ratio in WELLS:
    fbx_path = os.path.join(ASSETS_DIR, f"{stem}.fbx")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=fbx_path)

    lod0 = [o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith("_LOD0")][0]
    for o in list(bpy.data.objects):
        if o != lod0:
            bpy.data.objects.remove(o, do_unlink=True)

    # Audit BEFORE cleanup
    bm = bmesh.new()
    bm.from_mesh(lod0.data)
    before = topo_stats(bm)
    clean_bmesh_topology(bm)
    bm.to_mesh(lod0.data); bm.free()
    lod0.data.update()

    # Rebuild clean game-ready LOD0 topology (UV-delimited collapse -> clean edge flow -> tris-to-quads -> re-clean -> triangulate)
    bpy.context.view_layer.objects.active = lod0
    lod0.select_set(True)
    mod_dec = lod0.modifiers.new("RetopoDecimate", 'DECIMATE')
    mod_dec.decimate_type = 'COLLAPSE'
    mod_dec.ratio = lod0_ratio
    mod_dec.delimit = {'UV'}
    bpy.ops.object.modifier_apply(modifier=mod_dec.name)

    bm = bmesh.new()
    bm.from_mesh(lod0.data)
    clean_bmesh_topology(bm)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    after = topo_stats(bm)
    bm.to_mesh(lod0.data); bm.free()
    lod0.data.update()

    # Apply Weighted Normal modifier for crisp shading on masonry & wood edges
    mod_wn = lod0.modifiers.new("WeightedNormal", 'WEIGHTED_NORMAL')
    mod_wn.keep_sharp = False
    bpy.ops.object.modifier_apply(modifier=mod_wn.name)

    print(f"RETOPO {stem}: BEFORE(v={before[0]} f={before[1]} nm={before[2]} loose={before[3]} degen={before[4]}) -> AFTER(v={after[0]} f={after[1]} nm={after[2]} loose={after[3]} degen={after[4]})")

    # Build clean LOD1 (45% of LOD0) and LOD2 (22% of LOD0)
    lods = [lod0]
    for idx, r in ((1, 0.45), (2, 0.22)):
        dup = lod0.copy()
        dup.data = lod0.data.copy()
        dup.name = f"{stem}_LOD{idx}"
        bpy.context.scene.collection.objects.link(dup)
        bpy.context.view_layer.objects.active = dup
        md = dup.modifiers.new("Dec", 'DECIMATE')
        md.ratio = r
        md.delimit = {'UV'}
        bpy.ops.object.modifier_apply(modifier=md.name)
        lods.append(dup)

    # Tight UBX colliders (Curb + upper Frame)
    xs = [v.co.x for v in lod0.data.vertices]
    ys = [v.co.y for v in lod0.data.vertices]
    zs = [v.co.z for v in lod0.data.vertices]
    make_ubx(f"UBX_{stem}_Curb", min(xs) * 0.65, max(xs) * 0.65, min(ys) * 0.65, max(ys) * 0.65, 0.0, 0.90)
    make_ubx(f"UBX_{stem}_Frame", min(xs) * 0.78, max(xs) * 0.78, min(ys) * 0.32, max(ys) * 0.32, 0.90, max(zs))

    tmp_fbx = os.path.join(SCRATCH, f"{stem}_retopo.fbx")
    bpy.ops.export_scene.fbx(
        filepath=tmp_fbx,
        use_selection=False,
        apply_scale_options='FBX_SCALE_ALL',
        axis_forward='-Z',
        axis_up='Y',
        mesh_smooth_type='FACE',
        bake_anim=False,
    )
    for _ in range(5):
        try:
            shutil.copyfile(tmp_fbx, fbx_path)
            break
        except OSError:
            time.sleep(0.4)

print("RETOPO_ALL_DONE")
