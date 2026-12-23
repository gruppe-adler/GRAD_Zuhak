"""The lamp arms of a room's cable model, without the cable (user rule 2026-12-21: no built-in cable models any more).
TT_Pow_<room> holds the cable, clips, junction boxes, lamp feeds AND the two iron rods that carry each lamp. This keeps
only the rods and writes them as a new FBX with the single slot TT_Sup_Iron (a new file, because removing a slot from an
existing FBX makes the Workbench show a modal dialog).
  blender --factory-startup -b --python-exit-code 1 -P lamp_arms.py -- <TT_Pow_room.fbx> <rooms.json key> <out.fbx>
The arm ends come from staging/rooms/rooms.json ('lamps'), not from the prefab: one Hall_Lake lamp sat 25 cm below its arm.
Check the LAMP lines: every lamp needs 2 arm parts."""
import bpy, bmesh, json, mathutils, os, sys
V = mathutils.Vector
src, key, out = sys.argv[sys.argv.index('--') + 1:]
plan = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'staging', 'rooms', 'rooms.json')))
lamps = [V((x, z, y)) for x, y, z in plan[key]['lamps']]      # engine x, up, z -> Blender x, forward, up
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
bpy.ops.import_scene.fbx(filepath=src)
bpy.context.view_layer.update()
o = [o for o in bpy.data.objects if o.type == 'MESH'][0]
mw = o.matrix_world
iron = [i for i, m in enumerate(o.data.materials) if m.name.startswith('TT_Sup_Iron')][0]
bm = bmesh.new()
bm.from_mesh(o.data)
# loose parts by position (seams split vertices)
at = {}
pos = lambda v: (round(v.co.x, 4), round(v.co.y, 4), round(v.co.z, 4))
for f in bm.faces:
    for v in f.verts:
        at.setdefault(pos(v), []).append(f)
seen, parts = set(), []
for f in bm.faces:
    if f in seen or f.material_index != iron:
        continue
    stack, part = [f], []
    seen.add(f)
    while stack:
        g = stack.pop()
        part.append(g)
        for v in g.verts:
            for h in at[pos(v)]:
                if h not in seen and h.material_index == iron:
                    seen.add(h)
                    stack.append(h)
    parts.append(part)
keep = set()
for n, lamp in enumerate(lamps):
    ends = (lamp + V((0, 0, 0.012)), lamp + V((0, 0, 0.006)))      # upper rod, brace
    mine = []
    for p in parts:
        pts = [mw @ v.co for g in p for v in g.verts]
        near = min((q - e).length for q in pts for e in ends)
        size = max((a - b).length for a in pts[::3] for b in pts[::3])
        if near < 0.09 and size > 0.10:
            mine.append(p)
    print('LAMP', n, [round(c, 2) for c in lamp], 'arm parts', len(mine))
    for p in mine:
        keep.update(p)
bmesh.ops.delete(bm, geom=[f for f in bm.faces if f not in keep], context='FACES')
for f in bm.faces:
    f.material_index = 0
bm.to_mesh(o.data)
bm.free()
mat = o.data.materials[iron]
o.data.materials.clear()
o.data.materials.append(mat)
mat.name = 'TT_Sup_Iron'
o.name = o.data.name = os.path.splitext(os.path.basename(out))[0]
for other in list(bpy.data.objects):
    if other is not o:
        bpy.data.objects.remove(other)
print('RESULT lamps', len(lamps), 'tris', sum(len(p.vertices) - 2 for p in o.data.polygons))
bpy.ops.object.select_all(action='SELECT')
bpy.ops.export_scene.fbx(filepath=out, use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True,
                         mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
