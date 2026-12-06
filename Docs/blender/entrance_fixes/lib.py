"""Shared by the entrance fixes: paths, the dug kit's ring and texture convention (tunnelkit_build_clear.py), FBX in and out."""
import hashlib, math, os, shutil

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
STAGE = os.environ.get('EF_STAGE') or os.path.join(os.environ.get('TEMP', HERE), 'shashpul_entrance_fixes')      # OUTSIDE the addon: an open Workbench imports every file inside it, under the real resources' IDs
BACKUP = os.path.join(HERE, 'backup')       # the files as they were before the first install (.bak)
PLATFORMS = ['PC', 'XBOX_ONE', 'XBOX_SERIES', 'PS4', 'PS5', 'HEADLESS']
REPEAT = 2.0                                # metres per texture repeat in the dug kit
UV_EARTH = 1 / REPEAT / 16                  # the emat tiles 16 times
HALF_V = 3.9


def backup_path(rel):
    """Backups carry .bak: Workbench imports every real FBX, meta and material it finds anywhere inside the addon"""
    return os.path.join(BACKUP, *rel.split('/')) + '.bak'


def src(rel):
    """The file a fix starts from: the pre-fix backup if this fix has been installed already, else the addon's"""
    b = backup_path(rel)
    if not os.path.exists(b):
        return os.path.join(ADDON, *rel.split('/'))
    copy = os.path.join(STAGE, '_original', *rel.split('/'))
    os.makedirs(os.path.dirname(copy), exist_ok=True)
    shutil.copy2(b, copy)
    return copy


def stage(rel):
    p = os.path.join(STAGE, *rel.split('/'))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def guid(key):
    return hashlib.md5(('GZ_ENTRANCE2_' + key).encode()).hexdigest()[:16].upper()


def resource_meta(rel, cls, confs=None):
    out = ['MetaFileClass {', ' Name "{%s}%s"' % (guid(rel), rel), ' Configurations {']
    for i, p in enumerate(PLATFORMS):
        if confs:
            out += ['  %s %s : "%s" {' % (cls, p, confs[p]), '  }']
        else:
            out += ['  %s %s%s {' % (cls, p, '' if i == 0 else ' : PC'), '  }']
    out += ['  %s Xbox : PC {' % cls, '  }', ' }', '}', '']
    return '\n'.join(out)


def write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', newline='\n', encoding='utf-8') as f:
        f.write(text)


# ---- the standing ring ------------------------------------------------------------------------------------------------

def mk_profile(hw=0.80, H=2.20, r=0.30, nf=4, na=6):
    cr = min(0.3, hw * 0.45)
    zws = r + 0.55 * (H - r)
    right = []
    for k in range(nf + 1):
        a = math.radians(-90 + 90 * k / nf)
        right.append((hw - r + r * math.cos(a), r + r * math.sin(a)))
    right.append((hw, zws))
    for i in range(1, na + 1):
        a = math.radians(90 * i / na)
        right.append((cr + (hw - cr) * math.cos(a), zws + (H - zws) * math.sin(a)))
    return right + [(-x, z) for x, z in reversed(right)]


