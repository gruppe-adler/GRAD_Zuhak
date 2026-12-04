"""Poplar 6: game mesh of one tree (8 LODs incl. impostor, colliders, wind vertex colour) and its FBX.

Run inside Blender after p6_analyze.py (and after p6_bake.py + p6_textures.py have made the atlas).
Builds into the scene "GZ_Poplar", tree base at the origin.

Materials (3): GZ_Poplar_Bark (trunk, limbs, branches), GZ_Poplar_Crown (leaf cards), GZ_Poplar_Impostor (last LOD,
its own atlas with two views of every tree).
Wind: vertex colour B is the flutter weight. Every card hinges at its joint on the branch: B = 0 there,
rising to 1 at the tip. Bark is plain white, the impostor does not flutter.
"""
import bmesh
import bpy
import json
import math
import numpy as np
import re
import zlib

NAME = bpy.app.driver_namespace.get('p6_name', 'GZ_Poplar_8m')
WORK = "C:/Users/nomisum/Documents/GZ_Poplar_work"
SCRIPTS = "c:/Users/nomisum/Documents/my games/ArmaReforgerWorkbench/addons/Shashpul/Docs/blender/poplars"
# total tris, branch segment (m, 0 = none), leaf cards per spray, card scale, joint fan
LODS = ((12000, 0.20, 2.00, 1.00, True),
        (6000, 0.45, 1.25, 1.05, True),
        (3000, 0.0, 1.00, 1.12, True),
        (1500, 0.0, 0.80, 1.30, False),
        (750, 0.0, 0.40, 2.20, False),    # the far steps: few, large cards, held inside the LOD0 outline
        (375, 0.0, 0.20, 3.20, False),
        (190, 0.0, 0.10, 4.60, False))    # LOD7 is the impostor
# grown trees carry two to three times the twigs of the 8 m one at the same leaf size, so they get more triangles
BUDGET = {'GZ_Poplar_12m': 1.25, 'GZ_Poplar_15m': 1.5, 'GZ_Poplar_Pollard': 0.8,  # and the small ones need far fewer
          'GZ_Poplar_2m': 0.35, 'GZ_Poplar_3m': 0.5, 'GZ_Poplar_4m': 0.65, 'GZ_Poplar_5m': 0.8}.get(NAME, 1.0)
LODS = tuple((int(lod[0] * BUDGET),) + lod[1:] for lod in LODS)
CARD_FILL = 1.08  # card size relative to real size
# thinning: drop second cards where the crown has this much more leaf area than the source tree has there
DENSE_LIMIT, DENSE_MAX_SHARE = 1.25, 0.30
TRUNK_MIN = (3300, 900, 700, 300, 220, 120, 60)  # per LOD, the cards leave this much for stem and branches
TRUNK_MIN = tuple(int(v * BUDGET) for v in TRUNK_MIN)
BRANCH_U0, BRANCH_UW = 0.69, 0.31  # the branch strip in the bark sheet (p6_textures.py)
BARK, CROWN, IMPOSTOR = 0, 1, 2

d = bpy.app.driver_namespace['p6']
co, comp, comp_mat, verts_of, sprays = d['co'], d['comp'], d['comp_mat'], d['verts_of'], d['sprays']
loop_vert, loop_start, face_mat = d['loop_vert'], d['loop_start'], d['face_mat']
source = bpy.data.objects[d['tree']].data
loop_total = np.empty(len(source.polygons), np.int32); source.polygons.foreach_get('loop_total', loop_total)
uv = np.empty(len(source.loops) * 2, np.float32); source.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
info = json.load(open(WORK + "/atlas/cells.json"))
NEW_SEED = ('GZ_Poplar_2m', 'GZ_Poplar_3m', 'GZ_Poplar_4m', 'GZ_Poplar_5m', 'GZ_Poplar_Forked', 'GZ_Poplar_Pollard')
# variants share their source's crown, so they get their own choice of sprites; the first six trees keep seed 6
rng = np.random.default_rng(zlib.crc32(NAME.encode()) if NAME in NEW_SEED or '_Bent' in NAME or '_Stem' in NAME else 6)

zmin = float(co[:, 2].min())
foot = co[co[:, 2] < zmin + 0.05].mean(0)
offset = np.array((foot[0], foot[1], zmin))
LEAF_SIZE = bpy.data.objects[d['tree']].get('leaf_size', 1.0)  # smaller leaves on the small trees
bend = bpy.data.objects[d['tree']].get('bend')  # set by p6_variants.py
bend = json.loads(bend) if bend else None


def bend_axis(z):
    """Where the tree's axis is at height z (above the foot); the origin for straight trees."""
    z = np.atleast_1d(np.asarray(z, float))
    if not bend:
        return np.zeros((len(z), 2))
    kind, reach, azimuth, height = bend
    t = np.clip(z / height, 0.0, 1.0)
    shape = {'bow': np.sin(math.pi * t), 'lean': t ** 2, 'sweep': 1.0 - (1.0 - t) ** 3}[kind]
    return np.outer(reach * shape, (math.cos(math.radians(azimuth)), math.sin(math.radians(azimuth))))

# ---------------------------------------------------------------- scene and preview materials
scene = bpy.data.scenes.get('GZ_Poplar') or bpy.data.scenes.new('GZ_Poplar')
for o in list(scene.collection.objects):
    bpy.data.objects.remove(o)
bpy.context.window.scene = scene
# a rebuild must get the exact object names back: drop everything an earlier run left behind
for o in list(bpy.data.objects):
    if o.name.startswith((NAME + '_LOD', 'UCX_')):
        bpy.data.objects.remove(o)
for me_old in list(bpy.data.meshes):
    if me_old.name.startswith((NAME + '_LOD', 'UCX_', 'p6_trunk')):
        bpy.data.meshes.remove(me_old)


def preview_material(name, colour_path, alpha_path=None):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Roughness'].default_value = 0.7
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(colour_path, check_existing=True)
    tex.image.reload()
    tex.image.alpha_mode = 'CHANNEL_PACKED'  # BCR alpha is roughness, not opacity
    nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    if alpha_path:
        a = nt.nodes.new('ShaderNodeTexImage')
        a.image = bpy.data.images.load(alpha_path, check_existing=True)
        a.image.reload()
        a.image.colorspace_settings.name = 'Non-Color'
        cut = nt.nodes.new('ShaderNodeMath'); cut.operation = 'GREATER_THAN'; cut.inputs[1].default_value = 0.4
        nt.links.new(a.outputs['Color'], cut.inputs[0])
        nt.links.new(cut.outputs[0], bsdf.inputs['Alpha'])
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    return m


mat_bark = preview_material('GZ_Poplar_Bark', WORK + "/stage/GZ_Poplar_Bark_BCR.tif")
mat_crown = preview_material('GZ_Poplar_Crown', WORK + "/stage/GZ_Poplar_Crown_BCR.tif", WORK + "/stage/GZ_Poplar_Crown_A.png")
mat_imp = preview_material('GZ_Poplar_Impostor', WORK + "/stage/GZ_Poplar_Impostor_BCR.tif",
                           WORK + "/stage/GZ_Poplar_Impostor_A.png")
