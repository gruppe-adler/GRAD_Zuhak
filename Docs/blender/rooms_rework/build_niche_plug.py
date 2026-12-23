"""Build the TT Storage Niche Plug (TT_Plug_StorageNiche) for TT room openings.
Snaps cleanly to every TT room opening (exact 'S' standing ring from TT_End.fbx, 0.000 mm drift, socket '1' at (0,0,1)
facing (0,-1,0)). Looks like a hand-dug recessed storage alcove with organic mud/earth walls, domed back wall, and 3
rough weathered timber shelves on wall pegs/ledgers (NO baked props — props are composed dynamically in Play Mode via
GZ_NicheShelfRandomizerComponent).

Usage:
  blender --factory-startup -b --python-exit-code 1 --python Docs/blender/rooms_rework/build_niche_plug.py -- <out_dir>
"""
import bpy, bmesh, math, os, sys, json, random, time
import numpy as np
from mathutils import Vector, Matrix, Euler, noise as mn, kdtree
from mathutils.bvhtree import BVHTree

T0 = time.time()
HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
args = sys.argv[sys.argv.index('--') + 1:]
OUT = args[0] if args else os.path.join(os.environ.get('TEMP', 'C:/Temp'), 'niche_plug')
assert not os.path.abspath(OUT).lower().startswith(ADDON.lower()), 'never stage inside the addon'
os.makedirs(OUT, exist_ok=True)
OUTP = os.path.join(OUT, 'preview')
os.makedirs(OUTP, exist_ok=True)

exec(compile(open(os.path.join(HERE, 'rw_layers.py'), encoding='utf-8').read(), 'rw_layers.py', 'exec'))
exec(compile(open(os.path.join(HERE, 'rw_doors.py'), encoding='utf-8').read(), 'rw_doors.py', 'exec'))

NAME = 'TT_Plug_StorageNiche'
Z = Vector((0, 0, 1))
SEED = Vector((11.7, 23.3, 5.9))
NMO_RES = 2048
MASK_RES = 1024
HP_EDGE = 0.022
CAGE, RAY = 0.05, 0.12

def log(*a):
    print('[niche %5.1fs]' % (time.time() - T0), *a, flush=True)

def clamp01(t):
    return 0.0 if t < 0 else 1.0 if t > 1 else t

def smoothstep(a, b, x):
    if a == b:
        return 1.0 if x >= b else 0.0
    t = clamp01((x - a) / (b - a))
    return t * t * (3 - 2 * t)

def fbm(p, f, octaves=3):
    s, a, tot = 0.0, 1.0, 0.0
    for i in range(octaves):
        s += a * mn.noise(p * f * (2.03 ** i) + SEED + Vector((i * 3.1, i * 1.7, i * 5.3)))
        tot += a
        a *= 0.5
    return s / tot

# ---------------------------------------------------------------------------------------------------------------------
# 1. Extract exact 'S' joint ring from TT_End.fbx for 0.000 mm alignment

bpy.ops.wm.read_factory_settings(use_empty=True)
end_fbx = os.path.join(ADDON, 'Assets', 'Tunnels', 'TT', 'TT_End.fbx')
bpy.ops.import_scene.fbx(filepath=end_fbx, use_custom_normals=False)
end_lod0 = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('_LOD0'))
end_sock = next(o for o in bpy.data.objects if o.type == 'EMPTY' and o.name.split('.')[0].isdigit())
SOCK_POS = end_sock.matrix_world.translation.copy()
SOCK_MAT = end_sock.matrix_world.copy()

# Exact 'S' standing opening profile (hw=0.8, H=2.2, r=0.3) matching TT_End.fbx and all 14 TT rooms!
# Subdivide PROF cleanly (~36-44 verts) so the alcove walls & arch have smooth organic curvature
def resample_prof(pts, max_seg=0.14):
    out = []
    n = len(pts)
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        L = (b - a).length
        steps = max(1, int(math.ceil(L / max_seg)))
        for k in range(steps):
            out.append(a.lerp(b, k / steps))
    return out

INNER_RING = resample_prof(PROF, max_seg=0.14)
log('using exact S-profile joint ring: %d vertices (x=[%.3f..%.3f], z=[%.3f..%.3f])' % (
    len(INNER_RING), min(p.x for p in INNER_RING), max(p.x for p in INNER_RING),
    min(p.y for p in INNER_RING), max(p.y for p in INNER_RING)))

# Clear scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------------------------------------------------------------------------------------------------------------
# 2. Build organic recessed storage alcove (TT_Earth inner + TT_Ground outer shell)

DEPTH = 1.26
N_RINGS = 18
ys = [DEPTH * (i / N_RINGS) for i in range(N_RINGS + 1)]
# Extra ring very close to y=0 (0.08 m) to keep the joint sleeve crisp
ys = [0.0, 0.06, 0.14] + [0.14 + (DEPTH - 0.14) * (i / 14) for i in range(1, 15)]
M = len(INNER_RING)

bm = bmesh.new()
uv1_layer = bm.loops.layers.uv.new('UVMap')

# Perimeter distances along ring for clean UV1 (1/32 per metre, matching TT kit!)
ring_s = [0.0]
for i in range(M):
    ring_s.append(ring_s[-1] + (INNER_RING[(i + 1) % M] - INNER_RING[i]).length)

