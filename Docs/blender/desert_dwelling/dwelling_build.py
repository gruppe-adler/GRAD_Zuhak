"""Rebuilds the desert cave dwelling as a CLEAN low-poly model. The Tripo AI mesh (145 MB, 4.3 M tris, one fused
shell) stays what it is: a template. This script imports it at x3 scale as a wireframe reference overlay and
builds the real dwelling next to it from parametric primitives with proper UVs and sharp edges.

  blender --factory-startup -b --python dwelling_build.py -- <tripo.fbx> <staging out folder> [--gui]

What it builds (all sizes in metres, target footprint ~3.0 x 2.1 x 2.5 m = Tripo dims x 3):
  DW_Rock    - entrance arch: half-torus standing in the XZ plane, opening free width 3.0 m
  DW_Adobe   - dome hut: hemisphere r 1.1 m with an arched doorway cut (boolean), sits inside/behind the arch
  DW_Floor   - packed-earth disc r 1.6 m
  DW_Steps   - three flat stones in front of the doorway (one object, 3 boxes)
The reference mesh is imported as 'REF_Tripo', shown wireframe, NEVER exported. In --gui mode Blender stays
open so you can move/scale parts against the overlay, then File/Export manually - or just tweak PARAMS and
rerun headless. Sharp edges are set where curvature breaks so mesh_smooth_type='EDGE' exports correct normals.

Textures: parts carry material slots named after the tiling sets - 'DW_Rock026' for the arch,
'DW_Ground087' for dome / floor / steps (rename the slots in PARAMS if you use other sets; the install
script maps a slot to Assets/Desert/Dwelling/Data/<slot>.emat, so the slot name = tiling folder stem).
"""
import bpy, bmesh, os, sys, json, math
from math import pi
from mathutils import Vector

PARAMS = {
    'scale': 3.0,            # the template mesh is imported at this scale
    'arch_major': 1.5,        # half-torus major radius -> 3.0 m free opening
    'arch_minor': 0.45,       # rock thickness
    'arch_segs': (32, 14),    # (major, minor) resolution
    'dome_r': 1.1,            # hut radius
    'dome_segs': (24, 12),    # (segments, rings)
    'door_w': 0.9, 'door_h': 1.5, 'door_arch_r': 0.45,
    'door_angle': 0,          # radians around Z, 0 = doorway faces +X
    'floor_r': 1.6,
    'slot_rock': 'DW_Rock026',
    'slot_adobe': 'DW_Ground087',
}


def log(*a):
    print(*a, flush=True)


def fresh_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def import_reference(fbx, scale):
    if not fbx or not os.path.exists(fbx):
        log('REFERENCE: no fbx given, building without overlay')
        return None
    bpy.ops.import_scene.fbx(filepath=fbx)
    ref = bpy.context.selected_objects[0]
    ref.name = 'REF_Tripo'
    ref.scale = (scale, scale, scale)
    ref.display_type = 'WIRE'
    ref.hide_render = True
    log('REFERENCE:', ref.name, 'imported at x', scale, '(wire, not exported)')
    return ref


def mat_slot(ob, slot):
    m = bpy.data.materials.get(slot) or bpy.data.materials.new(slot)
    m.name = slot
    if ob.data.materials:
        ob.data.materials[0] = m
    else:
        ob.data.materials.append(m)
    return m


def finish(ob, slot, smooth=True, sharp_angle=None):
    """Pivot at base centre (world positions stay - the parts must keep their assembled place),
    one named material slot, optional sharp edges."""
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.select_all(action='DESELECT')   # origin_set moves EVERY selected object
    ob.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bb = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    cx = (min(v.x for v in bb) + max(v.x for v in bb)) / 2
    cy = (min(v.y for v in bb) + max(v.y for v in bb)) / 2
    cz = min(v.z for v in bb)
    bpy.context.scene.cursor.location = (cx, cy, cz)
    bpy.ops.object.origin_set(type='ORIGIN_CURSOR')
    bpy.context.scene.cursor.location = (0, 0, 0)
    ob.data.materials.clear()
    mat_slot(ob, slot)
    if smooth:
        bpy.ops.object.shade_smooth()
        try:
            bpy.ops.object.shade_auto_smooth(angle=0.6435)   # Blender 4.1+; 37 deg
        except (AttributeError, TypeError):
            pass                                              # older Blender: nothing to do, sharp edges carry it
    if sharp_angle is not None:
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='DESELECT')
        bpy.ops.mesh.edges_select_sharp(sharpness=sharp_angle)
        bpy.ops.mesh.mark_sharp()
        bpy.ops.object.mode_set(mode='OBJECT')
    return ob


def build_arch(p):
    bpy.ops.mesh.primitive_torus_add(major_radius=p['arch_major'], minor_radius=p['arch_minor'],
                                     major_segments=p['arch_segs'][0], minor_segments=p['arch_segs'][1],
                                     location=(0, 0, 0), rotation=(pi / 2, 0, 0))
    ob = bpy.context.active_object
    bpy.ops.object.mode_set(mode='EDIT')
    # keep only the upper half (z >= 0) -> standing arch
    bm = bmesh.from_edit_mesh(ob.data)
    for v in list(bm.verts):
        if v.co.z < 0:
            bm.verts.remove(v)
    bmesh.update_edit_mesh(ob.data)
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.dissolve_degenerate(threshold=1e-6)
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    ob.name = 'DW_Rock'
    return finish(ob, p['slot_rock'])