MATS = (mat_bark, mat_crown, mat_imp)


class Mesh:
    def __init__(self):
        self.v, self.f, self.uv, self.m, self.col = [], [], [], [], []

    def face(self, points, uvs, material, weights=None):
        n = len(self.v)
        self.v.extend(points)
        self.f.append(list(range(n, n + len(points))))
        self.uv.extend(uvs)
        self.m.append(material)
        self.col.extend(weights if weights else [1.0] * len(points))

    def add(self, other):
        n = len(self.v)
        self.v.extend(other.v)
        self.f.extend([i + n for i in f] for f in other.f)
        self.uv.extend(other.uv)
        self.m.extend(other.m)
        self.col.extend(other.col)


# ---------------------------------------------------------------- branches: thin tubes rebuilt on the source rings
def strip(u, v):
    return (BRANCH_U0 + BRANCH_UW * u, v * 0.5)


def branch_tubes(mesh, segment):
    for c in np.where(np.isin(comp_mat, [2, 3]))[0]:
        v = verts_of(c)
        rings = co[v[:len(v) - 1]].reshape(-1, 6, 3) - offset
        tip = co[v[-1]] - offset
        centres = rings.mean(1)
        steps = np.linalg.norm(np.diff(centres, axis=0), axis=1)
        length = float(steps.sum())
        if segment > 0.3 and length < 0.5:
            continue
        along = np.concatenate([[0], np.cumsum(steps)])
        segs = max(1, min(len(rings) - 1, int(round(length / segment))))
        pick = np.unique(np.round(np.linspace(0, len(rings) - 1, segs + 1)).astype(int))
        radius = float(np.linalg.norm(rings[0] - centres[0], axis=1).mean())
        sides = [0, 2, 4]
        tile = max(4 * math.pi * radius, 0.05)  # the bark photo is 1:2, one wrap around the branch
        for a, b in zip(pick[:-1], pick[1:]):
            for k in range(3):
                i, j = sides[k], sides[(k + 1) % 3]
                u0, u1 = k / 3, (k + 1) / 3
                mesh.face([rings[a, i], rings[a, j], rings[b, j], rings[b, i]],
                          [strip(u0, along[a] / tile), strip(u1, along[a] / tile),
                           strip(u1, along[b] / tile), strip(u0, along[b] / tile)], BARK)
        last = pick[-1]
        for k in range(3):
            i, j = sides[k], sides[(k + 1) % 3]
            mesh.face([rings[last, i], rings[last, j], tip],
                      [strip(k / 3, along[last] / tile), strip((k + 1) / 3, along[last] / tile),
                       strip((k + 0.5) / 3, (along[last] + 0.02) / tile)], BARK)


# ---------------------------------------------------------------- stems: regular rings sampled from the source
# The source's wood is one welded skin per stem, with side limbs further up. Up to the first limb each stem is rebuilt
# from horizontal slices: the same number of sides all the way, rings where the shape asks for them, a plain
# cylindrical bark mapping (the columns of p6_bark.py). The surface roots are lobes of the lowest rings, so they are one
# skin with the trunk and share its bark. What lies above is the source mesh, reduced (limb_mesh).
LAYOUT = json.load(open(WORK + "/atlas/bark_layout.json"))
# per LOD: sides, how far the stem may be off the source before another ring goes in (m), longest ring spacing (m)
STEM_LODS = ((16, 0.004, 0.30), (9, 0.008, 0.60), (7, 0.014, 1.2), (5, 0.025, 2.5), (4, 0.04, 4.0), (3, 0.07, 8.0),
             (3, 0.12, 20.0))
# the rings of the foot, in trunk radii above ground (below 0: buried)
FOOT_RINGS = ((-2.2, -0.8, -0.15, 0.3, 0.7, 1.25, 2.0, 3.0), (-2.2, -0.15, 0.7, 3.0), (-1.5, 0.0, 3.0))
WRAP_M = 0.34  # about this much girth per repeat of the bark around a stem
LIMB_TRIS = (3000, 900, 550, 280, 140)  # per LOD for limbs and leader; the last mesh levels have only a pole there
OVERLAP = 0.15  # m the reduced upper part reaches down over the ring stem, so that no gap opens between them


def wood_tubes():
    """(points, edges) of every wood tube of the source, relative to the tree's foot."""
    face_comp = comp[loop_vert[loop_start]]
    wood = np.isin(face_mat, [0, 1])
    tubes = []
    for c in np.unique(face_comp[wood]):
        edges = []
        for f in np.where(wood & (face_comp == c))[0]:
            v = loop_vert[loop_start[f]:loop_start[f] + loop_total[f]]
            edges.append(np.stack((v, np.roll(v, -1)), 1))
        edges = np.unique(np.sort(np.concatenate(edges), 1), axis=0)
        used, local = np.unique(edges, return_inverse=True)
        tubes.append((co[used] - offset, local.reshape(-1, 2)))
    return tubes


TUBES = wood_tubes()


def cross_section(tube, z):
    """The slice of a tube at height z: centre, and the surface's distance from it by angle (sorted)."""
    points, edges = tube
    a, b = points[edges[:, 0]], points[edges[:, 1]]
    hit = ((a[:, 2] - z) * (b[:, 2] - z) <= 0) & (a[:, 2] != b[:, 2])
    if hit.sum() < 5:
        return None
    a, b = a[hit], b[hit]
    p = (a + (b - a) * ((z - a[:, 2]) / (b[:, 2] - a[:, 2]))[:, None])[:, :2]
    centre = (p.max(0) + p.min(0)) / 2
    angle = np.arctan2(p[:, 1] - centre[1], p[:, 0] - centre[0])
    order = np.argsort(angle)
    return centre, angle[order], np.linalg.norm(p - centre, axis=1)[order]


def profile(tube):
    """Heights, centres and mean radius every 2 cm, up to where the slice stops being one round stem; and whether
    that is the tube's own end."""
    points = tube[0]
    z_low, z_high = float(points[:, 2].min()), float(points[:, 2].max())
    rows, whole = [], True
    for z in np.arange(z_low + 0.012, z_high - 0.004, 0.02):
        s = cross_section(tube, z)
        if not s:
            continue
        centre, angle, r = s
        if rows and z > z_low + 0.5 and np.any(face_mat == 1):  # the pollard has no limbs, only its head
            last_centre = rows[-1][1:3]
            below = float(np.median([row[3] for row in rows[-20:-6] or rows[:1]]))  # girth 10 - 40 cm further down
            p = centre + np.stack((np.cos(angle), np.sin(angle)), 1) * r[:, None]
            wide = np.linalg.norm(p - last_centre, axis=1).max() > 1.5 * below + 0.012
            if wide or r.mean() > 1.18 * below + 0.004:  # a limb is leaving
                whole = False
                break
        rows.append((z, centre[0], centre[1], float(r.mean())))
    if not whole:
        rows = rows[:-4]
    return np.array(rows), whole


