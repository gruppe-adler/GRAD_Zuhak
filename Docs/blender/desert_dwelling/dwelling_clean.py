"""Cleans the Tripo 'desert cave dwelling' FBX for Enfusion: separates the meshes, packs the AI textures into
the project's BCR / NMO channel layout and exports one FBX per part for recomposing in the Workbench.

  blender --factory-startup -b --python dwelling_clean.py -- <tripo.fbx> <fbm texture folder> <staging out folder> [ratio] [split_angle]

Example:
  blender --factory-startup -b --python dwelling_clean.py -- ^
    "C:/Users/nomisum/Downloads/desert cave dwelling 3d model/tripo_convert_....fbx" ^
    "C:/Users/nomisum/Downloads/desert cave dwelling 3d model/tripo_convert_....fbm" ^
    staging 0.35

What it does, in order:
  1. imports the FBX into an empty scene, reports every object (verts / tris / dims / materials / UV layer)
  2. applies all transforms, joins everything into one mesh, removes doubles and degenerate faces,
     recalculate normals (AI meshes usually have a share flipped)
  3. splits by loose parts (connected components) = the 'separating meshes' step; drops stray micro-parts
     (fewer than MIN_TRIS triangles), optionally decimates every part to `ratio` of its triangles
  4. names the parts DW_01 .. by size (largest first), origin at the base centre of each part's bounding box
     (the pivot you compose on in the Workbench), zero rotation
  5. packs the Tripo maps into Enfusion layout (project rules, Docs/Enfusion_PBR_Quality_Rules.md):
        BCR.RGB = basecolor, BCR.A = roughness
        NMO.R = normal X, NMO.G = 1 - normal Y (DirectX flip; set FLIP_NORMAL_Y = False if Tripo's map is
                already DirectX - check the preview in the Workbench: bumpy-out = correct)
        NMO.B = metallic (this is a rock / adobe model, the map should be near black)
        NMO.A = AO approximation from the basecolor (Tripo ships no AO): blurred luminance, crevices darker.
                NOT a bake - for the big tiling surfaces use the ambientCG sets, they have real AO
  6. exports staging/DW_nn_*.fbx per part (Enfusion import settings like ts_build.py) plus
     staging/manifest.json (dims, tris, pivot of every part); every part carries one material slot 'DW_Atlas'

NOT run yet (2026-12-21): written blind, the FBX (145 MB) cannot be opened outside the user's machine.
Check the console report before trusting the export.
"""
import bpy, bmesh, os, sys, json, struct
import numpy as np
from math import radians
from mathutils import Vector

MIN_TRIS = 24          # loose parts below this are crumbs and go
FLIP_NORMAL_Y = True    # OpenGL -> DirectX; check in the Workbench, bricks must bump OUT
MERGE_DIST = 0.0004     # metres, merge-by-distance before splitting


def log(*a):
    print(*a, flush=True)


# ---------------------------------------------------------------------------------------------------------------------
# textures (BCR / NMO packing, the same TIFF writer as ts_textures.py)

def load_img(path):
    im = bpy.data.images.load(path)
    im.colorspace_settings.name = 'Non-Color'
    w, h = im.size
    px = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(px)
    bpy.data.images.remove(im)
    return np.round(px.reshape(h, w, 4)[::-1] * 255).astype(np.uint8)      # top row first


def tiff(path, rgba):
    h, w = rgba.shape[:2]
    data = rgba.tobytes()
    tags = [(256, 3, 1, w), (257, 3, 1, h), (258, 3, 4, None), (259, 3, 1, 1), (262, 3, 1, 2), (273, 4, 1, None), (277, 3, 1, 4),
            (278, 4, 1, h), (279, 4, 1, len(data)), (284, 3, 1, 1), (338, 3, 1, 2)]
    ifd_at = 8
    bits_at = ifd_at + 2 + 12 * len(tags) + 4
    data_at = bits_at + 8
    out = [b'II', struct.pack('<HI', 42, ifd_at), struct.pack('<H', len(tags))]
    for tag, typ, count, val in tags:
        if tag == 258:
            val = bits_at
        if tag == 273:
            val = data_at
        out.append(struct.pack('<HHII', tag, typ, count, val))
    out += [struct.pack('<I', 0), struct.pack('<4H', 8, 8, 8, 8), data]
    with open(path, 'wb') as f:
        f.write(b''.join(out))


