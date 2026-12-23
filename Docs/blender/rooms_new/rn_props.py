"""The separate prop models for the new rooms (2026-12-21). Each prop is its own FBX (LOD0..LOD2 + UTM_ collider), composed in the room
prefabs as a child entity. Built only from what the references showed as CORE of the scene:

  Room_BunkLog   log bunk bed (survival shelter reference; the rifle and the bedding roll are not built)
  Room_PitCover  plank cover over the alcove's floor pit (ancient alcove reference; no bucket, no teapot)
  Room_FireRing  stone ring round the dwelling's fire bowl (desert cave dwelling reference; no canister, shoes, door, firewood, kettle)


  blender --factory-startup -b --python-exit-code 1 --python rn_props.py
  env RN_OUT (default C:/Users/nomisum/Documents/Shashpul_rooms_new), RN_ONLY=name,name
Textures are only ones already in the addon (no new source): bark = Bamiyan_PoplarBark, timber = TT_Sup_Timber, rock = CliffLayer_StoneDark,
sacks = Bamiyan_Burlap. UVs carry the real-world scale (1.5 m / 1.2 m per repeat -> >= 1365 px/m on 2K maps).
"""
import bpy, bmesh, os, sys, json, math, random, struct, time
import numpy as np
from mathutils import Vector, Matrix, noise
from mathutils.bvhtree import BVHTree

E = os.environ.get
ROOT = E('RN_OUT', r"C:\Users\nomisum\Documents\Shashpul_rooms_new")
OUT = os.path.join(ROOT, 'props')
ONLY = [s for s in E('RN_ONLY', '').split(',') if s]
os.makedirs(OUT, exist_ok=True)
REPORT = {}
R_WOOD, R_BARK, R_ROCK, R_SACK = 1.5, 1.2, 1.2, 0.9       # metres per texture repeat (2K maps: 1365 / 1700 / 1700 / 2270 px/m)


def log(m):
    print(m, flush=True)


bpy.ops.wm.read_factory_settings(use_empty=True)
Z = Vector((0, 0, 1))


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def new_bm():
    return bmesh.new()


def finish_obj(bm, name, mats, smooth_all=True, recalc=True):
    """triangles only, welded, recalculated normals (recalc=False: keep the winding as built); materials by slot list"""
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.0004)
    if recalc:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method='BEAUTY', ngon_method='BEAUTY')
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(bpy.data.materials.get(m) or bpy.data.materials.new(m))
    for p in me.polygons:
        p.use_smooth = smooth_all
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def box_bm(bm, c, size, bevel=0.0, mat=0, bow=0.0, warp=0.0, seed=0, segs=1, uvfn=None):
    """a box centred at c with size (x, y, z); segs along Y; bow: sag in the middle (z), warp: twist; returns the new faces"""
    sx, sy, sz = size
    rows = max(1, segs)
    ys = [-sy / 2 + sy * i / rows for i in range(rows + 1)]
    rings = []
    rnd = random.Random(seed)
    for i, y in enumerate(ys):
        t = i / rows
        dz = bow * (1 - (2 * t - 1) ** 2)
        tw = warp * (t - 0.5)
        ring = []
        for sxs, szs in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            ring.append(bm.verts.new((c[0] + sxs * sx / 2 + sxs * tw * 0.5, c[1] + y, c[2] + szs * sz / 2 + dz + szs * tw * 0.3)))
        rings.append(ring)
    faces = []
    for i in range(rows):
        for k in range(4):
            j = (k + 1) % 4
            faces.append(bm.faces.new((rings[i][k], rings[i][j], rings[i + 1][j], rings[i + 1][k])))
    faces.append(bm.faces.new(list(reversed(rings[0]))))
    faces.append(bm.faces.new(rings[-1]))
    for f in faces:
        f.material_index = mat
    return faces


def log_bm(bm, p0, p1, r0, r1, sides=8, rings=6, bow=0.012, seed=0, mat=0, cap=True, tex_repeat=R_BARK):
    """a crooked, tapered log between p0 and p1 (radius r0 -> r1), bark UVs: u round the girth, v along the grain, random offset per log"""
    rnd = random.Random(seed)
    p0, p1 = Vector(p0), Vector(p1)
    ax = (p1 - p0)
    L = ax.length
    ax.normalize()
    side = ax.cross(Z)
    if side.length < 1e-4:
        side = Vector((1, 0, 0))
    side.normalize()
    up = side.cross(ax).normalized()
    ph = [rnd.uniform(0, 6.28) for _ in range(4)]
    off = (rnd.uniform(0, 1), rnd.uniform(0, 1))
    uv = bm.loops.layers.uv.verify()
    rings_v = []
    for i in range(rings + 1):
        t = i / rings
        c = p0 + ax * (L * t) + side * (bow * math.sin(t * 3.1 + ph[0])) + up * (bow * math.sin(t * 2.3 + ph[1]))
        rr = (r0 + (r1 - r0) * t) * (1 + 0.06 * math.sin(t * 9 + ph[2]))
        if cap and i in (0, rings):
            rr *= 0.86
        ring = []
        for k in range(sides):
            a = 2 * math.pi * k / sides
            wob = 1 + 0.07 * math.sin(a * 3 + ph[3] + t * 5)
            ring.append(bm.verts.new(c + (side * math.cos(a) + up * math.sin(a)) * rr * wob))
        rings_v.append((ring, t, rr))
    faces = []
    for i in range(rings):
        for k in range(sides):
            j = (k + 1) % sides
            f = bm.faces.new((rings_v[i][0][k], rings_v[i][0][j], rings_v[i + 1][0][j], rings_v[i + 1][0][k]))
            faces.append(f)
            circ = 2 * math.pi * (r0 + r1) / 2
            for l in f.loops:
                kk = [rings_v[i][0].index(l.vert) if l.vert in rings_v[i][0] else rings_v[i + 1][0].index(l.vert)][0]
                tt = rings_v[i][1] if l.vert in rings_v[i][0] else rings_v[i + 1][1]
                u = kk / sides
                if k == sides - 1 and kk == 0:
                    u = 1.0
                l[uv].uv = (u * circ / tex_repeat + off[0], tt * L / tex_repeat + off[1])
    for end, rg in ((0, rings_v[0][0]), (1, rings_v[-1][0])):
        f = bm.faces.new(list(reversed(rg)) if end == 0 else rg)
        faces.append(f)
        for l in f.loops:
            l[uv].uv = ((l.vert.co.x + off[0]) / tex_repeat * 2, (l.vert.co.y + off[1]) / tex_repeat * 2)
    for f in faces:
        f.material_index = mat
    return faces


def planar_uv(bm, faces, scale, off, grain_axis=1):
    """UVs for a plank-like box: v runs along the grain axis (default Y), u across; per face the dominant normal axis picks the plane"""
    uv = bm.loops.layers.uv.verify()
    for f in faces:
        f.normal_update()
        n = f.normal
        a = max(range(3), key=lambda i: abs(n[i]))
        axes = [0, 1, 2]
        axes.remove(a)
        if grain_axis in axes:
            v_ax = grain_axis
            u_ax = [x for x in axes if x != v_ax][0]
        else:
            u_ax, v_ax = axes
        for l in f.loops:
            l[uv].uv = (l.vert.co[u_ax] / scale + off[0], l.vert.co[v_ax] / scale + off[1])