PROFILES = [profile(t) for t in TUBES]


def ring_radii(tube, prof, z, angles):
    """Centre and radius by angle for a ring at z: averaged over a short stretch, and no corner sticking far out."""
    centre = cross_section(tube, float(np.clip(z, prof[0, 0], prof[-1, 0])))[0]
    found = []
    for dz in (-0.04, -0.02, 0.0, 0.02, 0.04):
        s = cross_section(tube, float(np.clip(z + dz, prof[0, 0], prof[-1, 0])))
        if s:
            found.append(np.interp(angles, s[1], s[2], period=math.tau))
    radius = np.mean(found, axis=0)
    return centre, np.clip(radius, 0.004, 1.2 * np.median(radius) + 0.004)


def ring_heights(prof, tolerance, spacing):
    """The fewest slices that keep axis and girth within the tolerance, none further apart than the spacing
    (twice that above head height)."""
    keep = {0, len(prof) - 1}
    todo = [(0, len(prof) - 1)]
    while todo:
        i, j = todo.pop()
        if j - i < 2:
            continue
        t = (prof[i + 1:j, 0] - prof[i, 0]) / (prof[j, 0] - prof[i, 0])
        straight = prof[i, 1:] + t[:, None] * (prof[j, 1:] - prof[i, 1:])
        error = np.abs(prof[i + 1:j, 1:] - straight).max(1)
        k = i + 1 + int(np.argmax(error))
        limit = spacing if prof[i, 0] < 3.0 else 2 * spacing
        if error.max() <= tolerance:
            if prof[j, 0] - prof[i, 0] <= limit:
                continue
            k = (i + j) // 2
        keep.add(k)
        todo += [(i, k), (k, j)]
    return [float(prof[i, 0]) for i in sorted(keep)]


def root_lobes(sides, phase):
    """Four to six uneven roots: (direction, strength, half width), directions on ring corners of LOD0."""
    pick = np.random.default_rng(zlib.crc32((NAME + 'roots').encode()))  # its own generator: the crown stays as it was
    start, count = pick.uniform(0, math.tau), int(pick.integers(4, 6))
    lobes = []
    for n in range(count):
        angle = start + n * math.tau / count + pick.uniform(-0.35, 0.35)
        angle = phase + round((angle - phase) / (math.tau / sides)) * math.tau / sides
        lobes.append((angle, pick.uniform(0.35, 1.0), pick.uniform(0.48, 0.65)))
    return lobes


def flare(angles, h, lobes):
    """Factor on the radius at h trunk radii above ground: nothing from 3 up; below, rounded toes that run out
    along the ground and dive back in."""
    g = np.zeros(len(angles))
    for direction, strength, width in lobes:
        off = np.angle(np.exp(1j * (angles - direction)))
        g = np.maximum(g, strength * np.exp(-(off / width) ** 2))
    if h >= 0:
        return 1.0 + g * 1.4 * max(1.0 - h / 3.0, 0.0) ** 3.0
    return 1.0 + g * float(np.interp(-h, (0.0, 0.15, 0.8, 2.2), (1.4, 2.0, 2.3, 0.8)))


def stems(mesh, index):
    base_sides, tolerance, spacing = STEM_LODS[index]
    main = min(range(len(TUBES)), key=lambda i: PROFILES[i][0][0, 0])
    prof = PROFILES[main][0]
    girth = math.tau * float(np.interp(min(0.5, prof[-1, 0] / 2), prof[:, 0], prof[:, 3]))
    wraps = max(1, int(round(girth / WRAP_M)))  # the same for every LOD and every tube of the tree
    scale = float(np.clip(girth / wraps / 0.32, 0.35, 1.3))  # bark features follow the trunk's size
    foot_m, stem_m = LAYOUT['foot_m'] * scale, LAYOUT['stem_m'] * scale
    per_wrap = max(int(round(base_sides / wraps)), int(math.ceil(3 / wraps)))
    sides = wraps * per_wrap
    pick = np.random.default_rng(zlib.crc32((NAME + 'bark').encode()))
    phase = pick.uniform(0, math.tau)  # which side of the photo faces where differs from tree to tree
    lod0_sides = wraps * max(int(round(STEM_LODS[0][0] / wraps)), 1)
    lobes = root_lobes(lod0_sides, phase) if index < 2 else []
    angles = phase + np.arange(sides) * math.tau / sides
    fill = math.pi / sides / math.sin(math.pi / sides)  # a coarse ring keeps the girth of the round stem
    fill = 1.0 + (fill - 1.0) * 0.8
    everything, tops = [], []
    for tube, (prof, whole) in zip(TUBES, PROFILES):
        zs = ring_heights(prof, tolerance, spacing)
        rooted = prof[0, 0] < 0.05
        foot = []
        if rooted:
            radius = float(np.interp(min(0.35, prof[-1, 0] / 3), prof[:, 0], prof[:, 3]))
            foot = [(h * radius, h) for h in FOOT_RINGS[min(index, 2)]]
            foot[0] = (min(foot[0][0], -0.1 if radius > 0.03 else -0.04), foot[0][1])  # deep enough for a slope
            zs = [z for z in zs if z > foot[-1][0] + 0.5 * radius]
        if prof[0, 0] + 0.1 < foot_m < prof[-1, 0] - 0.1:  # a ring where the two bark columns meet
            zs = sorted([z for z in zs if abs(z - foot_m) > 0.06] + [foot_m])
        rings = []
        for z, h in foot + [(z, None) for z in zs]:
            centre, radii_ = ring_radii(tube, prof, z, angles)
            radii_ = radii_ * fill
            if h is not None and lobes:
                radii_ = radii_ * flare(angles, h, lobes)
            rings.append(np.stack((centre[0] + np.cos(angles) * radii_, centre[1] + np.sin(angles) * radii_,
                                   np.full(sides, z)), 1))
        z_of = np.array([ring[0, 2] for ring in rings])
        # length along the surface, so that the bark does not stretch over the roots
        along = np.tile(z_of[:, None], (1, sides))
        for i in range(len(foot) - 2, -1, -1):
            along[i] = along[i + 1] - np.linalg.norm(rings[i + 1] - rings[i], axis=1)

        def column(first, f, z):
            u = (first + f * LAYOUT['width']) / LAYOUT['sheet']
            if first == LAYOUT['foot_px']:
                return (u, max(abs(z) / foot_m, 0.004))  # mirrored under ground
            return (u, (z - foot_m) / stem_m)

        for i in range(len(rings) - 1):
            first = LAYOUT['foot_px'] if (z_of[i] + z_of[i + 1]) / 2 < foot_m else LAYOUT['stem_px']
            for k in range(sides):
                j = (k + 1) % sides
                f0, f1 = (k % per_wrap) / per_wrap, (k % per_wrap + 1) / per_wrap
                mesh.face([rings[i][k], rings[i][j], rings[i + 1][j], rings[i + 1][k]],
                          [column(first, f0, along[i, k]), column(first, f1, along[i, j]),
                           column(first, f1, along[i + 1, j]), column(first, f0, along[i + 1, k])], BARK)
        if whole:
            centre = cross_section(tube, float(prof[-1, 0]))[0]
            tip = np.array((centre[0], centre[1], float(tube[0][:, 2].max())))
            first = LAYOUT['foot_px'] if z_of[-1] < foot_m else LAYOUT['stem_px']
            for k in range(sides):
                j = (k + 1) % sides
                f0, f1 = (k % per_wrap) / per_wrap, (k % per_wrap + 1) / per_wrap
                mesh.face([rings[-1][k], rings[-1][j], tip],
                          [column(first, f0, z_of[-1]), column(first, f1, z_of[-1]),
                           column(first, (f0 + f1) / 2, tip[2])], BARK)
        else:
            middle = rings[-1].mean(0)
            inner = middle + (rings[-1] - middle) * 0.7 + (0.0, 0.0, 0.025)
            # its own rim, a hair inside: shared corners would tip the shading of the whole last segment
            rim = middle + (rings[-1] - middle) * 0.97 - (0.0, 0.0, 0.002)
            first = LAYOUT['foot_px'] if z_of[-1] < foot_m else LAYOUT['stem_px']
            for k in range(sides):
                j = (k + 1) % sides
                f0, f1 = (k % per_wrap) / per_wrap, (k % per_wrap + 1) / per_wrap
                mesh.face([rim[k], rim[j], inner[j], inner[k]],
                          [column(first, f0, z_of[-1]), column(first, f1, z_of[-1]),
                           column(first, f1, z_of[-1] + 0.04), column(first, f0, z_of[-1] + 0.04)], BARK)
        tops.append(rings[-1])
        everything.append(len(rings))
    print('  LOD%d stem: %d sides, rings %s up to %s m, bark %d x around'
          % (index, sides, everything, [round(float(p[0][-1, 0]), 2) for p in PROFILES], wraps))
    return tops