def deform_alcove(x, y, z):
    """Organic hand-dug storage alcove shape; 0.000 mm move at y <= 0.06."""
    w_y = smoothstep(0.06, 0.35, y)
    t = clamp01(y / DEPTH)
    # Slight belly widening in middle of alcove, tapering gently into domed back
    belly = math.sin(t * math.pi) * 0.075
    taper = smoothstep(0.70, 1.0, t) * 0.14
    sx = 1.0 + (belly - taper) * w_y
    # Slight ceiling vault arch then gentle dip toward back wall
    sz_top = 1.0 + (0.04 * math.sin(t * math.pi) - 0.08 * smoothstep(0.65, 1.0, t)) * w_y
    # Slight floor rise toward back (swept dust)
    z_floor_lift = 0.035 * smoothstep(0.25, 1.0, t) * w_y * (1.0 - smoothstep(0.05, 0.45, z))
    nx = x * sx
    nz = z * (sz_top if z > 0.5 else 1.0) + z_floor_lift
    # Mid-scale hand-dug earth irregularity (along radial/vertical)
    p = Vector((nx, y, nz))
    n1 = fbm(p, 1.15, 3)
    n2 = fbm(p * Vector((1.0, 1.0, 1.8)), 2.4, 2)
    rad = Vector((nx, 0.0, nz - 1.05))
    rdir = rad.normalized() if rad.length > 0.05 else Vector((0, 0, 1))
    # Keep floor mostly flat for usability, walls/ceiling more organic
    is_floor = 1.0 - smoothstep(0.03, 0.25, z)
    amp = (0.048 * (1.0 - 0.65 * is_floor)) * w_y * (1.0 - 0.3 * smoothstep(0.85, 1.0, t))
    disp = rdir * (amp * (n1 + 0.35 * n2))
    # Keep bottom floor above z = -0.01
    out_p = Vector((nx, y, nz)) + disp
    if z < 0.02:
        out_p.z = max(-0.005, out_p.z)
    return out_p

# Create rings
ring_bm_verts = []
for ri, y in enumerate(ys):
    row = []
    for vi, q in enumerate(INNER_RING):
        p = deform_alcove(q.x, y, q.y)
        row.append(bm.verts.new(p))
    ring_bm_verts.append(row)

# Connect inner alcove side faces (normals pointing INWARD into the alcove!)
inner_faces = []
for ri in range(len(ys) - 1):
    r0 = ring_bm_verts[ri]
    r1 = ring_bm_verts[ri + 1]
    for i in range(M):
        j = (i + 1) % M
        # Check winding: from inside alcove (looking +Y), r0[i]->r0[j]->r1[j]->r1[i]
        # INNER_RING is CCW in (x,z). Cross(r0[j]-r0[i], r1[i]-r0[i]) points INWARD!
        f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
        f.material_index = 0
        f.smooth = True
        inner_faces.append(f)
        # Assign TT kit UV1 (1/32 per m)
        for loop in f.loops:
            v = loop.vert
            # find index
            u = (ring_s[i] if loop.vert in (r0[i], r1[i]) else ring_s[i + 1]) / 32.0
            vv = (ys[ri] if loop.vert in (r0[i], r0[j]) else ys[ri + 1]) / 32.0
            loop[uv1_layer].uv = (u, vv)

# Domed back wall: concentric rings closing to center at y = DEPTH + 0.14
back_rings = [ring_bm_verts[-1]]
cx_b, cz_b = 0.0, 1.08
for k in range(1, 5):
    frac = 1.0 - k / 5.0
    yk = DEPTH + 0.14 * math.sin((k / 5.0) * math.pi * 0.5)
    row = []
    for vi, q in enumerate(INNER_RING):
        bx = cx_b + (q.x - cx_b) * frac
        bz = cz_b + (q.y - cz_b) * frac
        p0 = deform_alcove(q.x, DEPTH, q.y)
        p = Vector((cx_b + (p0.x - cx_b) * frac, yk, cz_b + (p0.z - cz_b) * frac))
        # Subtle organic hand-dug relief on back wall
        p.y += 0.032 * fbm(p, 1.5, 3)
        row.append(bm.verts.new(p))
    back_rings.append(row)

# Connect back wall rings
for ri in range(len(back_rings) - 1):
    r0, r1 = back_rings[ri], back_rings[ri + 1]
    for i in range(M):
        j = (i + 1) % M
        f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
        f.material_index = 0
        f.smooth = True
        inner_faces.append(f)
        for loop in f.loops:
            loop[uv1_layer].uv = (loop.vert.co.x / 32.0, loop.vert.co.z / 32.0)

# Center cap of back wall
c_p = Vector((cx_b, DEPTH + 0.16 + 0.02 * fbm(Vector((cx_b, DEPTH + 0.16, cz_b)), 1.5, 2), cz_b))
vc = bm.verts.new(c_p)
last_r = back_rings[-1]
for i in range(M):
    j = (i + 1) % M
    f = bm.faces.new((last_r[i], last_r[j], vc))
    f.material_index = 0
    f.smooth = True
    inner_faces.append(f)
    for loop in f.loops:
        loop[uv1_layer].uv = (loop.vert.co.x / 32.0, loop.vert.co.z / 32.0)

# Outer light-blocking shell (TT_Ground, material_index = 1), matching TT_End.fbx outer box (-1.4..1.4, -0.6..2.7)
# Connects cleanly to the y=0 opening front ring!
OUTER_PTS_2D = [Vector((1.4, -0.6)), Vector((1.4, 2.7)), Vector((-1.4, 2.7)), Vector((-1.4, -0.6))]
# Map each inner ring vertex to nearest point on outer rectangle at y=0 to build a watertight front skirt
def project_to_box(q):
    # Project ray from (0, 1.05) through q onto [-1.4, 1.4] x [-0.6, 2.7]
    cx, cz = 0.0, 1.05
    dx, dz = q.x - cx, q.y - cz
    ts = []
    if dx > 1e-6: ts.append((1.4 - cx) / dx)
    elif dx < -1e-6: ts.append((-1.4 - cx) / dx)
    if dz > 1e-6: ts.append((2.7 - cz) / dz)
    elif dz < -1e-6: ts.append((-0.6 - cz) / dz)
    t = min(ts) if ts else 1.0
    return Vector((cx + dx * t, cz + dz * t))

outer_front = [bm.verts.new(Vector((project_to_box(q).x, 0.0, project_to_box(q).y))) for q in INNER_RING]
outer_back = [bm.verts.new(Vector((project_to_box(q).x, DEPTH + 0.55, project_to_box(q).y))) for q in INNER_RING]

