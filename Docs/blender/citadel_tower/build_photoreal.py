"""CitadelTower_01 photoreal pipeline: high-poly sculpt -> game mesh -> global NMO + masks + dirt.

    blender --factory-startup -b --python build_photoreal.py -- <work_dir> sculpt
    blender --factory-startup -b <work_dir>/work_hi.blend --python build_photoreal.py -- <work_dir> low
    blender --factory-startup -b <work_dir>/work_geo.blend --python build_photoreal.py -- <work_dir> tex
    blender --factory-startup -b --python build_photoreal.py -- <work_dir> wood     (beams only)

sculpt: the high-poly wall and rock base.
low: game meshes to the triangle budget, UVs, stones and beams.
tex: bakes the global NMO (normal + AO), paints the layer masks and dirt masks, builds preview materials
     and saves CitadelTower_01.blend (game meshes only) next to this script.

Texturing is MatPBRMulti style: tiling layers + MaskMap (R,G,B = layers 2-4) + GlobalNMOMap + a dirt layer
(DirtMaskMap, DirtUVTransform 1x1 on the unique UVs). No baked colour.
The beams use two plain PBR slots, bark and sawn end, from scanned textures (make_wood_textures.py).
"""
import bpy, bmesh, math, os, random, sys, json, time
import numpy as np
from mathutils import Vector, Matrix, noise
from mathutils.bvhtree import BVHTree

HERE = r"c:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul\Docs\blender\citadel_tower"
C = {"__name__": "citadel_lib"}
exec(open(os.path.join(HERE, "build_citadel.py"), encoding="utf-8").read(), C)

NAME, OUT, LAYERS = C["NAME"], C["OUT"], C["LAYERS"]
Z = Vector((0, 0, 1))
T0 = time.time()

# LOD0 triangle budget, about 200k for the whole tower (user's choice; LODs take care of distance).
# The raised ornament gets its own share so decimation does not melt it.
BUDGET = {"ornament": 50000, "wall": 118000, "base": 30000, "rubble": 12000}
RUBBLE = False         # loose stones scattered on the ground (off: the map terrain does that job)
ROCK_EXTRAS = False    # added slabs, fallen blocks and sand drifts around the rock base
BASE_RADIUS = 5.7      # the rock base is trimmed to this footprint (plus the front walls)


def log(*a):
    print("PR %6.0fs" % (time.time() - T0), *a, flush=True)


def obj(name):
    return bpy.data.objects[name]


# ---------------------------------------------------------------- mesh helpers
def coords(me):
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", co)
    no = np.empty(n * 3, np.float32); me.vertex_normals.foreach_get("vector", no)
    return co.reshape(-1, 3), no.reshape(-1, 3)


def displace(ob, fn):
    me = ob.data
    co, no = coords(me)
    d = np.empty(len(co), np.float32)
    for i in range(len(co)):
        d[i] = fn(Vector(co[i]), Vector(no[i]))
    co += no * d[:, None]
    me.vertices.foreach_set("co", co.ravel())
    me.update()


def smooth_mod(ob, factor, iterations):
    m = ob.modifiers.new("s", 'SMOOTH')
    m.factor = factor
    m.iterations = iterations
    C["apply_mods"](ob)


def join(name, objs):
    verts, faces, off = [], [], 0
    for o in objs:
        me = o.data
        verts.extend([v.co.copy() for v in me.vertices])
        faces.extend([[i + off for i in p.vertices] for p in me.polygons])
        off += len(me.vertices)
    return C["new_obj"](name, C["mesh_from"](name, verts, faces))


def copy_obj(src, name):
    me = src.data.copy()
    return C["new_obj"](name, me)


def shade_smooth(ob):
    me = ob.data
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    me.update()


def tris_of(ob):
    ob.data.calc_loop_triangles()
    return len(ob.data.loop_triangles)


# ---------------------------------------------------------------- wall
def pit(p, freq, size):
    """Small round pockets (fallen grit) as negative displacement."""
    d, cells = noise.voronoi(p * freq)
    gate = noise.noise(cells[0] * 5.17)
    if gate < 0.12:
        return 0.0
    k = max(0.0, 1.0 - d[0] / 0.42)
    return -size * k * k


def erode_wall(p, n):
    d = noise.noise(p * 2.4) * 0.013 + noise.noise(p * 6.5 + Vector((3, 9, 2))) * 0.0075 \
        + noise.noise(p * 19.0) * 0.0030 + noise.noise(p * 47.0) * 0.0013
    d += pit(p, 9.0, 0.016) + pit(p + Vector((7, 1, 5)), 24.0, 0.007)
    r_ = math.hypot(p.x, p.y)
    if 4.2 < r_ < 4.85 and p.z < C["LEDGES"][0] - 0.1 and C["plaster_outer"](C["phi_of"](p.x, p.y), p.z):
        q = p + noise.noise_vector(p * 2.1) * 0.34 + noise.noise_vector(p * 7.0) * 0.06
        dist, _ = noise.voronoi(Vector((q.x * 1.9, q.y * 1.9, q.z * 1.1)))
        gap = dist[1] - dist[0]
        if gap < 0.030 and noise.noise(p * 1.7) > 0.12:
            d -= (1.0 - gap / 0.030) * 0.013
    # rain rills running down exposed tops
    if p.z > 4.9 or C["front_broken"](C["phi_of"](p.x, p.y)):
        r = noise.noise(Vector((p.x * 9.0, p.y * 9.0, p.z * 1.6)))
        d -= max(0.0, r - 0.15) * 0.030
        d += noise.noise(p * 3.6 + Vector((11, 4, 8))) * 0.028
    return d


def sculpt_wall():
    core = C["build_core"](voxel=0.025, tris=10 ** 9)
    log("core", len(core.data.polygons))
    C["build_bricks"](core)
    C["build_wall_stones"](core)
    bricks, stones = obj(NAME + "_Bricks"), obj(NAME + "_WallStones")
    # keep the pieces: they say later which pixel is brick, which is mortar
    src = [copy_obj(bricks, "src_bricks"), copy_obj(stones, "src_stones")]
    for o in src:
        o.hide_render = True
    hi = join("hi_wall", [core, bricks, stones])
    for o in (core, bricks, stones):
        C["remove_obj"](o.name)
    C["remesh"](hi, 0.0115)
    log("fused wall", len(hi.data.polygons))
    smooth_mod(hi, 0.5, 3)
    log("rounded")
    displace(hi, erode_wall)
    log("eroded")
    shade_smooth(hi)
    return hi


# ---------------------------------------------------------------- rock base
def sand_ring(soup, bvh, r_in, r_out_, wall_r, height, phis=240, seed=3.0):
    """Closed ring of drifted sand lying on the rock, thickest against the wall."""
    stations = 9
    rows = []
    for i in range(phis):
        phi = i * 360.0 / phis
        e = C["er"](phi)
        door = max(0.0, 1.0 - abs(C["sgn"](phi)) / 16.0)
        amp = height * max(0.12, 0.75 + 1.1 * noise.noise(Vector((phi * 0.06, seed, 0)))) * (1.0 - 0.85 * door)
        top, bottom = [], []
        for k in range(stations):
            r = r_in + (r_out_ - r_in) * k / (stations - 1)
            h = bvh.ray_cast(e * r + Z * 3.0, -Z, 9.0)
            z = h[0].z if h[0] is not None else -1.2
            z = max(-1.3, min(z, 0.12))
            fall = max(0.0, 1.0 - abs(r - wall_r) / max(r_out_ - wall_r, wall_r - r_in))
            top.append(e * r + Z * (z + amp * fall ** 1.7 - 0.012))
            bottom.append(e * r + Z * (z - 0.30))
        rows.append(top + bottom[::-1])
    k = len(rows[0])
    verts = [v for row in rows for v in row]
    faces = []
    for i in range(phis):
        a, b = i * k, ((i + 1) % phis) * k
        for j in range(k):
            faces.append([a + j, b + j, b + (j + 1) % k, a + (j + 1) % k])
    soup.add(verts, faces)


def slab(soup, centre, e, length, depth, height, rnd):
    """A bedded block of the outcrop: long along the face, flat, with broken faces."""
    tmp = C["Soup"]()
    C["rock_chunk"](tmp, (0, 0, 0), 1.0, rnd, cuts=14, sub=3)
    t = Z.cross(e)
    tilt = Matrix.Rotation(rnd.uniform(-0.16, 0.16), 3, e) @ Matrix.Rotation(rnd.uniform(-0.12, 0.12), 3, t)
    verts = [Vector(centre) + tilt @ (t * (v.x * length) + e * (v.y * depth) + Z * (v.z * height)) for v in tmp.v]
    soup.add(verts, tmp.f)