# ---------------------------------------------------------------- limbs and leader above the ring stems: reduced source
def limb_mesh(target):
    chosen, placed = [], co - offset
    face_comp = comp[loop_vert[loop_start]]
    wood = np.isin(face_mat, [0, 1])
    for c, (prof, whole) in zip(np.unique(face_comp[wood]), PROFILES):
        if whole:
            continue
        z_to = float(prof[-1, 0])
        for f in np.where(wood & (face_comp == c))[0]:
            v = loop_vert[loop_start[f]:loop_start[f] + loop_total[f]]
            if co[v, 2].max() - offset[2] > z_to - OVERLAP:
                chosen.append(f)
                # what reaches down over the ring stem goes inside it, so no ragged edge stands off the bark
                for i in v[placed[v, 2] < z_to - 0.03]:
                    centre = np.array([np.interp(placed[i, 2], prof[:, 0], prof[:, k]) for k in (1, 2)])
                    limit = 0.8 * float(np.interp(placed[i, 2], prof[:, 0], prof[:, 3]))
                    rel = placed[i, :2] - centre
                    distance = float(np.linalg.norm(rel))
                    if distance > limit:
                        placed[i, :2] = centre + rel * (limit / distance)
    if not chosen:
        return None
    faces = np.array(chosen)
    loops = np.concatenate([np.arange(loop_start[f], loop_start[f] + loop_total[f]) for f in faces])
    verts, local = np.unique(loop_vert[loops], return_inverse=True)
    points = placed[verts]
    layer_uv = uv[loops].astype(float)
    polys, k = [], 0
    for f in faces:
        n = loop_total[f]
        ids = local[k:k + n]
        polys.append(ids.tolist())
        w = layer_uv[k:k + n]
        if face_mat[f] == 0:  # the trunk unwrap is not in the sheet: wrap it plainly
            rel = points[ids, :2] - points[ids, :2].mean(0) + (points[ids, :2].mean(0) - bend_axis(points[ids, 2].mean())[0])
            turn = np.arctan2(rel[:, 1], rel[:, 0]) / math.tau
            turn -= np.round(turn - turn[0])
            w = np.stack((turn - math.floor(turn.min()), turn * 0.0), 1)
        # tiling bark -> the strip of the bark sheet. Along the limb: height plus reach from the stem stands for its
        # length at any angle (the source v is squeezed on the long-stem variants)
        u = np.clip(w[:, 0] - math.floor(w[:, 0].min()), 0.0, 1.0)
        p = points[ids]
        v_along = (p[:, 2] + np.linalg.norm(p[:, :2] - bend_axis(p[:, 2]), axis=1)) / 0.6
        layer_uv[k:k + n] = np.stack((BRANCH_U0 + BRANCH_UW * u, v_along * 0.5), 1)
        k += n
    me = bpy.data.meshes.new('p6_trunk')
    me.from_pydata(points.tolist(), [], polys)
    me.uv_layers.new(name='UVMap')
    me.uv_layers[0].data.foreach_set('uv', layer_uv.astype(np.float32).ravel())
    me.materials.append(mat_bark)
    ob = bpy.data.objects.new('p6_trunk', me)
    scene.collection.objects.link(ob)
    mod = ob.modifiers.new('dec', 'DECIMATE')
    mod.ratio = min(target / float((loop_total[faces] - 2).sum()), 1.0)
    mod.use_collapse_triangulate = True
    dg = bpy.context.evaluated_depsgraph_get()
    out = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    return out


def pole(mesh, tops):
    """The last mesh levels have no limbs; a three-sided pole carries the leader on into the crown."""
    ring = max(tops, key=lambda r: r[0, 2])
    z0 = float(ring[0, 2])
    top = envelope['top']
    if z0 > 0.8 * top:
        return
    low = ring[:, :2].mean(0)
    radius = max(float(np.hypot(*(ring[:, :2] - low).T).mean()), 0.015)
    z1 = z0 + 0.65 * (top - z0)
    high = bend_axis(z1)[0]

    def triangle(xy, z, r):
        return [np.array((xy[0] + math.cos(k * math.tau / 3) * r, xy[1] + math.sin(k * math.tau / 3) * r, z)) for k in range(3)]

    a, b = triangle(low, z0 - 0.05, radius), triangle(high, z1, radius * 0.35)
    for k in range(3):
        n = (k + 1) % 3
        u0, u1 = BRANCH_U0 + BRANCH_UW * k / 3, BRANCH_U0 + BRANCH_UW * (k + 1) / 3
        mesh.face([a[k], a[n], b[n], b[k]], [(u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0)], BARK)


two_stems = bool(bpy.data.objects[d['tree']].get('stems'))  # forked, pollard: a single pole would lose a stem


# ---------------------------------------------------------------- leaf cards
cells = info['cells']
sprite_ids = [i for i, c in enumerate(cells) if c['role'] == 'spray']
W_px, H_px = 2048.0, 2048.0