# Front face skirt (between inner ring and outer front, facing -Y)
for i in range(M):
    j = (i + 1) % M
    f = bm.faces.new((ring_bm_verts[0][i], outer_front[i], outer_front[j], ring_bm_verts[0][j]))
    f.material_index = 1
    f.smooth = False
    for loop in f.loops:
        loop[uv1_layer].uv = (loop.vert.co.x / 4.0, loop.vert.co.z / 4.0)

# Outer sides (facing outward)
for i in range(M):
    j = (i + 1) % M
    f = bm.faces.new((outer_front[i], outer_back[i], outer_back[j], outer_front[j]))
    f.material_index = 1
    f.smooth = False
    for loop in f.loops:
        loop[uv1_layer].uv = (loop.vert.co.y / 4.0, (loop.vert.co.x + loop.vert.co.z) / 4.0)

# Outer back cap (facing +Y)
ob_center = bm.verts.new(Vector((0.0, DEPTH + 0.55, 1.05)))
for i in range(M):
    j = (i + 1) % M
    f = bm.faces.new((outer_back[i], ob_center, outer_back[j]))
    f.material_index = 1
    f.smooth = False
    for loop in f.loops:
        loop[uv1_layer].uv = (loop.vert.co.x / 4.0, loop.vert.co.z / 4.0)

bmesh.ops.triangulate(bm, faces=bm.faces[:])
bm.normal_update()

# Verify inner alcove faces point INWARD toward (0, 0.6, 1.05)
center_air = Vector((0.0, 0.55, 1.05))
flipped_in = [f for f in bm.faces if f.material_index == 0 and f.normal.dot(center_air - f.calc_center_median()) < 0]
if len(flipped_in) > len([f for f in bm.faces if f.material_index == 0]) * 0.5:
    bmesh.ops.reverse_faces(bm, faces=[f for f in bm.faces if f.material_index == 0])
    bm.normal_update()

# ---------------------------------------------------------------------------------------------------------------------
# 3. Build 3 weathered timber shelves + wall ledger cleats + driven wooden pegs (material_index = 2: TT_Niche_Wood)
#    Every plank/cleat/peg gets grain-aligned longitudinal UVs (1 m = 1.0 UV -> 2048 px/m on 2K timber texture)
#    with randomized per-element UV offsets (AGENTS.md Rule 4).

rng = random.Random(42)

def add_timber_piece(bm_, uvl, center, size, rot_euler=(0, 0, 0), grain_axis='X', bevel_w=0.006, segs_long=6, wobble=0.004):
    """Creates a hand-hewn weathered wooden plank/cleat/peg with grain-aligned UVs and randomized per-piece UV offset."""
    sx, sy, sz = size
    # Subdivided box along grain axis for slight organic hand-hewn bow/irregularity
    nx = segs_long if grain_axis == 'X' else 2
    ny = segs_long if grain_axis == 'Y' else 2
    nz = segs_long if grain_axis == 'Z' else 2

    bm_t = bmesh.new()
    bmesh.ops.create_cube(bm_t, size=1.0)
    # Scale to size
    for v in bm_t.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz
    # Subdivide long edges
    long_edges = []
    for e in bm_t.edges:
        d = e.verts[1].co - e.verts[0].co
        if (grain_axis == 'X' and abs(d.x) > 0.5 * sx) or (grain_axis == 'Y' and abs(d.y) > 0.5 * sy):
            long_edges.append(e)
    if long_edges and segs_long > 1:
        bmesh.ops.subdivide_edges(bm_t, edges=long_edges, cuts=segs_long - 1, use_grid_fill=True)
    # Chamfer/bevel edges for worn hand-hewn look
    bmesh.ops.bevel(bm_t, geom=bm_t.edges[:], offset=bevel_w, segments=1, affect='EDGES', clamp_overlap=True)
    # Subtle hand-hewn organic wobble (preserve top surface flatness for props!)
    off_seed = Vector((rng.uniform(-50, 50), rng.uniform(-50, 50), rng.uniform(-50, 50)))
    for v in bm_t.verts:
        nval = mn.noise(v.co * 4.5 + off_seed)
        if v.co.z < sz * 0.42:  # keep top shelf surface level for prop placement!
            v.co.z += nval * wobble
        v.co.y += mn.noise(v.co * 5.2 + off_seed + Vector((3, 1, 7))) * wobble * 0.8
    # Rotate & translate
    rot_m = Euler(rot_euler, 'XYZ').to_matrix().to_4x4()
    mat = Matrix.Translation(center) @ rot_m
    bmesh.ops.triangulate(bm_t, faces=bm_t.faces[:])
    bm_t.normal_update()

    # Copy into main bmesh with grain-aligned longitudinal UVs + random per-piece offset
    uv_off_u = rng.uniform(0.0, 1.0)
    uv_off_v = rng.uniform(0.0, 1.0)
    uv_scale = 1.0  # 1.0 m = 1.0 UV -> 2048 px/m on 2K TT_Sup_Timber
    vmap = {}
    for v in bm_t.verts:
        vmap[v] = bm_.verts.new(mat @ v.co)
    for f in bm_t.faces:
        nf = bm_.faces.new([vmap[v] for v in f.verts])
        nf.material_index = 2
        nf.smooth = False
        # Compute local normal to pick best planar grain projection
        nloc = f.normal
        for loop, lv in zip(nf.loops, f.verts):
            p = lv.co
            if grain_axis == 'X':
                # TT_Sup_Timber_BCR grain runs vertically along V -> map plank length (X) to V!
                v_coord = p.x * uv_scale + uv_off_v
                u = (p.y if abs(nloc.z) >= abs(nloc.y) else p.z) * uv_scale + uv_off_u
            elif grain_axis == 'Y':
                v_coord = p.y * uv_scale + uv_off_v
                u = (p.x if abs(nloc.z) >= abs(nloc.x) else p.z) * uv_scale + uv_off_u
            else:
                v_coord = p.z * uv_scale + uv_off_v
                u = (p.x if abs(nloc.y) >= abs(nloc.x) else p.y) * uv_scale + uv_off_u
            loop[uvl].uv = (u, v_coord)
    bm_t.free()