def blur_grey(g, iters=12):
    """Cheap box blur of a uint8 grey map (AO approximation)."""
    a = g.astype(np.float32)
    for _ in range(iters):
        p = np.pad(a, 1, mode='edge')
        a = (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) * 0.25
    return np.clip(a, 0, 255).astype(np.uint8)


def pack_textures(fbm, out):
    pre = [f for f in os.listdir(fbm) if f.endswith('.jpg')]
    base = [f for f in pre if 'basecolor' in f.lower()]
    nor = [f for f in pre if 'normal' in f.lower()]
    rough = [f for f in pre if 'roughness' in f.lower()]
    metal = [f for f in pre if 'metallic' in f.lower() and 'rm' not in f.lower()]
    if not (base and nor and rough):
        log('TEXTURES: need basecolor/normal/roughness jpgs in', fbm, '- got', pre)
        return
    b = load_img(os.path.join(fbm, base[0]))
    n = load_img(os.path.join(fbm, nor[0]))
    r = load_img(os.path.join(fbm, rough[0]))
    m = load_img(os.path.join(fbm, metal[0])) if metal else np.zeros(b.shape, np.uint8)
    if b.shape != n.shape:
        log('TEXTURES: map sizes differ (base %s normal %s) - resample in Blender first' % (b.shape, n.shape))
        return

    bcr = b.copy()
    bcr[..., 3] = r[..., 0]
    nmo = n.copy()
    if FLIP_NORMAL_Y:
        nmo[..., 1] = (255 - nmo[..., 1].astype(np.int16))
    nmo[..., 2] = m[..., 0]
    rgb = b[..., :3].astype(np.int16)
    luma = (rgb[..., 0] * 299 + rgb[..., 1] * 587 + rgb[..., 2] * 114) // 1000
    ao = blur_grey(luma)
    nmo[..., 3] = np.clip(96 + (ao.astype(np.int16) - 128) // 2, 40, 220)    # centred, never full white
    os.makedirs(out, exist_ok=True)
    tiff(os.path.join(out, 'DW_Atlas_BCR.tif'), bcr)
    tiff(os.path.join(out, 'DW_Atlas_NMO.tif'), nmo)
    log('TEXTURES: packed DW_Atlas_BCR / _NMO,', b.shape[1], 'x', b.shape[0])


# ---------------------------------------------------------------------------------------------------------------------
# mesh

def tri_count(ob):
    me = ob.data
    if hasattr(me, 'polygons'):
        return len(me.polygons)
    return 0


def clean_and_split(context, ratio, split_angle=0):
    bpy.ops.object.select_all(action='SELECT')
    meshes = [ob for ob in context.selected_objects if ob.type == 'MESH']
    if not meshes:
        log('MESH: no mesh objects in the FBX')
        return []
    context.view_layer.objects.active = meshes[0]
    bpy.ops.object.join()
    joined = context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.remove_doubles(threshold=MERGE_DIST)
    bpy.ops.mesh.dissolve_degenerate(threshold=MERGE_DIST)
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.mesh.select_all(action='DESELECT')
    if split_angle and split_angle > 0:
        # the Tripo mesh is ONE fused shell: cut along sharp creases so separate(LOOSE) has something to do.
        # 40 deg is a start; retry higher (60) if it stays one part, lower (25) if it shatters.
        bpy.ops.mesh.edges_select_sharp(sharpness=radians(split_angle))
        bpy.ops.mesh.edge_split()
        log('   sharp split at', split_angle, 'deg')
    if ratio and ratio < 1.0:
        mod = joined.modifiers.new('dw_dec', 'DECIMATE')
        mod.ratio = ratio
        bpy.ops.object.mode_set(mode='OBJECT')
        bpy.ops.object.modifier_apply(modifier=mod.name)
        bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.separate(type='LOOSE')
    bpy.ops.object.mode_set(mode='OBJECT')

    parts = [ob for ob in bpy.data.objects if ob.type == 'MESH']
    keep = []
    for ob in parts:
        if tri_count(ob) >= MIN_TRIS:
            keep.append(ob)
        else:
            log('   drop crumb:', ob.name, tri_count(ob), 'tris')
            bpy.data.objects.remove(ob, do_unlink=True)
    keep.sort(key=tri_count, reverse=True)
    return keep


def finish_part(context, ob, idx):
    d = ob.dimensions
    ob.name = 'DW_%02d_%dx%dx%d' % (idx, round(d.x * 100), round(d.y * 100), round(d.z * 100))
    # pivot: base centre of the bounding box (compose on the floor in the Workbench)
    corners = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    px = (min(c.x for c in corners) + max(c.x for c in corners)) / 2
    py = (min(c.y for c in corners) + max(c.y for c in corners)) / 2
    pz = min(c.z for c in corners)
    context.view_layer.objects.active = ob
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='OBJECT')
    cursor = context.scene.cursor
    cursor.location = (px, py, pz)
    bpy.ops.object.origin_set(type='ORIGIN_CURSOR')
    ob.rotation_euler = (0, 0, 0)
    # one known material slot per part, so the install can map FBX slot 'DW_Atlas' -> Assets/.../DW_Atlas.emat
    keep = (ob.data.materials[0] if ob.data.materials else bpy.data.materials.new('DW_Atlas'))
    keep.name = 'DW_Atlas'
    ob.data.materials.clear()
    ob.data.materials.append(keep)
    return ob