def pick_cell(leaves, avoid):
    """A sprite with about as many leaves as the group it stands for; a random one of the five closest."""
    options = [i for i in sorted(sprite_ids, key=lambda i: abs(math.log(leaves / cells[i]['leaves']))) if i != avoid][:5]
    return int(options[rng.integers(len(options))])


def rotate(v, axis, degrees):
    a = math.radians(degrees)
    return v * math.cos(a) + np.cross(axis, v) * math.sin(a) + axis * float(axis @ v) * (1 - math.cos(a))


def frame(up, side, tilt, roll):
    """Card axes: the shoot axis tipped by a random amount, the card plane rolled about it."""
    wobble = rng.normal(size=3)
    wobble -= up * float(wobble @ up)
    up = rotate(up, wobble / np.linalg.norm(wobble), rng.uniform(-tilt, tilt))
    side = side - up * float(side @ up)
    side = rotate(side / np.linalg.norm(side), up, roll)
    return up, side


def make_card(joint, up, side, leaves, avoid):
    cell = pick_cell(leaves, avoid)
    # one scale for width and height keeps the leaves at their real shape and size; CARD_FILL makes up for the
    # gaps that flat cards leave compared with the single leaves of the source
    size = float(np.clip(math.sqrt(leaves / cells[cell]['leaves']), 0.8, 1.25)) * CARD_FILL * LEAF_SIZE
    return dict(cell=cell, mirror=bool(rng.integers(2)), joint=joint, up=up, side=side,
                sx=size * rng.uniform(0.92, 1.1), sy=size * rng.uniform(0.92, 1.1),
                bend=float(rng.uniform(0.08, 0.22) * rng.choice((-1, 1))), ripple=rng.uniform(-0.06, 0.06, 6))


plan = []
for s_ in sprays:
    up1, side1 = frame(s_['up'], s_['side'], 14.0, rng.uniform(-55, 55))
    one = make_card(s_['origin'], up1, side1, s_['leaves'], -1)
    if s_['second']:
        up2 = s_['second']['up'] + 0.5 * s_['up']
        up2, side2 = frame(up2 / np.linalg.norm(up2), side1, 16.0, rng.uniform(50, 130))
        two = make_card(s_['second']['origin'], up2, side2, 0.7 * s_['leaves'], one['cell'])
    else:
        up2, side2 = frame(s_['up'], side1, 28.0, rng.uniform(55, 125))
        two = make_card(s_['origin'], up2, side2, 0.8 * s_['leaves'], one['cell'])
    plan.append((one, two))


def sprite_outline(c):
    """Hexagon of a cell: sprite coordinates in metres and the matching atlas UVs."""
    left, top = c['col'] * c.get('cell_w', info['cell_w']), c['row'] * c.get('cell_h', info['cell_h'])
    out = []
    for px, py in c['hex']:
        x = c['x0'] + (px - c['px0']) / (c['px1'] - c['px0']) * (c['x1'] - c['x0'])
        y = c['y1'] - (py - c['py0']) / (c['py1'] - c['py0']) * (c['y1'] - c['y0'])
        out.append((x, y, ((left + px) / W_px, 1.0 - (top + py) / H_px)))
    return out


def uv_at(c, x, y):
    left, top = c['col'] * info['cell_w'], c['row'] * info['cell_h']
    px = c['px0'] + (x - c['x0']) / (c['x1'] - c['x0']) * (c['px1'] - c['px0'])
    py = c['py0'] + (c['y1'] - y) / (c['y1'] - c['y0']) * (c['py1'] - c['py0'])
    return ((left + px) / W_px, 1.0 - (top + py) / H_px)


def inside(poly, x, y):
    sides = [(x1 - x0) * (y - y0) - (y1 - y0) * (x - x0) for (x0, y0, _), (x1, y1, _) in zip(poly, poly[1:] + poly[:1])]
    return all(v >= 0 for v in sides) or all(v <= 0 for v in sides)


def card(mesh, spec, scale, fan):
    c = cells[spec['cell']]
    sx, sy = spec['sx'] * scale, spec['sy'] * scale
    origin = spec['joint'] - offset
    up, side, mirror = spec['up'], spec['side'], spec['mirror']
    normal = np.cross(side, up)
    poly = sprite_outline(c)
    # turn the sprite about its joint so that its leaf mass points along the card axis (most of the stem's lean in
    # the picture stays visible, the leaves end up where the source tree has them)
    phi = 0.85 * math.atan2(c['centre'][0], c['centre'][1])
    cos, sin = math.cos(phi), math.sin(phi)
    top = max(max(x * sin + y * cos for x, y, _ in poly), 1e-3)
    ripple = iter(spec['ripple'])

    def point(x, y, w):
        rx, ry = x * cos - y * sin, x * sin + y * cos
        t = float(np.clip(ry / top, 0.0, 1.0))
        p = origin + side * ((-rx if mirror else rx) * sx) + up * (ry * sy)
        if fan and (x or y):  # bent out of flat; the joint stays where it is
            p = p + normal * (top * sy) * (spec['bend'] * t * t + next(ripple, 0.0))
        return p, w, t

    corners = [point(*q) for q in poly]
    if fan:  # triangles around the joint (the sprite origin), which has wind weight 0: the card hinges there
        jx, jy = 0.0, 0.0
        cx, cy = sum(q[0] for q in poly) / len(poly), sum(q[1] for q in poly) / len(poly)
        while not inside(poly, jx, jy):
            jx, jy = jx + (cx - jx) * 0.1, jy + (cy - jy) * 0.1
        joint = point(jx, jy, uv_at(c, jx, jy))
        faces = [[joint, corners[i], corners[(i + 1) % len(corners)]] for i in range(len(corners))]
    else:
        faces = [corners]
    for f in faces:
        if mirror:
            f = f[::-1]
        mesh.face([q[0] for q in f], [q[1] for q in f], CROWN, [q[2] for q in f])


def impostor_cards(mesh):
    """Two crossed cut-outs of the whole tree, textured with its own views from the impostor atlas."""
    views = [c for c in json.load(open(WORK + "/atlas/impostor.json"))['cells'] if c['tree'] == NAME]
    assert len(views) == 2, 'bake the impostor views of %s and run p6_textures.py' % NAME
    for c in views:
        side = np.array(c['side'])
        poly = sprite_outline(c)
        mesh.face([side * x + np.array((0.0, 0.0, y)) for x, y, _ in poly], [q[2] for q in poly], IMPOSTOR, [0.0] * len(poly))


# ---------------------------------------------------------------- thin out the spots that are denser than the source
VOXEL = 0.22


def card_points(spec):
    """Sample points on a card (same turn, mirror and scale as card(), without the bending)."""
    c = cells[spec['cell']]
    phi = 0.85 * math.atan2(c['centre'][0], c['centre'][1])
    x, y = np.array(c['samples']).T
    rx, ry = x * math.cos(phi) - y * math.sin(phi), x * math.sin(phi) + y * math.cos(phi)
    if spec['mirror']:
        rx = -rx
    return (spec['joint'] + np.outer(rx * spec['sx'], spec['side']) + np.outer(ry * spec['sy'], spec['up']),
            c['leaf_area'] * spec['sx'] * spec['sy'] / len(x))