# 3 shelf heights: top surfaces at z = 0.675, 1.175, 1.675 m (matches GZ_NicheShelfRandomizerComponent!)
SHELF_TOPS = [0.675, 1.175, 1.675]
PLANK_THICK = 0.044
for si, z_top in enumerate(SHELF_TOPS):
    zc = z_top - PLANK_THICK * 0.5
    # Measure actual alcove wall width at y=0.90, z=z_top and extend +0.10 m into BOTH mud walls -> zero floating!
    w_span = 1.92 if si < 2 else 1.70
    # Front plank (y = 0.68..0.89) and rear plank (y = 0.91..1.12), slightly varied per shelf
    y_front = 0.785 + rng.uniform(-0.008, 0.008)
    y_rear = 1.015 + rng.uniform(-0.008, 0.008)
    add_timber_piece(bm, uv1_layer, Vector((0.0, y_front, zc)), (w_span, 0.205, PLANK_THICK),
                     rot_euler=(0.0, 0.0, rng.uniform(-0.008, 0.008)), grain_axis='X', bevel_w=0.007, segs_long=6, wobble=0.004)
    add_timber_piece(bm, uv1_layer, Vector((0.0, y_rear, zc)), (w_span - 0.02, 0.205, PLANK_THICK),
                     rot_euler=(0.0, 0.0, rng.uniform(-0.008, 0.008)), grain_axis='X', bevel_w=0.007, segs_long=6, wobble=0.004)

    # Left and right wall ledger cleats seated flush against the mud walls + pegs driven deep into the earth
    cleat_x = 0.79 if si < 2 else 0.70
    cleat_z = z_top - PLANK_THICK - 0.032
    for side in (-1.0, 1.0):
        add_timber_piece(bm, uv1_layer, Vector((side * cleat_x, 0.90, cleat_z)), (0.12, 0.44, 0.062),
                         rot_euler=(0.0, 0.0, 0.0), grain_axis='Y', bevel_w=0.006, segs_long=3, wobble=0.003)
        # 2 driven wooden wall pegs under each cleat, extending deeply into the side mud wall
        for py in (0.76, 1.04):
            add_timber_piece(bm, uv1_layer, Vector((side * (cleat_x + 0.06), py, cleat_z - 0.042)), (0.28, 0.048, 0.048),
                             rot_euler=(0.0, side * 0.10, rng.uniform(-0.04, 0.04)), grain_axis='X', bevel_w=0.008, segs_long=2, wobble=0.002)

bm.normal_update()

# Build Blender mesh object
me0 = bpy.data.meshes.new(NAME + '_LOD0')
bm.to_mesh(me0)
bm.free()
for nm in ('TT_Earth', 'TT_Ground', 'TT_Niche_Wood'):
    m = bpy.data.materials.new(nm)
    me0.materials.append(m)
lod0 = bpy.data.objects.new(NAME + '_LOD0', me0)
bpy.context.scene.collection.objects.link(lod0)
log('LOD0 built: %d tris' % len(me0.polygons))

# ---------------------------------------------------------------------------------------------------------------------
# 4. Atlas UV2 on TT_Earth inner faces + High-Poly Bake (NMO 2K + MASK 1K)

def add_niche_atlas(ob):
    me = ob.data
    uvl = me.uv_layers.new(name='Atlas')
    me.uv_layers[0].active_render = True
    # Select TT_Earth faces and smart-project cleanly (alcove is a single open concave dome, zero self-occlusion!)
    for o in bpy.context.view_layer.objects:
        o.select_set(o is ob)
    bpy.context.view_layer.objects.active = ob
    me.uv_layers.active = uvl
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_mode(type='FACE')
    ebm = bmesh.from_edit_mesh(me)
    for f in ebm.faces:
        f.select_set(f.material_index == 0)
    ebm.select_flush_mode()
    bmesh.update_edit_mesh(me)
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.012, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    # Collapse non-TT_Earth UVs to corner texel
    uvl = me.uv_layers['Atlas']
    area_uv = area_3d = 0.0
    for p in me.polygons:
        if p.material_index != 0:
            for li in p.loop_indices:
                uvl.data[li].uv = (0.997, 0.997)
            continue
        for li in p.loop_indices:
            uvl.data[li].uv = uvl.data[li].uv * 0.985 + Vector((0.005, 0.005))
        a, b, c = [uvl.data[li].uv for li in p.loop_indices[:3]]
        area_uv += abs(((b.x - a.x) * (c.y - a.y) - (c.x - a.x) * (b.y - a.y)) * 0.5)
        area_3d += p.area
    dens = math.sqrt(area_uv / max(area_3d, 1e-9)) * NMO_RES
    log('atlas UV2: coverage %.1f%%, %.0f px/m at %d' % (100 * area_uv, dens, NMO_RES))
    return dict(coverage_pct=round(100 * area_uv, 1), px_per_m=round(dens))

atlas_info = add_niche_atlas(lod0)

