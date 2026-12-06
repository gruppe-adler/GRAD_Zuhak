"""The three breakthroughs (TT_Brk_*):
- the first ~1.7 m of the dug end was cave rock: it becomes TT_EarthDug (visual and collider);
- the dug tube takes the dug kit's own UVs (u along, v round, 2 m per repeat, 0 at the opening), so it runs on from the kit;
- TT_Earth was over 65535 triangles (or just under): split into TT_Earth and TT_Earth2, two emats with the same content.
Only slot numbers and UVs change: no vertex moves, normals stay.
    blender --factory-startup -b --python fix_brk.py        -> staging/Assets/Tunnels/Cave"""
import bpy, os, re, sys
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *

#            openings of dug kind, and the length the u runs over when the tube has an opening at both ends
PIECES = {'TT_Brk_Breakthrough': ('1', None), 'TT_Brk_Cutting': ('1', '2'), 'TT_Brk_Hole': ('1', None)}
COLLAR_TO = 1.8       # m in from the opening: cave rock on the tube's wall up to here becomes dug soil


def parts(me):
    """connected components, as lists of face indices"""
    parent = list(range(len(me.vertices)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for p in me.polygons:
        a = find(p.vertices[0])
        for v in p.vertices[1:]:
            parent[find(v)] = a
    out = {}
    for p in me.polygons:
        out.setdefault(find(p.vertices[0]), []).append(p.index)
    return list(out.values())


def slot(me, name):
    names = [m.name for m in me.materials]
    return names.index(name) if name in names else None


def process(name, s1, s2):
    rel = 'Assets/Tunnels/Cave/%s.fbx' % name
    objs = load_fbx(bpy, src(rel))
    floor, out = opening(bpy, s1)
    inward = -out
    lat = out.cross(Vector((0, 0, 1)))
    stretch = 1.0
    if s2:
        other, _ = opening(bpy, s2)
        length = (other - floor).dot(inward)
        stretch = max(1, round(length / REPEAT)) * REPEAT / length
    ends = [(floor, inward)] + ([(opening(bpy, s2)[0], -inward)] if s2 else [])
    for o in sorted((o for o in objs if o.type == 'MESH'), key=lambda o: o.name):
        me, M = o.data, o.matrix_world
        R = M.to_3x3().normalized()
        V = [M @ v.co for v in me.vertices]
        earth, dug = slot(me, 'TT_Earth'), slot(me, 'TT_EarthDug')
        assert earth is not None and dug is not None, (name, o.name, [m.name for m in me.materials])
        collar = 0
        # the stub and sleeve at a dug opening are parts of their own: all of their rock becomes dug soil
        for comp in parts(me):
            verts = {v for i in comp for v in me.polygons[i].vertices}
            if any(all(-0.35 < (V[v] - f).dot(d) < 1.45 and (V[v] - f).length < 3.2 for v in verts) for f, d in ends):
                for i in comp:
                    if me.polygons[i].material_index == earth:
                        me.polygons[i].material_index = dug
                        collar += 1
        # the rest of the tube's wall near an opening
        for p in me.polygons:
            if p.material_index != earth:
                continue
            c = sum((V[v] for v in p.vertices), Vector()) / len(p.vertices)
            for f, d in ends:
                depth = (c - f).dot(d)
                if -0.35 < depth < COLLAR_TO:
                    dist, _ = ring_at((c - f).dot(lat), c.z - f.z)
                    if -0.22 < dist < 0.22:
                        p.material_index = dug
                        collar += 1
                        break
        mapped, kept = 0, 0
        if o.name.endswith('_LOD0'):
            def on_tube(p):
                c = sum((M @ me.vertices[v].co for v in p.vertices), Vector()) / len(p.vertices)
                dist, _ = ring_at((c - floor).dot(lat), c.z - floor.z)
                return me.materials[p.material_index].name.startswith('TT_EarthDug') and -0.22 < dist < 0.22 and abs((R @ p.normal).dot(out)) <= 0.8

            cut = split_mirror_lines(bpy, o, floor, lat, on_tube)
            print('BRK %s: %d faces across a mirror line cut' % (name, cut), flush=True)
            me = o.data
            V = [M @ v.co for v in me.vertices]
            uv = me.uv_layers['UVMap'].data
            for p in me.polygons:
                if p.material_index != dug:
                    continue
                c = sum((V[v] for v in p.vertices), Vector()) / len(p.vertices)
                uf, zf = (c - floor).dot(lat), c.z - floor.z
                dist, _ = ring_at(uf, zf)
                if not (-0.22 < dist < 0.22) or abs((R @ p.normal).dot(out)) > 0.8:
                    kept += 1
                    continue
                for li in p.loop_indices:
                    q = V[me.loops[li].vertex_index] - floor
                    _, v = ring_at(q.dot(lat), q.z)
                    v = corner_v(q.dot(lat), v, uf, zf)
                    uv[li].uv = (q.dot(inward) * stretch * UV_EARTH, v * UV_EARTH)
                mapped += 1
            # split the rock slot in two by position along the piece
            faces = [p for p in me.polygons if p.material_index == earth]
            along = sorted((M @ p.center).dot(inward) for p in faces)
            middle = along[len(along) // 2]
            second = bpy.data.materials.new('TT_Earth2')
            me.materials.append(second)
            two = len(me.materials) - 1
            for p in faces:
                if (M @ p.center).dot(inward) > middle:
                    p.material_index = two
        count = {}
        for p in me.polygons:
            n = me.materials[p.material_index].name
            count[n] = count.get(n, 0) + len(p.vertices) - 2
        print('BRK %s %s: collar faces to dug soil %d; tube UVs on %d faces, %d dug faces off the ring left as they were; triangles %s'
              % (name, o.name, collar, mapped, kept, count), flush=True)
    export_fbx(bpy, stage(rel))
    materials(name)


def materials(name):
    base = 'Assets/Tunnels/Cave/Data/%s.emat' % name
    twin = 'Assets/Tunnels/Cave/Data/%s_B.emat' % name
    text = open(src(base), encoding='utf-8').read()
    ids = iter(range(99))
    text = re.sub(r'(MatUVTransform ")\{[0-9A-F]{16}\}(")', lambda m: '%s{%s}%s' % (m.group(1), guid('%s.uv%d' % (twin, next(ids))), m.group(2)), text)
    write_text(stage(twin), text)
    write_text(stage(twin + '.meta'), resource_meta(twin, 'EMATResourceClass'))
    meta_rel = 'Assets/Tunnels/Cave/%s.xob.meta' % name
    meta = open(src(meta_rel), encoding='utf-8').read()
    if 'SourceMaterial "TT_Earth2"' not in meta:
        entry = ('    MaterialAssignClass "{%s}" {\n     SourceMaterial "TT_Earth2"\n     AssignedMaterial "{%s}%s"\n    }\n'
                 % (guid(name + '.slot.TT_Earth2'), guid(twin), twin))
        assert '   }\n   MeshParams {' in meta
        meta = meta.replace('   }\n   MeshParams {', entry + '   }\n   MeshParams {', 1)
    write_text(stage(meta_rel), meta)


for name, (s1, s2) in PIECES.items():
    process(name, s1, s2)