leaf_pts = np.array([co[verts_of(c)].mean(0) for c in np.where(comp_mat >= 6)[0]])
grid_lo = leaf_pts.min(0) - 1.0
shape = tuple(((leaf_pts.max(0) + 1.0 - grid_lo) / VOXEL).astype(int) + 1)


def voxels(points):
    return tuple(np.clip(((points - grid_lo) / VOXEL).astype(int), 0, np.array(shape) - 1).T)


def blur(g):
    for axis in range(3):
        g = 0.25 * np.roll(g, 1, axis) + 0.5 * g + 0.25 * np.roll(g, -1, axis)
    return g


source_density = np.zeros(shape)
np.add.at(source_density, voxels(leaf_pts), 1.0)
game_density = np.zeros(shape)
for pair in plan:
    for spec in pair:
        pts_, w = card_points(spec)
        np.add.at(game_density, voxels(pts_), w)
# both normalised to their own total, so a ratio of 1 means "as much as this share of the source"
source_blurred = blur(source_density / source_density.sum())
total_game = game_density.sum()


def crowding(spec, blurred):
    pts_, _ = card_points(spec)
    v = voxels(pts_)
    return float(np.median(blurred[v] / np.maximum(source_blurred[v], np.percentile(source_blurred[source_blurred > 0], 20))))


dropped, budget_drop = set(), int(len(plan) * DENSE_MAX_SHARE)
while len(dropped) < budget_drop:
    blurred = blur(game_density / total_game)
    ratios = sorted(((crowding(pair[1], blurred), i) for i, pair in enumerate(plan) if i not in dropped), reverse=True)
    batch = [i for r, i in ratios[:10] if r > DENSE_LIMIT]
    if not batch:
        break
    for i in batch:
        pts_, w = card_points(plan[i][1])
        np.add.at(game_density, voxels(pts_), -w)
        dropped.add(i)
print('second cards dropped in dense spots: %d of %d' % (len(dropped), len(plan)))


# ---------------------------------------------------------------- which cards the lower LODs keep
# One ranking for all of them, so that every LOD is a subset of the one above (nothing appears during a cross-fade):
# first the cards that draw the crown's outline, then the first card of every spray, then the second ones, each
# group spread evenly through the crown.
Z_STEP, SECTORS = 0.3, 10
cards = [(i, k, plan[i][k]) for i in range(len(sprays)) for k in (0, 1) if k == 0 or i not in dropped]
samples = [card_points(spec)[0] - offset for _, _, spec in cards]


def bins(points):
    z = np.floor(points[:, 2] / Z_STEP).astype(int)
    rel = points[:, :2] - bend_axis(points[:, 2])
    a = np.floor((np.arctan2(rel[:, 1], rel[:, 0]) + math.pi) / math.tau * SECTORS).astype(int) % SECTORS
    return z, a


def radii(points):
    return np.linalg.norm(points[:, :2] - bend_axis(points[:, 2]), axis=1)


reach = {}  # (height step, direction) -> (largest radius, card)
for n, pts_ in enumerate(samples):
    z, a = bins(pts_)
    for key, radius in zip(zip(z.tolist(), a.tolist()), radii(pts_).tolist()):
        if radius > reach.get(key, (0.0, -1))[0]:
            reach[key] = (radius, n)
highest = max(range(len(cards)), key=lambda n: samples[n][:, 2].max())
rim = sorted({n for _, n in reach.values()} | {highest})


def spread(members, taken):
    """Farthest-point order of the members, away from the cards already taken."""
    centres = np.array([s.mean(0) for s in samples])
    left = list(members)
    dist = np.full(len(left), 1e9)
    for c in taken:
        dist = np.minimum(dist, ((centres[left] - centres[c]) ** 2).sum(1))
    out = []
    while left:
        i = int(np.argmax(dist))
        c = left.pop(i)
        dist = np.delete(dist, i)
        if left:
            dist = np.minimum(dist, ((centres[left] - centres[c]) ** 2).sum(1))
        out.append(c)
    return out


# the outline cards that matter most come first (spread out), so a very low LOD still gets an even rim
ranking = spread(rim, [])
ranking += spread([n for n, c in enumerate(cards) if c[1] == 0 and n not in set(ranking)], ranking)
ranking += spread([n for n, c in enumerate(cards) if c[1] == 1 and n not in set(ranking)], ranking)
print('cards %d, of which %d draw the outline' % (len(cards), len(rim)))
far_order = []  # filled by LOD3: its cards spread evenly through the crown, for the levels below
envelope = {}  # filled from LOD0: larger cards of the lower LODs are pulled back to this outline


def outline_limit(z, a):
    near = [envelope.get((z, (a + da) % SECTORS), 0.0) for da in (-1, 0, 1)]  # same height only: the tip is narrow
    return max(envelope.get((z, a), 0.0), 0.85 * max(near))


def hold_outline(mesh):
    for n, (p, material) in enumerate(zip(mesh.v, np.repeat(mesh.m, [len(f) for f in mesh.f]))):
        if material != CROWN:
            continue
        z, a = bins(p[None])
        centre = bend_axis(p[2])[0]
        radius, limit = float(np.linalg.norm(p[:2] - centre)), outline_limit(int(z[0]), int(a[0]))
        if limit <= 0:  # nothing at this height and direction in LOD0: use the narrowest of that height
            limit = min((v for k, v in envelope.items() if k != 'top' and k[0] == int(z[0])), default=0.0)
        shrink = min(1.0, limit / radius) if radius > 1e-4 and limit > 0 else 1.0
        xy = centre + (p[:2] - centre) * shrink
        mesh.v[n] = np.array((xy[0], xy[1], min(p[2], envelope['top'])))


# ---------------------------------------------------------------- crown density, held through the LODs
# How much of the view the leaf cards really cover (alpha-tested), seen from three sides. Every lower LOD gets the
# card size that comes closest to LOD0 in each of the three, so a tree does not thin out or thicken at a switch.
PIXEL = 0.025  # m
VIEWS = (0.0, math.pi / 3, 2 * math.pi / 3)


def opacity_of(name):
    image = bpy.data.images.load("%s/stage/GZ_Poplar_%s_A.png" % (WORK, name), check_existing=True)
    pixels = np.empty(image.size[0] * image.size[1] * 4, np.float32)
    image.pixels.foreach_get(pixels)
    return pixels[0::4].reshape(image.size[1], image.size[0]) > 0.5  # rows bottom-up, like UVs


OPACITY = opacity_of('Crown')
density = []  # per LOD, covered area in m2 from each of the three sides