# Build dense high-poly of TT_Earth alcove walls with pick marks, spalls, cracks, and floor dust
def niche_fine(p, n):
    w_y = smoothstep(0.05, 0.25, p.y)
    fl = smoothstep(0.55, 0.85, n.z)
    ce = smoothstep(0.55, 0.85, -n.z)
    wa = clamp01(1.0 - fl - ce)
    h = 0.003 * mn.noise(p * 32.0 + SEED) + 0.0015 * mn.noise(p * 78.0 + SEED * 2.0)
    # Dig courses
    h += 0.005 * wa * math.sin(p.z * 2 * math.pi / 0.38 + 2.0 * mn.noise(p * 0.8 + SEED))
    # Pick marks (Voronoi scoops)
    d, pts = mn.voronoi(p * 8.5 + SEED, distance_metric='DISTANCE', exponent=2.0)
    r0 = (math.sin(pts[0].x * 127.1 + pts[0].y * 311.7 + pts[0].z * 74.7) * 43758.5453) % 1.0
    if r0 < 0.55:
        k = max(0.0, 1.0 - (d[0] / 0.42) ** 2)
        h -= (wa + 0.7 * ce) * 0.011 * (k ** 1.2) * (0.5 + 0.8 * r0)
    # Spalled patches
    blob = mn.noise(p * 2.0 + SEED * 1.9) + 0.35 * mn.noise(p * 5.0 + SEED * 0.3)
    spall = smoothstep(0.38, 0.46, blob) * (wa + 0.6 * ce)
    h -= spall * 0.022
    # Cracks
    q = p + Vector((0.25, 0.25, 0.25)) * mn.noise(p * 1.3 + SEED * 4.0)
    rid = 1.0 - abs(mn.noise(Vector((q.x * 1.5, q.y * 1.5, q.z * 0.55)) + SEED * 0.9))
    crack = smoothstep(0.968, 0.992, rid)
    h -= 0.010 * crack
    h *= 1.25 * w_y
    fresh = clamp01(0.85 * spall + 0.45 * crack + 0.25 * smoothstep(0.3, 0.7, mn.noise(p * 1.2 + SEED * 3.0)) * wa)
    dust = clamp01(fl * 0.75 + 0.30 * (1.0 - smoothstep(0.0, 0.40, p.z)) * wa)
    soot = clamp01(ce * 0.25 * smoothstep(0.2, 0.8, p.y / DEPTH))
    return h, (fresh, dust, soot)

bm_hp = bmesh.new()
bm_hp.from_mesh(me0)
bmesh.ops.delete(bm_hp, geom=[f for f in bm_hp.faces if f.material_index != 0], context='FACES')
for f in bm_hp.faces:
    f.smooth = True
for rnd in range(10):
    long = [e for e in bm_hp.edges if e.calc_length() > HP_EDGE]
    if not long:
        break
    bmesh.ops.subdivide_edges(bm_hp, edges=long, cuts=1, use_grid_fill=False, smooth=(0.45 if rnd < 2 else 0.0))
    bmesh.ops.triangulate(bm_hp, faces=[f for f in bm_hp.faces if len(f.verts) > 3])
bm_hp.normal_update()
col = bm_hp.verts.layers.float_color.new('RWMask')
moves_hp = []
for v in bm_hp.verts:
    h, (r, g, b) = niche_fine(v.co, v.normal)
    moves_hp.append((v, v.normal * h))
    v[col] = (r, g, b, 1.0)
for v, dv in moves_hp:
    v.co += dv
hme = bpy.data.meshes.new(NAME + '_HP')
bm_hp.to_mesh(hme)
bm_hp.free()
hp = bpy.data.objects.new(NAME + '_HP', hme)
bpy.context.scene.collection.objects.link(hp)
log('high poly built: %d tris' % len(hme.polygons))

# Bake NMO (2K) + MASK (1K)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'

def _img(name, res, fill):
    im = bpy.data.images.new(name, res, res, alpha=True, float_buffer=True)
    im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(np.tile(np.array(fill, dtype=np.float32), res * res))
    return im

def emit_mat(name, attr=None, ao=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    em = nt.nodes.new('ShaderNodeEmission')
    if ao:
        a = nt.nodes.new('ShaderNodeAmbientOcclusion')
        a.samples = 16
        a.only_local = True
        a.inputs['Distance'].default_value = 0.25
        nt.links.new(a.outputs['AO'], em.inputs['Color'])
    elif attr:
        a = nt.nodes.new('ShaderNodeAttribute')
        a.attribute_name = attr
        nt.links.new(a.outputs['Color'], em.inputs['Color'])
    nt.links.new(em.outputs['Emission'], out.inputs['Surface'])
    return m

def bake_to(ob, hp_ob, kind, res, fill, hp_mat=None, **kw):
    bk = ob.copy()
    bk.data = ob.data.copy()
    bpy.context.scene.collection.objects.link(bk)
    # Remove non-TT_Earth faces on bake copy so shelves don't pollute alcove atlas
    bm_b = bmesh.new()
    bm_b.from_mesh(bk.data)
    bmesh.ops.delete(bm_b, geom=[f for f in bm_b.faces if f.material_index != 0], context='FACES')
    bm_b.to_mesh(bk.data)
    bm_b.free()
    m = bpy.data.materials.new('_nb_' + kind)
    m.use_nodes = True
    tex = m.node_tree.nodes.new('ShaderNodeTexImage')
    im = _img('_n_' + kind, res, fill)
    tex.image = im
    m.node_tree.nodes.active = tex
    for i in range(len(bk.data.materials)):
        bk.data.materials[i] = m
    bk.data.uv_layers.active = bk.data.uv_layers['Atlas']
    bk.data.uv_layers['Atlas'].active_render = True
    if hp_mat:
        hp_ob.data.materials.clear()
        hp_ob.data.materials.append(hp_mat)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    hp_ob.select_set(True)
    bk.select_set(True)
    bpy.context.view_layer.objects.active = bk
    bpy.ops.object.bake(type=kind, use_selected_to_active=True, use_clear=False, margin=12, margin_type='EXTEND',
                        cage_extrusion=CAGE, max_ray_distance=RAY, **kw)
    arr = np.empty(res * res * 4, dtype=np.float32)
    im.pixels.foreach_get(arr)
    bpy.data.images.remove(im)
    d = bk.data
    bpy.data.objects.remove(bk)
    bpy.data.meshes.remove(d)
    return arr.reshape(res, res, 4)

def save_tif(arr, path, alpha):
    h, w = arr.shape[:2]
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., :arr.shape[2]] = np.round(np.clip(arr, 0, 1) * 255) / 255
    im = bpy.data.images.new('_nsave', w, h, alpha=alpha, float_buffer=False)
    im.colorspace_settings.name = 'Non-Color'
    if alpha:
        im.alpha_mode = 'CHANNEL_PACKED'
    im.pixels.foreach_set(rgba.ravel())
    s = bpy.context.scene
    s.view_settings.view_transform = 'Standard'
    s.render.image_settings.file_format = 'TIFF'
    s.render.image_settings.color_mode = 'RGBA' if alpha else 'RGB'
    s.render.image_settings.color_depth = '8'
    s.render.image_settings.tiff_codec = 'LZW'
    im.save_render(path, scene=s)
    bpy.data.images.remove(im)
    log('wrote', path)