def half_chain():
    """The right half from the floor's middle to the crown's middle, with the kit's texture metres at every point"""
    ring = mk_profile()
    right = ring[:len(ring) // 2]
    pts = [(0.0, 0.0)] + right + [(0.0, 2.2)]
    d = [0.0]
    for a, b in zip(pts, pts[1:]):
        d.append(d[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    return pts, [HALF_V * x / d[-1] for x in d]


CHAIN, CHAIN_V = half_chain()


def ring_at(u, z):
    """(signed distance to the ring, positive outside; texture metres round the ring) of a point u across, z above the floor"""
    au = abs(u)
    best = None
    for i in range(len(CHAIN) - 1):
        (x0, z0), (x1, z1) = CHAIN[i], CHAIN[i + 1]
        dx, dz = x1 - x0, z1 - z0
        L = dx * dx + dz * dz
        t = 0.0 if L < 1e-12 else max(0.0, min(1.0, ((au - x0) * dx + (z - z0) * dz) / L))
        px, pz = x0 + dx * t, z0 + dz * t
        dist = math.hypot(au - px, z - pz)
        if best is None or dist < best[0]:
            cross = dx * (z - z0) - dz * (au - x0)          # left of the counter-clockwise chain = inside
            best = (dist, -dist if cross > 0 else dist, CHAIN_V[i] + (CHAIN_V[i + 1] - CHAIN_V[i]) * t)
    return best[1], best[2]


def corner_v(u_corner, v_corner, u_face, z_face):
    """Left and right of the ring mirror each other. A face across the floor's or crown's middle carries on past the middle
    instead of folding back on itself"""
    if u_corner * u_face >= 0:
        return v_corner
    return -v_corner if z_face < 1.1 else 2 * HALF_V - v_corner


# ---- Blender ----------------------------------------------------------------------------------------------------------

def load_fbx(bpy, path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=path)
    bpy.context.view_layer.update()
    return list(bpy.context.scene.objects)


def export_fbx(bpy, path):
    """The settings every tunnel piece was exported with"""
    for o in bpy.context.view_layer.objects:
        o.select_set(o.type in ('MESH', 'EMPTY'))
    bpy.context.view_layer.objects.active = next(o for o in bpy.context.view_layer.objects if o.type == 'MESH')
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True,
                             mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')


def opening(bpy, name):
    """(floor point, unit vector out) of a memory point"""
    from mathutils import Vector
    e = next(o for o in bpy.context.scene.objects if o.type == 'EMPTY' and o.name == name)
    out = Vector([round(x) for x in e.matrix_world.to_3x3().normalized().col[2]])
    return e.matrix_world.translation - Vector((0, 0, 1.0)), out


def split_mirror_lines(bpy, ob, floor, lat, pick):
    """Cuts the picked faces that lie across the middle line (where the kit's texture mirrors) along it. No point leaves the old
    surface; the shading normals are carried over from the old corners. pick(polygon) -> bool. Returns the number of faces cut"""
    import bmesh
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    from mathutils.geometry import barycentric_transform
    me, M = ob.data, ob.matrix_world
    Mi = M.inverted()
    chosen = set()
    for p in me.polygons:
        if not pick(p):
            continue
        u = [(M @ me.vertices[v].co - floor).dot(lat) for v in p.vertices]
        if min(u) < -0.03 and max(u) > 0.03:
            chosen.add(p.index)
    if not chosen:
        return 0
    custom = 'custom_normal' in me.attributes
    old_v = [v.co.copy() for v in me.vertices]
    old_t = [list(p.vertices) for p in me.polygons]
    assert all(len(t) == 3 for t in old_t)
    old_n = [[me.corner_normals[l].vector.copy() for l in p.loop_indices] for p in me.polygons]
    tree = BVHTree.FromPolygons(old_v, old_t)
    key = lambda co: (round(co.x, 5), round(co.y, 5), round(co.z, 5))
    same = {frozenset(key(old_v[k]) for k in t): {key(old_v[k]): n for k, n in zip(t, ns)} for t, ns in zip(old_t, old_n)}
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    faces = [bm.faces[i] for i in chosen]
    geom = list({v for f in faces for v in f.verts}) + list({e for f in faces for e in f.edges}) + faces
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=Mi @ floor, plane_no=(Mi.to_3x3() @ lat).normalized(), dist=0.0001)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    bm.to_mesh(me)
    bm.free()
    me.update()
    if custom:
        out = [None] * len(me.loops)
        for p in me.polygons:
            c = p.center.copy()
            kept = same.get(frozenset(key(me.vertices[v].co) for v in p.vertices))
            for l in p.loop_indices:
                co = me.vertices[me.loops[l].vertex_index].co
                if kept:                                      # a face the cut did not touch keeps its normals exactly
                    out[l] = kept[key(co)]
                    continue
                q = co.lerp(c, 0.02)
                near = tree.find_nearest_range(q, 0.002)
                if near:           # thin sheets lie back to back: the old face looking the same way, then the closest
                    _, _, i, _ = min(near, key=lambda h: (h[1].dot(p.normal) < 0.7, h[3]))
                else:
                    _, _, i, _ = tree.find_nearest(q)
                a, b, d = (old_v[k] for k in old_t[i])
                w = barycentric_transform(co, a, b, d, Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1)))
                n = old_n[i][0] * max(w.x, 0) + old_n[i][1] * max(w.y, 0) + old_n[i][2] * max(w.z, 0)
                out[l] = n.normalized()
        me.normals_split_custom_set(out)
    return len(chosen)