def coverage(part, opacity=OPACITY, above=-1e9):
    points, uvs = np.array(part.v), np.array(part.uv)
    height_px, width_px = opacity.shape
    covered = []
    for angle in VIEWS:
        flat = np.stack((points[:, 0] * math.cos(angle) + points[:, 1] * math.sin(angle), points[:, 2]), 1) / PIXEL
        low = np.floor(flat.min(0)).astype(int)
        flat = flat - low
        size = np.ceil(flat.max(0)).astype(int) + 1
        mask = np.zeros((size[1], size[0]), bool)
        for f in part.f:
            for i in range(1, len(f) - 1):
                ids = [f[0], f[i], f[i + 1]]
                (ax, ay), (bx, by), (cx, cy) = flat[ids]
                det = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
                if abs(det) < 1e-6:
                    continue
                x0, x1 = int(min(ax, bx, cx)), int(max(ax, bx, cx)) + 1
                y0, y1 = int(min(ay, by, cy)), int(max(ay, by, cy)) + 1
                px = np.arange(x0, x1) + 0.5
                py = (np.arange(y0, y1) + 0.5)[:, None]
                wa = ((by - cy) * (px - cx) + (cx - bx) * (py - cy)) / det
                wb = ((cy - ay) * (px - cx) + (ax - cx) * (py - cy)) / det
                wc = 1.0 - wa - wb
                ys, xs = np.nonzero((wa >= 0) & (wb >= 0) & (wc >= 0))
                if not len(xs):
                    continue
                w = np.stack((wa[ys, xs], wb[ys, xs], wc[ys, xs]), 1)
                uv_ = w @ uvs[ids]
                hit = opacity[np.clip((uv_[:, 1] * height_px).astype(int), 0, height_px - 1),
                              np.clip((uv_[:, 0] * width_px).astype(int), 0, width_px - 1)]
                mask[ys[hit] + y0, xs[hit] + x0] = True
        skip = max(int(above / PIXEL) - low[1], 0) if above > -1e8 else 0
        covered.append(int(mask[skip:].sum()) * PIXEL * PIXEL)
    return np.array(covered)


def off(covered):
    """Worst of the three sides against LOD0."""
    return float(np.abs(covered / density[0] - 1.0).max())