def build_dome(p):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=p['dome_segs'][0], ring_count=p['dome_segs'][1],
                                         radius=p['dome_r'], location=(0, 0, 0))
    dome = bpy.context.active_object
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(dome.data)
    for v in list(bm.verts):
        if v.co.z < 0:
            bm.verts.remove(v)
    bmesh.update_edit_mesh(dome.data)
    bpy.ops.object.mode_set(mode='OBJECT')

    # door cutter: box + half-cylinder arch, unioned, then subtract from the dome
    w, h, r, a = p['door_w'], p['door_h'], p['door_arch_r'], p['door_angle']
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, h / 4))
    box = bpy.context.active_object
    box.scale = (w, w * 1.2, h / 2)     # reaches into the dome from +X
    box.location = (p['dome_r'] * 0.55 * math.cos(a),
                    p['dome_r'] * 0.55 * math.sin(a), h / 2)
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=r, depth=w * 1.2,
                                        location=(box.location.x, box.location.y, h / 2 + r / 2),
                                        rotation=(pi / 2, 0, 0))
    cyl = bpy.context.active_object
    mod = dome.modifiers.new('dw_door', 'BOOLEAN')
    mod.operation, mod.object = 'DIFFERENCE', box
    bpy.context.view_layer.objects.active = dome
    bpy.ops.object.modifier_apply(modifier=mod.name)
    mod = dome.modifiers.new('dw_door2', 'BOOLEAN')
    mod.operation, mod.object = 'DIFFERENCE', cyl
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(box, do_unlink=True)
    bpy.data.objects.remove(cyl, do_unlink=True)
    dome.name = 'DW_Adobe'
    return finish(dome, p['slot_adobe'], sharp_angle=0.9)   # 51 deg: the boolean rim gets hard normals


def build_floor(p):
    bpy.ops.mesh.primitive_circle_add(vertices=32, radius=p['floor_r'], fill_type='NGON', location=(0, 0, 0.02))
    ob = bpy.context.active_object
    ob.name = 'DW_Floor'
    return finish(ob, p['slot_adobe'], smooth=False)


def build_steps(p):
    """Three flat entrance stones, joined into one object."""
    cubes = []
    for (x, y, w, h) in [(p['dome_r'] + 0.45, 0.0, 0.8, 0.10),
                         (p['dome_r'] + 0.85, 0.35, 0.5, 0.16),
                         (p['dome_r'] + 0.80, -0.30, 0.5, 0.15)]:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, h / 2))
        c = bpy.context.active_object
        c.scale = (w, 0.4, h)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        cubes.append(c)
    bpy.ops.object.select_all(action='DESELECT')
    for c in cubes:
        c.select_set(True)
    bpy.context.view_layer.objects.active = cubes[0]
    bpy.ops.object.join()
    steps = bpy.context.active_object
    steps.name = 'DW_Steps'
    return finish(steps, p['slot_adobe'], smooth=False)


def uvs():
    bpy.ops.object.select_all(action='DESELECT')
    for ob in [o for o in bpy.data.objects if o.type == 'MESH' and o.name.startswith('DW_')]:
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(angle_limit=pi / 4, island_margin=0.05, correct_aspect=True)
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='DESELECT')


def export(stage, parts):
    os.makedirs(stage, exist_ok=True)
    manifest = {}
    for ob in parts:
        bpy.ops.object.select_all(action='DESELECT')
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        path = os.path.join(stage, ob.name + '.fbx')
        bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={'MESH'},
                                 use_mesh_modifiers=True, mesh_smooth_type='EDGE', add_leaf_bones=False,
                                 bake_anim=False, path_mode='AUTO')
        d = ob.dimensions
        manifest[ob.name] = {'tris': len(ob.data.polygons), 'dims': [round(v, 3) for v in d],
                             'origin': [round(v, 3) for v in ob.location],
                             'slots': [m.name for m in ob.data.materials]}
        log('   export', ob.name, manifest[ob.name]['tris'], 'tris ->', path)
    with open(os.path.join(stage, 'manifest.json'), 'w') as f:
        json.dump(manifest, f, indent=1)


def main():
    argv = sys.argv[sys.argv.index('--') + 1:]
    fbx = argv[0] if argv and argv[0].lower() != '--gui' else ''
    stage = argv[1] if len(argv) > 1 and argv[1] != '--gui' else 'staging_build'
    p = PARAMS
    fresh_scene()
    import_reference(fbx, p['scale'])
    parts = [build_arch(p), build_dome(p), build_floor(p), build_steps(p)]
    uvs()
    export(stage, parts)
    log('DONE -', len(parts), 'parts in', stage)
    if '--gui' in argv:
        log('GUI mode: tweak parts against REF_Tripo, then export manually')


main()