def main():
    argv = sys.argv[sys.argv.index('--') + 1:]
    fbx, fbm, stage = argv[0], argv[1], argv[2]
    ratio = float(argv[3]) if len(argv) > 3 else 0.35
    split_angle = float(argv[4]) if len(argv) > 4 else 0.0
    os.makedirs(stage, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    log('IMPORT', fbx)
    bpy.ops.import_scene.fbx(filepath=fbx)
    for ob in bpy.data.objects:
        if ob.type == 'MESH':
            log('   object %-30s %7d tris  %s m  uv:%s' % (ob.name, tri_count(ob),
                tuple(round(v, 2) for v in ob.dimensions), bool(ob.data.uv_layers)))
    log('   materials:', [m.name for m in bpy.data.materials])

    parts = clean_and_split(bpy.context, ratio, split_angle)
    log('SPLIT:', len(parts), 'parts')
    manifest = {}
    for i, ob in enumerate(parts, 1):
        ob = finish_part(bpy.context, ob, i)
        manifest[ob.name] = {'tris': tri_count(ob),
                             'dims': [round(v, 3) for v in ob.dimensions],
                             'origin': [round(v, 3) for v in ob.matrix_world.translation]}
        path = os.path.join(stage, ob.name + '.fbx')
        bpy.ops.object.select_all(action='DESELECT')
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={'MESH'},
                                 use_mesh_modifiers=True, mesh_smooth_type='EDGE', add_leaf_bones=False,
                                 bake_anim=False, path_mode='AUTO')
        log('   export', ob.name, manifest[ob.name]['tris'], 'tris ->', path)

    pack_textures(fbm, os.path.join(stage, 'textures'))
    with open(os.path.join(stage, 'manifest.json'), 'w') as f:
        json.dump(manifest, f, indent=1)
    log('DONE -', len(parts), 'parts, see', stage)


main()