def build_lod(index):
    mesh = Mesh()
    impostor = index == len(LODS)
    limbs = None
    if impostor:
        impostor_cards(mesh)
    else:
        total, segment, per_spray, scale, fan = LODS[index]
        # trees with many more sprays than the 8 m one must stay inside the same budget: first coarser branches,
        # then fewer cards
        per_card = 6 if fan else 4
        room = total - TRUNK_MIN[index]

        def tube_tris(seg):
            probe = Mesh()
            branch_tubes(probe, seg)
            return sum(len(f) - 2 for f in probe.f)

        wanted = min(int(round(len(sprays) * per_spray)), len(cards))
        tubes = tube_tris(segment) if segment else 0
        # straight pieces much longer than this at LOD0 leave the leaf joints hanging beside the branch
        while segment and tubes + per_card * wanted > room and segment < (0.28 if index == 0 else 0.6):
            segment *= 1.15
            tubes = tube_tris(segment)
        count = min(wanted, int((room - tubes) // per_card))
        if index:
            scale *= min((wanted / float(count)) ** 0.25, 1.15)
        if segment:
            branch_tubes(mesh, segment)
        print('  LOD%d branch segment %.2f, cards %d of %d, scale %.2f' % (index, segment, count, len(cards), scale))
        # LOD4 and below keep too few cards for 'outline first' (the crown would go hollow): they take an even spread
        # of LOD3's cards instead. Still one subset of the next, so nothing new appears at a switch.
        if index == 3:
            far_order[:] = spread(ranking[:count], [])
        chosen = sorted(far_order[:count] if index > 3 else ranking[:count])

        def leaves(size):
            part = Mesh()
            for n in chosen:
                start = len(part.v)
                card(part, cards[n][2], size, fan)
                if index > 3:  # a large card that sticks out above the tree moves down, instead of being squashed flat
                    over = max(p[2] for p in part.v[start:]) - envelope['top']
                    if over > 0:
                        part.v[start:] = [p - np.array((0.0, 0.0, over)) for p in part.v[start:]]
            if index:
                hold_outline(part)
            return part

        part = leaves(scale)
        covered = coverage(part)
        if index:
            best = (off(covered), scale, part, covered)
            for _ in range(8):
                ratio = float((covered / density[0]).mean())
                if abs(ratio - 1.0) < 0.02:
                    break
                scale = min(max(scale * ratio ** -0.9, 0.4), 12.0)
                part = leaves(scale)
                covered = coverage(part)
                if off(covered) < best[0]:
                    best = (off(covered), scale, part, covered)
            _, scale, part, covered = best
        density.append(covered)
        print('  LOD%d density from three sides %s%% of LOD0, card scale %.2f'
              % (index, (100 * covered / density[0]).round().astype(int).tolist(), scale))
        mesh.add(part)
        if index == 0:
            crown = np.array([p for p, m in zip(mesh.v, np.repeat(mesh.m, [len(f) for f in mesh.f])) if m == CROWN])
            z, a = bins(crown)
            for key, radius in zip(zip(z.tolist(), a.tolist()), radii(crown).tolist()):
                envelope[key] = max(envelope.get(key, 0.0), radius)
            envelope['top'] = float(crown[:, 2].max())
        tops = stems(mesh, index)
        if index < 5 or two_stems:  # the limbs would collapse into slabs on the last levels
            limbs = limb_mesh(int(LIMB_TRIS[min(index, 4)] * {5: 0.4, 6: 0.2}.get(index, 1.0) * BUDGET))
        if index >= 5 and not two_stems:
            pole(mesh, tops)

    me = bpy.data.meshes.new("%s_LOD%d" % (NAME, index))
    me.from_pydata([tuple(map(float, p)) for p in mesh.v], [], mesh.f)
    me.uv_layers.new(name='UVMap')
    me.uv_layers[0].data.foreach_set('uv', np.array(mesh.uv, np.float32).ravel())
    for m in MATS:
        me.materials.append(m)
    me.polygons.foreach_set('material_index', np.array(mesh.m, np.int32))

    bm = bmesh.new()
    bm.from_mesh(me)
    layer = bm.loops.layers.float_color.new('Col')
    k = 0
    bm.faces.ensure_lookup_table()
    for f in bm.faces:
        for loop in f.loops:
            loop[layer] = (1.0, 1.0, mesh.col[k], 1.0)
            k += 1
    tube_verts = list({v for f in bm.faces if f.material_index == BARK for v in f.verts})
    if tube_verts:
        bmesh.ops.remove_doubles(bm, verts=tube_verts, dist=0.0005)
    for f in bm.faces:
        f.smooth = f.material_index == BARK
    bm.faces.ensure_lookup_table()
    start = len(bm.faces)
    if limbs:
        bm.from_mesh(limbs)
        bm.faces.ensure_lookup_table()
        for f in bm.faces[start:]:
            f.material_index = BARK
            for loop in f.loops:
                loop[layer] = (1.0, 1.0, 1.0, 1.0)
    for f in bm.faces:
        f.smooth = f.material_index == BARK
    bm.to_mesh(me)
    bm.free()
    if limbs:
        bpy.data.meshes.remove(limbs)
    # slots a LOD does not use are dropped, so the impostor is one material and the others two
    used = sorted({p.material_index for p in me.polygons})
    index_of = {old: new for new, old in enumerate(used)}
    remap = np.array([index_of[p.material_index] for p in me.polygons], np.int32)
    me.materials.clear()
    for old in used:
        me.materials.append(MATS[old])
    me.polygons.foreach_set('material_index', remap)
    me.update()
    ob = bpy.data.objects.new(me.name, me)
    scene.collection.objects.link(ob)
    return ob


lods = [build_lod(i) for i in range(len(LODS) + 1)]
far = Mesh()
impostor_cards(far)
leaf_floor = float(np.percentile(np.array([v.co[2] for p in lods[0].data.polygons
                                           if lods[0].data.materials[p.material_index].name == 'GZ_Poplar_Crown'
                                           for v in [lods[0].data.vertices[i] for i in p.vertices]]), 0.5))
def filled(mask, size):
    """The gap filling of p6_mips.solid() (grow, then shrink), without PIL."""
    def pick(x, fn):
        for axis in (0, 1):
            x = fn.reduce([np.roll(x, s, axis) for s in range(-(size // 2), size // 2 + 1)])
        return x

    return mask | pick(pick(mask, np.maximum), np.minimum) if size > 1 else mask


_close = int(re.search(r"^IMPOSTOR_CLOSE = (\d+)", open(SCRIPTS + "/p6_mips.py", encoding="utf-8").read(), re.M).group(1))
billboard = coverage(far, filled(opacity_of('Impostor'), _close), leaf_floor) / density[0]
print('  billboard density from three sides %s%% of LOD0' % (100 * billboard).round().astype(int).tolist())
for ob in lods[1:]:
    ob.hide_set(True)
    ob.hide_render = True

# ---------------------------------------------------------------- colliders (simple hulls, under 50 triangles each)
pts = np.array([v.co[:] for v in lods[0].data.vertices])
height = float(pts[:, 2].max())
crown_base = float(np.percentile(np.array([s['origin'][2] - zmin for s in sprays]), 1))


def collider(name, points, usage):
    bm = bmesh.new()
    for p in points:
        bm.verts.new(tuple(map(float, p)))
    res = bmesh.ops.convex_hull(bm, input=bm.verts[:])
    inner = [e for e in res.get('geom_interior', []) if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.delete(bm, geom=inner, context='VERTS')
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    kind = 'Foliage' if usage == 'Foliage' else 'Wood'
    me.materials.append(bpy.data.materials.get(kind) or bpy.data.materials.new(kind))
    ob = bpy.data.objects.new(name, me)
    ob['usage'] = usage
    scene.collection.objects.link(ob)
    ob.hide_render = True
    ob.display_type = 'WIRE'
    return ob


span = height - crown_base
rings = []
for fz in (0.04, 0.45, 0.96):
    z = crown_base + fz * span
    near = pts[np.abs(pts[:, 2] - z) < span * 0.1]
    r = float(np.percentile(radii(near), 80)) if len(near) > 10 else 0.2
    ax = bend_axis(z)[0]
    rings += [(ax[0] + math.cos(k * math.tau / 8) * r, ax[1] + math.sin(k * math.tau / 8) * r, min(z, height - 0.05))
              for k in range(8)]
trunk_comp = comp == comp[int(np.argmin(co[:, 2]))]
low = co[trunk_comp & (co[:, 2] - zmin < 0.5)] - offset
base_r = float(np.percentile(np.hypot(low[:, 0], low[:, 1]), 60))


def trunk_axis(z):
    p = co[trunk_comp & (np.abs(co[:, 2] - zmin - z) < 0.08)][:, :2] - offset[:2]
    return np.median(p, axis=0) if len(p) else np.zeros(2)




def trunk_ring(z, r):
    ax = trunk_axis(z)
    return [(ax[0] + math.cos(k * math.tau / 6) * r, ax[1] + math.sin(k * math.tau / 6) * r, z) for k in range(6)]


top_z = crown_base + 0.8
stems = bpy.data.objects[d['tree']].get('stems')  # set by p6_shapes.py: [[x, y, z, radius], [x, y, z, radius]] each
if stems:
    def ring(x, y, z, r):
        return [(x + math.cos(k * math.tau / 6) * r, y + math.sin(k * math.tau / 6) * r, z) for k in range(6)]

    pieces = [('_%d' % (i + 1), ring(*low) + ring(*high)) for i, (low, high) in enumerate(json.loads(stems))]
elif bend:  # one hull over a curved trunk would fill the inside of the curve: three stacked pieces follow it
    levels = [(top_z * i / 3, base_r * (1.0 - 0.4 * i / 3)) for i in range(4)]
    pieces = [('_%d' % (i + 1), trunk_ring(*levels[i]) + trunk_ring(*levels[i + 1])) for i in range(3)]
else:
    pieces = [('', trunk_ring(0.0, base_r) + trunk_ring(crown_base * 0.5, base_r * 0.75) + trunk_ring(top_z, base_r * 0.6))]
cols = [collider('UCX_Fol_' + NAME, rings, 'Foliage')]
for letter, usage in (('C', 'Tree'), ('F', 'FireGeo')):
    cols += [collider('UCX_Trunk_%s_%s%s' % (letter, NAME, suffix), points, usage) for suffix, points in pieces]

# ---------------------------------------------------------------- export
bpy.ops.object.select_all(action='DESELECT')
for o in cols + lods:
    o.hide_set(False)
    o.select_set(True)
bpy.context.view_layer.objects.active = lods[0]
fbx = "%s/stage/%s.fbx" % (WORK, NAME)
bpy.ops.export_scene.fbx(filepath=fbx, use_selection=True, object_types={'MESH'}, use_mesh_modifiers=True,
                         mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO',
                         use_custom_props=True, colors_type='LINEAR')
for o in cols + lods[1:]:
    o.hide_set(True)
bpy.ops.object.select_all(action='DESELECT')


def tris(me, slot=None):
    return sum(len(p.vertices) - 2 for p in me.polygons if slot is None or me.materials[p.material_index].name == slot)


report = {'name': NAME, 'height': height, 'crown_base': crown_base, 'trunk_radius': base_r,
          'crown_radius': float(np.percentile(radii(pts), 98)),
          'collider_names': [o.name for o in cols],
          'lods': [tris(o.data) for o in lods],
          'lod0_bark_crown': [tris(lods[0].data, 'GZ_Poplar_Bark'), tris(lods[0].data, 'GZ_Poplar_Crown')],
          'colliders': [tris(o.data) for o in cols], 'density': [(v / density[0]).round(3).tolist() for v in density],
          'billboard_density': billboard.round(3).tolist()}
json.dump(report, open("%s/stage/%s.json" % (WORK, NAME), "w"), indent=1)
print(json.dumps(report))
