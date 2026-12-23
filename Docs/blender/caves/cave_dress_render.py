"""Review renders of a dressing layer on its bare shell (geometry only, flat colours).
  blender --factory-startup -b --python-exit-code 1 --python cave_dress_render.py -- <shell fbx (shellgen or built)> <dressing fbx (built)> <out folder> [<eye x,y> <look x,y>]
Writes dress_eye.png (1.65 m eye height looking along the room), dress_close_mite.png (45 cm from the biggest collider part = a stalagmite or column),
dress_close_mite.png shows collision parts in orange (the UTM_ mesh of the dressing) so the collider can be judged."""
import bpy, sys, os, math
from mathutils import Vector
from mathutils.bvhtree import BVHTree
a = sys.argv[sys.argv.index('--') + 1:]
shell_f, dress_f, out = a[0], a[1], a[2]
os.makedirs(out, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=shell_f)
shell = [o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('LOD0')]
sh_names = {o.name for o in bpy.data.objects}
bpy.ops.import_scene.fbx(filepath=dress_f)
dress = [o for o in bpy.data.objects if o.type == 'MESH' and o.name not in sh_names and o.name.endswith('LOD0')]
utm = [o for o in bpy.data.objects if o.type == 'MESH' and o.name not in sh_names and o.name.startswith('UTM_')]
for o in bpy.data.objects:
    if o.type == 'MESH' and (o.name.endswith(('LOD1', 'LOD2')) or (o.name.startswith('UTM_') and o not in utm)):
        o.hide_render = True
for o in utm:
    o.hide_render = True


def mat(name, col):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = col
    b.inputs['Roughness'].default_value = 0.85
    return m


m_shell, m_dress, m_coll = mat('s', (0.55, 0.52, 0.47, 1)), mat('d', (0.86, 0.80, 0.66, 1)), mat('c', (1.0, 0.45, 0.1, 1))
for o in shell:
    o.data.materials.clear(); o.data.materials.append(m_shell)
for o in dress:
    o.data.materials.clear(); o.data.materials.append(m_dress)
for o in utm:
    o.data.materials.clear(); o.data.materials.append(m_coll)
depsgraph = bpy.context.evaluated_depsgraph_get()
sc = bpy.context.scene
sc.render.engine = 'BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items] else 'BLENDER_EEVEE'
sc.render.resolution_x, sc.render.resolution_y = 1300, 760
sc.world = bpy.data.worlds.new('w'); sc.world.use_nodes = True
sc.world.node_tree.nodes['Background'].inputs[0].default_value = (0.35, 0.35, 0.38, 1)
sc.world.node_tree.nodes['Background'].inputs[1].default_value = 0.5
tree = BVHTree.FromObject(shell[0], depsgraph)


def floor_at(x, y):
    h = tree.ray_cast(Vector((x, y, 40.0)), Vector((0, 0, -1)))
    # the lowest upward-facing hit below 2 m above the lowest floor
    zs = []
    o = Vector((x, y, 40.0))
    for _ in range(12):
        h = tree.ray_cast(o, Vector((0, 0, -1)))
        if h[0] is None:
            break
        zs.append((h[0].z, h[1].z > 0))
        o = h[0] + Vector((0, 0, -0.01))
    ups = [z for z, up in zs if up]
    return min(ups) if ups else None


def shot(name, eye, target, lens=24, sun=True):
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    sc.collection.objects.link(cam)
    cam.data.lens = lens
    cam.data.clip_start = 0.05
    cam.location = eye
    cam.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat('-Z', 'Y').to_euler()
    sc.camera = cam
    for o in [o for o in bpy.data.objects if o.type == 'LIGHT']:
        bpy.data.objects.remove(o)
    li = bpy.data.objects.new('l', bpy.data.lights.new('l', 'POINT'))
    li.data.energy = 600
    li.data.shadow_soft_size = 0.5
    sc.collection.objects.link(li)
    li.location = eye + Vector((0, 0, 0.3))
    sc.render.filepath = os.path.join(out, name)
    bpy.ops.render.render(write_still=True)


ex, ey = (float(v) for v in a[3].split(',')) if len(a) > 3 else (0.0, -3.0)
lx, ly = (float(v) for v in a[4].split(',')) if len(a) > 4 else (0.0, 6.0)
fz = floor_at(ex, ey) or 0.0
shot('dress_eye.png', Vector((ex, ey, fz + 1.65)), Vector((lx, ly, fz + 2.2)))
# close-up: the tallest separate collider part (a stalagmite or a column), seen from 45 cm
import bmesh
for o in utm:
    o.hide_render = False
bm = bmesh.new()
bm.from_mesh(utm[0].data)
seen, parts = set(), []
for v in bm.verts:
    if v.index in seen:
        continue
    st, comp = [v], []
    seen.add(v.index)
    while st:
        w = st.pop()
        comp.append(w)
        for e in w.link_edges:
            u = e.other_vert(w)
            if u.index not in seen:
                seen.add(u.index)
                st.append(u)
    zs = [q.co.z for q in comp]
    parts.append((max(zs) - min(zs), comp))
parts.sort(key=lambda t: -t[0])
if parts:
    hgt, comp = parts[min(2, len(parts) - 1)]
    cx = sum(q.co.x for q in comp) / len(comp)
    cy = sum(q.co.y for q in comp) / len(comp)
    zmin = min(q.co.z for q in comp)
    # camera 45 cm in front of the part's surface, looking at its lower third; approach from the room centre
    d = Vector((-cx, -cy, 0))
    d = d.normalized() if d.length > 1e-3 else Vector((0, -1, 0))
    rad = max(math.hypot(q.co.x - cx, q.co.y - cy) for q in comp)
    eye = Vector((cx, cy, zmin + 1.0)) + d * (rad + 0.45)
    shot('dress_close_collider.png', eye, Vector((cx, cy, zmin + 0.6)), lens=28)
    print('close part: height %.2f radius %.2f at %.1f %.1f' % (hgt, rad, cx, cy))
print('DONE', len(dress), len(utm))