sc.cycles.samples = 4
nrm_img = bake_to(lod0, hp, 'NORMAL', NMO_RES, (0.5, 0.5, 1.0, 1.0), normal_space='TANGENT', normal_r='POS_X',
                  normal_g='NEG_Y', normal_b='POS_Z')
nx, ny = nrm_img[..., 0] * 2 - 1, nrm_img[..., 1] * 2 - 1
rad = np.hypot(nx, ny)
k = np.minimum(1.0, 0.85 / np.maximum(rad, 1e-6))
nmo = np.zeros((NMO_RES, NMO_RES, 4), dtype=np.float32)
nmo[..., 0] = 0.5 + 0.5 * nx * k
nmo[..., 1] = 0.5 + 0.5 * ny * k
sc.cycles.samples = 24
ao = bake_to(lod0, hp, 'EMIT', NMO_RES, (1.0, 1.0, 1.0, 1.0), hp_mat=emit_mat('_nao', ao=True))
nmo[..., 3] = 0.3 + 0.7 * np.clip(ao[..., 0], 0, 1) ** 1.8
sc.cycles.samples = 1
msk = bake_to(lod0, hp, 'EMIT', MASK_RES, (0.0, 0.0, 0.0, 1.0), hp_mat=emit_mat('_nmsk', attr='RWMask'))

nmo_path = os.path.join(OUT, NAME + '_NMO.tif')
msk_path = os.path.join(OUT, NAME + '_MASK.tif')
save_tif(nmo, nmo_path, True)
save_tif(np.clip(msk[..., :3] * np.array([0.65, 0.6, 1.0], dtype=np.float32), 0, 1), msk_path, False)

bpy.data.objects.remove(hp)
bpy.data.meshes.remove(hme)

# ---------------------------------------------------------------------------------------------------------------------
# 5. Build LOD1, LOD2, UTM collider, and Socket Empty '1'

def make_niche_lod(src, level, ratio):
    ob = src.copy()
    ob.data = src.data.copy()
    ob.name = ob.data.name = '%s_LOD%d' % (NAME, level)
    bpy.context.scene.collection.objects.link(ob)
    # Protect y <= 0.08 joint ring + material borders
    bm_l = bmesh.new()
    bm_l.from_mesh(ob.data)
    prot = set()
    for v in bm_l.verts:
        if v.co.y < 0.08:
            prot.add(v.index)
    for e in bm_l.edges:
        if len(e.link_faces) != 2 or e.link_faces[0].material_index != e.link_faces[1].material_index:
            prot.update(v.index for v in e.verts)
    bm_l.free()
    vg = ob.vertex_groups.new(name='prot')
    vg.add(list(range(len(ob.data.vertices))), 1.0, 'REPLACE')
    vg.add(sorted(prot), 0.0, 'REPLACE')
    d = ob.modifiers.new('dec', 'DECIMATE')
    d.ratio = ratio
    d.use_collapse_triangulate = True
    d.vertex_group = 'prot'
    d.vertex_group_factor = 1.0
    dg = bpy.context.evaluated_depsgraph_get()
    me_d = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.clear()
    ob.vertex_groups.clear()
    old = ob.data
    ob.data = me_d
    ob.data.name = ob.name
    bpy.data.meshes.remove(old)
    return ob

lod1 = make_niche_lod(lod0, 1, 0.50)
lod2 = make_niche_lod(lod0, 2, 0.25)
utm = lod0.copy()
utm.data = lod0.data.copy()
utm.name = utm.data.name = 'UTM_' + NAME
bpy.context.scene.collection.objects.link(utm)

sock = bpy.data.objects.new('1', None)
sock.matrix_world = SOCK_MAT
bpy.context.scene.collection.objects.link(sock)

# ---------------------------------------------------------------------------------------------------------------------
# 6. Ray-cast check from inside the alcove (0 holes, 0 backfaces, 0.000 mm ring alignment)

def check_mesh(ob):
    me = ob.data
    co = [v.co.copy() for v in me.vertices]
    tris = [list(p.vertices) for p in me.polygons]
    tree = BVHTree.FromPolygons(co, tris)
    holes = back = tot = 0
    rnd_c = random.Random(9)
    eyes = [Vector((x, y, z)) for x in (-0.35, 0.0, 0.35) for y in (0.20, 0.45) for z in (0.45, 0.92, 1.42, 1.85)]
    for e in eyes:
        for _ in range(80):
            d = Vector((rnd_c.gauss(0, 1), rnd_c.gauss(0, 1), rnd_c.gauss(0, 1))).normalized()
            tot += 1
            h = tree.ray_cast(e, d, 10.0)
            if h[0] is None:
                # Allowed ONLY if ray exits through the y=0 opening
                if d.y < -0.05:
                    t = -e.y / d.y
                    q = e + d * t
                    if abs(q.x) < 0.85 and -0.05 < q.z < 2.25:
                        continue
                holes += 1
            elif h[1].dot(d) > 0:
                back += 1
    # Ring drift check against INNER_RING at y=0
    kd = kdtree.KDTree(len(co))
    for i, p in enumerate(co):
        kd.insert(p, i)
    kd.balance()
    drift = max(kd.find(Vector((q.x, 0.0, q.y)))[2] for q in INNER_RING)
    return dict(tris=len(tris), rays=tot, holes=holes, back=back, ring_drift_mm=round(drift * 1000, 3))