def lods_and_export(name, lod0, utm_boxes, empties_out=()):
    """LOD1/LOD2 by decimation, UTM_ collider from boxes (list of (centre, size, yaw)), FBX"""
    objs = [lod0]
    lod0.name = name + '_LOD0'
    for ratio, nm in ((0.5, '_LOD1'), (0.25, '_LOD2')):
        c = lod0.copy()
        c.data = lod0.data.copy()
        c.name = name + nm
        bpy.context.scene.collection.objects.link(c)
        mod = c.modifiers.new('d', 'DECIMATE')
        mod.ratio = ratio
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(c.evaluated_get(dg))
        c.modifiers.clear()
        old = c.data
        c.data = me
        bpy.data.meshes.remove(old)
        objs.append(c)
    bm = bmesh.new()
    for c, s, yaw in utm_boxes:
        sub = bmesh.new()
        bmesh.ops.create_cube(sub, size=1.0)
        bmesh.ops.scale(sub, vec=Vector(s), verts=sub.verts[:])
        bmesh.ops.rotate(sub, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(yaw), 3, 'Z'), verts=sub.verts[:])
        bmesh.ops.translate(sub, vec=Vector(c), verts=sub.verts[:])
        me_ = bpy.data.meshes.new('tmp')
        sub.to_mesh(me_)
        sub.free()
        bm.from_mesh(me_)
        bpy.data.meshes.remove(me_)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new('UTM_' + name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(lod0.data.materials[0])
    utm = bpy.data.objects.new('UTM_' + name, me)
    bpy.context.scene.collection.objects.link(utm)
    objs.append(utm)
    d = os.path.join(OUT, name)
    os.makedirs(d, exist_ok=True)
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = lod0
    bpy.ops.export_scene.fbx(filepath=os.path.join(d, name + '.fbx'), use_selection=True, object_types={'MESH', 'EMPTY'},
                             use_mesh_modifiers=True, mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
    info = dict(LOD0=len(lod0.data.polygons), LOD1=len(objs[1].data.polygons), LOD2=len(objs[2].data.polygons), UTM=len(utm.data.polygons),
                slots=[m.name for m in lod0.data.materials],
                slot_tris_LOD0=[sum(1 for p in lod0.data.polygons if p.material_index == i) for i in range(len(lod0.data.materials))],
                bbox=[[round(min(v.co[i] for v in lod0.data.vertices), 3) for i in range(3)], [round(max(v.co[i] for v in lod0.data.vertices), 3) for i in range(3)]])
    REPORT[name] = info
    log('%s: %s' % (name, info))
    return objs


# ---------------------------------------------------------------------------------------------------------------------

def bunk_v1():
    bm = new_bm()
    W, Ln, H = 0.95, 1.95, 1.72
    pr = 0.058
    px, py = W / 2 - 0.04, Ln / 2 - 0.05
    rnd = random.Random(5)
    # four posts
    for k, (sx, sy) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
        h = H + rnd.uniform(-0.03, 0.05)
        log_bm(bm, (sx * px, sy * py, -0.02), (sx * px + rnd.uniform(-0.01, 0.01), sy * py, h), pr * rnd.uniform(0.95, 1.12), pr * rnd.uniform(0.85, 1.0), seed=10 + k, rings=7)
    # long rails (along Y) under each deck edge and a guard rail on the top deck; cross rails at the ends
    deck_z = (0.40, 1.10)
    for dz in deck_z:
        for sx in (-1, 1):
            log_bm(bm, (sx * (px + 0.02), -Ln / 2 - 0.04, dz - 0.07), (sx * (px + 0.02), Ln / 2 + 0.04, dz - 0.07 + rnd.uniform(-0.01, 0.01)), 0.040, 0.037,
                   seed=int(30 + dz * 10 + sx), rings=8)
        for sy in (-1, 1):
            log_bm(bm, (-W / 2 - 0.035, sy * (py + 0.025), dz - 0.12), (W / 2 + 0.035, sy * (py + 0.025), dz - 0.12), 0.036, 0.034, seed=int(50 + dz * 10 + sy), rings=5)
    for sy in (-1, 1):                                       # head and foot guard rails, upper deck
        log_bm(bm, (-W / 2 - 0.03, sy * (py + 0.025), 1.44), (W / 2 + 0.03, sy * (py + 0.025), 1.44), 0.034, 0.034, seed=int(60 + sy), rings=5)
    log_bm(bm, (-px - 0.025, -Ln / 2 + 0.2, 1.44), (-px - 0.025, Ln / 2 - 0.2, 1.43), 0.033, 0.033, seed=70, rings=8)       # one long guard rail
    # braces (corner struts between post and rail)
    for sx, sy, dz in ((-1, -1, 0.40), (1, 1, 0.40), (-1, 1, 1.10), (1, -1, 1.10)):
        log_bm(bm, (sx * px, sy * (py - 0.30), dz - 0.38), (sx * px, sy * py, dz - 0.06), 0.026, 0.026, seed=int(80 + dz * 3 + sx + sy), rings=3, sides=6)
    n_logs = len(bm.faces)
    # decks: boards across the width, random width / thickness / warp, gaps
    boards = []
    for di, dz in enumerate(deck_z):
        y = -Ln / 2 + 0.01
        k = 0
        while y < Ln / 2 - 0.12:
            w = rnd.uniform(0.12, 0.2)
            w = min(w, Ln / 2 - y - 0.005)
            t = rnd.uniform(0.032, 0.042)
            wid = W + 0.07 + rnd.uniform(-0.03, 0.04)
            fs = box_bm(bm, (rnd.uniform(-0.012, 0.012), y + w / 2, dz + t / 2 - 0.02), (wid, w, t), mat=1, bow=rnd.uniform(-0.006, 0.006), warp=rnd.uniform(-0.01, 0.01), seed=di * 40 + k, segs=1)
            off = (rnd.uniform(0, 1), rnd.uniform(0, 1))
            planar_uv(bm, fs, R_WOOD, off, grain_axis=0)
            boards.append(((0.0, y + w / 2, dz + t / 2 - 0.02), (wid, w, t)))
            y += w + rnd.uniform(0.006, 0.018)
            k += 1
    # the logs' UVs were set per vertex; give them their slot 0 (bark)
    ob = finish_obj(bm, 'Room_BunkLog', ['Room_Log', 'Room_Plank'])
    boxes = [((0, 0, dz + 0.0), (W + 0.05, Ln + 0.05, 0.05), 0) for dz in deck_z] + [((sx * px, sy * py, H / 2), (0.12, 0.12, H), 0) for sx in (-1, 1) for sy in (-1, 1)]
    lods_and_export('Room_BunkLog', ob, boxes)


# --- modelled wood detail baked into a normal map (2026-12-22, user: 'more micro detail on the planks and wood, too plasticy, more
#     roughness, defects, all bump mapped in the end but modelled first'). The LOD0 gets a second UV set (UVBake, unique); a voxel
#     remesh of it (5 mm) is displaced per part in the part's own frame (grain along the part's long axis, found by PCA): boards get
#     grain grooves, end checks and splits, knots and chipped edges; poles get bark fissures, dry checks, branch scars and cracked
#     end grain. Baked to <name>_NMO.tif (NMO packing: R X, G DirectX Y, B 0, A 1) for the MatPBRMulti GlobalNMOMap on UV set 2.
def _tif8(path, rgba8):
    h, w = rgba8.shape[:2]
    tags = [(256, 3, 1, w), (257, 3, 1, h), (258, 3, 4, None), (259, 3, 1, 1), (262, 3, 1, 2), (273, 4, 1, None),
            (277, 3, 1, 4), (278, 4, 1, h), (279, 4, 1, h * w * 4), (338, 3, 1, 2), (284, 3, 1, 1)]
    tags.sort()
    ifd = 8
    n = len(tags)
    bits_at = ifd + 2 + 12 * n + 4
    data_at = bits_at + 8
    o = [b'II', struct.pack('<HI', 42, ifd), struct.pack('<H', n)]
    for t, ty, c, v in tags:
        v = bits_at if t == 258 else (data_at if t == 273 else v)
        o.append(struct.pack('<HHII', t, ty, c, v) if not (ty == 3 and c == 1) else struct.pack('<HHIHH', t, ty, c, v, 0))
    o.append(struct.pack('<I', 0))
    o.append(struct.pack('<4H', 8, 8, 8, 8))
    o.append(np.ascontiguousarray(rgba8).tobytes())
    open(path, 'wb').write(b''.join(o))


def detail_bake(name, ob, res=4096, voxel=0.005, seed=7):
    import numpy as np_
    from mathutils.bvhtree import BVHTree
    t0 = time.time()
    me = ob.data
    # 1. the bake UVs (unique, second set); UVMap stays the first (render) set
    uv0 = me.uv_layers[0].name           # the render UVs (bmesh default name)
    uvb = me.uv_layers.new(name='UVBake')
    me.uv_layers.active = uvb
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.002, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.uv.pack_islands(rotate=True, margin_method='FRACTION', margin=0.002)
    bpy.ops.object.mode_set(mode='OBJECT')
    me.uv_layers[uv0].active_render = True
    # 2. parts = linked islands of the low mesh, each with its PCA frame and half extents
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    part = [-1] * len(bm.faces)
    parts = []
    for f in bm.faces:
        if part[f.index] >= 0:
            continue
        stack, members = [f], []
        part[f.index] = len(parts)
        while stack:
            g = stack.pop()
            members.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if part[h.index] < 0:
                        part[h.index] = len(parts)
                        stack.append(h)
        vs = list({v for g in members for v in g.verts})
        P = np_.array([v.co[:] for v in vs])
        c = P.mean(0)
        w_, V = np_.linalg.eigh(np_.cov((P - c).T) + np_.eye(3) * 1e-9)
        ax = [Vector(V[:, i]) for i in (2, 1, 0)]            # major (grain), mid, minor
        loc = (P - c) @ np_.array([a[:] for a in ax]).T
        half = np_.abs(loc).max(0)
        r = random.Random(seed * 1000 + len(parts))
        mat = members[0].material_index
        ha = float(half[0])
        info = dict(c=Vector(c), ax=ax, half=[float(x) for x in half], mat=mat, small=float(half[0]) < 0.04,
                    cracks=[(r.uniform(-0.8, 0.8), r.choice((-1, 1)), r.uniform(0.06, 0.35) if mat == 1 else r.uniform(0.2, 0.9) * ha * 2,
                             r.uniform(0.0015, 0.0035), r.uniform(0.003, 0.007), r.uniform(0, 6.28)) for _ in range(r.randint(1, 4))],
                    knots=[(r.uniform(-0.8, 0.8) * ha, r.uniform(-0.6, 0.6), r.uniform(0.012, 0.03), r.uniform(0, 6.28)) for _ in range(r.randint(0, 2) + (1 if mat == 0 else 0))],
                    ph=Vector((r.uniform(0, 90), r.uniform(0, 90), r.uniform(0, 90))))
        parts.append(info)
    bvh = BVHTree.FromBMesh(bm)
    face_part = list(part)
    bm.free()
    # 3. the high: voxel remesh of a copy, displaced per part
    hi = ob.copy()
    hi.data = me.copy()
    hi.name = name + '_HIGH'
    bpy.context.scene.collection.objects.link(hi)
    md = hi.modifiers.new('vr', 'REMESH')
    md.mode = 'VOXEL'
    md.voxel_size = voxel
    md.use_smooth_shade = True
    dg = bpy.context.evaluated_depsgraph_get()
    mh = bpy.data.meshes.new_from_object(hi.evaluated_get(dg))
    hi.modifiers.clear()
    old = hi.data
    hi.data = mh
    bpy.data.meshes.remove(old)
    hb = bmesh.new()
    hb.from_mesh(mh)
    hb.normal_update()

    def sm(t):
        t = max(0.0, min(1.0, t))
        return t * t * (3 - 2 * t)

    moves = []
    for v in hb.verts:
        hit = bvh.find_nearest(v.co)
        if hit[0] is None:
            moves.append(0.0)
            continue
        pi = parts[face_part[hit[2]]]
        if pi['small']:
            moves.append(0.0)
            continue
        q = v.co - pi['c']
        a, b, cc = q.dot(pi['ax'][0]), q.dot(pi['ax'][1]), q.dot(pi['ax'][2])
        ha, hb_, hc = pi['half']
        ph = pi['ph']
        d = 0.0
        if pi['mat'] == 1:                         # a sawn board
            nb, nc = b / max(hb_, 1e-3), cc / max(hc, 1e-3)
            d += 0.0009 * noise.noise(Vector((a * 2.0, b * 70.0, cc * 70.0)) + ph)                 # fibre
            g = 1.0 - abs(noise.noise(Vector((a * 0.5, b * 22.0, cc * 22.0)) + ph * 0.7))
            d -= 0.0024 * g ** 5                                                                    # weathered grain: soft wood eroded
            for cb, end, ln, wd, dp, ph2 in pi['cracks']:                                          # checks running in from one end
                a0 = end * ha
                t_ = (a0 - a) * end / max(ln, 1e-3)
                if 0.0 <= t_ <= 1.0:
                    off = cb * hb_ + 0.004 * math.sin(a * 23 + ph2)
                    dd = abs(b - off)
                    if dd < wd:
                        d -= dp * (1 - dd / wd) * (1 - t_) ** 0.7
            for ka, kb, kr, kp in pi['knots']:
                rr = math.hypot((a - ka) / 1.7, b - kb * hb_)
                if rr < kr * 1.8:
                    d += 0.0011 * math.cos(min(rr / kr, 1.8) * math.pi * 1.3 + kp) * (1 - rr / (kr * 1.8))
            e_ = min(hb_ - abs(b), hc - abs(cc), ha - abs(a) + 0.5)                                # distance to the nearest long edge
            chip = sm(1 - e_ / 0.009)
            d -= chip * (0.0018 + 0.005 * max(0.0, noise.noise(v.co * 28.0 + ph)))                # chipped, worn edges
            endz = sm(1 - (ha - abs(a)) / 0.012)                                                   # rough sawn end
            d -= endz * 0.0015 * (0.5 + 0.5 * noise.noise(v.co * 60.0 + ph))
        else:                                      # a bark pole
            th = math.atan2(cc, b)
            fis = 1.0 - abs(noise.noise(Vector((a * 6.0, math.cos(th) * 5.0, math.sin(th) * 5.0)) + ph))
            d -= 0.0045 * fis ** 4                                                                  # bark fissures along the stem
            d += 0.0008 * noise.noise(Vector((a * 9.0, math.cos(th) * 6.0, math.sin(th) * 6.0)) + ph * 1.3)
            for cb, end, ln, wd, dp, ph2 in pi['cracks'][:2]:                                     # dry checks along the grain
                thc = cb * math.pi
                dth = abs(math.atan2(math.sin(th - thc), math.cos(th - thc))) * math.hypot(b, cc)
                a0 = end * ha
                t_ = (a0 - a) * end / max(ln, 1e-3)
                if 0.0 <= t_ <= 1.0 and dth < wd * 1.4:
                    d -= dp * 1.2 * (1 - dth / (wd * 1.4)) * math.sin(math.pi * t_) ** 0.5
            for ka, kb, kr, kp in pi['knots']:                                                     # branch scars
                thk = kb * math.pi * 1.6
                dth = math.atan2(math.sin(th - thk), math.cos(th - thk)) * math.hypot(b, cc)
                rr = math.hypot((a - ka) / 1.3, dth)
                if rr < kr * 1.6:
                    d += 0.003 * (1 - rr / (kr * 1.6)) ** 2 - 0.0035 * math.exp(-(rr / (kr * 0.35)) ** 2)
            endz = sm(1 - (ha - abs(a)) / 0.01)                                                    # cut end: growth rings, radial checks
            if endz > 0:
                rad = math.hypot(b, cc)
                d -= endz * (0.0004 * (0.5 + 0.5 * math.sin(rad * 700.0 + ph.x)) + 0.0025 * abs(math.sin(th * 2.5 + ph.y)) ** 30)
        moves.append(d)
    for v, d in zip(hb.verts, moves):
        v.co += v.normal * d
    hb.to_mesh(mh)
    hb.free()
    log('%s high: %d tris, %d parts, %.0f s' % (name, sum(len(p.vertices) - 2 for p in mh.polygons), len(parts), time.time() - t0))
    # 4. the bake (Cycles, tangent space on UVBake, DirectX green)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = 1
    sc.cycles.device = 'CPU'
    img = bpy.data.images.new(name + '_nrm', res, res, float_buffer=False)
    img.generated_color = (0.5, 0.5, 1.0, 1.0)
    img.colorspace_settings.name = 'Non-Color'
    keep = list(me.materials)
    bmat = bpy.data.materials.new('bake_' + name)
    bmat.use_nodes = True
    nt = bmat.node_tree
    tx = nt.nodes.new('ShaderNodeTexImage')
    tx.image = img
    uvn = nt.nodes.new('ShaderNodeUVMap')
    uvn.uv_map = 'UVBake'
    nt.links.new(uvn.outputs['UV'], tx.inputs['Vector'])
    nt.nodes.active = tx
    for i in range(len(me.materials)):
        me.materials[i] = bmat
    bpy.ops.object.select_all(action='DESELECT')
    hi.select_set(True)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    me.uv_layers.active = me.uv_layers['UVBake']
    t1 = time.time()
    bpy.ops.object.bake(type='NORMAL', use_selected_to_active=True, use_clear=False, margin=8, margin_type='EXTEND',
                        normal_space='TANGENT', normal_r='POS_X', normal_g='NEG_Y', normal_b='POS_Z', cage_extrusion=0.008, max_ray_distance=0.02)
    for i, m_ in enumerate(keep):
        me.materials[i] = m_
    me.uv_layers.active = me.uv_layers[uv0]
    px = np_.array(img.pixels[:], np_.float32).reshape(res, res, 4)[::-1]
    nmo = np_.stack([px[..., 0], px[..., 1], np_.zeros_like(px[..., 0]), np_.ones_like(px[..., 0])], -1)
    d = os.path.join(OUT, name)
    os.makedirs(d, exist_ok=True)
    _tif8(os.path.join(d, name + '_NMO.tif'), np_.round(nmo * 255).astype(np_.uint8))
    flat = float((np_.abs(px[..., 0] - 0.5) + np_.abs(px[..., 1] - 0.5) < 0.004).mean())
    log('%s normal baked in %.0f s, %d px, flat share %.2f' % (name, time.time() - t1, res, flat))
    REPORT.setdefault(name, {})['detail_bake'] = dict(res=res, voxel=voxel, parts=len(parts), flat_share=round(flat, 3))
    bpy.data.objects.remove(hi)


def nail_up(bm, x, y, z, r, mat=1):
    """a flat nail head on top of a board, facing +Z"""
    uv = bm.loops.layers.uv.verify()
    seg = 10
    lo = [bm.verts.new((x + r * math.cos(2 * math.pi * q / seg), y + r * math.sin(2 * math.pi * q / seg), z)) for q in range(seg)]
    top = bm.verts.new((x, y, z + 0.003))
    for q in range(seg):
        f = bm.faces.new((lo[q], lo[(q + 1) % seg], top))
        f.material_index = mat
        for l in f.loops:
            l[uv].uv = (0.5 + (l.vert.co.x - x) * 3, 0.5 + (l.vert.co.y - y) * 3)


def bunk():
    """2026-12-22 v2 (user: 'the bunk bed is a joke, needs way more detail, more asymmetry, more little defects'): a poor builder's
    bunk of crooked poplar poles and scrap boards - posts of different height that lean, one post spliced with a nailed splint,
    decks a little out of level, boards of every width with gaps, one short, one broken, one missing, a patch board on top,
    nails, a headboard of two scraps, ladder rungs nailed to the foot posts, uneven braces, a branch stub. Slots as v1
    (0 Room_Log, 1 Room_Plank). RN_BUNK=v1 builds the old one."""
    if E('RN_BUNK', '') == 'v1':
        return bunk_v1()
    bm = new_bm()
    rnd = random.Random(51)
    W, Ln = 0.95, 1.95
    px, py = W / 2 - 0.04, Ln / 2 - 0.05
    # posts: (sx, sy, height, radius, lean x, lean y)
    posts = [(-1, -1, 1.79, 0.062, 0.02, -0.015), (1, -1, 1.70, 0.055, -0.012, 0.01), (1, 1, 1.84, 0.068, 0.025, 0.02), (-1, 1, 1.63, 0.05, -0.03, 0.0)]
    top_of = {}
    for k, (sx, sy, h, r, lx, ly) in enumerate(posts):
        x0, y0 = sx * px + rnd.uniform(-0.015, 0.015), sy * py + rnd.uniform(-0.015, 0.015)
        if (sx, sy) == (-1, 1):          # the spliced post: a stump to 0.98 m, a second pole lapped on beside it up to the top
            log_bm(bm, (x0, y0, -0.02), (x0, y0, 0.98), r * 1.1, r, seed=100 + k, rings=5, bow=0.01)
            log_bm(bm, (x0 - 0.07, y0 + 0.01, 0.80), (x0 - 0.07 + lx, y0 + ly, h), r * 0.95, r * 0.8, seed=110 + k, rings=6, bow=0.015)
            # the splint: a scrap board nailed across the lap, on the outer face
            beam(bm, (x0 - 0.035, y0 + r + 0.012, 0.74), (x0 - 0.04, y0 + r + 0.014, 1.06), 0.11, 0.022, seed=120, mat=1, segs=2, bow=0.003)
            top_of[(sx, sy)] = (x0 - 0.07 + lx, y0 + ly, h)
        else:
            log_bm(bm, (x0, y0, -0.02), (x0 + lx, y0 + ly, h), r * rnd.uniform(1.05, 1.18), r * rnd.uniform(0.8, 0.92), seed=100 + k, rings=7, bow=0.018)
            top_of[(sx, sy)] = (x0 + lx, y0 + ly, h)
    # deck heights at the head (y-) and foot (y+) end and per side: out of level by a few cm
    decks = [dict(z_h=0.38, z_f=0.42, tilt=0.012), dict(z_h=1.09, z_f=1.12, tilt=-0.018)]

    def deck_z(d, x, y):
        t = (y + Ln / 2) / Ln
        return d['z_h'] + (d['z_f'] - d['z_h']) * t + d['tilt'] * (x / (W / 2))

    # long rails under each deck edge (crooked poles, uneven overhang) and cross rails at the ends
    for di, d in enumerate(decks):
        for sx in (-1, 1):
            oh0, oh1 = rnd.uniform(0.02, 0.15), rnd.uniform(0.02, 0.12)
            x = sx * (px + 0.025)
            r_ = rnd.uniform(0.036, 0.05)
            log_bm(bm, (x, -Ln / 2 - oh0, deck_z(d, x, -Ln / 2) - 0.065), (x + rnd.uniform(-0.015, 0.015), Ln / 2 + oh1, deck_z(d, x, Ln / 2) - 0.065),
                   r_, r_ * rnd.uniform(0.78, 0.92), seed=200 + di * 10 + sx, rings=8, bow=0.025)
        for sy in (-1, 1):
            y = sy * (py + 0.03)
            if di == 0 and sy == 1:          # one cross rail is a squared scrap timber instead of a pole
                beam(bm, (-W / 2 - 0.06, y, deck_z(d, 0, y) - 0.12), (W / 2 + 0.03, y + 0.01, deck_z(d, 0, y) - 0.115), 0.07, 0.05, seed=230, mat=1, segs=3, bow=0.006)
            else:
                log_bm(bm, (-W / 2 - rnd.uniform(0.02, 0.09), y, deck_z(d, -W / 2, y) - 0.12), (W / 2 + rnd.uniform(0.02, 0.08), y, deck_z(d, W / 2, y) - 0.12),
                       0.035, 0.031, seed=240 + di * 10 + sy, rings=5, bow=0.012)
    # a branch stub on the upper right rail
    log_bm(bm, (px + 0.03, 0.31, deck_z(decks[1], px, 0.31) - 0.06), (px + 0.11, 0.38, deck_z(decks[1], px, 0.31) + 0.02), 0.016, 0.009, seed=260, rings=2, sides=6)

    # deck boards across the width (along X): every width, thickness and length, small yaw, gaps; defects per deck
    def board(d, y, w, t, x0, x1, seed, dz=0.0, yaw=0.0):
        z0 = deck_z(d, x0, y) + t / 2 - 0.022 + dz
        z1 = deck_z(d, x1, y) + t / 2 - 0.022 + dz + rnd.uniform(-0.004, 0.004)
        beam(bm, (x0, y - yaw, z0), (x1, y + yaw, z1), t, w, seed=seed, mat=1, segs=3, bow=rnd.uniform(-0.004, 0.006))
        for xn in (x0 + 0.04, x1 - 0.04):         # nails over the long rails
            if abs(abs(xn) - (px + 0.025)) < 0.09:
                for yy in ((y - w * 0.25, y + w * 0.25) if w > 0.15 else (y,)):
                    nail_up(bm, xn + rnd.uniform(-0.01, 0.01), yy + rnd.uniform(-0.01, 0.01), max(z0, z1) + t / 2 - 0.0005, rnd.uniform(0.006, 0.009))

    for di, d in enumerate(decks):
        y = -Ln / 2 + rnd.uniform(0.0, 0.03)
        k = 0
        missing = 5 if di == 0 else -1
        short = 2 if di == 0 else 6
        broken = 8 if di == 0 else 3
        while y < Ln / 2 - 0.1:
            w = rnd.choice((rnd.uniform(0.09, 0.13), rnd.uniform(0.14, 0.2), rnd.uniform(0.2, 0.25)))
            w = min(w, Ln / 2 - y)
            t = rnd.uniform(0.02, 0.042)
            xl = -W / 2 - rnd.uniform(0.0, 0.09)
            xr = W / 2 + rnd.uniform(0.0, 0.08)
            yaw = rnd.uniform(-0.015, 0.015)
            yc = y + w / 2
            if k == missing:
                pass                                                   # a gap: the board is gone
            elif k == short:
                board(d, yc, w, t, xl if rnd.random() < 0.5 else -0.12, xr if rnd.random() >= 0.5 else 0.2, 300 + di * 50 + k, yaw=yaw)
            elif k == broken:                                          # snapped near the middle: both halves dip at the break
                xb = rnd.uniform(-0.1, 0.15)
                board(d, yc, w, t, xl, xb - 0.006, 300 + di * 50 + k, yaw=yaw)
                z_ = deck_z(d, xb, yc) + t / 2 - 0.022
                beam(bm, (xb + 0.006, yc + yaw * 0.3, z_ - 0.016), (xr, yc + yaw, deck_z(d, xr, yc) + t / 2 - 0.022), t, w * 0.97, seed=400 + k, mat=1, segs=3, bow=0.0)
            else:
                board(d, yc, w, t, xl, xr, 300 + di * 50 + k, yaw=yaw)
            y += w + rnd.uniform(0.004, 0.03)
            k += 1
    # the patch: a scrap board laid across the gap of the missing board on the lower deck, slanted, nailed at its ends
    d0 = decks[0]
    yg = -Ln / 2 + 0.95
    beam(bm, (-0.36, yg - 0.07, deck_z(d0, -0.36, yg) + 0.03), (0.33, yg + 0.06, deck_z(d0, 0.33, yg) + 0.033), 0.022, 0.21, seed=450, mat=1, segs=3, bow=0.004)
    for xn, yn in ((-0.3, yg - 0.06), (0.27, yg + 0.05)):
        nail_up(bm, xn, yn, deck_z(d0, xn, yn) + 0.0415, 0.008)
    # headboard: two scrap boards nailed across the head posts above the lower deck, not parallel
    for zb, w_, dzr in ((0.58, 0.14, 0.025), (0.79, 0.11, -0.03)):
        beam(bm, (-px - 0.07, -py - 0.075, zb), (px + 0.05, -py - 0.07, zb + dzr), w_, 0.022, seed=470 + int(zb * 100), mat=1, segs=3, bow=0.004)
    # ladder rungs nailed on the foot posts (outer face), one slanted, the top one missing
    for zr, dzr in ((0.66, 0.0), (0.9, 0.035)):
        beam(bm, (-px - 0.08, py + 0.075, zr), (px + 0.06, py + 0.07, zr + dzr), 0.09, 0.024, seed=500 + int(zr * 100), mat=1, segs=3, bow=0.003)
    # guard rail on the open side of the upper deck: a crooked pole from the head post to a short stick on the rail
    zu = deck_z(decks[1], -px, 0.0)
    log_bm(bm, (-px - 0.03, 0.42, zu - 0.05), (-px - 0.025, 0.46, zu + 0.32), 0.022, 0.018, seed=520, rings=3, sides=6)
    hx, hy, _ = top_of[(-1, -1)]
    log_bm(bm, (hx - 0.01, -py + 0.02, zu + 0.36), (-px - 0.03, 0.47, zu + 0.30), 0.03, 0.026, seed=530, rings=7, bow=0.02)
    # braces: a long diagonal on the back side, a short knee strut at one corner
    log_bm(bm, (px + 0.04, -py + 0.08, 0.12), (px + 0.035, py - 0.25, 1.0), 0.03, 0.026, seed=540, rings=7, bow=0.02)
    log_bm(bm, (-px, -py + 0.28, 0.06), (-px + 0.01, -py + 0.02, 0.34), 0.026, 0.024, seed=550, rings=3, sides=6)
    ob = finish_obj(bm, 'Room_BunkLog', ['Room_Log', 'Room_Plank'])
    # hard edges at box corners and pole ends (> 50 deg): smooth-shaded welded boxes bent the shading over every board face (a plastic
    # look) and left the triangle diagonal as a line in the baked normals (seen 2026-12-22). Round pole sides (< 50 deg) stay smooth.
    me_ = ob.data
    bm_ = bmesh.new()
    bm_.from_mesh(me_)
    bm_.normal_update()
    n_hard = 0
    for e_ in bm_.edges:
        if len(e_.link_faces) == 2 and e_.link_faces[0].normal.angle(e_.link_faces[1].normal, 0.0) > math.radians(float(E('RN_HARD_DEG', '50'))):
            e_.smooth = False
            n_hard += 1
    bm_.to_mesh(me_)
    bm_.free()
    log('bunk hard edges: %d' % n_hard)
    if E('RN_DETAIL', '1') == '1':
        detail_bake('Room_BunkLog', ob, res=int(E('RN_DETAIL_RES', '4096')))
    boxes = [((0, 0, dd['z_h'] / 2 + dd['z_f'] / 2), (W + 0.05, Ln + 0.05, 0.05), 0) for dd in decks] + \
            [((sx * px, sy * py, 0.9), (0.12, 0.12, 1.8), 0) for sx in (-1, 1) for sy in (-1, 1)]
    lods_and_export('Room_BunkLog', ob, boxes)


def pitcover(pit_w=1.7, pit_d=1.55):
    """Squat-latrine plank frame matching the ancient alcove reference: two wide weathered planks with a central
    ~0.38 m gap, resting across two narrower cross-battens near the front and back ends."""
    bm = new_bm()
    rnd = random.Random(3)
    # Two narrower cross-battens underneath (along X), resting on the pit rim at z=0..0.042
    for by in (-0.52, 0.52):
        fs = box_bm(bm, (0.0, by + rnd.uniform(-0.02, 0.02), 0.021),
                    (1.06 + rnd.uniform(-0.04, 0.04), 0.13, 0.042),
                    mat=1, bow=rnd.uniform(-0.004, 0.004), warp=rnd.uniform(-0.005, 0.005),
                    seed=70 + int(by * 10), segs=3)
        planar_uv(bm, fs, R_WOOD, (rnd.uniform(0, 1), rnd.uniform(0, 1)), grain_axis=0)
    # Two wide planks (along Y) on top of the battens, framing the central ~0.38 m squat gap
    for k, px in enumerate((-0.34, 0.34)):
        w = rnd.uniform(0.29, 0.32)
        t = rnd.uniform(0.046, 0.052)
        L = pit_w + rnd.uniform(0.02, 0.10)
        fs = box_bm(bm, (px + rnd.uniform(-0.015, 0.015), rnd.uniform(-0.02, 0.02), 0.042 + t / 2),
                    (w, L, t), mat=0, bow=rnd.uniform(-0.006, 0.008), warp=rnd.uniform(-0.008, 0.008),
                    seed=10 + k, segs=5)
        planar_uv(bm, fs, R_WOOD, (rnd.uniform(0, 1), rnd.uniform(0, 1)), grain_axis=1)
    ob = finish_obj(bm, 'Room_PitCover', ['Room_Plank', 'Room_PlankB'])
    if E('RN_DETAIL', '1') == '1':
        detail_bake('Room_PitCover', ob, res=int(E('RN_DETAIL_RES', '2048')))
    boxes = [((-0.34, 0.0, 0.06), (0.32, pit_w + 0.1, 0.06), 0),
             ((0.34, 0.0, 0.06), (0.32, pit_w + 0.1, 0.06), 0)]
    lods_and_export('Room_PitCover', ob, boxes)


def latrine_pit():
    """Separate sculpted earthen/muddy latrine pit basin + rim + scattered stones/clods to seat inside the Alcove
    floor hole (replacing the rough kit-cut pit walls with a proper asset matching the ancient alcove reference)."""
    import numpy as np_
    from mathutils.bvhtree import BVHTree
    bm = new_bm()
    rnd = random.Random(42)
    nx, ny = 44, 38
    hx, hy = 0.92, 0.80        # outer skirt half-extents (1.84 x 1.60 m, overlaps the Alcove hole)
    ix, iy = 0.64, 0.52        # inner pit opening half-extents (1.28 x 1.04 m)
    depth = 0.37               # sits cleanly above the Alcove cut floor (-0.455 m) so the room floor never clips through
    grid = []
    for j in range(ny):
        v_ = -hy + (2 * hy) * j / (ny - 1)
        row = []
        for i in range(nx):
            u_ = -hx + (2 * hx) * i / (nx - 1)
            p2 = Vector((u_, v_, 0.0))
            # Organic wobble on the pit boundary
            wob = 0.06 * noise.noise(p2 * 2.4 + Vector((3.1, 7.2, 0.0))) + 0.03 * noise.noise(p2 * 5.5)
            du = abs(u_) / (ix + wob)
            dv = abs(v_) / (iy + wob)
            # Smooth super-ellipse distance: <1 inside pit, ~1 at rim, >1 on apron
            r = (du ** 4 + dv ** 4) ** 0.25
            if r < 1.0:
                # Inside pit: steep lumpy walls down to uneven damp bottom
                t_wall = min(1.0, max(0.0, (1.0 - r) / 0.28))
                t_wall = t_wall * t_wall * (3.0 - 2.0 * t_wall)
                z = 0.025 * (1.0 - t_wall) - depth * t_wall
                z += 0.035 * noise.noise(Vector((u_ * 3.2, v_ * 3.2, 1.4))) * (0.4 + 0.6 * t_wall)
                z += 0.018 * noise.noise(Vector((u_ * 7.5, v_ * 7.5, 4.1)))
            else:
                # Rim & outer apron: slight mounded rim (+0.03 m) sloping down to -0.05 m under floor
                t_rim = min(1.0, max(0.0, (r - 1.0) / 0.42))
                t_rim = t_rim * t_rim * (3.0 - 2.0 * t_rim)
                z = 0.028 * (1.0 - t_rim) - 0.05 * t_rim
                z += 0.020 * noise.noise(Vector((u_ * 3.5, v_ * 3.5, 2.2))) * (1.0 - 0.6 * t_rim)
            row.append(bm.verts.new((u_, v_, z)))
        grid.append(row)
    for j in range(ny - 1):
        for i in range(nx - 1):
            bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
    # Embedded stones / mud clods around the rim and upper walls (smooth subdivisions=2)
    for k in range(18):
        ang = 2 * math.pi * k / 18 + rnd.uniform(-0.15, 0.15)
        rad = rnd.uniform(0.98, 1.22)
        cx = math.cos(ang) * ix * rad
        cy = math.sin(ang) * iy * rad
        cz = 0.005 if rad > 1.04 else -0.07
        sz = rnd.uniform(0.028, 0.055)
        ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=sz)
        ph = Vector((rnd.uniform(0, 50), rnd.uniform(0, 50), rnd.uniform(0, 50)))
        for v in ret['verts']:
            v.co.z *= rnd.uniform(0.5, 0.8)
            v.co += v.co.normalized() * sz * 0.35 * noise.noise(v.co * 18.0 + ph)
            v.co += Vector((cx, cy, cz))
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.normal_update()
    uvl = bm.loops.layers.uv.verify()
    for f in bm.faces:
        f.material_index = 0
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for l in f.loops:
            c = l.vert.co
            if az >= ax and az >= ay:
                u_uv, v_uv = c.x, c.y
            elif ax >= ay:
                u_uv, v_uv = c.y, c.z
            else:
                u_uv, v_uv = c.x, c.z
            l[uvl].uv = ((u_uv + 1.0) / 32.0, (v_uv + 1.0) / 32.0)
    ob = finish_obj(bm, 'Room_LatrinePit', ['Room_PitEarth'])
    # Bake 2K DetailNormalMap (UV set 2 'UVBake') from 6 mm voxel high poly with mud lumps & digging ridges
    if E('RN_DETAIL', '1') == '1':
        res = int(E('RN_DETAIL_RES', '2048'))
        me = ob.data
        uv0 = me.uv_layers[0].name
        uvb = me.uv_layers.new(name='UVBake')
        me.uv_layers.active = uvb
        bpy.ops.object.select_all(action='DESELECT')
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.002, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
        bpy.ops.uv.pack_islands(rotate=True, margin_method='FRACTION', margin=0.002)
        bpy.ops.object.mode_set(mode='OBJECT')
        me.uv_layers[uv0].active_render = True
        me_h = me.copy()
        hi = bpy.data.objects.new('Pit_High', me_h)
        bpy.context.collection.objects.link(hi)
        hi.select_set(True)
        bpy.context.view_layer.objects.active = hi
        m_vox = hi.modifiers.new('v', 'REMESH')
        m_vox.mode = 'VOXEL'
        m_vox.voxel_size = 0.007
        m_vox.use_smooth_shade = True
        bpy.ops.object.modifier_apply(modifier='v')
        for v in hi.data.vertices:
            p = v.co
            n = v.normal
            d = 0.012 * noise.noise(p * 14.0 + Vector((1.7, 3.3, 5.1))) + 0.006 * noise.noise(p * 34.0 + Vector((9.2, 2.1, 0.7)))
            v.co = p + n * d
        hi.data.update()
        me_h.polygons.foreach_set('use_smooth', [True] * len(me_h.polygons))
        im = bpy.data.images.new('Room_LatrinePit_NMO', res, res, alpha=True)
        im.colorspace_settings.name = 'Non-Color'
        mat = bpy.data.materials.new('bake_pit')
        mat.use_nodes = True
        nt = mat.node_tree
        imn = nt.nodes.new('ShaderNodeTexImage')
        imn.image = im
        nt.nodes.active = imn
        orig_mat = me.materials[0]
        me.materials[0] = mat
        sc = bpy.context.scene
        sc.render.engine = 'CYCLES'
        sc.cycles.device = 'CPU'
        sc.cycles.samples = 4
        sc.render.bake.use_selected_to_active = True
        sc.render.bake.cage_extrusion = 0.035
        sc.render.bake.max_ray_distance = 0.06
        sc.render.bake.normal_space = 'TANGENT'
        sc.render.bake.normal_r, sc.render.bake.normal_g, sc.render.bake.normal_b = 'POS_X', 'NEG_Y', 'POS_Z'
        sc.render.bake.margin = 16
        me.uv_layers.active_index = 1
        uvb.active = True
        bpy.ops.object.select_all(action='DESELECT')
        hi.select_set(True)
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.bake(type='NORMAL')
        sc.render.bake.use_selected_to_active = False
        # Pack AO=1 in alpha
        px = np_.array(im.pixels[:], dtype=np_.float32).reshape(res, res, 4)
        px[:, :, 3] = 1.0
        px[:, :, 2] = 0.0
        rgba8 = np_.clip(px * 255.0 + 0.5, 0, 255).astype(np_.uint8)
        out_dir = os.path.join(OUT, 'Room_LatrinePit')
        os.makedirs(out_dir, exist_ok=True)
        _tif8(os.path.join(out_dir, 'Room_LatrinePit_NMO.tif'), rgba8)
        me.materials[0] = orig_mat
        bpy.data.materials.remove(mat)
        bpy.data.images.remove(im)
        bpy.data.objects.remove(hi)
        bpy.data.meshes.remove(me_h)
        me.uv_layers.active_index = 0
    boxes = [((0.0, 0.0, -depth), (2 * ix, 2 * iy, 0.08), 0)]
    lods_and_export('Room_LatrinePit', ob, boxes)


def fire_ring():
    bm = new_bm()
    rnd = random.Random(8)
    n = 10
    uv_layer = bm.loops.layers.uv.verify()
    for k in range(n):
        a = 2 * math.pi * (k + rnd.uniform(-0.15, 0.15)) / n
        rad = 0.46 + rnd.uniform(-0.04, 0.05)
        c = Vector((rad * math.cos(a), rad * math.sin(a), 0.0))
        sz = rnd.uniform(0.11, 0.17)
        stretch = Vector((rnd.uniform(1.0, 1.5), rnd.uniform(0.8, 1.2), rnd.uniform(0.6, 0.85)))
        seg, rin = 8, 6
        rot = rnd.uniform(0, 6.28)
        verts = {}
        ph = Vector((rnd.uniform(0, 50), rnd.uniform(0, 50), rnd.uniform(0, 50)))
        top = bm.verts.new(c + Vector((0, 0, sz * stretch.z * (1 + 0.15 * noise.noise(ph)))))
        grid = []
        for j in range(1, rin):
            th = math.pi / 2 * (1 - j / rin) + 0.0
            ring = []
            for i in range(seg):
                ph_ = 2 * math.pi * i / seg
                d = Vector((math.cos(ph_) * math.cos(th), math.sin(ph_) * math.cos(th), math.sin(th)))
                r = sz * (1 + 0.28 * noise.noise(d * 2.1 + ph) + 0.1 * noise.noise(d * 5 + ph))
                p = Vector((d.x * stretch.x, d.y * stretch.y, d.z * stretch.z)) * r
                p = Matrix.Rotation(rot, 3, 'Z') @ p
                ring.append(bm.verts.new(c + p))
            grid.append(ring)
        # flat underside (buried 4 cm)
        base = []
        for i in range(seg):
            v = grid[-1][i].co.copy()
            base.append(bm.verts.new((v.x, v.y, -0.045)))
        grid.append(base)
        fs = []
        for i in range(seg):
            j = (i + 1) % seg
            fs.append(bm.faces.new((top, grid[0][i], grid[0][j])))
        for r in range(len(grid) - 1):
            for i in range(seg):
                j = (i + 1) % seg
                fs.append(bm.faces.new((grid[r][i], grid[r + 1][i], grid[r + 1][j], grid[r][j])))
        fs.append(bm.faces.new(list(reversed(base))))
        off = (rnd.uniform(0, 1), rnd.uniform(0, 1))
        for f in fs:
            f.normal_update()
            n_ = f.normal
            a_ = max(range(3), key=lambda i: abs(n_[i]))
            ua, va = [(1, 2), (0, 2), (0, 1)][a_]
            for l in f.loops:
                l[uv_layer].uv = (l.vert.co[ua] / R_ROCK + off[0], l.vert.co[va] / R_ROCK + off[1])
            f.material_index = 0
    ob = finish_obj(bm, 'Room_FireRing', ['Room_FireStone'])
    boxes = []
    lods_and_export('Room_FireRing', ob, [((0, 0, 0.07), (0.9, 0.9, 0.14), 0)])


def sacks():
    bm = new_bm()
    rnd = random.Random(21)
    uv_layer = bm.loops.layers.uv.verify()
    placements = [((-0.0, 0.0, 0.0), 12, 1.0), ((0.46, 0.08, 0.0), -20, 0.95), ((0.18, 0.5, 0.0), 40, 1.05), ((0.2, 0.2, 0.26), 8, 0.95), ((-0.38, 0.4, 0.0), -35, 0.9)]
    for k, (c, yaw, s) in enumerate(placements):
        L_, Wd, Ht = 0.62 * s, 0.38 * s, 0.2 * s
        lon, lat = 14, 10
        ph = Vector((rnd.uniform(0, 30), rnd.uniform(0, 30), rnd.uniform(0, 30)))
        rot = Matrix.Rotation(math.radians(yaw), 3, 'Z')
        grid = []
        for j in range(lat + 1):
            th = math.pi * j / lat           # 0 top .. pi bottom
            ring = []
            for i in range(lon):
                a = 2 * math.pi * i / lon
                d = Vector((math.sin(th) * math.cos(a), math.sin(th) * math.sin(a), math.cos(th)))
                # a sack: long ellipsoid, flattened by its own weight, the ends pinched, slumped sides
                p = Vector((d.x * L_ / 2 * (1 - 0.18 * abs(d.x) ** 3), d.y * Wd / 2, d.z * Ht))
                p.z = max(p.z, -Ht * 0.55) if p.z < 0 else p.z
                p += Vector((0, 0, 0.012 * noise.noise(d * 3 + ph)))
                p.x += 0.018 * noise.noise(d * 4 + ph)
                ring.append(bm.verts.new(rot @ p + Vector(c) + Vector((0, 0, Ht * 0.55))))
            grid.append(ring)
        # poles
        fs = []
        for j in range(lat):
            for i in range(lon):
                i2 = (i + 1) % lon
                if j == 0:
                    f = bm.faces.new((grid[0][i], grid[1][i], grid[1][i2]))
                elif j == lat - 1:
                    f = bm.faces.new((grid[j][i], grid[j + 1][i], grid[j][i2]))
                else:
                    f = bm.faces.new((grid[j][i], grid[j + 1][i], grid[j + 1][i2], grid[j][i2]))
                fs.append(f)
        off = (rnd.uniform(0, 1), rnd.uniform(0, 1))
        # continuous lat/long UVs (no cage, no cloth sim): u round, v pole to pole, scaled to the burlap weave
        for f in fs:
            for l in f.loops:
                vi = l.vert
                jj = next(jx for jx, ring in enumerate(grid) if vi in ring)
                ii = grid[jj].index(vi)
                u = ii / lon * (L_ + Wd) * math.pi / 2 / R_SACK
                l[uv_layer].uv = (u + off[0], jj / lat * (math.pi * Ht * 0.9 + 0.3) / R_SACK + off[1])
            f.material_index = 0
    ob = finish_obj(bm, 'Room_SackPile', ['Room_Burlap'])
    lods_and_export('Room_SackPile', ob, [((0.05, 0.22, 0.17), (1.1, 0.95, 0.34), 0)])


# ---------------------------------------------------------------------------------------------------------------------
# stove pipe (the dwelling's chimney): bent sheet metal that runs in the bored flue, local origin = the bottom of the flue's vertical run (the
# prefab puts it at the fire, local +Y = out of the cliff). Dimensions come from the dwelling report (flue block) when it exists.

R_METAL = 0.8            # metres per texture repeat (2K map: 2560 px/m)


def flue_params():
    p = os.path.join(ROOT, 'dwelling', 'TT_Room_CliffDwelling_report.json')
    for sub in (E('RN_SCREEN_FROM', 'dwelling'), 'dwelling', 'dwelling_quick'):     # the newest room version (v2 reports carry 'screen')
        q = os.path.join(ROOT, sub, 'TT_Room_CliffDwelling_report.json')
        if os.path.exists(q) and 'screen' in json.load(open(q)):
            p = q
            break
    log('flue from ' + p)
    d = dict(zc=2.0, zx=4.35, d_exit=3.2, bend_r=0.22, ceiling_z=2.8, face_d=2.85)
    try:
        rep = json.load(open(p))
        fl = rep['flue']
        d.update(zc=fl['zc'], zx=fl['zx'], d_exit=fl['d_exit'], bend_r=fl['bend_r'])
        d['ceiling_z'] = rep.get('flue_test', {}).get('ceiling_z', d['ceiling_z'])
        d['face_d'] = rep.get('flue_test', {}).get('face_d', d['d_exit'] - 0.35)
        d['face_d_riser'] = rep.get('flue_test', {}).get('face_d_riser') or d['face_d']
        if (rep.get('cliff') or {}).get('mode'):          # the room sits in a carved ridge cliff: the flue ends 0.45 m past the niche's back
            d['face_d'] = d['face_d_riser'] = fl['d_exit'] - 0.45 + 0.05       # plane (+5 cm for its pockets); the riser stands in the niche
            log('flue: cliff mode, face at %.2f m' % d['face_d'])
    except Exception as ex:
        log('NOTE: no dwelling report for the flue (%r): defaults' % (ex,))
    return d


def stovepipe():
    fp = flue_params()
    H = fp['zx'] - fp['zc']                 # height of the corner above the pipe's foot
    RB = fp['bend_r']
    rr = 0.125                              # the bore is 0.135: 1 cm play, nothing inside the rock may be thicker than the pipe
    out_bend_r = 0.2
    # the horizontal run ends outside the cliff face, then bends up: clear of the face's furthest point over the riser's height
    # (2026-12-22: 0.1 m past the face AT the exit let the riser run through the rock above it)
    y_end = max(fp['face_d'], fp.get('face_d_riser', fp['face_d'])) + 0.2
    rise = 0.55
    rnd = random.Random(77)
    # centre line as a list of points with the pipe radius at each; built as: foot hood (cone), vertical run, bend, horizontal run, outer bend, riser
    pts = []
    def add_line(a, b, n):
        for i in range(n + 1):
            t = i / n
            pts.append(a.lerp(b, t))
    A = Vector((0, 0, -0.30))                                    # the hood's lip hangs 30 cm below the bore floor
    K1 = Vector((0, 0, H - RB))
    add_line(A, K1, 22)
    for k in range(1, 9):                                         # elbow 1: up -> out
        a_ = math.radians(90 * k / 8)
        pts.append(Vector((0, RB * (1 - math.cos(a_)), H - RB + RB * math.sin(a_))))
    K2 = Vector((0, y_end - out_bend_r, H))
    add_line(Vector((0, RB, H)), K2, 18)
    for k in range(1, 9):                                         # elbow 2 (outside): out -> up
        a_ = math.radians(90 * k / 8)
        pts.append(Vector((0, y_end - out_bend_r + out_bend_r * math.sin(a_), H + out_bend_r * (1 - math.cos(a_)))))
    top = Vector((0, y_end, H + out_bend_r))
    add_line(top, top + Vector((0, 0, rise)), 8)
    # dedupe consecutive identical points
    P = [pts[0]]
    for q in pts[1:]:
        if (q - P[-1]).length > 1e-4:
            P.append(q)
    n = len(P)
    seg = 16
    # frames by parallel transport
    tang = [(P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized() for i in range(n)]
    u0 = tang[0].cross(Vector((1, 0, 0))).normalized()
    us, vs = [], []
    u = u0
    for i in range(n):
        t = tang[i]
        u = (u - t * u.dot(t)).normalized()
        us.append(u)
        vs.append(t.cross(u).normalized())
    # length along the pipe for UV and for the features
    s_acc = [0.0]
    for i in range(1, n):
        s_acc.append(s_acc[-1] + (P[i] - P[i - 1]).length)
    total = s_acc[-1]
    seam_a = 0.9                                                  # angle where the folded seam runs
    ph = [rnd.uniform(0, 6.28) for _ in range(4)]
    dents = [(rnd.uniform(0.25, 0.8) * total, rnd.uniform(0, 6.28), rnd.uniform(0.05, 0.09)) for _ in range(5)]
    bm = new_bm()
    uv = bm.loops.layers.uv.verify()
    rings = []
    ang_len = 2 * math.pi * rr
    for i in range(n):
        s = s_acc[i]
        base_r = rr
        if s < 0.30 and i < 24:                                   # smoke hood: flared lip
            base_r = rr + (0.30 - s) / 0.30 * 0.09 * (1.0 if s < 0.3 else 0.0)
        ring = []
        # slight crookedness of the run: lateral shift of at most 5 mm (the bore has 10 mm play)
        wob = 0.003 * math.sin(s * 1.9 + ph[0])
        for k in range(seg):
            a_ = 2 * math.pi * k / seg
            r_ = base_r
            if s > 0.35:                                            # inside the rock: never thicker than the pipe
                r_ = rr
            # crimped joints every 0.85 m: a shallow bead (only in the room and outside, never in the bore)
            for ds, da, w in dents:
                dd = min(abs(a_ - da), 2 * math.pi - abs(a_ - da))
                r_ -= 0.0045 * math.exp(-((s - ds) / 0.12) ** 2 - (dd / 0.55) ** 2) * (w / 0.07)
            r_ *= 1 + 0.004 * math.sin(a_ * 2 + ph[1] + s * 2.0)
            c = P[i] + us[i] * wob
            ring.append(bm.verts.new(c + (us[i] * math.cos(a_) + vs[i] * math.sin(a_)) * r_))
        rings.append(ring)
    faces = []
    for i in range(n - 1):
        for k in range(seg):
            j = (k + 1) % seg
            f = bm.faces.new((rings[i][k], rings[i + 1][k], rings[i + 1][j], rings[i][j]))
            faces.append(f)
            for l in f.loops:
                vi = rings[i].index(l.vert) if l.vert in rings[i] else rings[i + 1].index(l.vert)
                row = i if l.vert in rings[i] else i + 1
                l[uv].uv = (vi / seg * ang_len / R_METAL + 0.37, s_acc[row] / R_METAL + 0.21)
    # inside is visible through the open lip: give the hood and the rain-cap end real wall thickness by a second, inner shell
    inner = []
    for i in range(n):
        ring_i = []
        for k in range(seg):
            v = rings[i][k]
            ring_i.append(bm.verts.new(v.co - (v.co - P[i]).normalized() * 0.0016))
        inner.append(ring_i)
    for i in (0, n - 1):
        for k in range(seg):
            j = (k + 1) % seg
            bm.faces.new((rings[i][k], rings[i][j], inner[i][j], inner[i][k]) if i == 0 else (rings[i][j], rings[i][k], inner[i][k], inner[i][j]))
    for i in range(n - 1):
        for k in range(seg):
            j = (k + 1) % seg
            bm.faces.new((inner[i][k], inner[i][j], inner[i + 1][j], inner[i + 1][k]))
    # rain cap: a shallow cone on three legs above the open end
    capc = P[-1] + Vector((0, 0, 0.075))
    cone = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=14, radius1=0.2, radius2=0.015, depth=0.07, matrix=Matrix.Translation(capc + Vector((0, 0, 0.04))))
    for v in cone['verts']:
        v.co.x += 0.006 * math.sin(v.co.y * 40); v.co.y += 0.005 * math.sin(v.co.x * 33)
    for k in range(3):
        a_ = 2 * math.pi * k / 3 + 0.5
        b0 = P[-1] + (us[-1] * math.cos(a_) + vs[-1] * math.sin(a_)) * (rr - 0.004)
        t0 = capc + Vector((0, 0, 0.02)) + (us[-1] * math.cos(a_) + vs[-1] * math.sin(a_)) * 0.09
        log_bm(bm, b0, t0, 0.0045, 0.0045, sides=5, rings=1, bow=0.0, seed=300 + k, cap=False)
    # a seam strip (the folded seam of the sheet) as a thin ridge along the whole run, a crimped bead near each joint
    ridge = []
    for i in range(n):
        a_ = seam_a
        c = P[i] + (us[i] * math.cos(a_) + vs[i] * math.sin(a_)) * (rr + 0.0012)
        nrm_ = (us[i] * math.cos(a_) + vs[i] * math.sin(a_))
        side = tang[i].cross(nrm_).normalized()
        ridge.append([bm.verts.new(c - side * 0.007), bm.verts.new(c + nrm_ * 0.0042), bm.verts.new(c + side * 0.007)])
    for i in range(n - 1):
        for k in range(2):
            f = bm.faces.new((ridge[i][k], ridge[i + 1][k], ridge[i + 1][k + 1], ridge[i][k + 1]))
            for l in f.loops:
                l[uv].uv = (0.05 * (k + 1), s_acc[i if l.vert in ridge[i] else i + 1] / R_METAL)
    # joint beads: a ring slightly proud of the pipe, only where the pipe is in the air (hood and outside), 7 mm
    for s0 in (0.45, total - 0.7):
        i0 = min(range(n), key=lambda i: abs(s_acc[i] - s0))
        ringb = []
        for z_ in (-0.008, 0.008):
            r_ = [bm.verts.new(P[i0] + tang[i0] * z_ + (us[i0] * math.cos(2 * math.pi * k / seg) + vs[i0] * math.sin(2 * math.pi * k / seg)) * (rr + (0.006 if abs(z_) < 0.0001 else 0.0045)))
                  for k in range(seg)]
            ringb.append(r_)
        for k in range(seg):
            j = (k + 1) % seg
            f = bm.faces.new((ringb[0][k], ringb[1][k], ringb[1][j], ringb[0][j]))
            for l in f.loops:
                l[uv].uv = (k / seg * ang_len / R_METAL, s0 / R_METAL)
    ob = finish_obj(bm, 'Room_StovePipe', ['Room_StovePipeMetal'])
    # the pipe's own UVs were written face by face and kept through the weld; no cage bake, no cloth
    zroom = fp['ceiling_z'] - fp['zc']
    boxes = [((0, 0, 0.35), (0.26, 0.26, 0.7), 0), ((0, 0, zroom + 0.15), (0.26, 0.26, 0.3), 0)]
    # outside riser
    boxes.append(((0, y_end, H + out_bend_r + rise / 2), (0.26, 0.26, rise), 0))
    lods_and_export('Room_StovePipe', ob, boxes)
    REPORT['Room_StovePipe']['path'] = dict(H=H, bend_r=RB, y_end=y_end, total_length=round(total, 3), radius=rr, ceiling_z_rel=round(zroom, 3))


# ---------------------------------------------------------------------------------------------------------------------
# window tarps: a flat grid with clean planar UVs FIRST (real-world scale), then bent: hung from a batten, sagging, wrinkled, torn and frayed.
# Two sheets (front and back, 3 mm apart, back flipped) so the thin plastic reads from both sides.

R_PLASTIC = 1.0          # metres per texture repeat (2K map: 2048 px/m)


def tarp(name, seed, width, height, belly, wrinkle, tear, mat_name, nail_n, drop):
    rnd = random.Random(seed)
    nx, nz = 42, 34
    bm = new_bm()
    uv = bm.loops.layers.uv.verify()
    ph = [rnd.uniform(0, 6.28) for _ in range(10)]
    off = (rnd.uniform(0, 1), rnd.uniform(0, 1))
    top = height                                   # local z of the batten line; the sheet hangs from z = top down to z = top - height - drop
    sh = height + drop
    tear_u = 0.93 if seed % 2 else 0.07            # which lower corner is torn (inside the margin that overlaps the wall, so the window stays covered)
    rip_u = tear_u + (-0.045 if tear_u > 0.5 else 0.045)
    rip_top = 0.30 if tear > 0.8 else 0.42          # v where the long rip ends (0 = batten, 1 = hem)

    def nz1(x, k):                                  # smooth 1-D noise in -1..1
        return (math.sin(x * 11.0 + ph[k]) * 0.5 + math.sin(x * 27.0 + ph[k + 1] * 1.7) * 0.3 + math.sin(x * 61.0 + ph[k + 2]) * 0.2)

    def sd(u, v):
        """> 0: sheet. A continuous ragged outline (hem, torn corner, a long tapering rip, a short second slit), in sheet units of metres"""
        m = 1e9
        hem = (1.0 - (0.030 + 0.045 * (0.5 + 0.5 * nz1(u, 0)) + 0.012 * nz1(u * 3.1, 3))) - v           # ragged hem, no stair steps
        m = min(m, hem * sh)
        if tear > 0:                                  # corner tear: noisy blob
            ang = math.atan2((v - 0.97) * sh, (u - tear_u) * width)
            rad = math.hypot((u - tear_u) * width, (v - 0.97) * sh)
            lim = 0.16 * tear * (0.65 + 0.35 * math.sin(ang * 4 + ph[4]) + 0.18 * math.sin(ang * 9 + ph[5]) + 0.08 * math.sin(ang * 21 + ph[6]))
            m = min(m, rad - lim)
        if tear > 0.5:                                # long rip from the hem upward: a thin wedge with wobbly edges
            t_ = max(0.0, min(1.0, (v - rip_top) / max(1e-3, 0.98 - rip_top)))
            cu = rip_u + 0.012 * math.sin(v * 14 + ph[7]) + 0.006 * math.sin(v * 41 + ph[8])
            hw = (0.004 + 0.046 * t_ ** 1.1) * (1.0 + 0.25 * nz1(v, 7))
            if v > rip_top:
                m = min(m, abs(u - cu) * width - hw)
        if tear > 0.8:                                # short second slit, oblique
            vv = (v - 0.80)
            cu = 0.30 + 0.35 * vv + 0.008 * math.sin(v * 33 + ph[9])
            if 0.0 < vv < 0.2:
                m = min(m, abs(u - cu) * width - 0.016 * (vv / 0.2) ** 0.8)
        # the side edges are cut a little uneven as well
        m = min(m, (min(u, 1 - u)) * width - 0.012 - 0.012 * (0.5 + 0.5 * nz1(v, 1)))
        return m

    if os.environ.get('RN_DBGSD'):
        for jj in range(0, 43, 2):
            print(''.join('#' if sd(ii / 52, jj / 42) > 0 else '.' for ii in range(0, 53)))

    def shape(x0, z0):
        v = (top - z0) / sh                          # 0 at the batten, 1 at the hem
        u = x0 / width + 0.5
        y = -belly * (math.sin(math.pi * min(max(u, 0.0), 1.0)) ** 0.8) * (v ** 1.3)                      # belly into the room (-Y), none at the batten
        pleat = math.sin(x0 * (22 + 6 * math.sin(ph[0])) + ph[1] + v * 2.5) * wrinkle * (0.9 * (1 - v) + 0.35) * 0.55
        pleat += math.sin(x0 * (9 + 3 * math.sin(ph[2])) + ph[3] - v * 3.0) * wrinkle * 0.8 * (1 - 0.5 * v)
        diag = math.sin((x0 * 6.0 + z0 * 4.5) + ph[2]) * wrinkle * 0.55 * smooth(v * 2)
        fold = math.sin(z0 * 11 + x0 * 3 + ph[3]) * wrinkle * 0.3 * v
        wv = pleat + diag + fold
        wv *= 0.2 + 0.8 * smooth(v * 3.0)                           # little at the nails
        y += -(math.sqrt(wv * wv + 2.5e-5) - 0.005)                # folds only ever stand out into the room: the sheet never goes into the wall (soft crease)
        z = z0 + 0.04 * math.sin(x0 * 8 + ph[4]) * v * v + 0.03 * (abs(2 * u - 1) ** 3) * v
        x = x0 * (1 - 0.035 * v) + 0.012 * math.sin(z0 * 8 + ph[5])
        return x, y, z

    # flat grid positions and the signed outline value at each; vertices outside the outline that belong to a kept cell are pulled onto the
    # outline along the grid edge to a kept neighbour (a smooth ragged edge instead of a stair of whole cells) - all in the FLAT sheet
    flat = [[((i / nx - 0.5) * width, top - (j / nz) * sh) for i in range(nx + 1)] for j in range(nz + 1)]
    sdv = [[sd(i / nx, j / nz) for i in range(nx + 1)] for j in range(nz + 1)]
    kept = lambda j, i: sdv[j][i] > 0
    cells = []
    for j in range(nz):
        for i in range(nx):
            cs_ = [(j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i)]
            if sum(1 for c in cs_ if kept(*c)) >= 2 or (sum(1 for c in cs_ if kept(*c)) == 1 and rnd.random() < 0.5):
                cells.append((j, i))
    used = set()
    for j, i in cells:
        used.update([(j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i)])
    snapped = {}
    for (j, i) in used:
        if kept(j, i):
            snapped[(j, i)] = flat[j][i]
            continue
        best = None
        for dj, di in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            jj, ii = j + dj, i + di
            if 0 <= jj <= nz and 0 <= ii <= nx and kept(jj, ii):
                if best is None or sdv[jj][ii] > sdv[best[0]][best[1]]:
                    best = (jj, ii)
        if best is None:
            snapped[(j, i)] = flat[j][i]
            continue
        k_ = sdv[best[0]][best[1]]
        t_ = k_ / (k_ - sdv[j][i])
        a_, b2 = flat[best[0]][best[1]], flat[j][i]
        snapped[(j, i)] = (a_[0] + (b2[0] - a_[0]) * t_, a_[1] + (b2[1] - a_[1]) * t_)
    vmap = {}
    for key in used:
        x0, z0 = snapped[key]
        x, y, z = shape(x0, z0)
        vmap[key] = bm.verts.new((x, y, z))
    faces = []
    for j, i in cells:
        cs_ = [(j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i)]
        vs_ = [vmap[c] for c in cs_]
        if len(set(vs_)) < 4:
            continue
        try:
            f = bm.faces.new(vs_)
        except ValueError:
            continue
        faces.append((f, cs_))
    # clean continuous UVs from the flat (snapped) positions, before any deformation: planar, real-world scale
    for f, cs_ in faces:
        for l in f.loops:
            key = next(c for c in cs_ if vmap[c] is l.vert)
            x0, z0 = snapped[key]
            l[uv].uv = (x0 / R_PLASTIC + off[0], z0 / R_PLASTIC + off[1])
        f.material_index = 0
    # the sheet's back: copy, 3 mm behind, flipped
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    fr = bm.faces[:]
    back = bmesh.ops.duplicate(bm, geom=fr)
    bv = [g for g in back['geom'] if isinstance(g, bmesh.types.BMVert)]
    bf = [g for g in back['geom'] if isinstance(g, bmesh.types.BMFace)]
    for v in bv:
        v.co.y += 0.003
    bmesh.ops.reverse_faces(bm, faces=bf)
    # batten (a rough lath, long axis X) with nails, slot 1: planar grain UVs, random offset
    bw = width + 0.14
    cx, cy, cz = rnd.uniform(-0.01, 0.01), -0.022, top + 0.016
    sx_, sy_, sz_ = bw / 2, 0.016, 0.016
    cuts = 4
    rows = []
    for i in range(cuts + 1):
        x = -sx_ + 2 * sx_ * i / cuts
        dz = 0.004 * math.sin(i * 1.3 + ph[0])
        dy = 0.004 * math.sin(i * 0.9 + ph[1])
        rows.append([bm.verts.new((cx + x, cy + dy + yy, cz + dz + zz)) for yy, zz in ((-sy_, -sz_), (sy_, -sz_), (sy_, sz_), (-sy_, sz_))])
    lf = []
    for i in range(cuts):
        for k in range(4):
            j = (k + 1) % 4
            lf.append(bm.faces.new((rows[i][k], rows[i][j], rows[i + 1][j], rows[i + 1][k])))
    lf.append(bm.faces.new(list(reversed(rows[0]))))
    lf.append(bm.faces.new(rows[-1]))
    boff = (rnd.uniform(0, 1), rnd.uniform(0, 1))
    for f in lf:
        f.material_index = 1
        f.normal_update()
        nrm_ = f.normal
        for l in f.loops:
            co = l.vert.co
            if abs(nrm_.x) > 0.7:
                l[uv].uv = (co.y / R_WOOD + boff[0], co.z / R_WOOD + boff[1])
            elif abs(nrm_.y) > abs(nrm_.z):
                l[uv].uv = (co.x / R_WOOD + boff[0], co.z / R_WOOD + boff[1])
            else:
                l[uv].uv = (co.x / R_WOOD + boff[0], co.y / R_WOOD + boff[1])
    # nails: flat heads through the tarp into the batten
    for k in range(nail_n):
        nxp = cx + (-sx_ + 0.07 + (2 * sx_ - 0.14) * (k + rnd.uniform(-0.2, 0.2)) / max(nail_n - 1, 1))
        hd = []
        for ring_y in (cy - sy_ - 0.003, cy - sy_ - 0.0005):
            hd.append([bm.verts.new((nxp + 0.0065 * math.cos(2 * math.pi * q / 8), ring_y, cz + 0.0065 * math.sin(2 * math.pi * q / 8))) for q in range(8)])
        nf = []
        for q in range(8):
            q2 = (q + 1) % 8
            nf.append(bm.faces.new((hd[0][q], hd[0][q2], hd[1][q2], hd[1][q])))
        nf.append(bm.faces.new(list(reversed(hd[0]))))
        for ff in nf:
            ff.material_index = 1
            for l in ff.loops:
                l[uv].uv = (0.5, 0.5)
    # side nails pin the sheet to the wall round the window (only where the sheet exists)
    for (u_n, v_n) in ((0.025, 0.45), (0.975, 0.45), (0.04, 0.93), (0.96, 0.93)):
        if sd(u_n, v_n) < 0.02:
            continue
        xn, zn = (u_n - 0.5) * width, top - v_n * sh
        xs, ys, zs = shape(xn, zn)
        hd = []
        for ring_y in (ys - 0.006, ys - 0.0015):
            hd.append([bm.verts.new((xs + 0.0065 * math.cos(2 * math.pi * q / 8), ring_y, zs + 0.0065 * math.sin(2 * math.pi * q / 8))) for q in range(8)])
        nf = []
        for q in range(8):
            q2 = (q + 1) % 8
            nf.append(bm.faces.new((hd[0][q], hd[0][q2], hd[1][q2], hd[1][q])))
        nf.append(bm.faces.new(list(reversed(hd[0]))))
        for ff in nf:
            ff.material_index = 1
            for l in ff.loops:
                l[uv].uv = (0.5, 0.5)
    ob = finish_obj(bm, name, [mat_name, 'Room_Plank'])
    # collider: one thin box over the hanging sheet
    lods_and_export(name, ob, [((0, -belly * 0.4, top - (height + drop) / 2), (width, 0.05, height + drop), 0)])
    REPORT[name]['sheet'] = dict(width=width, height=height, drop=drop, belly=belly, wrinkle=wrinkle, tear=tear)


def tarp_a():
    tarp('Room_TarpWindowA', 31, 1.32, 1.0, 0.12, 0.05, 0.6, 'Room_TarpBlue', 5, 0.16)


def tarp_b():
    tarp('Room_TarpWindowB', 52, 1.28, 0.96, 0.10, 0.06, 1.0, 'Room_TarpGrey', 4, 0.20)


# ---------------------------------------------------------------------------------------------------------------------
# Room_FrontScreen (dwelling v2, 2026-12-22): the timber frame that closes the cave mouth, with a door gap (the door is the user's own prop)
# and plastic sheets nailed TAUT on every edge (reference: desert cave dwelling, the sheets are stretched over the frame, not hanging).
# Local frame: origin = the screen plane's centre on the floor, +Y = out of the cliff, +X = the mouth profile's x (rn_dwelling2.py).
# Sheet: a flat grid with clean planar UVs first (real-world scale), outline snapped onto the cell's edge, then displaced: a slight
# pillow between the fixings, puckers radiating from every nail, one or two diagonal tension wrinkles, soft packing-fold creases, a
# small hole in some. Front and back sheet 2 mm apart. Frame members: rough timber, grain along each member, own UV offset each.

def screen_params():
    for sub in (E('RN_SCREEN_FROM', 'dwelling'), 'dwelling', 'dwelling_quick'):
        p = os.path.join(ROOT, sub, 'TT_Room_CliffDwelling_report.json')
        if os.path.exists(p):
            rep = json.load(open(p))
            if 'screen' in rep:
                log('screen from ' + p)
                return rep['screen']
    raise RuntimeError('no dwelling report with a screen: build the dwelling (rn_build.py, RN_ROOM=dwelling) first')


def beam(bm, p0, p1, w, d, seed, mat=2, segs=4, bow=0.008):
    """a rough square timber from p0 to p1 (w across in the screen plane, d deep along Y), grain along its length, slight bow and twist"""
    rnd = random.Random(seed)
    p0, p1 = Vector(p0), Vector(p1)
    ax = (p1 - p0)
    L = ax.length
    ax.normalize()
    yv = Vector((0, 1, 0))
    sv = ax.cross(yv).normalized()
    ph = rnd.uniform(0, 6.28)
    tw = rnd.uniform(-0.04, 0.04)
    off = (rnd.uniform(0, 1), rnd.uniform(0, 1))
    uv = bm.loops.layers.uv.verify()
    rings = []
    for i in range(segs + 1):
        t = i / segs
        c = p0 + ax * (L * t) + sv * (bow * math.sin(math.pi * t + ph) * 0.6)          # bows in the screen plane only: never through a sheet
        a_ = tw * (t - 0.5)
        s2 = sv * math.cos(a_) + yv * math.sin(a_)
        y2 = yv * math.cos(a_) - sv * math.sin(a_)
        ww = w * (1 + rnd.uniform(-0.06, 0.06))
        dd = d * (1 + rnd.uniform(-0.06, 0.06))
        rings.append([bm.verts.new(c + s2 * (sx * ww / 2) + y2 * (sy * dd / 2)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    faces = []
    perim = [0.0, w, w + d, 2 * w + d, 2 * w + 2 * d]
    for i in range(segs):
        for k in range(4):
            j = (k + 1) % 4
            f = bm.faces.new((rings[i][k], rings[i][j], rings[i + 1][j], rings[i + 1][k]))
            for l in f.loops:
                row = i if l.vert in rings[i] else i + 1
                kk = rings[row].index(l.vert)
                uu = perim[k] if kk == k else perim[k + 1]
                l[uv].uv = (uu / R_WOOD + off[0], (L * row / segs) / R_WOOD + off[1])
            faces.append(f)
    for rg in (list(reversed(rings[0])), rings[-1]):
        f = bm.faces.new(rg)
        for l in f.loops:
            l[uv].uv = (off[0] + 0.3 + l.vert.co.x / R_WOOD, off[1] + l.vert.co.y / R_WOOD)
        faces.append(f)
    for f in faces:
        f.material_index = mat
    return faces


def nail_head(bm, c, r, y0, thick, mat=1):
    """a round flat head (cap nail / washer) lying on the sheet, facing +Y"""
    uv = bm.loops.layers.uv.verify()
    seg = 16                      # 10 showed facets at 40 cm (2026-12-22)
    lo = [bm.verts.new((c[0] + r * math.cos(2 * math.pi * q / seg), y0, c[1] + r * math.sin(2 * math.pi * q / seg))) for q in range(seg)]
    hi = [bm.verts.new((c[0] + r * 0.92 * math.cos(2 * math.pi * q / seg), y0 + thick, c[1] + r * 0.92 * math.sin(2 * math.pi * q / seg))) for q in range(seg)]
    top = bm.verts.new((c[0], y0 + thick * 1.25, c[1]))
    fs = []
    for q in range(seg):
        q2 = (q + 1) % seg
        fs.append(bm.faces.new((lo[q], lo[q2], hi[q2], hi[q])))
        fs.append(bm.faces.new((hi[q], hi[q2], top)))
    for f in fs:
        f.material_index = mat
        for l in f.loops:
            l[uv].uv = (0.5 + (l.vert.co.x - c[0]) * 2, 0.5 + (l.vert.co.z - c[1]) * 2)


def front_screen():
    S = screen_params()
    prof = [tuple(p) for p in S['profile']]
    # the layout is built with the door on the -X side (planks in the narrow panel beside it, the wide side: stud, blue window, grey
    # sheet below - as in the reference); a door on the +X side builds the mirror image (profile mirrored now, geometry at the end)
    FLIP = S['door_x'] > 0
    if FLIP:
        prof = [(-x, z) for x, z in reversed(prof)]
    rnd = random.Random(61)
    poly = prof + [prof[0]]

    def x_at(z):
        """left and right x of the mouth outline at height z"""
        xs = []
        for (ax_, az), (bx, bz) in zip(poly[:-1], poly[1:]):
            if (az - z) * (bz - z) <= 0 and abs(bz - az) > 1e-9:
                xs.append(ax_ + (bx - ax_) * (z - az) / (bz - az))
        return (min(xs), max(xs)) if len(xs) >= 2 else (0.0, 0.0)

    def z_top(x):
        zs = []
        for (ax_, az), (bx, bz) in zip(poly[:-1], poly[1:]):
            if (ax_ - x) * (bx - x) <= 0 and abs(bx - ax_) > 1e-9:
                zs.append(az + (bz - az) * (x - ax_) / (bx - ax_))
        return max(zs) if zs else 0.0

    dx, dw, dh = (-S['door_x'] if FLIP else S['door_x']), S['door_w'], S['door_h']
    MOUTH_CROWN = max(z for _, z in prof)
    M = 0.045                                   # half a member's width (where the sheets are fixed)
    Pl, Pr = dx - dw / 2 - M, dx + dw / 2 + M   # door posts (centre lines)
    Rh = dh + M                                 # head rail, full width
    Rs = 0.95                                   # sill boards of the two window panes
    Rb = M
    INTO = 0.035                                # members and sheets reach this far into the rock (wedged in; no gap at the reveal)
    xl_lo, xr_lo = x_at(0.5)
    xl_s, xr_s = x_at(Rs)
    xl_h, xr_h = x_at(Rh)
    wide_side = 'r' if (xr_lo - Pr) > (Pl - xl_lo) else 'l'
    Ps = (Pr + xr_lo) / 2 if wide_side == 'r' else (Pl + xl_lo) / 2
    bm = new_bm()
    uv = bm.loops.layers.uv.verify()
    sd_ = [0]

    def seed():
        sd_[0] += 1
        return 700 + sd_[0]

    # --- frame: what very poor people put together - crooked bark poles dug into the floor and wedged under the arch, a crooked pole
    #     as head rail, scrap boards as sills, nothing square, nothing level, no two members alike. Every member's outer side lies in
    #     the plane just behind the sheets (y = -0.002), so the sheets lie on the frame.
    def pole(p0, p1, r0, r1, sides=7, rings=6, bow=0.02):
        rq = random.Random(seed())
        p0, p1 = Vector(p0), Vector(p1)
        ax = p1 - p0
        L_ = ax.length
        ax.normalize()
        yv = Vector((0, 1, 0))
        sv = ax.cross(yv).normalized()
        ph = [rq.uniform(0, 6.28) for _ in range(4)]
        off = (rq.uniform(0, 1), rq.uniform(0, 1))
        ringsv = []
        for i in range(rings + 1):
            t = i / rings
            rr = (r0 + (r1 - r0) * t) * (1 + 0.07 * math.sin(t * 9 + ph[0]))
            c = p0 + ax * (L_ * t) + sv * (bow * math.sin(math.pi * t * rq.uniform(0.8, 1.2) + ph[1] * 0.2) + 0.006 * math.sin(t * 11 + ph[2]))
            c.y = -0.002 - rr                     # the outer side in the sheets' plane
            ringsv.append([bm.verts.new(c + (sv * math.cos(2 * math.pi * k / sides) + yv * math.sin(2 * math.pi * k / sides)) * rr * (1 + 0.06 * math.sin(k * 2.1 + ph[3] + t * 4)))
                           for k in range(sides)])
        circ = 2 * math.pi * (r0 + r1) / 2
        for i in range(rings):
            for k in range(sides):
                j = (k + 1) % sides
                f = bm.faces.new((ringsv[i][k], ringsv[i][j], ringsv[i + 1][j], ringsv[i + 1][k]))
                f.material_index = 3
                for l in f.loops:
                    row = i if l.vert in ringsv[i] else i + 1
                    kk = ringsv[row].index(l.vert)
                    uu = (k / sides) if kk == k else ((k + 1) / sides)
                    l[uv].uv = (uu * circ / R_BARK + off[0], (L_ * row / rings) / R_BARK + off[1])
        for rg in (list(reversed(ringsv[0])), ringsv[-1]):
            f = bm.faces.new(rg)
            f.material_index = 3
            for l in f.loops:
                l[uv].uv = (off[0] + l.vert.co.x / R_BARK * 3, off[1] + l.vert.co.z / R_BARK * 3)

    def lean():
        return rnd.uniform(-0.02, 0.02)

    for x in (Pl, Pr):                          # door posts
        xt = x + lean()
        pole((x, 0, -0.03), (xt, 0, z_top(xt) + INTO), rnd.uniform(0.048, 0.056), rnd.uniform(0.036, 0.044))
    x0, x1 = x_at(Rh)                           # head rail: a crooked pole, the ends at different heights
    pole((x0 - INTO, 0, Rh + rnd.uniform(-0.02, 0.02)), (x1 + INTO, 0, Rh + rnd.uniform(-0.02, 0.02)), 0.042, 0.036, rings=8, bow=0.025)
    for (xa, xb) in ((x_at(Rs)[0] - INTO, Pl + 0.03), (Pr - 0.03, x_at(Rs)[1] + INTO)):      # sill boards: scrap planks, tilted
        beam(bm, (xa, -0.013, Rs + rnd.uniform(-0.022, 0.022)), (xb, -0.013, Rs + rnd.uniform(-0.022, 0.022)), rnd.uniform(0.085, 0.12), 0.022, seed(), segs=3, bow=0.006)
    xs_ = Ps + lean()                           # a thin stud in the wider side
    pole((Ps, 0, -0.03), (xs_, 0, Rh), 0.034, 0.028, bow=0.018)
    for side in (0, 1):                         # a pole against each reveal, dug in, wedged under the arch
        xr_ = x_at(1.0)[side] + (0.055 if side == 0 else -0.055)
        xt = xr_ + (0.03 if side == 0 else -0.03)
        pole((xr_, 0, -0.03), (xt, 0, z_top(xt) + INTO), 0.045, 0.036)
    mid = (Pl + Pr) / 2 + 0.07                  # a short stub pole over the door, head rail to the arch
    pole((mid, 0, Rh), (mid + 0.03, 0, z_top(mid + 0.03) + INTO), 0.032, 0.03, rings=3, bow=0.008)
    Ru = MOUTH_CROWN - 0.24                      # the upper rail under the arch: the top sheet is nailed to it, a dark gap above it (reference)
    xu0, xu1 = x_at(Ru)
    pole((xu0 - INTO, 0, Ru + rnd.uniform(-0.015, 0.02)), (xu1 + INTO, 0, Ru + rnd.uniform(-0.02, 0.015)), 0.036, 0.03, rings=7, bow=0.02)
    col_bm = bm.copy()                           # the cloth's collider: poles and boards (the planks are nailed over the sheets' edges)
    # the panel left of the door is boarded with scrap planks (reference): different widths, crooked, gaps, one short
    rp = random.Random(77)
    zb_ = 0.01
    while zb_ < Rs + 0.02:
        hgt = rp.uniform(0.12, 0.24)
        zc_ = zb_ + hgt / 2
        x0p = x_at(min(zc_, 1.5))[0] - INTO
        if rp.random() < 0.25:
            x0p += rp.uniform(0.15, 0.35)        # a short one: the frame shows behind
        x1p = Pl + rp.uniform(0.0, 0.05)
        tilt = rp.uniform(-0.02, 0.02)
        beam(bm, (x0p, 0.011, zc_ - tilt), (x1p, 0.011, zc_ + tilt), hgt, 0.02 + rp.uniform(0.0, 0.006), seed(), segs=3, bow=0.005)
        for xn in (x_at(1.0)[0] + 0.055, Pl):
            if xn > x0p + 0.03:
                for dzn in (-hgt * 0.28, hgt * 0.28):
                    nail_head(bm, (xn + rp.uniform(-0.01, 0.01), zc_ + dzn + rp.uniform(-0.01, 0.01)), 0.006, 0.0225, 0.002, mat=2)
        zb_ += hgt + rp.uniform(0.004, 0.02)

    # --- sheets: (name, material, cell sd function (x, z) -> > 0 inside, bbox, fixed edges for nails, hole). Fix kinds: 'v' vertical member,
    #     'h' horizontal member, 't' horizontal member at the sheet's TOP edge (the sheet droops in scallops between the nails there)
    def cell_rect(xa, xb, za, zb, reveal_l, reveal_r, top_arch=False, seed_=0):
        rq = random.Random(seed_)
        ph = [rq.uniform(0, 6.28) for _ in range(8)]

        def ov(t, k):       # a sheet's free edge runs 1-4 cm past the member's centre line, wavy (cut by hand), never stair-stepped
            return 0.012 + 0.013 * (1 + math.sin(t * 6.3 + ph[k])) + 0.005 * math.sin(t * 23 + ph[k + 4])

        def f(x, z):
            l_, r_ = x_at(min(max(z, 0.02), 2.6))
            left = (x - (l_ - INTO)) if reveal_l else (x - (xa - ov(z, 0)))
            right = ((r_ + INTO) - x) if reveal_r else ((xb + ov(z, 1)) - x)
            top = (z_top(x) + INTO - z) if top_arch else ((zb + ov(x, 2)) - z)
            return min(left, right, top, z - max(0.006, za - ov(x, 3)))
        return f

    G_ = 0.05                                  # bbox margin past the members (the overshoot)
    # every sheet its own kind and colour (reference photo: blue, clear and grey side by side; 2026-12-22 win_l clear, patch blue): what poor people got hold of - a crumpled blue tarp with holes, a grey film hanging loose
    # from its top edge, clear whitish film across the top with a patch nailed over it, a small blue piece by the planks. opt: nail spacing,
    # slack (cut too big), bending stiffness (tarp stiffer than film), how much the draught moves it, battens
    sheets = []
    sheets.append(('win_l', 'Room_TarpClear', cell_rect(None, Pl, Rs + 0.06, Rh, True, False, seed_=2), (xl_s - INTO - 0.05, Pl + G_, Rs + 0.06 - G_, Rh + G_),
                   [('v', Pl), ('t', Rh)], None, dict(step=(0.34, 0.5), slack=0.03, bend=0.3, wind=0.7, crease=0.006, crinkles=6)))
    sheets.append(('low_r', 'Room_TarpGrey', cell_rect(Pr, None, Rb, Rs, False, True, seed_=3), (Pr - G_, xr_lo + INTO + 0.05, 0.0, Rs + G_),
                   [('t', Rs)], None, dict(step=(0.2, 0.3), slack=0.04, bend=0.12, wind=0.4, batten=[Rs], crease=0.007, crinkles=5)))          # hangs from its top edge only
    sheets.append(('win_r', 'Room_TarpBlue', cell_rect(Pr, None, Rs - 0.14, Rh, False, True, seed_=4), (Pr - G_, xr_s + INTO + 0.05, Rs - 0.14 - G_, Rh + G_),
                   [('v', Pr), ('v', Ps), ('t', Rh)], [((Pr + xr_s) * 0.5 + 0.06, (Rs + Rh) * 0.5 + 0.1, 0.13), ((Pr + xr_s) * 0.5 + 0.4, Rs + 0.28, 0.07),
                                                       ((Pr + xr_s) * 0.5 - 0.25, Rs + 0.05, 0.05)],
                   dict(step=(0.24, 0.36), slack=0.04, bend=0.6, wind=1.0, crease=0.014, crinkles=4)))                                         # crumpled, its foot loose over the grey
    ztop = max(z_top(x) for x in [xl_h + (xr_h - xl_h) * k / 20 for k in range(21)])
    xl_u, xr_u = x_at(Ru)
    sheets.append(('top', 'Room_TarpClear', cell_rect(None, None, Rh, Ru, True, True, seed_=5), (xl_h - INTO - 0.05, xr_h + INTO + 0.05, Rh - G_, Ru + G_),
                   [('v', Pl), ('v', Pr), ('h', Rh), ('t', Ru)], [((Pl + Pr) * 0.5 + 0.55, Rh + 0.12, 0.05)], dict(step=(0.26, 0.36), slack=0.03, bend=0.1, wind=1.0, crease=0.005, crinkles=7)))
    pc_x, pc_z = (Pl + Pr) * 0.5 - 0.35, Rh + 0.13
    sheets.append(('patch', 'Room_TarpBlue', cell_rect(pc_x - 0.17, pc_x + 0.17, pc_z - 0.11, pc_z + 0.11, False, False, seed_=6),
                   (pc_x - 0.17 - G_, pc_x + 0.17 + G_, pc_z - 0.11 - G_, pc_z + 0.11 + G_), [('c', (pc_x - 0.17, pc_x + 0.17, pc_z - 0.11, pc_z + 0.11))], None,
                   dict(step=(0.3, 0.4), slack=0.02, bend=0.2, wind=0.3, crease=0.004, crinkles=2)))                                         # a patch nailed over the clear film
    mats = ['Room_TarpGrey', 'Room_TarpBlue', 'Room_Plank', 'Room_Log', 'Room_TarpClear']
    GRID = float(E('RN_SCREEN_GRID', '0.03'))
    sheet_objs = []
    for si, (nm, mat, sdf, bb, fixes, hole, opt) in enumerate(sheets):
        rs = random.Random(900 + si)
        xa, xb, za, zb = bb
        nx_ = max(4, int(math.ceil((xb - xa) / GRID)))
        nz_ = max(4, int(math.ceil((zb - za) / GRID)))
        # nails along the fixed edges (round cap heads), every 0.22-0.32 m
        nails = []
        st0, st1 = opt['step']
        for kind, val in fixes:
            if kind == 'c':                              # a patch: one nail near each corner
                cx0, cx1, cz0, cz1 = val
                nails += [(cx0 + 0.03 + rs.uniform(-0.01, 0.01), cz0 + 0.03), (cx1 - 0.03, cz0 + 0.03 + rs.uniform(-0.01, 0.01)),
                          (cx1 - 0.03 + rs.uniform(-0.01, 0.01), cz1 - 0.03), (cx0 + 0.03, cz1 - 0.03)]
            elif kind == 'v':
                z = za + rs.uniform(0.08, 0.14)
                while z < zb - 0.05:
                    if sdf(val, z) > -0.01 or sdf(val - 0.02, z) > -0.01 or sdf(val + 0.02, z) > -0.01:
                        nails.append((val + rs.uniform(-0.012, 0.012), z))
                    z += rs.uniform(st0, st1)
            else:
                x = xa + rs.uniform(0.09, 0.16)
                while x < xb - 0.05:
                    if sdf(x, val + 0.01) > -0.02 or sdf(x, val - 0.01) > -0.02:
                        nails.append((x, val + rs.uniform(-0.01, 0.01)))
                    x += rs.uniform(st0, st1)
        lines = [('v' if k == 'v' else 'h', v) for k, v in fixes if k != 'c']
        tops = [v for k, v in fixes if k == 't']
        top_line = tops[0] if tops else None
        tn = sorted(n for n in nails if top_line is not None and abs(n[1] - top_line) < 0.03)
        # loose film: a few large soft bulges and folds (no fine crumple - that read as hammered metal), plus the micro detail of the texture
        bulges = [(rs.uniform(xa, xb), rs.uniform(za, zb), rs.uniform(0.18, 0.4), rs.choice((-1, 1)) * rs.uniform(0.008, 0.02)) for _ in range(rs.randint(2, 4))]
        folds = [(rs.uniform(xa, xb), rs.uniform(za, zb), rs.uniform(-0.6, 0.6) + (math.pi / 2 if rs.random() < 0.6 else 0.0), rs.uniform(0.3, 0.6), rs.uniform(0.006, 0.013))
                 for _ in range(rs.randint(1, 3))]
        pillow = rs.choice((-1, 1)) * rs.uniform(0.01, 0.022)
        cx_, cz_ = (xa + xb) / 2, (za + zb) / 2

        def disp(x, z):
            """(dy out of the plane, dz down) of the flat sheet point (x, z)"""
            e_ = sdf(x, z)
            for kind, v in lines:
                e_ = min(e_, abs((x if kind == 'v' else z) - v) - M)
            env = smooth(e_ / 0.1)                       # 0 on the frame and at the edges, 1 from 10 cm in
            w = pillow * smooth(e_ / 0.4)
            for bx, bz, br, ba in bulges:
                w += ba * math.exp(-((x - bx) ** 2 + (z - bz) ** 2) / (br * br))
            for fx, fz, fa, fl, famp in folds:            # a soft ridge: mostly up-down (gravity), some slanting
                ca, sa = math.cos(fa), math.sin(fa)
                along_ = (x - fx) * ca + (z - fz) * sa
                acr = -(x - fx) * sa + (z - fz) * ca
                w += famp * math.exp(-(acr / 0.035) ** 2) * math.exp(-(along_ / fl) ** 2)
            for nx0, nz0 in nails:                       # puckers radiating from each nail
                rx, rz = x - nx0, z - nz0
                rr = math.hypot(rx, rz)
                if rr < 0.25:
                    th = math.atan2(rz, rx)
                    w += 0.004 * math.exp(-rr / 0.07) * math.sin(5 * th + nx0 * 31 + nz0 * 17) * smooth(rr / 0.025)
            w *= env
            dz = 0.0
            if top_line is not None and len(tn) >= 2 and z < top_line + 0.06:
                # scallops: between two nails of the top edge the sheet droops, most at the edge itself, and stands out a little
                for (x0_, _), (x1_, _) in zip(tn[:-1], tn[1:]):
                    if x0_ <= x <= x1_:
                        t_ = (x - x0_) / max(x1_ - x0_, 1e-3)
                        sag = 0.02 * ((x1_ - x0_) / 0.3) * math.sin(math.pi * t_) * math.exp(-max(0.0, top_line - z) / 0.14)
                        dz -= sag
                        w += 0.45 * sag
                        break
                for nx0, nz0 in tn:                      # a long fold hangs from every top nail, wider as it falls
                    if z < nz0:
                        dd_ = nz0 - z
                        fall = math.exp(-dd_ / 0.45) * smooth(dd_ / 0.05)
                        wid = 0.025 + 0.04 * dd_
                        w += 0.012 * math.exp(-((x - nx0) / wid) ** 2) * fall
            return w, dz

        def sdv_(x, z):
            v = sdf(x, z)
            for hi_, (hx, hz, hr) in enumerate(hole or ()):
                th = math.atan2(z - hz, x - hx)
                lim = hr * (0.75 + 0.2 * math.sin(3 * th + si + hi_) + 0.1 * math.sin(7 * th + 2 * si) + 0.06 * math.sin(13 * th + hi_))
                v = min(v, math.hypot(x - hx, z - hz) - lim)
            return v

        def grad_(x, z):
            e = 0.003
            gx = (sdv_(x + e, z) - sdv_(x - e, z)) / (2 * e)
            gz = (sdv_(x, z + e) - sdv_(x, z - e)) / (2 * e)
            n_ = math.hypot(gx, gz) or 1.0
            return gx / n_, gz / n_

        # the full grid over the box; every vertex outside the outline is moved onto it along the outline's gradient (a smooth cut edge,
        # no stair steps); cells with all corners outside, or with one far outside, are dropped
        flat = [[(xa + (xb - xa) * i / nx_, za + (zb - za) * j / nz_) for i in range(nx_ + 1)] for j in range(nz_ + 1)]
        s0 = {}
        snapped = {}
        for j in range(nz_ + 1):
            for i in range(nx_ + 1):
                x, z = flat[j][i]
                s0[(j, i)] = s_ = sdv_(x, z)
                for _ in range(5):
                    if s_ > -1e-4:
                        break
                    gx, gz = grad_(x, z)
                    x -= gx * s_
                    z -= gz * s_
                    s_ = sdv_(x, z)
                snapped[(j, i)] = (x, z)
        cells = []
        for j in range(nz_):
            for i in range(nx_):
                cs_ = [(j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i)]
                sv_ = [s0[c] for c in cs_]
                if max(sv_) > 0.0 and min(sv_) > -2.5 * GRID:
                    cells.append((j, i))
        used = set()
        for j, i in cells:
            used.update([(j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i)])
        # the flat sheet: clean planar UVs on the grid BEFORE the cloth simulation (AGENTS.md rule 3); pins at the nails, under the battens
        # and where the sheet is tucked into the rock
        y0 = 0.0075 + 0.0015 * si                     # in front of the frame (outer side at -0.002..+0.001) and outside its 3 mm collision shell
        off = (rs.uniform(0, 1), rs.uniform(0, 1))
        mi = mats.index(mat)
        sb = bmesh.new()
        suv = sb.loops.layers.uv.verify()
        dl = sb.verts.layers.deform.verify()
        vmap = {}
        for key in used:
            x0, z0 = snapped[key]
            vmap[key] = sb.verts.new((x0, y0, z0))
        for j, i in cells:
            cs_ = [(j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i)]
            vs_ = [vmap[c] for c in cs_]
            try:
                f = sb.faces.new(list(reversed(vs_)))       # normal +Y (out)
            except ValueError:
                continue
            f.material_index = mi
            for l in f.loops:
                key = next(c for c in cs_ if vmap[c] is l.vert)
                x0, z0 = snapped[key]
                l[suv].uv = (x0 / R_PLASTIC + off[0], z0 / R_PLASTIC + off[1])
        batten_z = list(opt.get('batten', ()))
        npin = 0
        for v in sb.verts:
            x, z = v.co.x, v.co.z
            pin = any(math.hypot(x - nx0, z - nz0) < 0.024 for nx0, nz0 in nails)
            pin = pin or any(abs(z - bz) < 0.017 for bz in batten_z)
            if not pin:
                l_, r_ = x_at(min(max(z, 0.02), 2.6))
                pin = x < l_ + 0.008 or x > r_ - 0.008 or z > z_top(x) - 0.008
            if pin:
                v[dl][0] = 1.0
                npin += 1
        # 2026-12-22 (user: plastic bag look, not curtain swags): the film comes off a folded pack. Its rest shape gets the fold grid
        # (flat facets meeting at sharp creases, a small zigzag across and up) and a few long diagonal crinkles; the angular bending
        # model keeps these creases through the cloth run. Outward only (the frame's collision shell is behind y0); pinned points stay put.
        cr = opt.get('crease', 0.0)
        if cr > 0.0:
            fx_, fz_ = rs.uniform(0.26, 0.42), rs.uniform(0.22, 0.36)
            ph_x, ph_z = rs.uniform(0, 1), rs.uniform(0, 1)
            ax_, az_ = cr * rs.uniform(0.8, 1.2), cr * rs.uniform(0.5, 0.9)
            crk = [(rs.uniform(xa, xb), rs.uniform(za, zb), rs.uniform(0, math.pi), rs.uniform(0.15, 0.45), rs.uniform(0.012, 0.03),
                    cr * rs.uniform(0.4, 0.9)) for _ in range(opt.get('crinkles', 4))]

            def tri_(t):
                t = t - math.floor(t)
                return 1.0 - abs(2.0 * t - 1.0)

            for v in sb.verts:
                if v[dl].get(0, 0.0) > 0.5:
                    continue
                x, z = v.co.x, v.co.z
                e_ = sdf(x, z)
                for kind, lv in lines:
                    e_ = min(e_, abs((x if kind == 'v' else z) - lv) - M)
                for nx0, nz0 in nails:
                    e_ = min(e_, math.hypot(x - nx0, z - nz0) - 0.02)
                w = ax_ * tri_(x / fx_ + ph_x) + az_ * tri_(z / fz_ + ph_z)
                for kx, kz, ka, kl, kw, kamp in crk:
                    ca, sa = math.cos(ka), math.sin(ka)
                    al_ = (x - kx) * ca + (z - kz) * sa
                    ac_ = -(x - kx) * sa + (z - kz) * ca
                    if abs(al_) < kl and abs(ac_) < kw:
                        w += kamp * (1.0 - abs(ac_) / kw) * (1.0 - (al_ / kl) ** 2)
                v.co.y += w * smooth(max(e_, 0.0) / 0.07)
        me_s = bpy.data.meshes.new('sheet_' + nm)
        sb.to_mesh(me_s)
        sb.free()
        for m_ in mats:
            me_s.materials.append(bpy.data.materials.get(m_) or bpy.data.materials.new(m_))
        ob_s = bpy.data.objects.new('sheet_' + nm, me_s)
        bpy.context.scene.collection.objects.link(ob_s)
        ob_s.vertex_groups.new(name='pin')
        sheet_objs.append((ob_s, opt))
        REPORT.setdefault('_screen_sheets', {})[nm] = dict(verts=len(me_s.vertices), pinned=npin, nails=len(nails))
        # cap nails (round heads: roofing-felt nails / bottle caps) and the battens: added to the frame mesh, they never move
        for nx0, nz0 in nails:
            nail_head(bm, (nx0, nz0), rs.uniform(0.015, 0.021), y0 + 0.0005, 0.003, mat=2)
        for bz in batten_z:
            xs_ = [x for x in (xa + 0.02 + (xb - xa - 0.04) * k / 40 for k in range(41)) if sdf(x, bz) > -0.03]
            if xs_:
                beam(bm, (min(xs_), y0 + 0.011, bz), (max(xs_), y0 + 0.011, bz + rs.uniform(-0.006, 0.006)), 0.04, 0.016, seed(), mat=2, segs=3, bow=0.003)

    # --- cloth: the sheets were cut a little too big (slack), gravity pulls them, a light wind from outside presses them onto the crooked
    #     frame (collider: poles, boards and the floor). The settled frame is baked into the mesh; then the back side, 2 mm behind.
    #     2026-12-22: a wind from OUTSIDE pushed the film through the 4 cm poles; now a weak draught from the cave pushes the sheets
    #     outwards, away from the frame (they billow between the nails, as in the reference), collider thicker and checked more often
    SLACK = float(E('RN_SCREEN_SLACK', '0.08'))
    NFR = int(E('RN_SCREEN_FRAMES', '70'))
    cb = col_bm.copy()
    bmesh.ops.recalc_face_normals(cb, faces=cb.faces[:])        # outward: a collider with inverted faces pushes the film through it
    for (x0_, x1_, z_) in ((-2.4, 2.4, -0.001),):          # the floor
        vv = [cb.verts.new((x0_, -0.6, z_)), cb.verts.new((x1_, -0.6, z_)), cb.verts.new((x1_, 0.6, z_)), cb.verts.new((x0_, 0.6, z_))]
        cb.faces.new(vv)
    me_c = bpy.data.meshes.new('screen_collider')
    cb.to_mesh(me_c)
    cb.free()
    col_ob = bpy.data.objects.new('screen_collider', me_c)
    bpy.context.scene.collection.objects.link(col_ob)
    col_ob.modifiers.new('col', 'COLLISION')
    col_ob.collision.thickness_outer = 0.003
    col_ob.collision.cloth_friction = 8.0
    bpy.ops.object.effector_add(type='WIND', location=(0.0, -1.5, 1.4), rotation=(-math.pi / 2, 0.0, 0.0))   # local +Z -> +Y: out of the cave
    wind = bpy.context.active_object
    wind.field.strength = float(E('RN_SCREEN_WIND', '0.15'))
    wind.field.noise = 0.6
    wind.field.flow = 0.0
    scn = bpy.context.scene
    scn.frame_start, scn.frame_end = 1, NFR
    for ob_s, opt in sheet_objs:
        md = ob_s.modifiers.new('cloth', 'CLOTH')
        st = md.settings
        st.quality = 10
        st.mass = 0.04                                  # thin film
        st.air_damping = 2.0
        st.tension_stiffness = st.compression_stiffness = 12.0
        st.shear_stiffness = 4.0
        st.bending_stiffness = opt['bend']
        st.shrink_min = -opt['slack'] * SLACK / 0.08          # RN_SCREEN_SLACK scales every sheet's own slack (0.08 = as set)
        st.effector_weights.wind = opt['wind']
        st.vertex_group_mass = 'pin'
        st.pin_stiffness = 1.0
        cs = md.collision_settings
        cs.use_collision = True
        cs.distance_min = 0.003
        cs.collision_quality = 4
        cs.use_self_collision = False
        md.point_cache.frame_start, md.point_cache.frame_end = 1, NFR
    for fr in range(1, NFR + 1):
        scn.frame_set(fr)
    dg = bpy.context.evaluated_depsgraph_get()
    moved = 0.0
    for ob_s, _opt in sheet_objs:
        me_e = bpy.data.meshes.new_from_object(ob_s.evaluated_get(dg))
        sb = bmesh.new()
        sb.from_mesh(me_e)
        bpy.data.meshes.remove(me_e)
        moved = max([moved] + [abs(v.co.y) for v in sb.verts])
        sb.normal_update()
        fr_ = sb.faces[:]
        if E('RN_SCREEN_GLASS', '1') == '1':
            # 2026-12-22 film test: the films use MatPBRBasicGlass (Cull none, alpha blend, backscatter): one layer only,
            # a back copy 2 mm behind would blend twice and flicker in sorting. RN_SCREEN_GLASS=0 = opaque films with back side
            me_f = bpy.data.meshes.new('tmp_sheet')
            sb.to_mesh(me_f)
            sb.free()
            for m_ in mats:
                me_f.materials.append(bpy.data.materials.get(m_))
            bm.from_mesh(me_f)
            bpy.data.meshes.remove(me_f)
            continue
        back = bmesh.ops.duplicate(sb, geom=fr_)
        bvs = [g for g in back['geom'] if isinstance(g, bmesh.types.BMVert)]
        bfs = [g for g in back['geom'] if isinstance(g, bmesh.types.BMFace)]
        nrm = {v: v.normal.copy() for v in sb.verts if v not in set(bvs)}
        vmap_b = back['vert_map']
        for v_src, v_dst in vmap_b.items():
            if isinstance(v_src, bmesh.types.BMVert) and v_src in nrm:
                v_dst.co = v_src.co - nrm[v_src] * 0.002
        bmesh.ops.reverse_faces(sb, faces=bfs)
        me_f = bpy.data.meshes.new('tmp_sheet')
        sb.to_mesh(me_f)
        sb.free()
        for m_ in mats:
            me_f.materials.append(bpy.data.materials.get(m_))
        bm.from_mesh(me_f)                               # appended to the frame mesh (same slot order)
        bpy.data.meshes.remove(me_f)
        bpy.data.objects.remove(ob_s)
    bpy.data.objects.remove(col_ob)
    bpy.data.objects.remove(wind)
    REPORT.setdefault('_screen_sheets', {})['cloth'] = dict(slack=SLACK, frames=NFR, max_abs_y=round(moved, 3))
    log('cloth settled: %d sheets, %d frames, slack %.2f, sheets reach |y| <= %.3f m' % (len(sheet_objs), NFR, SLACK, moved))
    bmesh.ops.dissolve_degenerate(bm, dist=0.0006, edges=bm.edges[:])         # slivers where outline projection met
    bmesh.ops.recalc_face_normals(bm, faces=[f for f in bm.faces if f.material_index in (2, 3)])      # timber and nails only: the thin sheets keep their sides
    if FLIP:
        for v in bm.verts:
            v.co.x = -v.co.x
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    ob = finish_obj(bm, 'Room_FrontScreen', mats, smooth_all=True, recalc=False)
    # collider: the panels either side of the door and above it (the door gap stays open)
    xl0, xr0 = x_at(0.5)
    boxes = [(((xl0 + Pl) / 2, -0.03, Rh / 2), (Pl - xl0 + 0.05, 0.1, Rh), 0), (((Pr + xr0) / 2, -0.03, Rh / 2), (xr0 - Pr + 0.05, 0.1, Rh), 0),
             (((xl_h + xr_h) / 2, -0.03, (Rh + ztop) / 2), (xr_h - xl_h, 0.1, ztop - Rh), 0)]
    if FLIP:
        boxes = [((-c_[0], c_[1], c_[2]), sz_, yw_) for c_, sz_, yw_ in boxes]
    lods_and_export('Room_FrontScreen', ob, boxes)
    REPORT['Room_FrontScreen']['frame'] = dict(door_posts=(round(Pl, 3), round(Pr, 3)), head=round(Rh, 3), sill=Rs, stud=round(Ps, 3), sheets=[s_[0] for s_ in sheets], mirrored=FLIP)


BUILD = dict(screen=front_screen, bunk=bunk, pitcover=pitcover, latrinepit=latrine_pit, firering=fire_ring, stovepipe=stovepipe, tarpa=tarp_a, tarpb=tarp_b)      # sacks() dropped: not core to the scene (review 2026-12-21)
for nm, fn in BUILD.items():
    if ONLY and nm not in ONLY:
        continue
    fn()
    # clear the scene for the next prop
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
json.dump(REPORT, open(os.path.join(OUT, 'props_report.json'), 'w'), indent=1)
log('props done')