def rock_fade(p, n):
    """0 where the rock must stay quiet: floor, flat tops, and under and around the wall foot."""
    r = math.hypot(p.x, p.y)
    if r < 3.4:
        return 0.0
    steep = max(0.0, min(1.0, (0.86 - n.z) / 0.35))
    if r < 5.15 and p.z > -0.75:
        steep *= max(0.0, min(1.0, (r - 4.8) / 0.35))
    return steep


def rock_blocks(p, n):
    """Large forms: joint-bounded blocks, each standing proud or set back and slightly tilted."""
    steep = rock_fade(p, n)
    if steep <= 0.0:
        return 0.0
    q = p + noise.noise_vector(p * 0.8) * 0.45 + noise.noise_vector(p * 2.3) * 0.12
    d = noise.noise(p * 0.75) * 0.15
    for scale, setback, lean, crack, seed in (((0.95, 0.95, 0.62), 0.16, 0.11, 0.24, 1.91),
                                              ((2.3, 2.3, 1.8), 0.055, 0.045, 0.10, 5.3)):
        cq = Vector((q.x * scale[0], q.y * scale[1], q.z * scale[2]))
        dist, cells = noise.voronoi(cq)
        cid = cells[0]
        d += noise.noise(cid * seed) * setback * 2.0 + (cq - cid).dot(noise.noise_vector(cid * 3.17)) * lean
        gate = max(0.0, noise.noise(q * 0.9 + Vector((seed, 0, 0))) + 0.35)
        d -= max(0.0, 0.07 - (dist[1] - dist[0])) * crack * 2.0 * min(1.0, gate)
    layer = q.z * 1.9 + noise.noise(q * 0.7) * 2.2
    seam = abs(layer - math.floor(layer) - 0.5) * 2.0
    d -= max(0.0, seam - 0.80) * 0.24 * max(0.0, noise.noise(q * 1.1 + Vector((4, 2, 9))))
    return d * steep


def rock_grain(p, n):
    sand = noise.noise(p * 3.1) * 0.012 + noise.noise(p * 13.0) * 0.005 + noise.noise(p * 41.0) * 0.002 \
        + pit(p, 11.0, 0.008)
    steep = rock_fade(p, n)
    stone = abs(noise.noise(p * 4.5)) * -0.045 + noise.noise(p * 9.0) * 0.016 + noise.noise(p * 23.0) * 0.008 \
        + noise.noise(p * 57.0) * 0.0028
    q = p + noise.noise_vector(p * 2.6) * 0.14
    cq = Vector((q.x * 3.4, q.y * 3.4, q.z * 2.5))
    dist, cells = noise.voronoi(cq)
    cid = cells[0]
    flake = noise.noise(cid * 2.7) * 0.034 + (cq - cid).dot(noise.noise_vector(cid * 4.1)) * 0.026 \
        - max(0.0, 0.045 - (dist[1] - dist[0])) * 0.22 * max(0.0, noise.noise(q * 2.2) + 0.2)
    return (stone + flake) * steep + sand * (1.0 - steep)


def footing_cutter():
    """The volume the rock base is trimmed to: irregular and spreading toward the ground, not a drum."""
    keep = C["Soup"]()
    count = 72

    def ring_verts(z, spread):
        out = []
        for k in range(count):
            a = k / count * 2 * math.pi
            ca, sa = math.cos(a), math.sin(a)
            r = BASE_RADIUS + spread + 0.55 * noise.noise(Vector((ca * 2.4, sa * 2.4, z * 0.7))) \
                + 0.28 * noise.noise(Vector((ca * 7.5, sa * 7.5, z * 1.9)))
            r = max(r, 4.95)
            out.append(Vector((ca * r, sa * r, z)))
        return out

    rings = [ring_verts(z, sp) for z, sp in
             ((-2.7, 0.75), (-2.0, 0.45), (-1.35, 0.05), (-0.75, -0.2), (-0.25, -0.42), (0.35, -0.5), (2.0, -0.5))]
    verts = [v for ring in rings for v in ring]
    faces = []
    for j in range(len(rings) - 1):
        for k in range(count):
            a, b = j * count + k, j * count + (k + 1) % count
            faces.append([a, b, b + count, a + count])
    faces.append(list(range(count))[::-1])
    faces.append([(len(rings) - 1) * count + k for k in range(count)])
    keep.add(verts, faces)
    # the entrance apron, side wall and buttress reach further forward
    low = [(-4.6, -2.6), (-4.3, -5.4), (-1.6, -6.4), (0.4, -7.2), (2.9, -7.5), (4.3, -6.3), (4.1, -2.6)]
    top = [(-4.0, -2.8), (-3.9, -4.9), (-1.4, -5.6), (0.6, -6.4), (2.7, -7.1), (3.4, -6.4), (3.5, -2.8)]
    keep.prism([Vector((x, y, -2.72)) for x, y in low], [Vector((x, y, 0.4)) for x, y in top])
    return keep


def sculpt_base(seed=47):
    rnd = random.Random(seed)
    ref = obj("Mesh_0")
    me = ref.data.copy()
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    co = (co - np.array(C["REF_C"], np.float32)) * np.float32(C["REF_S"])
    me.vertices.foreach_set("co", co.ravel())
    me.materials.clear()
    me.update()
    base = C["new_obj"]("hi_base", me)
    C["remesh"](base, 0.035)
    cut = C["Soup"]()
    cut.box((0, 0, 6.03), Vector((12, 0, 0)), Vector((0, 12, 0)), Vector((0, 0, 6.0)))
    c = cut.obj("tmp_cut")
    C["boolean"](base, c)
    C["remove_obj"]("tmp_cut")
    log("base core", len(base.data.polygons))

    k = footing_cutter().obj("tmp_keep")
    C["remesh"](k, 0.06)
    C["boolean"](base, k, 'INTERSECT')
    C["remove_obj"]("tmp_keep")
    log("base trimmed", len(base.data.polygons))
    if not ROCK_EXTRAS:
        return finish_base(base)

    dg = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(base, dg)
    extra = C["Soup"]()
    # bedded slabs around the outcrop, in three rough courses
    for z0, step, h_ in ((-0.75, 17.0, 0.34), (-1.55, 20.0, 0.48), (-2.45, 23.0, 0.55)):
        phi = rnd.uniform(0, step)
        while phi < 360:
            e = C["er"](phi)
            z = z0 + rnd.uniform(-0.28, 0.28)
            h = bvh.ray_cast(e * 14 + Z * z, -e, 14)
            phi += step * rnd.uniform(0.6, 1.4)
            if h[0] is None or math.hypot(h[0].x, h[0].y) < 5.0:
                continue
            depth = rnd.uniform(0.35, 0.65)
            slab(extra, h[0] - e * depth * 0.55, e, rnd.uniform(0.45, 1.05), depth, h_ * rnd.uniform(0.65, 1.25), rnd)
    # fallen blocks at the foot of the front-left buttress
    for x, y, rad in ((-3.15, -4.55, 0.55), (-2.55, -5.05, 0.50), (-3.75, -3.80, 0.52), (-1.85, -4.90, 0.34),
                      (-4.05, -3.10, 0.42), (-3.55, -4.40, 0.36)):
        h = bvh.ray_cast(Vector((x, y, 4)), -Z, 12)
        if h[0] is not None:
            C["rock_chunk"](extra, h[0] + Z * rad * 0.3, rad, rnd,
                            squash=(1.0, rnd.uniform(0.8, 1.0), rnd.uniform(0.6, 0.85)), cuts=14, sub=3)
    sand_ring(extra, bvh, 4.25, 6.1, 4.58, 0.34)
    sand_ring(extra, bvh, 2.35, 3.72, 3.45, 0.22, seed=11.0)
    ex = extra.obj("tmp_extra")
    hi = join("hi_base_u", [base, ex])
    C["remove_obj"]("tmp_extra")
    C["remove_obj"]("hi_base")
    hi.name = "hi_base"
    return finish_base(hi)


def finish_base(hi):
    hi.name = "hi_base"
    C["remesh"](hi, 0.022)
    log("fused base", len(hi.data.polygons))
    smooth_mod(hi, 0.5, 3)
    displace(hi, rock_blocks)
    C["remesh"](hi, 0.021)
    smooth_mod(hi, 0.4, 1)
    displace(hi, rock_grain)
    shade_smooth(hi)
    log("base sculpted")
    return hi


# ---------------------------------------------------------------- stones
N_VAR = 9          # 0-2 pale field stone, 3-5 pink sandstone, 6-8 red rock