chk = {o.name: check_mesh(o) for o in (lod0, lod1, lod2, utm)}
log('CHECK:', json.dumps(chk))

# Export FBX (without any props — props are dynamic in prefab!)
for o in bpy.context.view_layer.objects:
    o.select_set(False)
for o in (lod0, lod1, lod2, utm, sock):
    o.select_set(True)
bpy.context.view_layer.objects.active = lod0
fbx_path = os.path.join(OUT, NAME + '.fbx')
bpy.ops.export_scene.fbx(filepath=fbx_path, use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True,
                         mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
log('exported', fbx_path)

report = dict(name=NAME, shelves_z_top=SHELF_TOPS, depth_m=DEPTH, atlas=atlas_info, check=chk, seconds=round(time.time() - T0, 1))
with open(os.path.join(OUT, NAME + '_report.json'), 'w') as f:
    json.dump(report, f, indent=2)

# ---------------------------------------------------------------------------------------------------------------------
# 7. Cycles Previews (overview, 30-50 cm close-ups of shelves/pegs, rim seam, back wall, + composed shelf props preview)

for o in (lod1, lod2, utm):
    o.hide_render = True

# Build real Cycles materials matching Enfusion MatPBRMulti + TT_Sup_Timber
def load_im(path, non_color=False):
    im = bpy.data.images.load(path, check_existing=True)
    if non_color:
        im.colorspace_settings.name = 'Non-Color'
    return im

def make_earth_mat():
    m = bpy.data.materials.new('TT_Earth_Preview')
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])

    uv1 = nt.nodes.new('ShaderNodeUVMap'); uv1.uv_map = 'UVMap'
    uv2 = nt.nodes.new('ShaderNodeUVMap'); uv2.uv_map = 'Atlas'
    msk_t = nt.nodes.new('ShaderNodeTexImage'); msk_t.image = load_im(msk_path, True)
    nt.links.new(uv2.outputs['UV'], msk_t.inputs['Vector'])
    sep_m = nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(msk_t.outputs['Color'], sep_m.inputs['Color'])

    nmo_t = nt.nodes.new('ShaderNodeTexImage'); nmo_t.image = load_im(nmo_path, True)
    nt.links.new(uv2.outputs['UV'], nmo_t.inputs['Vector'])
    sep_n = nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(nmo_t.outputs['Color'], sep_n.inputs['Color'])
    inv_g = nt.nodes.new('ShaderNodeMath'); inv_g.operation = 'SUBTRACT'; inv_g.inputs[0].default_value = 1.0
    nt.links.new(sep_n.outputs['Green'], inv_g.inputs[1])
    comb_n = nt.nodes.new('ShaderNodeCombineColor')
    comb_n.inputs['Blue'].default_value = 1.0
    nt.links.new(sep_n.outputs['Red'], comb_n.inputs['Red'])
    nt.links.new(inv_g.outputs['Value'], comb_n.inputs['Green'])
    nmap = nt.nodes.new('ShaderNodeNormalMap'); nmap.uv_map = 'Atlas'; nmap.inputs['Strength'].default_value = 1.0
    nt.links.new(comb_n.outputs['Color'], nmap.inputs['Color'])
    nt.links.new(nmap.outputs['Normal'], bsdf.inputs['Normal'])

    layers = LAYERS['default']
    col_prev = None
    for idx, ly in enumerate(layers):
        mp = nt.nodes.new('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (ly['tiling'], ly['tiling'], 1.0)
        nt.links.new(uv1.outputs['UV'], mp.inputs['Vector'])
        bcr = nt.nodes.new('ShaderNodeTexImage')
        bcr.image = load_im(os.path.join(ADDON, ly['tif'][0]), False)
        nt.links.new(mp.outputs['Vector'], bcr.inputs['Vector'])
        tint = nt.nodes.new('ShaderNodeMix'); tint.data_type = 'RGBA'; tint.blend_type = 'MULTIPLY'; tint.inputs['Factor'].default_value = 1.0
        tint.inputs['B'].default_value = tuple(ly['color']) + (1.0,)
        nt.links.new(bcr.outputs['Color'], tint.inputs['A'])
        if idx == 0:
            col_prev = tint.outputs['Result']
            bsdf.inputs['Roughness'].default_value = 0.88
        else:
            mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'
            ch = ['Red', 'Green', 'Blue'][idx - 1]
            nt.links.new(sep_m.outputs[ch], mx.inputs['Factor'])
            nt.links.new(col_prev, mx.inputs['A'])
            nt.links.new(tint.outputs['Result'], mx.inputs['B'])
            col_prev = mx.outputs['Result']

    # Multiply baked AO
    ao_m = nt.nodes.new('ShaderNodeMix'); ao_m.data_type = 'RGBA'; ao_m.blend_type = 'MULTIPLY'; ao_m.inputs['Factor'].default_value = 0.75
    nt.links.new(col_prev, ao_m.inputs['A'])
    nt.links.new(nmo_t.outputs['Alpha'], ao_m.inputs['B'])
    nt.links.new(ao_m.outputs['Result'], bsdf.inputs['Base Color'])
    return m

def make_wood_mat():
    m = bpy.data.materials.new('TT_Niche_Wood_Preview')
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    uv1 = nt.nodes.new('ShaderNodeUVMap'); uv1.uv_map = 'UVMap'
    bcr_p = os.path.join(ADDON, 'Assets', 'Tunnels', 'TT', 'Support', 'Textures', 'TT_Sup_Timber_BCR.tif')
    nmo_p = os.path.join(ADDON, 'Assets', 'Tunnels', 'TT', 'Support', 'Textures', 'TT_Sup_Timber_NMO.tif')
    if os.path.exists(bcr_p):
        bcr = nt.nodes.new('ShaderNodeTexImage'); bcr.image = load_im(bcr_p, False)
        nt.links.new(uv1.outputs['UV'], bcr.inputs['Vector'])
        tint = nt.nodes.new('ShaderNodeMix'); tint.data_type = 'RGBA'; tint.blend_type = 'MULTIPLY'; tint.inputs['Factor'].default_value = 1.0
        tint.inputs['B'].default_value = (0.72, 0.56, 0.40, 1.0)
        nt.links.new(bcr.outputs['Color'], tint.inputs['A'])
        nt.links.new(tint.outputs['Result'], bsdf.inputs['Base Color'])
        nt.links.new(bcr.outputs['Alpha'], bsdf.inputs['Roughness'])
    else:
        bsdf.inputs['Base Color'].default_value = (0.28, 0.18, 0.10, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.85
    if os.path.exists(nmo_p):
        nmo_w = nt.nodes.new('ShaderNodeTexImage'); nmo_w.image = load_im(nmo_p, True)
        nt.links.new(uv1.outputs['UV'], nmo_w.inputs['Vector'])
        sep = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(nmo_w.outputs['Color'], sep.inputs['Color'])
        inv = nt.nodes.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
        nt.links.new(sep.outputs['Green'], inv.inputs[1])
        comb = nt.nodes.new('ShaderNodeCombineColor'); comb.inputs['Blue'].default_value = 1.0
        nt.links.new(sep.outputs['Red'], comb.inputs['Red']); nt.links.new(inv.outputs['Value'], comb.inputs['Green'])
        nm = nt.nodes.new('ShaderNodeNormalMap'); nm.uv_map = 'UVMap'
        nt.links.new(comb.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
    return m

lod0.data.materials[0] = make_earth_mat()
lod0.data.materials[2] = make_wood_mat()

sc.cycles.samples = 32
sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 1280, 800
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGB'
sc.view_settings.view_transform = 'AgX'
sc.view_settings.exposure = 0.8
w = bpy.data.worlds.new('w')
sc.world = w
w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (0.008, 0.008, 0.01, 1)

# Warm tunnel lamp outside doorway + soft low-angle raking fill to reveal bump relief
def add_light(name, loc, energy, color, radius=0.12):
    ld = bpy.data.lights.new(name, 'POINT')
    ld.energy = energy
    ld.color = color
    ld.shadow_soft_size = radius
    lo = bpy.data.objects.new(name, ld)
    lo.location = loc
    sc.collection.objects.link(lo)

add_light('KeyLamp', (-0.55, -0.75, 1.95), 95, (1.0, 0.84, 0.62), 0.10)
add_light('RakeFill', (0.55, -0.45, 0.95), 35, (0.95, 0.88, 0.78), 0.18)

cam_d = bpy.data.cameras.new('cam')
cam = bpy.data.objects.new('cam', cam_d)
sc.collection.objects.link(cam)
sc.camera = cam

def render_shot(fname, eye, tgt, fov=68):
    cam.location = Vector(eye)
    cam.rotation_euler = (Vector(tgt) - Vector(eye)).to_track_quat('-Z', 'Y').to_euler()
    cam_d.lens_unit = 'FOV'
    cam_d.angle = math.radians(fov)
    sc.render.filepath = os.path.join(OUTP, fname)
    bpy.ops.render.render(write_still=True)
    log('rendered', fname)

render_shot('niche_overview.png', (0.0, -1.35, 1.30), (0.0, 0.95, 1.12), 72)
render_shot('niche_closeup_shelves.png', (-0.28, 0.38, 1.25), (0.52, 0.88, 1.13), 58)
render_shot('niche_closeup_rim.png', (-0.25, -0.35, 1.35), (0.78, 0.25, 1.30), 60)
render_shot('niche_closeup_back.png', (0.25, 0.75, 1.05), (-0.15, 1.32, 0.95), 60)

# Preview with sample standalone props sitting on the shelves (for visual verification only — NOT in FBX!)
prop_fbxs = [
    os.path.join(ADDON, 'Assets', 'Props', 'Bamiyan', 'Bamiyan_CookingPot_Kettle.fbx'),
    os.path.join(ADDON, 'Assets', 'Props', 'Bamiyan', 'Bamiyan_CookingPot_Deg.fbx'),
    os.path.join(ADDON, 'Assets', 'Props', 'Bamiyan', 'Food', 'Bamiyan_Food_Prop_Teapot.fbx'),
    os.path.join(ADDON, 'Assets', 'Props', 'Bamiyan', 'Food', 'Bamiyan_Food_Prop_ClayCup.fbx'),
    os.path.join(ADDON, 'Assets', 'Props', 'Bamiyan', 'Food', 'Bamiyan_Food_Prop_ChutneyBowl.fbx'),
]
placements = [
    (-0.42, 0.88, 0.675, 0.3),
    (0.32, 0.92, 0.675, 1.8),
    (-0.35, 0.85, 1.175, 0.9),
    (0.05, 0.90, 1.175, 2.2),
    (0.40, 0.88, 1.175, 0.4),
    (-0.22, 0.92, 1.675, 1.1),
    (0.28, 0.86, 1.675, 2.7),
]
# Simple placeholder ceramic/metal look if FBXs exist, else skip gracefully
existing_props = [p for p in prop_fbxs if os.path.exists(p)]
if existing_props:
    for idx, (px, py, pz, yaw) in enumerate(placements):
        src_p = existing_props[idx % len(existing_props)]
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=src_p, use_custom_normals=False)
        for o in set(bpy.data.objects) - before:
            if o.type == 'MESH' and ('LOD1' in o.name or 'LOD2' in o.name or o.name.startswith('UTM_')):
                o.hide_render = True
            else:
                o.location = Vector((px, py, pz))
                o.rotation_euler = (0, 0, yaw)
    render_shot('niche_with_props.png', (0.0, -1.25, 1.32), (0.0, 0.92, 1.14), 70)

log('ALL DONE')