def stone_variants(seed=61):
    rnd = random.Random(seed)
    his, los = [], []
    for i in range(N_VAR):
        angular = i >= 6
        s = C["Soup"]()
        C["rock_chunk"](s, (0, 0, 0), 0.82, rnd, squash=(1.0, rnd.uniform(0.7, 0.95), rnd.uniform(0.5, 0.75)),
                        cuts=16 if angular else (9 if i >= 3 else 5), sub=6)
        hi = s.obj("hi_stone_%d" % i)
        C["remesh"](hi, 0.022)
        off = Vector((rnd.uniform(-40, 40), rnd.uniform(-40, 40), rnd.uniform(-40, 40)))

        def f(p, n, off=off, angular=angular):
            q = p + off
            d = noise.noise(q * 1.6) * 0.11 + noise.noise(q * 4.2) * 0.045 + noise.noise(q * 11.0) * 0.018 \
                + noise.noise(q * 29.0) * 0.006
            dist, cells = noise.voronoi(q * 2.6)
            d -= max(0.0, 0.05 - (dist[1] - dist[0])) * (0.9 if angular else 0.3)
            return d + pit(q, 6.0, 0.035)

        displace(hi, f)
        shade_smooth(hi)
        hi.location = (i * 5.0, 60.0, 0.0)
        lo = copy_obj(hi, "lo_stone_%d" % i)
        C["decimate"](lo, 80)
        lo.location = hi.location
        shade_smooth(lo)
        his.append(hi)
        los.append(lo)
    # one shared atlas: unwrap all variants together
    bpy.ops.object.select_all(action='DESELECT')
    for o in los:
        o.select_set(True)
    bpy.context.view_layer.objects.active = los[0]
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.context.scene.tool_settings.use_uv_select_sync = True
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(70), island_margin=0.004)
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(margin=0.004, rotate=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    log("stone variants")
    return his, los


# ---------------------------------------------------------------- weighted decimation
def in_ornament(c, n):
    r = math.hypot(c.x, c.y)
    if not (2.84 < c.z < 5.0 and 4.2 < r < 4.9):
        return False
    return (c.x * n.x + c.y * n.y) / r > -0.35 and not C["front_broken"](C["phi_of"](c.x, c.y))


def decimate_selection(ob, want_ornament, target):
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.context.scene.tool_settings.mesh_select_mode = (False, False, True)
    bpy.ops.mesh.select_all(action='DESELECT')
    bm = bmesh.from_edit_mesh(ob.data)
    bm.normal_update()
    count = 0
    for f in bm.faces:
        if in_ornament(f.calc_center_median(), f.normal) == want_ornament:
            f.select_set(True)
            count += 1
    bmesh.update_edit_mesh(ob.data)
    if count > target:
        bpy.ops.mesh.decimate(ratio=target / count)
    bpy.ops.object.mode_set(mode='OBJECT')
    log("decimated", "ornament" if want_ornament else "wall", count, "->", target)


# ---------------------------------------------------------------- unwrap
def smooth_labels(bm, labels, rounds):
    for _ in range(rounds):
        new = labels[:]
        for f in bm.faces:
            votes = {labels[f.index]: 1}
            for e in f.edges:
                for g in e.link_faces:
                    if g is not f:
                        votes[labels[g.index]] = votes.get(labels[g.index], 0) + 1
            best = max(votes.items(), key=lambda kv: kv[1])
            if best[1] > votes[labels[f.index]]:
                new[f.index] = best[0]
        labels = new
    return labels


def tower_unwrap(ob, smooth_it=18, rounds=8, cyl=True):
    """Large charts shaped to the tower: cylinder for the faces, (r, z) for reveals, plan view for tops.

    Classes and coordinates come from a smoothed copy, so brick relief does not shred the charts."""
    sm = copy_obj(ob, "tmp_uvsmooth")
    smooth_mod(sm, 0.5, smooth_it)
    sme = sm.data
    co = [v.co.copy() for v in sme.vertices]
    bm = bmesh.new()
    bm.from_mesh(sme)
    bm.faces.ensure_lookup_table()
    bm.faces.index_update()
    info, scores, labels = [], [], []
    for f in bm.faces:
        c, n = f.calc_center_median(), f.normal.copy()
        r = math.hypot(c.x, c.y) or 1e-6
        radial = Vector((c.x / r, c.y / r, 0))
        tangent = Z.cross(radial)
        phi = C["phi_of"](c.x, c.y)
        nr, nt, nz = n.dot(radial), n.dot(tangent), n.z
        if not cyl:                                  # rock: box projection
            nr, nt, nz = n.x, n.y, n.z
        sc = {0: abs(nr) * 1.12, 1: abs(nt), 2: abs(nz)}
        axis = max(sc, key=sc.get)
        sign = 1 if (nr, nt, nz)[axis] >= 0 else 0
        sector = int(((phi + 45) % 360) // 90) if axis == 0 or not cyl else int(phi // 180)
        info.append((c, phi, r))
        scores.append((nr, nt, nz))
        labels.append(axis * 100 + sign * 10 + sector)
    labels = smooth_labels(bm, labels, rounds)
    for i in range(len(labels)):                     # never leave a face on a projection that squashes it
        axis, sign = labels[i] // 100, (labels[i] // 10) % 10
        v = scores[i][axis]
        if v * (1 if sign else -1) < 0.34:
            best = max(range(3), key=lambda k: abs(scores[i][k]))
            labels[i] = best * 100 + (1 if scores[i][best] >= 0 else 0) * 10 + labels[i] % 10
    uv = np.zeros((len(sme.loops), 2), np.float64)
    ids = {}
    for f in bm.faces:
        i = f.index
        lab = labels[i]
        axis, sign = lab // 100, (lab // 10) % 10
        c, phi, r = info[i]
        off = ids.setdefault(lab, len(ids)) * 120.0
        for loop in sme.polygons[i].loop_indices:
            v = co[sme.loops[loop].vertex_index]
            if cyl:
                ph = C["phi_of"](v.x, v.y)
                if ph - phi > 180:
                    ph -= 360
                elif phi - ph > 180:
                    ph += 360
                a = math.radians(ph) * (4.55 if r > 4.03 else 3.45)
                if axis == 0:
                    u, w = (a if sign else -a), v.z
                elif axis == 1:
                    rv = math.hypot(v.x, v.y)
                    u, w = (-rv if sign else rv), v.z
                else:
                    rv, t = math.hypot(v.x, v.y), math.radians(ph) * 4.0
                    u, w = (t, rv) if not sign else (t, -rv)
            else:
                if axis == 0:
                    u, w = (v.y if sign else -v.y), v.z
                elif axis == 1:
                    u, w = (-v.x if sign else v.x), v.z
                else:
                    u, w = v.x, (v.y if sign else -v.y)
            uv[loop] = (u + off, w)
    bm.free()
    C["remove_obj"]("tmp_uvsmooth")
    me = ob.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    uv -= uv.min(0)
    uv /= uv.max()
    me.uv_layers[0].data.foreach_set("uv", uv.astype(np.float32).ravel())
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.context.scene.tool_settings.use_uv_select_sync = True
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(margin=0.0014, rotate=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    log("unwrapped", ob.name, uv_stats(ob))


def uv_stats(ob):
    me = ob.data
    me.calc_loop_triangles()
    uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers[0].data.foreach_get("uv", uv); uv = uv.reshape(-1, 2)
    a3 = au = 0.0
    for t in me.loop_triangles:
        a, b, c = (uv[i] for i in t.loops)
        au += abs((b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])) / 2
        a3 += t.area
    return {"metres_per_uv": round(math.sqrt(a3 / au), 2), "uv_fill": round(au, 3), "area_m2": round(a3, 1)}


# ---------------------------------------------------------------- low-poly stone scatter and wood
def scatter_stones(base, wall, los, seed=71):
    rnd = random.Random(seed)
    dg = bpy.context.evaluated_depsgraph_get()
    bb = BVHTree.FromObject(base, dg)
    bw = BVHTree.FromObject(wall, dg)
    tiny = []
    for i, lo in enumerate(los):
        t = copy_obj(lo, "tiny_stone_%d" % i)
        C["decimate"](t, 40)
        tiny.append(t)

    def mesh_data(o):
        me = o.data
        me.calc_loop_triangles()
        v = [vv.co.copy() for vv in me.vertices]
        uvl = me.uv_layers[0].data
        f = [list(t.vertices) for t in me.loop_triangles]
        uv = [[uvl[li].uv.copy() for li in t.loops] for t in me.loop_triangles]
        return v, f, uv

    big_d = [mesh_data(o) for o in los]
    small_d = [mesh_data(o) for o in tiny]
    verts, faces, uvs, tint = [], [], [], []

    def put(x, y, size, kind):
        if len(faces) > BUDGET["rubble"] - 80:
            return False
        hb = bb.ray_cast(Vector((x, y, 9)), -Z, 20)
        if hb[0] is None or hb[1].z < 0.6:
            return False
        hw = bw.ray_cast(Vector((x, y, 9)), -Z, 20)
        if hw[0] is not None and hw[0].z > hb[0].z - 0.02:
            return False                                      # under or inside masonry
        var = kind * 3 + rnd.randrange(3)
        v, f, uv = (big_d if size > 0.11 else small_d)[var]
        rot = (Z.rotation_difference(hb[1]).to_matrix()
               @ Matrix.Rotation(rnd.uniform(0, 6.28), 3, 'Z')
               @ Matrix.Rotation(rnd.gauss(0, 0.22), 3, 'X'))
        centre = hb[0] + hb[1] * size * rnd.uniform(0.02, 0.24)   # partly buried
        n0 = len(verts)
        verts.extend([centre + rot @ (p * size) for p in v])
        k = rnd.uniform(0.72, 1.0)
        for tri, tuv in zip(f, uv):
            faces.append([n0 + i for i in tri])
            uvs.extend(tuv)
            tint.extend([k] * 3)
        return True

    def pick_kind():
        k = rnd.random()
        return 0 if k < 0.14 else (1 if k < 0.36 else 2)

    def cluster(count, centre_fn, spread, smin, smax, power):
        placed = tries = 0
        while placed < count and tries < count * 5:
            tries += 1
            cx, cy = centre_fn()
            kind = pick_kind()
            for j in range(rnd.randint(1, 9)):
                size = smin + (smax - smin) * rnd.random() ** power * (1.0 if j == 0 else 0.45)
                x, y = cx + rnd.gauss(0, spread), cy + rnd.gauss(0, spread)
                if C["DOOR_X"][0] + 0.2 < x < C["DOOR_X"][1] - 0.2 and -6 < y < -2.4 and size > 0.06:
                    continue
                if put(x, y, size, kind if rnd.random() < 0.8 else pick_kind()):
                    placed += 1

    def ring(r0, r1):
        def f():
            p = C["er"](rnd.uniform(0, 360)) * rnd.uniform(r0, r1)
            return p.x, p.y
        return f

    def box(x0, x1, y0, y1):
        return lambda: (rnd.uniform(x0, x1), rnd.uniform(y0, y1))

    cluster(10, ring(5.3, 6.6), 0.1, 0.28, 0.50, 1.0)          # boulders
    cluster(30, box(1.2, 3.8, -6.4, -3.6), 0.16, 0.04, 0.30, 2.2)
    cluster(120, ring(4.6, 5.15), 0.16, 0.025, 0.27, 3.0)      # fallen from the outer face
    cluster(80, box(-3.0, 2.2, -7.0, -4.6), 0.22, 0.02, 0.19, 3.0)
    cluster(90, ring(2.9, 3.4), 0.13, 0.025, 0.17, 2.6)        # rubble against the inner wall
    cluster(80, ring(5.2, 6.8), 0.35, 0.02, 0.14, 2.6)
    cluster(35, ring(0.3, 2.8), 0.30, 0.015, 0.06, 2.0)
    cluster(260, ring(4.6, 6.2), 0.40, 0.012, 0.035, 1.5)      # small scatter, until the budget is used

    me = C["mesh_from"](NAME + "_Rubble", verts, faces)
    uvl = me.uv_layers.new(name="UVMap")
    uvl.data.foreach_set("uv", np.array(uvs, np.float32).ravel())
    col = me.color_attributes.new("Col", 'BYTE_COLOR', 'CORNER')
    col.data.foreach_set("color", np.repeat(np.array(tint, np.float32)[:, None], 4, 1).ravel())
    ob = C["new_obj"](NAME + "_Rubble", me)
    shade_smooth(ob)
    me.set_sharp_from_angle(angle=math.radians(38))
    for t in tiny:
        C["remove_obj"](t.name)
    log("rubble tris", tris_of(ob))
    return ob


def build_wood(seed=31):
    """Weathered pole ends: bark sides (material slot 0) and a sawn cut with growth rings (slot 1).

    The bark wraps the pole exactly once, so there is no seam. The cut is mapped from the scanned disc,
    rim to rim. Every beam gets its own turn of both textures: evenly spread, neighbours far apart.
    """
    rnd = random.Random(seed)
    with open(os.path.join(HERE, "wood_end_outline.json")) as f:
        end = json.load(f)
    (ecx, ecy), radii = end["centre"], end["radii"]

    def disc_edge(a):
        x = (a / (2 * math.pi)) % 1.0 * len(radii)
        i = int(x)
        return radii[i % len(radii)] + (radii[(i + 1) % len(radii)] - radii[i % len(radii)]) * (x - i)

    verts, faces, uvs, slots = [], [], [], []
    k = 20
    count = len(C["BEAMS_PHI"])
    for index, phi in enumerate(C["BEAMS_PHI"]):
        ph = phi + rnd.uniform(-2, 2)
        e = C["er"](ph)
        axis = (e + Z * rnd.uniform(-0.07, 0.03) + Z.cross(e) * rnd.uniform(-0.07, 0.07)).normalized()
        side = axis.orthogonal().normalized()
        up = axis.cross(side)
        z = C["BEAM_Z"] + rnd.uniform(-0.03, 0.03)
        base = e * (C["r_out"](z) - 0.25) + Z * z
        radius = rnd.uniform(0.092, 0.128)
        length = 0.25 + rnd.uniform(0.22, 0.48)
        off = rnd.uniform(0, 90)
        splits = [(rnd.uniform(0, 6.28), rnd.uniform(0.010, 0.024)) for _ in range(3)]
        for _ in range(30):                        # keeps the beam placement of the approved version
            rnd.random()
        fine = random.Random(seed * 1000 + index)  # all surface detail comes from here

        # texture turns: 4 and 2 are coprime to the beam count, so no two beams ever share one
        end_turn = (index * 4 % count) / count * 2 * math.pi
        bark_u = (index * 4 % count) / count
        bark_v = (index * 2 % count) / count
        # the cut is a flat plane, a little slanted: uneven points showed up as black shards
        slant = (fine.uniform(-0.12, 0.12), fine.uniform(-0.12, 0.12))

        def ring_r(a, t, r):
            g = noise.noise(Vector((math.cos(a) * 3.2 + off, math.sin(a) * 3.2, t * 3.0))) * 0.11 \
                + noise.noise(Vector((math.cos(a) * 11 + off, math.sin(a) * 11, t * 9.0))) * 0.04
            notch = 0.0
            for sa, depth in splits:
                d = abs((a - sa + math.pi) % (2 * math.pi) - math.pi)
                notch += depth * max(0.0, 1.0 - d / 0.17) * max(0.0, min(1.0, (t - length * 0.45) * 6))
            return r * (1.0 + g) - notch

        def saw(a, r):
            return r * (math.cos(a) * slant[0] + math.sin(a) * slant[1])

        def point(a, r, t):
            return base + axis * t + (side * math.cos(a) + up * math.sin(a)) * r

        stations = [length * i / 8 for i in range(9)]
        n0 = len(verts)
        circ = 2 * math.pi * radius
        for si, t in enumerate(stations):
            for i in range(k):
                a = i / k * 2 * math.pi
                r = ring_r(a, t, radius * (1.0 - 0.10 * (t / length) ** 3))
                verts.append(point(a, r, t + (saw(a, r) if si == len(stations) - 1 else 0.0)))
        for si in range(len(stations) - 1):
            for i in range(k):
                a, b = n0 + si * k + i, n0 + si * k + (i + 1) % k
                faces.append([a, b, b + k, a + k])
                u0, u1 = bark_u + i / k, bark_u + (i + 1) / k
                v0, v1 = bark_v + stations[si] / circ, bark_v + stations[si + 1] / circ
                uvs.extend([(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
                slots.append(0)

        def end_uv(i, fraction):
            a = i / k * 2 * math.pi
            r = disc_edge(a + end_turn) * fraction
            return (ecx + math.cos(a + end_turn) * r, ecy + math.sin(a + end_turn) * r)

        prev = [n0 + (len(stations) - 1) * k + i for i in range(k)]
        prev_f = 1.0
        for sc in (0.78, 0.45):
            cur = []
            for i in range(k):
                a = i / k * 2 * math.pi
                r = ring_r(a, length, radius * 0.90) * sc
                cur.append(len(verts))
                verts.append(point(a, r, length + saw(a, r)))
            for i in range(k):
                j = (i + 1) % k
                faces.append([prev[i], prev[j], cur[j], cur[i]])
                uvs.extend([end_uv(i, prev_f), end_uv(i + 1, prev_f), end_uv(i + 1, sc), end_uv(i, sc)])
                slots.append(1)
            prev, prev_f = cur, sc
        centre = len(verts)
        verts.append(point(0.0, 0.0, length))
        for i in range(k):
            faces.append([prev[i], prev[(i + 1) % k], centre])
            uvs.extend([end_uv(i, prev_f), end_uv(i + 1, prev_f), (ecx, ecy)])
            slots.append(1)

    me = C["mesh_from"](NAME + "_Wood", verts, faces)
    uvl = me.uv_layers.new(name="UVMap")
    uvl.data.foreach_set("uv", np.array(uvs, np.float32).ravel())
    for name in (NAME + "_Bark", NAME + "_WoodEnd"):
        me.materials.append(bpy.data.materials.get(name) or bpy.data.materials.new(name))
    me.polygons.foreach_set("material_index", np.array(slots, np.int32))
    ob = C["new_obj"](NAME + "_Wood", me)
    shade_smooth(ob)
    me.set_sharp_from_angle(angle=math.radians(50))
    return ob


# ---------------------------------------------------------------- geometry stages
def stage_sculpt(work):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    bpy.ops.import_scene.fbx(filepath=C["REF_FBX"])
    ref = next(o for o in bpy.context.scene.objects if o.type == 'MESH')
    ref.name = "Mesh_0"
    bpy.context.view_layer.update()
    ref.data.transform(ref.matrix_world)
    ref.matrix_world = Matrix.Identity(4)
    log("reference imported")

    sculpt_base()
    C["remove_obj"]("Mesh_0")
    sculpt_wall()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(work, "work_hi.blend"), compress=False)
    log("sculpt saved")


def stage_low(work):
    hw, hb = obj("hi_wall"), obj("hi_base")
    lw = copy_obj(hw, NAME + "_Wall")
    C["decimate"](lw, 1100000)
    decimate_selection(lw, True, BUDGET["ornament"])
    decimate_selection(lw, False, BUDGET["wall"])
    lw.modifiers.new("t", 'TRIANGULATE')
    C["apply_mods"](lw)
    log("wall game mesh", tris_of(lw))
    tower_unwrap(lw, smooth_it=12)
    lb = copy_obj(hb, NAME + "_Base")
    C["decimate"](lb, BUDGET["base"])
    log("base game mesh", tris_of(lb))
    tower_unwrap(lb, smooth_it=15, cyl=False)
    for o in (lw, lb):
        shade_smooth(o)
    if RUBBLE:
        his, los = stone_variants()
        scatter_stones(lb, lw, los)
    build_wood()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(work, "work_geo.blend"), compress=False)
    log("geo saved")


# ---------------------------------------------------------------- baking
def gpu():
    sc = bpy.context.scene
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'HIP'
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type == 'HIP'
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'GPU'


def new_image(name, res):
    old = bpy.data.images.get(name)
    if old:
        bpy.data.images.remove(old)
    im = bpy.data.images.new(name, res, res, alpha=True, float_buffer=False, is_data=True)
    im.colorspace_settings.name = 'Non-Color'
    return im


def pixels(im):
    a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
    im.pixels.foreach_get(a)
    return a.reshape(im.size[1], im.size[0], 4)


def bake_pair(pairs, res, visible_extra=()):
    """pairs: [(low, high)] sharing one atlas. Returns (normal rgb, ao) arrays."""
    sc = bpy.context.scene
    gpu()
    if sc.world is None:
        sc.world = bpy.data.worlds.new("w")
    sc.world.light_settings.distance = 1.4
    nim, aim = new_image("bake_n", res), new_image("bake_a", res)
    for im, kind, samples in ((nim, 'NORMAL', 4), (aim, 'AO', 96)):
        first = True
        for lo, hi in pairs:
            mat = bpy.data.materials.new("bake_tmp")
            mat.use_nodes = True
            tn = mat.node_tree.nodes.new("ShaderNodeTexImage")
            tn.image = im
            mat.node_tree.nodes.active = tn
            lo.data.materials.clear()
            lo.data.materials.append(mat)
            keep = {lo, hi} | set(visible_extra)
            for o in sc.objects:
                o.hide_render = o not in keep
            bpy.ops.object.select_all(action='DESELECT')
            hi.select_set(True)
            lo.select_set(True)
            bpy.context.view_layer.objects.active = lo
            sc.cycles.samples = samples
            b = sc.render.bake
            b.use_selected_to_active = True
            b.cage_extrusion = 0.045
            b.max_ray_distance = 0.12
            b.margin = 12
            b.normal_g = 'NEG_Y'              # Enfusion / DirectX
            bpy.ops.object.bake(type=kind, use_clear=first)
            first = False
            bpy.data.materials.remove(mat)
        log("baked", kind, [p[0].name for p in pairs][:3])
    n = pixels(nim)
    a = pixels(aim)[..., 0]
    covered = n[..., 2] > 0.2            # every baked tangent normal points out; the background does not
    return n[..., :3].copy(), a.copy(), covered


def save_rgba(name, rgb, alpha=None, folder=None):
    folder = folder or OUT
    os.makedirs(folder, exist_ok=True)
    res = rgb.shape[0]
    old = bpy.data.images.get(name)
    if old:
        bpy.data.images.remove(old)
    im = bpy.data.images.new(name, res, res, alpha=alpha is not None, is_data=True)
    im.colorspace_settings.name = 'Non-Color'
    if alpha is not None:
        im.alpha_mode = 'CHANNEL_PACKED'
    rgba = np.ones((res, res, 4), np.float32)
    rgba[..., :3] = np.clip(rgb, 0, 1)
    if alpha is not None:
        rgba[..., 3] = np.clip(alpha, 0, 1)
    im.pixels.foreach_set(rgba.ravel())
    im.filepath_raw = os.path.join(folder, name + ".tif")
    im.file_format = 'TIFF'
    im.save()
    im.source = 'FILE'
    return im


def save_nmo(name, normal, ao, covered):
    normal = normal.copy()
    normal[~covered] = (0.5, 0.5, 1.0)
    rgb = normal.copy()
    rgb[..., 2] = 0.0                     # metalness
    ao = np.where(covered, ao, 1.0)
    return save_rgba(name, rgb, ao)


# ---------------------------------------------------------------- masks
def raster_lowpoly(ob, res):
    me = ob.data
    me.calc_loop_triangles()
    pos = np.zeros((res, res, 3), np.float32)
    nrm = np.zeros((res, res, 3), np.float32)
    cov = np.zeros((res, res), bool)
    uvl = np.empty(len(me.loops) * 2, np.float32); me.uv_layers[0].data.foreach_get("uv", uvl); uvl = uvl.reshape(-1, 2)
    co, no = coords(me)
    for t in me.loop_triangles:
        uv = uvl[list(t.loops)] * res - 0.5
        lo = np.maximum(np.floor(uv.min(0) - 1).astype(int), 0)
        hi = np.minimum(np.ceil(uv.max(0) + 1).astype(int), res - 1)
        (x0, y0), (x1, y1), (x2, y2) = uv
        den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(den) < 1e-9:
            continue
        xs, ys = np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1))
        a = ((y1 - y2) * (xs - x2) + (x2 - x1) * (ys - y2)) / den
        b = ((y2 - y0) * (xs - x2) + (x0 - x2) * (ys - y2)) / den
        c = 1 - a - b
        inside = (a >= -0.03) & (b >= -0.03) & (c >= -0.03)
        if not inside.any():
            continue
        idx = list(t.vertices)
        w = np.stack([a[inside], b[inside], c[inside]], 1).astype(np.float32)
        iy, ix = ys[inside], xs[inside]
        pos[iy, ix] = w @ co[idx]
        nrm[iy, ix] = w @ no[idx]
        cov[iy, ix] = True
    return pos, nrm, cov


def piece_lookup(points):
    """For each point: is it on a brick / wall stone, and which mask colour does that piece have."""
    verts, polys, cols, kinds = [], [], [], []
    for kind, name in ((1, "src_bricks"), (2, "src_stones")):
        me = obj(name).data
        off = len(verts)
        verts.extend([v.co.copy() for v in me.vertices])
        mc = np.empty(len(me.polygons) * 3, np.float32); me.attributes["mcol"].data.foreach_get("vector", mc)
        mc = mc.reshape(-1, 3)
        for p in me.polygons:
            polys.append([i + off for i in p.vertices])
            cols.append(mc[p.index])
            kinds.append(kind)
    bvh = BVHTree.FromPolygons(verts, polys)
    kind = np.zeros(len(points), np.int8)
    col = np.zeros((len(points), 3), np.float32)
    find = bvh.find_nearest
    for i, p in enumerate(points.tolist()):
        h = find(p, 0.024)
        if h[2] is not None:
            kind[i] = kinds[h[2]]
            col[i] = cols[h[2]]
    return kind, col


def column_noise(phi, z, freq_phi, freq_z, seed):
    return C["fbm"](np.stack([phi * freq_phi, z * freq_z, np.zeros_like(z)], 1), 1.0, seed)


def wall_masks(pos, nrm, cov, ao):
    sm, fbm, vn = C["smooth"], C["fbm"], C["vnoise"]
    p = pos[cov]; n = nrm[cov]; ao = ao[cov]
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    r = np.hypot(x, y)
    phi = (np.degrees(np.arctan2(y, x)) - 270.0) % 360.0
    s = (phi + 180) % 360 - 180
    nr = (n[:, 0] * x + n[:, 1] * y) / np.maximum(r, 1e-4)
    kind, col = piece_lookup(p)
    log("piece lookup done")
    big, mid, fine, grain = fbm(p, 0.45, 1), fbm(p, 1.6, 5), fbm(p, 6.5, 9), fbm(p, 17.0, 13)
    outer = (nr > 0.35) & (r > 4.2)
    inner = (nr < -0.35) & (r < 3.8)

    # layers: base = red mud mortar, R = mud brick, G = tan lime clay (plaster, dust), B = darker brick / grime
    R = np.zeros_like(z)
    G = np.maximum(sm(0.62, 0.72, big + (grain - 0.5) * 0.3) * 0.25, sm(0.44, 0.70, mid + (fine - 0.5) * 0.5) * 0.28)
    B = sm(0.52, 0.72, fine) * 0.30

    plaster = np.zeros(len(p), bool)
    zl = C["LEDGES"][0] - 0.05
    idx = np.where(outer & (z < zl))[0]
    plaster[idx] = [C["plaster_outer"](float(phi[i]), float(z[i])) for i in idx]
    G = np.where(plaster, 0.55 + 0.40 * sm(0.38, 0.62, big + (fine - 0.5) * 0.4), G)
    B = np.where(plaster, sm(0.60, 0.74, fine + (grain - 0.5) * 0.4) * 0.30, B)
    patch = sm(0.0, 0.2, 1.0 - np.hypot((s - 52) / 19.0, (z - 1.15) / 1.15) + (mid - 0.5) * 1.2 + (grain - 0.5) * 0.5)
    G = np.maximum(G, patch * outer * 0.95)

    # every brick is the brick layer; its stored colour picks how far it leans to the darker tone
    brick = kind == 1
    tone = np.clip((0.66 - col[:, 0]) * 1.25 + (mid - 0.5) * 0.35, 0, 0.9)
    R = np.where(brick, 1.0, R)
    G = np.where(brick, np.clip(col[:, 1] * 0.55 + sm(0.66, 0.76, big) * 0.25, 0, 1), G)
    B = np.where(brick, np.clip(tone + col[:, 2] * 0.5 + sm(0.64, 0.76, fine) * 0.2, 0, 0.92), B)
    stone = kind == 2
    R = np.where(stone, 0.0, R)
    G = np.where(stone, 0.9, G)
    B = np.where(stone, 0.0, B)

    # wind-blown dust lies on whatever faces up
    up = sm(0.45, 0.9, n[:, 2] + (fine - 0.5) * 0.5)
    G = np.maximum(G, up * 0.8 * sm(0.25, 0.6, mid))
    B = np.maximum(B, sm(0.55, 0.15, ao) * 0.5)

    # ---------------- dirt: rain streaks, splash at the foot, grime in cavities, soot in niches
    streak = column_noise(phi * math.radians(1) * 4.5, z, 4.2, 0.22, 77)
    streak2 = column_noise(phi * math.radians(1) * 4.5, z, 11.0, 0.5, 83)
    runs = sm(0.52, 0.66, streak) * 0.85 + sm(0.58, 0.72, streak2) * 0.55
    under = np.zeros_like(z)
    for src, reach in ((C["LEDGES"][0], 1.5), (C["LEDGES"][1], 0.35), (C["LEDGES"][2], 0.6), (C["CREN_Z"], 1.1)):
        d = src - 0.04 - z
        under = np.maximum(under, np.where(d > 0, sm(reach, 0.0, d), 0.0))
    for bphi in C["BEAMS_PHI"]:
        d = C["BEAM_Z"] - 0.06 - z
        across = np.abs((phi - bphi + 180) % 360 - 180) * math.radians(1) * 4.55 + (grain - 0.5) * 0.12
        under = np.maximum(under, np.where(d > 0, sm(1.5, 0.0, d) * sm(0.17, 0.03, across) * 1.5, 0.0))
    for sphi, z0 in C["SLITS"]:
        d = z0 - z
        across = np.abs((phi - sphi + 180) % 360 - 180) * math.radians(1) * 4.55 + (grain - 0.5) * 0.1
        under = np.maximum(under, np.where(d > 0, sm(1.1, 0.0, d) * sm(0.22, 0.04, across) * 1.3, 0.0))
    D = np.clip(under * (0.18 + runs), 0, 1) * outer * 0.95
    D = np.maximum(D, outer * runs * sm(0.45, 0.65, big) * sm(1.8, 3.4, z) * 0.35)
    D = np.maximum(D, sm(1.45, 0.0, z + (mid - 0.5) * 1.8 + (grain - 0.5) * 0.5) * 0.85)
    D = np.maximum(D, sm(0.62, 0.18, ao) * 0.55)
    D = np.maximum(D, sm(0.66, 0.80, fbm(p, 1.1, 91) + (grain - 0.5) * 0.35) * 0.20)
    for nphi, w, z0, z1, depth in C["NICHES"]:
        across = np.abs((phi - nphi + 180) % 360 - 180) * math.radians(1) * 3.45
        rise = z - z1
        soot = sm(w * 0.65, w * 0.1, across) * np.where(rise > -0.3, sm(1.3, -0.1, rise), 0.0)
        D = np.maximum(D, inner * soot * (0.35 + 0.6 * sm(0.35, 0.65, mid)))
    D *= 1.0 - up * 0.7
    D = np.clip(D * (0.72 + 0.56 * grain), 0, 1)

    mask = np.zeros(pos.shape, np.float32)
    dirt = np.zeros(pos.shape, np.float32)
    mask[cov] = np.stack([R, G, B], 1)
    dirt[cov] = np.repeat(D[:, None], 3, 1)
    return mask, dirt


def base_masks(pos, nrm, cov, ao):
    sm, fbm = C["smooth"], C["fbm"]
    p = pos[cov]; n = nrm[cov]; ao = ao[cov]
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    r = np.hypot(x, y)
    big, mid, fine, grain = fbm(p, 0.35, 41), fbm(p, 1.3, 45), fbm(p, 4.5, 49), fbm(p, 15.0, 53)
    up = sm(0.62, 0.93, n[:, 2] + (fine - 0.5) * 0.35 + (grain - 0.5) * 0.15)
    side = 1 - up
    # base = red porous rock, R = pale sandstone / fine sand, G = pebbly soil, B = tan stone
    R = up * sm(0.30, 0.62, mid + (grain - 0.5) * 0.3)
    G = up * sm(0.47, 0.66, fbm(p, 0.8, 57) + (grain - 0.5) * 0.4) * 0.95
    G = np.maximum(G, sm(1.0, 0.0, np.abs(r - 4.85)) * up * sm(0.35, 0.6, fine))
    layer = z * 2.2 + (big - 0.5) * 2.5
    band = C["vnoise"](np.stack([layer, np.zeros_like(z), np.zeros_like(z)], 1), 1.0, 5)
    R = np.maximum(R, side * sm(0.50, 0.75, band + (fine - 0.5) * 0.45) * 0.8)
    B = side * sm(0.64, 0.76, fbm(p, 1.7, 61) + (grain - 0.5) * 0.3) * 0.45
    G = np.maximum(G, side * sm(0.62, 0.74, big) * 0.4)
    inside = r < C["R_IN"]
    G = np.where(inside, sm(0.46, 0.68, mid + (grain - 0.5) * 0.4) * 0.9, G)
    R = np.where(inside, sm(0.35, 0.65, big) * 0.7, R)

    streak = column_noise((np.arctan2(y, x)) * 5.5, z, 3.0, 0.35, 87)
    D = side * sm(0.50, 0.72, streak) * sm(0.3, 0.65, big) * 0.75          # water stains on the faces
    D = np.maximum(D, sm(0.74, 0.28, ao) * 0.8)
    D = np.maximum(D, sm(0.60, 0.75, fbm(p, 0.75, 93) + (grain - 0.5) * 0.3) * 0.40)
    D = np.maximum(D, sm(-1.9, -2.9, z + (mid - 0.5)) * 0.55)
    D = np.clip(D * (0.72 + 0.56 * grain), 0, 1)

    mask = np.zeros(pos.shape, np.float32)
    dirt = np.zeros(pos.shape, np.float32)
    mask[cov] = np.stack([R, G, B], 1)
    dirt[cov] = np.repeat(D[:, None], 3, 1)
    return mask, dirt


def stone_masks(los, ao_img, res):
    mask = np.zeros((res, res, 3), np.float32)
    dirt = np.zeros((res, res, 3), np.float32)
    allcov = np.zeros((res, res), bool)
    for i, lo in enumerate(los):
        pos, nrm, cov = raster_lowpoly(lo, res)
        p = pos[cov]
        mid, fine = C["fbm"](p, 1.5, 100 + i), C["fbm"](p, 5.0, 120 + i)
        sm = C["smooth"]
        kind = i // 3
        if kind == 0:      # pale field stone: tan layer
            R, G, B = sm(0.5, 0.7, mid) * 0.4, np.zeros_like(mid), 0.55 + 0.4 * sm(0.35, 0.65, fine)
        elif kind == 1:    # pink sandstone
            R, G, B = 0.65 + 0.35 * sm(0.3, 0.7, mid), np.zeros_like(mid), sm(0.6, 0.75, fine) * 0.4
        else:              # red rock
            R, G, B = sm(0.52, 0.7, mid) * 0.6, sm(0.6, 0.74, fine) * 0.45, np.zeros_like(mid)
        ao = ao_img[cov]
        D = np.maximum(sm(0.85, 0.4, ao) * 0.7, sm(0.58, 0.75, C["fbm"](p, 2.4, 140 + i)) * 0.45)
        mask[cov] = np.stack([R, G, B], 1)
        dirt[cov] = np.repeat(D[:, None], 3, 1)
        allcov |= cov
    return mask, dirt, allcov


# ---------------------------------------------------------------- preview material (imitates MatPBRMulti)
# (layer file stem, repeat in metres, tint)
WALL_LAYERS = [("CliffLayer_RockPorous", 1.9, (0.70, 0.76, 0.80)),          # mud mortar
               ("CitadelTowerLayer_MudBrick", 1.4, (1.0, 1.0, 1.0)),       # brick
               ("CliffLayer_Sand", 1.5, (0.88, 0.80, 0.76)),               # lime clay, dust
               ("CitadelTowerLayer_MudBrick", 1.4, (0.74, 0.66, 0.72))]    # darker brick
BASE_LAYERS = [("CliffLayer_RockPorous", 2.0, (0.62, 0.50, 0.48)),
               ("CliffLayer_SandstonePale", 1.7, (0.68, 0.60, 0.57)),
               ("CliffLayer_Scree", 1.1, (0.95, 0.85, 0.80)),
               ("CliffLayer_StoneTan", 1.4, (0.55, 0.43, 0.37))]
STONE_LAYERS = [("CliffLayer_RockPorous", 0.8, (0.74, 0.64, 0.60)),
                ("CliffLayer_SandstonePale", 0.8, (0.80, 0.72, 0.68)),
                ("CliffLayer_Scree", 0.6, (0.90, 0.82, 0.78)),
                ("CliffLayer_StoneTan", 0.7, (0.55, 0.47, 0.42))]
DIRT_COLOR = (0.050, 0.024, 0.017)        # linear
DIRT_OPACITY = 0.80
DETAIL_NORMAL = 0.9          # strength of the tiling layer normals (DetNormal_n in the emat)


def load(path, data=False):
    im = bpy.data.images.load(path, check_existing=True)
    if data:
        im.colorspace_settings.name = 'Non-Color'
    return im


def layer_file(stem, kind):
    """Tiling layers live with the cliffs; the tower's own brick layer lives with the tower."""
    folder = os.path.join(OUT, "_Layers") if stem.startswith("CitadelTower") else LAYERS
    return os.path.join(folder, "%s_%s.tif" % (stem, kind))


def multi_material(name, layers, muv, mask_im, dirt_im, nmo_im, vcol=False):
    old = bpy.data.materials.get(name)
    if old:
        bpy.data.materials.remove(old)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    out = N("ShaderNodeOutputMaterial")
    bsdf = N("ShaderNodeBsdfPrincipled")
    L(bsdf.outputs[0], out.inputs[0])
    uv = N("ShaderNodeUVMap"); uv.uv_map = "UVMap"

    def tex(im, vec=None):
        t = N("ShaderNodeTexImage"); t.image = im
        L(vec or uv.outputs[0], t.inputs[0])
        return t

    def mix(a, b, fac, blend='MIX'):
        m = N("ShaderNodeMix"); m.data_type = 'RGBA'; m.blend_type = blend
        if isinstance(fac, float):
            m.inputs[0].default_value = fac
        else:
            L(fac, m.inputs[0])
        for sock, val in ((m.inputs[6], a), (m.inputs[7], b)):
            if isinstance(val, tuple):
                sock.default_value = val
            else:
                L(val, sock)
        return m.outputs[2]

    def math_(op, a, b):
        m = N("ShaderNodeMath"); m.operation = op
        for sock, val in ((m.inputs[0], a), (m.inputs[1], b)):
            if isinstance(val, float):
                sock.default_value = val
            else:
                L(val, sock)
        return m.outputs[0]

    mask = tex(mask_im)
    sep = N("ShaderNodeSeparateColor"); L(mask.outputs[0], sep.inputs[0])
    col = nrm = rough = None
    for i, (stem, rep, tint) in enumerate(layers):
        mp = N("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (muv / rep, muv / rep, 1)
        mp.inputs["Rotation"].default_value = (0, 0, math.radians((0, 0, 0, 90)[i]))
        L(uv.outputs[0], mp.inputs[0])
        bcr = tex(load(layer_file(stem, "BCR")), mp.outputs[0])
        nm = tex(load(layer_file(stem, "NMO"), True), mp.outputs[0])
        c = mix(bcr.outputs["Color"], (*tint, 1.0), 1.0, 'MULTIPLY')
        if col is None:
            col, nrm, rough = c, nm.outputs["Color"], bcr.outputs["Alpha"]
        else:
            f = sep.outputs[i - 1]
            col = mix(col, c, f)
            nrm = mix(nrm, nm.outputs["Color"], f)
            mr = N("ShaderNodeMix"); L(f, mr.inputs[0]); L(rough, mr.inputs[2]); L(bcr.outputs["Alpha"], mr.inputs[3])
            rough = mr.outputs[0]

    dirt = tex(dirt_im)
    dsep = N("ShaderNodeSeparateColor"); L(dirt.outputs[0], dsep.inputs[0])
    dfac = math_('MULTIPLY', dsep.outputs[0], float(DIRT_OPACITY))
    col = mix(col, (*DIRT_COLOR, 1.0), dfac)

    nmo = tex(nmo_im)
    ao = nmo.outputs["Alpha"]
    aom = mix((1, 1, 1, 1), nmo.outputs["Alpha"], 0.45)
    col = mix(col, aom, 1.0, 'MULTIPLY')
    if vcol:
        at = N("ShaderNodeAttribute"); at.attribute_name = "Col"
        col = mix(col, at.outputs["Color"], 1.0, 'MULTIPLY')
    L(col, bsdf.inputs["Base Color"])
    L(math_('MAXIMUM', rough, 0.62), bsdf.inputs["Roughness"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.2

    # normals: both maps are DirectX; combine in tangent space, then hand Blender an OpenGL map
    def unpack(c):
        v = N("ShaderNodeVectorMath"); v.operation = 'MULTIPLY_ADD'
        L(c, v.inputs[0])
        v.inputs[1].default_value = (2, 2, 2)
        v.inputs[2].default_value = (-1, -1, -1)
        s = N("ShaderNodeSeparateXYZ"); L(v.outputs[0], s.inputs[0])
        return s.outputs[0], s.outputs[1]

    gx, gy = unpack(nmo.outputs["Color"])
    dx, dy = unpack(nrm)
    nx = math_('ADD', gx, math_('MULTIPLY', dx, DETAIL_NORMAL))
    ny = math_('ADD', gy, math_('MULTIPLY', dy, DETAIL_NORMAL))
    zz = math_('SUBTRACT', 1.0, math_('ADD', math_('MULTIPLY', gx, gx), math_('MULTIPLY', gy, gy)))
    nz = math_('SQRT', math_('MAXIMUM', zz, 0.04), 0.0)
    cmb = N("ShaderNodeCombineColor")
    L(math_('ADD', math_('MULTIPLY', nx, 0.5), 0.5), cmb.inputs[0])
    L(math_('ADD', math_('MULTIPLY', ny, -0.5), 0.5), cmb.inputs[1])
    L(math_('ADD', math_('MULTIPLY', nz, 0.5), 0.5), cmb.inputs[2])
    nmn = N("ShaderNodeNormalMap"); nmn.uv_map = "UVMap"
    L(cmb.outputs[0], nmn.inputs["Color"])
    L(nmn.outputs[0], bsdf.inputs["Normal"])
    return mat


def wood_material(kind):
    """Plain PBR preview of one wood slot: kind is "Bark" or "WoodEnd" (see make_wood_textures.py)."""
    name = NAME + "_" + kind
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    out = N("ShaderNodeOutputMaterial")
    bsdf = N("ShaderNodeBsdfPrincipled")
    L(bsdf.outputs[0], out.inputs[0])
    uv = N("ShaderNodeUVMap"); uv.uv_map = "UVMap"

    def texture(suffix, data):
        t = N("ShaderNodeTexImage")
        t.image = load(os.path.join(OUT, "%s_%s_%s.tif" % (NAME, kind, suffix)), data)
        t.image.alpha_mode = 'CHANNEL_PACKED'
        L(uv.outputs[0], t.inputs[0])
        return t

    bcr, nmo = texture("BCR", False), texture("NMO", True)
    s = N("ShaderNodeSeparateColor"); L(nmo.outputs[0], s.inputs[0])
    ao = N("ShaderNodeMix"); ao.data_type = 'RGBA'; ao.blend_type = 'MULTIPLY'
    ao.inputs[0].default_value = 0.7
    L(bcr.outputs["Color"], ao.inputs[6])
    L(nmo.outputs["Alpha"], ao.inputs[7])
    L(ao.outputs[2], bsdf.inputs["Base Color"])
    L(bcr.outputs["Alpha"], bsdf.inputs["Roughness"])
    inv = N("ShaderNodeMath"); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
    L(s.outputs[1], inv.inputs[1])
    c = N("ShaderNodeCombineColor")
    L(s.outputs[0], c.inputs[0]); L(inv.outputs[0], c.inputs[1]); c.inputs[2].default_value = 1.0
    nm = N("ShaderNodeNormalMap"); nm.uv_map = "UVMap"
    L(c.outputs[0], nm.inputs["Color"])
    L(nm.outputs[0], bsdf.inputs["Normal"])
    return mat


def wood_materials(ob):
    for slot, kind in enumerate(("Bark", "WoodEnd")):
        ob.data.materials[slot] = wood_material(kind)


def set_material(ob, mat):
    ob.data.materials.clear()
    ob.data.materials.append(mat)


def white_vertex_colour(ob):
    me = ob.data
    if "Col" not in me.color_attributes:
        col = me.color_attributes.new("Col", 'BYTE_COLOR', 'CORNER')
        col.data.foreach_set("color", np.ones(len(me.loops) * 4, np.float32))


# ---------------------------------------------------------------- tex stage
def stage_tex(work, rebake=True):
    cache = os.path.join(work, "bakes.npz")
    lw, lb = obj(NAME + "_Wall"), obj(NAME + "_Base")
    rub = bpy.data.objects.get(NAME + "_Rubble")
    wood = obj(NAME + "_Wood")
    hw, hb = obj("hi_wall"), obj("hi_base")
    los = [obj("lo_stone_%d" % i) for i in range(N_VAR)] if rub else []
    his = [obj("hi_stone_%d" % i) for i in range(N_VAR)] if rub else []
    RES, SRES = 4096, 2048
    if rebake or not os.path.exists(cache):
        wn, wa, wc = bake_pair([(lw, hw)], RES, visible_extra=(hb,))
        bn, ba, bc = bake_pair([(lb, hb)], RES, visible_extra=(hw,))
        data = dict(wn=wn, wa=wa, wc=wc, bn=bn, ba=ba, bc=bc)
        if rub:
            data["sn"], data["sa"], data["sc"] = bake_pair(list(zip(los, his)), SRES)
        np.savez(cache, **data)
    d = np.load(cache)
    imgs = {}
    imgs["wnmo"] = save_nmo(NAME + "_Wall_NMO", d["wn"], d["wa"], d["wc"])
    imgs["bnmo"] = save_nmo(NAME + "_Base_NMO", d["bn"], d["ba"], d["bc"])
    if rub:
        imgs["snmo"] = save_nmo(NAME + "_Rubble_NMO", d["sn"], d["sa"], d["sc"])
    log("NMO saved")

    MRES = 2048
    for key, ob, fn, ao in (("w", lw, wall_masks, d["wa"]), ("b", lb, base_masks, d["ba"])):
        pos, nrm, cov = raster_lowpoly(ob, MRES)
        mask, dirt = fn(pos, nrm, cov, ao[::2, ::2])
        mask, dirt = C["dilate"](mask, cov), C["dilate"](dirt, cov)
        tag = "Wall" if key == "w" else "Base"
        imgs[key + "mask"] = save_rgba("%s_%s_MASK" % (NAME, tag), mask)
        imgs[key + "dirt"] = save_rgba("%s_%s_DirtMASK" % (NAME, tag), dirt)
        log("masks", tag)
    if rub:
        mask, dirt, cov = stone_masks(los, d["sa"], SRES)
        imgs["smask"] = save_rgba(NAME + "_Rubble_MASK", C["dilate"](mask, cov))
        imgs["sdirt"] = save_rgba(NAME + "_Rubble_DirtMASK", C["dilate"](dirt, cov))
        log("masks stones")

    muv_w = uv_stats(lw)["metres_per_uv"]
    muv_b = uv_stats(lb)["metres_per_uv"]
    muv_s = uv_stats(los[0])["metres_per_uv"] if rub else 1.0
    for o in (lw, lb):
        white_vertex_colour(o)
    set_material(lw, multi_material(NAME + "_Wall", WALL_LAYERS, muv_w, imgs["wmask"], imgs["wdirt"], imgs["wnmo"]))
    set_material(lb, multi_material(NAME + "_Base", BASE_LAYERS, muv_b, imgs["bmask"], imgs["bdirt"], imgs["bnmo"]))
    # stones are scaled instances of unit variants: tile by the typical instance size
    if rub:
        set_material(rub, multi_material(NAME + "_Rubble", STONE_LAYERS, muv_s * 0.2, imgs["smask"], imgs["sdirt"],
                                         imgs["snmo"], vcol=True))
    wood_materials(wood)

    report = {"tiling": {}, "tris": {}}
    groups = [("Wall", WALL_LAYERS, muv_w), ("Base", BASE_LAYERS, muv_b)]
    if rub:
        groups.append(("Rubble", STONE_LAYERS, muv_s * 0.2))
    game = [o for o in (lw, lb, rub, wood) if o]
    for tag, layers, muv in groups:
        report["tiling"][tag] = [{"layer": s, "tiling": round(muv / r, 2), "rotation": (0, 0, 0, 90)[i],
                                  "tint_linear": t} for i, (s, r, t) in enumerate(layers)]
    for o in game:
        report["tris"][o.name] = tris_of(o)
    report["tris"]["total"] = sum(report["tris"].values())
    report["det_normal"] = DETAIL_NORMAL
    report["dirt"] = {"DirtColor_linear": DIRT_COLOR, "DirtOpacity": DIRT_OPACITY, "DirtUVTransform": "1 x 1"}
    with open(os.path.join(OUT, NAME + "_report.json"), "w") as f:
        json.dump(report, f, indent=1)
    log(report["tris"])

    # save only the game meshes
    scene = bpy.data.scenes.new("CitadelTower_01")
    for o in game:
        o.hide_render = False
        scene.collection.objects.link(o)
    bpy.data.libraries.write(os.path.join(HERE, "CitadelTower_01.blend"), {scene}, fake_user=True,
                             path_remap='ABSOLUTE')
    log("saved CitadelTower_01.blend")


def stage_wood():
    """Rebuild only the beams inside the finished CitadelTower_01.blend (no rebake)."""
    path = os.path.join(HERE, "CitadelTower_01.blend")
    with bpy.data.libraries.load(path) as (src, dst):
        dst.scenes = ["CitadelTower_01"]
    scene = dst.scenes[0]
    bpy.context.window.scene = scene
    C["remove_obj"](NAME + "_Wood")
    for m in [m for m in bpy.data.materials if m.name.startswith(NAME + "_Wood")]:
        bpy.data.materials.remove(m)
    ob = build_wood()
    for col in list(ob.users_collection):
        col.objects.unlink(ob)
        if col != scene.collection and not col.objects:
            bpy.data.collections.remove(col)
    scene.collection.objects.link(ob)
    wood_materials(ob)
    report_path = os.path.join(OUT, NAME + "_report.json")
    with open(report_path) as f:
        report = json.load(f)
    tris = report["tris"]
    tris[ob.name] = tris_of(ob)
    tris["total"] = sum(v for key, v in tris.items() if key != "total")
    with open(report_path, "w") as f:
        json.dump(report, f, indent=1)
    log(tris)
    bpy.data.libraries.write(path, {scene}, fake_user=True, path_remap='ABSOLUTE')
    log("saved", path)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    work, stage = args[0], args[1]
    if stage == "wood":
        stage_wood()
    elif stage == "sculpt":
        stage_sculpt(work)
    elif stage == "low":
        stage_low(work)
    elif stage == "tex":
        stage_tex(work, rebake=True)
    elif stage == "paint":                 # re-do masks and materials from the cached bakes
        stage_tex(work, rebake=False)
    log("done", stage)
