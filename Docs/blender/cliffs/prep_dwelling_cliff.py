"""The cliff round TT_Room_CliffDwelling (2026-12-22, user: 'make the surroundings a real cliff similar to existing ones ... look at
tunnel entrance cliffs'). Like prep_entry_cliffs.py: one of the Tripo ridges is searched for a place where the room fits inside the
rock behind a face that is steep enough for the standing Buddha niche, then carved and handed to integrate_meshy_cliffs.py, so the
niche, the mouth and the terrace get the cliff's own textures.

What is cut (all in the room's frame, from the room build report's 'cliff' record, rn_dwelling2.py with RN_DWELL_CLIFF=1):
- the room: its outline offset by shell - 0.12 m from -0.48 m to 0.48 m over the crown, so the cut surface lies inside the room's
  0.6 m shell (never seen; the gap over the lower walls is a closed void);
- the mouth: the arch profile at scale 1.0 from inside the shell to the niche (the shell's own hole is 4 % larger, so this rock rim
  hides the shell's end face);
- the niche: the lancet outline (NICHE in rn_dwelling2.py), from its back plane (niche_back) out into the open; its floor is the
  terrace and the way out;
- the flue: the pipe's path above the shell to 0.6 m out of the niche's back;
- behind the room (user's choice 2026-12-22, 'straight back out'): the walk joint ring + 0.35 m from the back socket straight on until
  it leaves the rock, so tunnel pieces attached there run through the rock (the cut lies inside their 0.6 m walls) and out of the
  cliff's back. The first pieces behind the room must be straight; the exit length is in the json.

  blender -b --factory-startup --python-exit-code 1 -P Docs/blender/cliffs/prep_dwelling_cliff.py -- <prepped ridges> <room report>
          <out> [--only 05] [--scales 30,40,50] [--pick N] [--preview DIR] [--search-only]
writes <out>/Dwelling/Dwelling.fbx and <out>/Dwelling.json (placement, protected zones, back exit) in the importer's frame
"""
import argparse
import importlib.util
import json
import math
import os
import sys
import time

import bmesh
import bpy
import numpy as np
from mathutils import Vector, Matrix, noise
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("prep_tripo_ridges", os.path.join(HERE, "prep_tripo_ridges.py"))
prep = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(prep)

FLUE_EXTRA = 0.07           # cliff bore radius over the room's flue radius (0.135): ~0.17 left after the pipeline, pipe 0.125
MOUTH_FLOOR = 0.02         # the cliff's floor in the mouth, over the room's floor
FLOORS = (0.5, 0.9, 1.4)      # height of the room floor (= ground at the mouth) over the ridge's base (as the entry cliffs)
CUT_IN = 0.12                 # the room cut lies this far inside the shell's outer face
FACE_GAP = 0.8                # searched: the face this far in front of the niche's back plane (the niche's depth)
TUBE_OUT = 0.35               # the back cut: joint ring + this (inside the tunnel pieces' 0.6 m walls)


def log(m):
    prep.log(m)


# ---------------------------------------------------------------- the room's frame
class Room:
    def __init__(self, rep):
        cl = rep['cliff']
        if not cl or not cl.get('mode'):
            raise RuntimeError('the room report has no cliff record: build the dwelling with RN_DWELL_CLIFF=1')
        self.cl = cl
        self.c = np.array(cl['c'], float)
        self.out = np.array(cl['out'], float)
        self.along = np.array(cl['along'], float)
        self.across = np.array([self.out[1], -self.out[0]])          # the mouth profile's x axis (rn_dwelling2: loft x)
        self.nb = cl['niche_back']
        self.shell = cl['shell']
        self.P = np.array(cl['outline'], float)
        self.crown = cl['crown']
        self.niche = cl['niche']
        self.mouth = np.array(cl['mouth'], float)
        self.flue = np.array(cl['flue'], float)
        self.flue_r = cl['flue_r']
        self.ring = cl['ring']
        s = rep['sockets'][0]
        self.sock = np.array(s[:3], float)
        self.sock_d = np.array([s[3], s[4]], float) / math.hypot(s[3], s[4])

    def frame(self, u, s, z):
        """room point from (along the wall, out of the wall, up)"""
        xy = self.c + self.along * u + self.out * s
        return np.array([xy[0], xy[1], z])

    def niche_hw(self, z):
        m = self.niche
        if z <= m['spring']:
            return m['hw']
        t = min(1.0, (z - m['spring']) / (m['apex'] - m['spring']))
        return m['hw'] * max(0.0, 1 - t ** 1.75) ** 0.72

    def outline_offset(self, d):
        """the interior outline pushed out by d (mitred; the outline is convex)"""
        P = self.P
        n = len(P)
        area = sum(P[i, 0] * P[(i + 1) % n, 1] - P[(i + 1) % n, 0] * P[i, 1] for i in range(n))
        sgn = 1.0 if area > 0 else -1.0
        out = []
        for i in range(n):
            a, b, cc = P[i - 1], P[i], P[(i + 1) % n]
            n1 = np.array([(b - a)[1], -(b - a)[0]]) * sgn
            n2 = np.array([(cc - b)[1], -(cc - b)[0]]) * sgn
            n1 /= np.linalg.norm(n1)
            n2 /= np.linalg.norm(n2)
            m = n1 + n2
            m /= np.linalg.norm(m)
            out.append(b + m * d / max(m.dot(n1), 0.3))
        return np.array(out)

    # point sets for the search (room frame)
    def env_points(self, margin, step=0.5):
        """the room's shell volume plus margin: must all be rock (except where the mouth goes through)"""
        ol = self.outline_offset(self.shell + margin)
        lo, hi = ol.min(0), ol.max(0)
        pts = []
        for x in np.arange(lo[0], hi[0] + 1e-6, step):
            for y in np.arange(lo[1], hi[1] + 1e-6, step):
                if not _in_poly(ol, x, y):
                    continue
                for z in np.arange(-self.shell, self.crown + self.shell + margin + 1e-6, step):
                    p = np.array([x, y, z])
                    if (p[:2] - self.c).dot(self.out) > self.nb - 0.05:
                        continue
                    pts.append(p)
        return np.array(pts)

    def niche_samples(self, step=0.4):
        m = self.niche
        out = []
        for z in np.arange(0.3, m['apex'] - 0.2, step):
            hw = self.niche_hw(z)
            for u in np.arange(-hw + 0.15, hw - 0.15 + 1e-6, step):
                out.append((m['uc'] + u, z))
        return out

    def niche_border(self, step=0.4, width=0.6):
        m = self.niche
        out = []
        for z in np.arange(0.3, m['apex'] + width, step):
            hw = self.niche_hw(min(z, m['apex'])) if z < m['apex'] else 0.0
            for side in (-1, 1):
                for w in (0.25, width):
                    out.append((m['uc'] + side * (hw + w), z))
        for u in np.arange(-0.4, 0.41, 0.2):
            out.append((m['uc'] + u, m['apex'] + 0.4))
        return out


def _in_poly(P, x, y):
    inside = False
    n = len(P)
    for i in range(n):
        x1, y1 = P[i]
        x2, y2 = P[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


# ---------------------------------------------------------------- the ridge
class Solid:
    """voxel solid of the closed ridge (prep_entry_cliffs.Solid)"""

    def __init__(self, ob):
        co = prep.get_co(ob.data)
        self.grid, self.lo = prep.voxelise(ob, co)
        self.co = co
        self.bvh = BVHTree.FromObject(ob, bpy.context.evaluated_depsgraph_get())

    def inside(self, pts):
        i = ((pts - self.lo) / prep.SPIKE_H).astype(int)
        ok = np.all((i >= 0) & (i < np.array(self.grid.shape)), axis=-1)
        i = np.where(ok[..., None], i, 0)
        return self.grid[i[..., 0], i[..., 1], i[..., 2]] & ok


def load_ridge(src, ridge, length, fine=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=os.path.join(src, ridge, ridge + ".fbx"))
    ob = next(o for o in bpy.data.objects if o.type == "MESH")
    ob.data.transform(ob.matrix_world)
    ob.matrix_world.identity()
    co = prep.get_co(ob.data)
    lo, hi = co.min(axis=0), co.max(axis=0)
    s = length / max(hi[0] - lo[0], hi[1] - lo[1])
    co = (co - [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]]) * s
    ob.data.vertices.foreach_set("co", co.astype(np.float32).ravel())
    ob.data.update()
    prep.decimate(ob, 700000 if fine else 150000)
    prep.seal(ob)
    if fine:
        prep.remesh(ob)          # a clean closed surface for the boolean
    return ob


class Place:
    """room frame -> ridge frame: yaw, then shift"""

    def __init__(self, room, d, S, zf):
        self.d = np.array(d, float)
        a = math.atan2(d[1], d[0]) - math.atan2(room.out[1], room.out[0])
        self.yaw = a
        ca, sa = math.cos(a), math.sin(a)
        self.R = np.array([[ca, -sa, 0], [sa, ca, 0], [0, 0, 1.0]])
        cr = self.R @ np.array([room.c[0], room.c[1], 0.0])
        target = np.array([S[0], S[1], 0]) - np.array([d[0], d[1], 0]) * (room.nb + FACE_GAP)
        self.t = np.array([target[0] - cr[0], target[1] - cr[1], zf])

    def __call__(self, pts):
        return np.asarray(pts) @ self.R.T + self.t

    def matrix(self):
        M = Matrix.Identity(4)
        for i in range(3):
            for j in range(3):
                M[i][j] = self.R[i, j]
            M[i][3] = self.t[i]
        return M


FAIL = {}


def evaluate(room, solid, pl, pts_env, nich, border):
    """None if the room does not fit, else (score, facts)"""
    env_in = solid.inside(pl(pts_env))
    if env_in.mean() < 0.995:
        FAIL['env'] = FAIL.get('env', 0) + 1
        return None
    # the niche: depth of rock in front of its back plane at every sample (0.25 m steps up to 4 m)
    depth = []
    for u, z in nich:
        d_ = 0.0
        for k in range(1, 17):
            if not solid.inside(pl(room.frame(u, room.nb + 0.25 * k, z)[None]))[0]:
                break
            d_ = 0.25 * k
        depth.append(d_)
    depth = np.array(depth)
    if (depth >= 0.25).mean() < 0.85 or np.median(depth) > 2.5:
        FAIL['niche_depth'] = FAIL.get('niche_depth', 0) + 1
        return None
    # the border round the niche stands in front of its back plane: a recess, not a cut-off face
    bor = np.array([solid.inside(pl(room.frame(u, room.nb + 0.3, z)[None]))[0] for u, z in border])
    if bor.mean() < 0.8:
        FAIL['border'] = FAIL.get('border', 0) + 1
        return None
    # the way out: open in front of the face at body height
    walk = []
    for s_ in np.arange(0.5, 4.01, 0.5):
        for u in (-0.9, 0.0, 0.9):
            for z in (0.4, 1.0, 1.7):
                walk.append(room.frame(room.niche['uc'] + u, room.nb + np.max(depth) + s_, z))
    walk_free = 1.0 - solid.inside(pl(np.array(walk))).mean()
    if walk_free < 0.9:
        FAIL['walk'] = FAIL.get('walk', 0) + 1
        return None
    # floor in front of the niche: the ridge must reach to the mouth's floor (no gap under the terrace)
    under = np.array([room.frame(room.niche['uc'] + u, room.nb + s_, -0.3) for u in (-1.5, 0.0, 1.5) for s_ in (0.2, 0.6)])
    if solid.inside(pl(under)).mean() < 0.8:
        FAIL['under'] = FAIL.get('under', 0) + 1
        return None
    # the back cut: from the socket straight on until it leaves the rock
    L = None
    for k in range(0, 121):
        q = room.sock + np.array([room.sock_d[0], room.sock_d[1], 0]) * (0.25 * k)
        ring = [q + np.array([0, 0, 1.1])] + [q + np.array([room.sock_d[1] * x, -room.sock_d[0] * x, z]) for x in (-1.15, 1.15) for z in (0.2, 2.4)]
        if not solid.inside(pl(np.array(ring))).any():
            L = 0.25 * k
            break
    if L is None or L > 24.0:
        FAIL['back'] = FAIL.get('back', 0) + 1
        return None
    # rock over the niche's apex and over the room
    cap = np.array([room.frame(room.niche['uc'] + u, room.nb + 0.2, room.niche['apex'] + h) for u in (-0.5, 0.0, 0.5) for h in (0.6, 1.2)])
    cap_ok = solid.inside(pl(cap)).mean()
    over = 0.0
    for h in np.arange(0.0, 6.01, 0.25):
        q = room.frame(0.0, -2.0, room.crown + room.shell + h)
        if not solid.inside(pl(q[None]))[0]:
            break
        over = h
    flat = float(np.std(depth[depth > 0]))
    score = 2.0 * cap_ok + 0.25 * min(over, 4.0) - 0.08 * L - 0.6 * flat - 0.4 * abs(np.median(depth) - 0.9) + walk_free
    return score, dict(back_exit_m=L, niche_depth_median=float(np.median(depth)), niche_depth_std=flat,
                       rock_over_apex=float(cap_ok), rock_over_room_m=over, walk_free=float(walk_free))


def search(room, solid, ridge, size):
    pts_env = room.env_points(0.45)
    nich = room.niche_samples()
    border = room.niche_border()
    lo, hi = solid.co.min(0), solid.co.max(0)
    centre = (lo + hi) / 2
    R = float(np.linalg.norm(hi[:2] - lo[:2]))
    found = []
    for ang in range(0, 360, 10):
        d = np.array([math.cos(math.radians(ang)), math.sin(math.radians(ang))])
        side = np.array([-d[1], d[0]])
        for lat in np.arange(-R / 2, R / 2 + 1e-6, 1.5):
            for zf in FLOORS:
                o = centre[:2] + side * lat + d * R
                hit = solid.bvh.ray_cast(Vector((o[0], o[1], zf + 1.5)), Vector((-d[0], -d[1], 0)))
                if hit[0] is None:
                    continue
                if abs(hit[1].z) > 0.6 or Vector((hit[1].x, hit[1].y)).dot(Vector((d[0], d[1]))) < 0.5:
                    continue      # only steep faces looking roughly our way
                pl = Place(room, d, (hit[0].x, hit[0].y), zf)
                ev = evaluate(room, solid, pl, pts_env, nich, border)
                if ev:
                    found.append((ev[0], ridge, size, ang, float(lat), zf, (hit[0].x, hit[0].y), ev[1]))
    found.sort(key=lambda t: -t[0])
    log(f"  ridge {ridge} at {size} m: ruled out {dict(FAIL)}")
    FAIL.clear()
    log(f"  ridge {ridge} at {size} m: {len(found)} places" + (f", best {found[0][0]:.2f} {found[0][7]}" if found else ""))
    return found


# ---------------------------------------------------------------- the cutters (room frame -> ridge frame)
def _mesh_ob(bm, name):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _sweep(rings, name):
    bm = bmesh.new()
    vr = [[bm.verts.new(Vector(p)) for p in r] for r in rings]
    for a, b in zip(vr, vr[1:]):
        for i in range(len(a)):
            j = (i + 1) % len(a)
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(vr[0][::-1])
    bm.faces.new(vr[-1])
    return _mesh_ob(bm, name)


def chunks(p):
    q = Vector(p) * 1.1
    q.z *= 1.8
    cell = noise.voronoi(q)[1][0]
    return noise.cell(cell * 7.31) * 0.4 + noise.fractal(Vector(p) * 2.3, 0.8, 2.0, 3) * 0.2


def cutters(room, pl, exit_len):
    obs = []
    # 1. the room
    ol = room.outline_offset(room.shell - CUT_IN)
    z0, z1 = -(room.shell - CUT_IN), room.crown + room.shell - CUT_IN
    bm = bmesh.new()
    lo_ = [bm.verts.new(Vector(pl(np.array([x, y, z0])))) for x, y in ol]
    hi_ = [bm.verts.new(Vector(pl(np.array([x, y, z1])))) for x, y in ol]
    n = len(ol)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((lo_[i], lo_[j], hi_[j], hi_[i]))
    bm.faces.new(lo_[::-1])
    bm.faces.new(hi_)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    obs.append(_mesh_ob(bm, 'cut_room'))
    # 2. the mouth: the arch at scale 1.0, from inside the shell to past the niche's back plane. Its floor lies 2 cm ABOVE the room's
    #    floor: rock covers the end of the room's floor at the shell's outer face (2026-12-22: 6 cm down left a 6 cm strip of the
    #    shell's outer skin under the sill in sight); the niche in front keeps its floor 6 cm down (a low step at the niche's back)
    prof = [(x, z) for x, z in room.mouth]
    prof = [(prof[0][0], MOUTH_FLOOR)] + [(x, max(z, MOUTH_FLOOR)) for x, z in prof[1:-1]] + [(prof[-1][0], MOUTH_FLOOR)]
    rings = []
    for s_ in (room.shell - 0.25, room.nb + 0.3):
        ring = []
        for x, z in prof:
            xy = room.c + room.across * x + room.out * s_
            ring.append(pl(np.array([xy[0], xy[1], z])))
        rings.append(ring)
    obs.append(_sweep(rings, 'cut_mouth'))
    # 3. the niche (a carved, worn figure niche, not a stencil): the lancet outline, swept out from its back in rings whose walls
    #    waver a few cm and flare ~0.3 m near the cliff's surface (worn rim); the back is a dense cap with shallow pockets (only
    #    deeper); angular chunks broken out along the rim, the big break at the upper right (NICHE 'brk')
    m = room.niche
    rng = np.random.default_rng(23)
    zs = list(np.linspace(-0.06, m['spring'], 14)) + list(np.linspace(m['spring'], m['apex'], 26))[1:]
    outline = [(-room.niche_hw(z), z) for z in zs] + [(room.niche_hw(z), z) for z in reversed(zs)][1:]
    outline = [(u, z) for u, z in outline if not (abs(u) < 1e-4 and z < m['apex'] - 1e-3)]
    zmid = m['spring'] * 0.6

    def ring(s_, k_out):
        pts = []
        for u, z in outline:
            q = room.frame(m['uc'] + u, s_, z)
            wav = noise.noise(Vector((u * 1.3, z * 0.9, s_ * 0.7))) * 0.05
            flare = k_out * 0.3 * (0.6 + 0.4 * noise.noise(Vector((u * 0.7 + 5, z * 0.5, 1.0))))
            du = (np.sign(u) if abs(u) > 1e-4 else 0.0) * (wav + flare)
            dz = (wav + flare) * (1.0 if z > m['apex'] - 0.5 else 0.25) if z > m['spring'] else 0.0
            if z < 0.0:
                dz = 0.0
            pts.append(pl(room.frame(m['uc'] + u + du, s_, z + dz)))
        return pts
    depth_face = room.nb + 0.9
    s_rows = [room.nb, room.nb + 0.12, room.nb + 0.3, room.nb + 0.55, depth_face, room.nb + 1.5, room.nb + 2.4, 30.0]
    rings = [ring(s_, 0.0 if s_ < room.nb + 0.5 else min(1.0, (s_ - room.nb - 0.5) / 0.9)) for s_ in s_rows]
    bm = bmesh.new()
    vr = [[bm.verts.new(Vector(p)) for p in r] for r in rings]
    for a, b in zip(vr, vr[1:]):
        for i in range(len(a)):
            j = (i + 1) % len(a)
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(vr[-1])
    # the back cap: concentric shrunk outlines, pushed back by a pocket noise (never forward of the back plane)
    prev = vr[0]
    for k in (0.8, 0.6, 0.4, 0.2):
        cur = []
        for u, z in outline:
            uu, zz = u * k, zmid + (z - zmid) * k
            if zz < 0.05:
                zz = 0.05 + (zz - 0.05) * 0.2
            q = room.frame(m['uc'] + uu, room.nb, zz)
            pq = pl(q)
            pocket = 0.0          # the relief comes after the remesh (niche_relief): pockets on the rings came out as a starburst
            cur.append(bm.verts.new(Vector(pq - np.array([pl.d[0], pl.d[1], 0]) * pocket)))
        for i in range(len(cur)):
            j = (i + 1) % len(cur)
            bm.faces.new((prev[j], prev[i], cur[i], cur[j]))
        prev = cur
    cen = bm.verts.new(Vector(pl(room.frame(m['uc'], room.nb, zmid))))
    for i in range(len(prev)):
        j = (i + 1) % len(prev)
        bm.faces.new((prev[j], prev[i], cen))
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    obs.append(_mesh_ob(bm, 'cut_niche'))
    # chunks broken out of the rim (cut at the face), the big one at 'brk'
    rim = []
    for z in np.linspace(m['spring'] * 0.5, m['apex'] - 0.3, 9):
        for side in (-1, 1):
            rim.append((m['uc'] + side * room.niche_hw(z), z, 0.25 + 0.2 * rng.random()))
    bu, bz = m.get('brk', (1.6, 8.2))
    rim.append((m['uc'] + bu, bz, 0.75))
    for u, z, size in rim:
        if rng.random() < 0.35 and size < 0.6:
            continue
        cbm = bmesh.new()
        bmesh.ops.create_cube(cbm, size=1.0)
        hx, hy, hz = size * rng.uniform(0.7, 1.3), size * rng.uniform(1.4, 2.2), size * rng.uniform(0.6, 1.2)
        rot = Matrix.Rotation(rng.uniform(-0.7, 0.7), 3, 'X') @ Matrix.Rotation(rng.uniform(-0.7, 0.7), 3, 'Y') @ Matrix.Rotation(rng.uniform(-0.7, 0.7), 3, 'Z')
        cen_ = pl(room.frame(u, depth_face, z))
        for v in cbm.verts:
            v.co = Vector(cen_) + rot @ Vector((v.co.x * hx, v.co.y * hy, v.co.z * hz))
        obs.append(_mesh_ob(cbm, 'cut_chip'))
    # 4. the flue above the shell, out 0.6 m past the niche's back plane. The path starts at the pipe's foot (2.0 m, in the room):
    #    the cut starts where the path crosses crown - 0.2 (2026-12-22: points below were dropped, so the vertical run from the
    #    room's cut up to the elbow stayed solid rock). Radius: the remesh and decimation take ~3 cm off a bore; the pipe is 0.125,
    #    the bore left after the pipeline must clear it with a few cm (a rough hole knocked through the rock, not a fitted sleeve)
    fl = [np.array(p, float) for p in room.flue]
    z0 = room.crown - 0.2
    pts = []
    for i, p in enumerate(fl):
        if p[2] > z0:
            if i > 0 and not pts and fl[i - 1][2] <= z0:
                q = fl[i - 1]
                pts.append(q + (p - q) * ((z0 - q[2]) / (p[2] - q[2])))
            pts.append(p)
    if pts:
        last = np.array(pts[-1])
        pts.append(last + np.array([room.out[0], room.out[1], 0]) * 0.6)
        r_ = room.flue_r + FLUE_EXTRA
        for a, b in zip(pts[:-1], pts[1:]):
            a, b = pl(np.array(a)), pl(np.array(b))
            ax = Vector(b - a)
            if ax.length < 1e-3:
                continue
            ax.normalize()
            u_ = ax.orthogonal().normalized()
            v_ = ax.cross(u_)
            ring_a = [Vector(a) - ax * 0.06 + (u_ * math.cos(t) + v_ * math.sin(t)) * r_ for t in np.linspace(0, 2 * math.pi, 17)[:-1]]
            ring_b = [Vector(b) + ax * 0.06 + (u_ * math.cos(t) + v_ * math.sin(t)) * r_ for t in np.linspace(0, 2 * math.pi, 17)[:-1]]
            obs.append(_sweep([ring_a, ring_b], 'cut_flue'))
    # 5. straight back out: the walk ring + TUBE_OUT from the back wall to 2 m past the exit
    rg = room.ring
    hw, H, rr = rg['hw'] + TUBE_OUT, rg['H'] + TUBE_OUT, rg['r'] + TUBE_OUT * 0.5
    zb = -TUBE_OUT
    prof = [(-hw, zb), (hw, zb)] + [(hw - rr + rr * math.cos(t), H - rr + rr * math.sin(t)) for t in np.linspace(0, math.pi / 2, 6)] \
        + [(-hw + rr + rr * math.cos(t), H - rr + rr * math.sin(t)) for t in np.linspace(math.pi / 2, math.pi, 6)]
    d3 = np.array([room.sock_d[0], room.sock_d[1], 0.0])
    side = np.array([room.sock_d[1], -room.sock_d[0], 0.0])
    rings = []
    for s_ in (-1.4, exit_len + 2.0):
        q = room.sock + d3 * s_
        rings.append([pl(q + side * x + np.array([0, 0, z])) for x, z in prof])
    obs.append(_sweep(rings, 'cut_back'))
    return obs


def carve(ob, tool):
    before = np.ptp(prep.get_co(ob.data), axis=0)
    m = ob.modifiers.new("cut", "BOOLEAN")
    m.operation = "DIFFERENCE"
    m.object = tool
    m.solver = "MANIFOLD"
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    ob.modifiers.clear()
    old, ob.data = ob.data, me
    bpy.data.meshes.remove(old)
    if not len(ob.data.vertices) or np.any(np.ptp(prep.get_co(ob.data), axis=0) < before * 0.8):
        raise RuntimeError("the boolean cut destroyed the mesh (%s)" % tool.name)


def niche_relief(ob, niche_bvh, mouth_bvh, d):
    """worn rock on the carved niche after the remesh: pockets on its back (only deeper, at most 0.15 m: the shell's face is 0.35 m
    behind), wavy walls, a rougher rim; nothing within 0.35 m of the mouth's cut (its rim must stay exact)"""
    me = ob.data
    me.update()
    co = prep.get_co(me)
    vn = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("normal", vn)
    vn = vn.reshape(-1, 3)
    dd = np.array([d[0], d[1], 0.0])
    n_moved = 0
    for i in range(len(co)):
        p = Vector(co[i])
        h = niche_bvh.find_nearest(p, 0.12)
        if h[0] is None:
            continue
        hm = mouth_bvh.find_nearest(p, 0.35)
        if hm[0] is not None:
            continue
        n = Vector(vn[i])
        facing = n.dot(Vector(dd))                    # 1 on the back (it faces out of the niche), ~0 on the walls
        rough = noise.fractal(p * 1.7, 0.75, 2.0, 4) * 0.045 + max(chunks(p) + 0.1, 0.0) * 0.12
        if facing > 0.6:
            off = -min(abs(rough) + max(noise.noise(p * 0.6), 0.0) * 0.06, 0.15)      # back: only into the rock
        else:
            off = rough * 0.8 - 0.02
        co[i] += vn[i] * off
        n_moved += 1
    me.vertices.foreach_set("co", co.astype(np.float32).ravel())
    me.update()
    return n_moved


def flue_zone(room):
    """the flue's path above the room (room frame) as segments, to 0.6 m past its exit"""
    pts = [np.array(p, float) for p in room.flue if p[2] > room.crown - 0.2]
    if not pts:
        return []
    pts.append(pts[-1] + np.array([room.out[0], room.out[1], 0]) * 0.6)
    pts = [pts[0] + np.array([0, 0, -0.6])] + pts
    return [(a, b) for a, b in zip(pts[:-1], pts[1:]) if np.linalg.norm(b - a) > 0.05]


def smooth_near(ob, tools_bvh, box, dist=0.2, iters=3):
    """takes the voxel steps off the carved edges (the remesh of a sharp boolean leaves saw teeth)"""
    me = ob.data
    co = prep.get_co(me)
    near = np.zeros(len(co), bool)
    cand = np.nonzero(np.all((co > box[0]) & (co < box[1]), axis=1))[0]
    for i in cand:
        hit = tools_bvh.find_nearest(Vector(co[i]))
        near[i] = hit[0] is not None and hit[3] < dist
    ev = np.empty(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get("vertices", ev)
    ev = ev.reshape(-1, 2)
    a = np.concatenate([ev[:, 0], ev[:, 1]])
    b = np.concatenate([ev[:, 1], ev[:, 0]])
    keep = near[a]
    a, b = a[keep], b[keep]
    deg = np.maximum(np.bincount(a, minlength=len(co)), 1)[:, None]
    for _ in range(iters):
        avg = np.stack([np.bincount(a, weights=co[b, k], minlength=len(co)) for k in range(3)], axis=1) / deg
        co[near] += 0.6 * (avg[near] - co[near])
    me.vertices.foreach_set("co", co.astype(np.float32).ravel())
    me.update()
    return int(near.sum())


def preview(ob, room, pl, out, name, exit_len):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light, sh.color_type, sh.single_color, sh.show_cavity, sh.show_shadows = "STUDIO", "SINGLE", (0.6, 0.5, 0.4), True, True
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y = 1000, 700
    bpy.ops.mesh.primitive_plane_add(size=300, location=(0, 0, pl.t[2] - 0.02))
    ground = bpy.context.object
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    c3 = pl(room.frame(room.niche['uc'], room.nb, 0.0))
    d = np.array([pl.d[0], pl.d[1], 0])
    side = np.array([-d[1], d[0], 0])
    views = {"front": (c3 + d * 22 + [0, 0, 5], c3 + [0, 0, 4.5], 35), "three_quarter": (c3 + d * 15 + side * 11 + [0, 0, 3], c3 + [0, 0, 3.5], 35),
             "mouth": (c3 + d * 6 + [0, 0, 1.7], c3 + [0, 0, 2.0], 28), "far": (c3 + d * 45 - side * 20 + [0, 0, 8], c3 + [0, 0, 5], 35),
             "top": (c3 + [0, 0, 60] - d * 5, c3 - d * 5, 40)}
    d3 = np.array([room.sock_d[0], room.sock_d[1], 0.0])
    ex = pl(room.sock + d3 * (exit_len + 1.0) + [0, 0, 1.2])
    views["back"] = (pl(room.sock + d3 * (exit_len + 9.0) + [0, 0, 2.5]) + side * 3, ex, 32)
    views["niche_close"] = (c3 + d * 3.2 + side * 1.2 + [0, 0, 1.6], c3 + [0, 0, 4.0], 22)
    for tag, (pos, look, lens) in views.items():
        cam.location = Vector(pos)
        cam.data.lens = lens
        cam.rotation_euler = (Vector(look) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(out, f"{name}_{tag}.png")
        bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(ground, do_unlink=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("report")
    ap.add_argument("out")
    ap.add_argument("--only", default="")
    ap.add_argument("--scales", default="30,40,50")
    ap.add_argument("--pick", type=int, default=0)
    ap.add_argument("--preview", default="")
    ap.add_argument("--search-only", action="store_true")
    args = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
    os.makedirs(args.out, exist_ok=True)
    room = Room(json.load(open(args.report)))
    ridges = args.only.split(",") if args.only else ["%02d" % i for i in range(1, 11)]
    scales = [float(s) for s in args.scales.split(",")]
    allf = []
    t0 = time.time()
    for ridge in ridges:
        for size in scales:
            ob = load_ridge(args.src, ridge, size)
            allf += search(room, Solid(ob), ridge, size)
    allf.sort(key=lambda t: -t[0])
    log(f"search done in {time.time() - t0:.0f} s, {len(allf)} places; top 8:")
    for f in allf[:8]:
        log(f"  {f[0]:.2f} ridge {f[1]} {f[2]:.0f} m heading {f[3]} lat {f[4]:.1f} floor {f[5]} {f[7]}")
    if not allf:
        raise RuntimeError("no ridge has room for the dwelling")
    json.dump([dict(score=f[0], ridge=f[1], size=f[2], heading=f[3], lat=f[4], floor=f[5], facts=f[7]) for f in allf[:40]],
              open(os.path.join(args.out, "Dwelling_candidates.json"), "w"), indent=1)
    if args.search_only:
        return
    score, ridge, size, ang, lat, zf, S, facts = allf[min(args.pick, len(allf) - 1)]
    ob = load_ridge(args.src, ridge, size, fine=True)
    d = (math.cos(math.radians(ang)), math.sin(math.radians(ang)))
    # the face point again on the fine mesh (same ray)
    solid = Solid(ob)
    lo, hi = solid.co.min(0), solid.co.max(0)
    centre = (lo + hi) / 2
    R = float(np.linalg.norm(hi[:2] - lo[:2]))
    o = centre[:2] + np.array([-d[1], d[0]]) * lat + np.array(d) * R
    hit = solid.bvh.ray_cast(Vector((o[0], o[1], zf + 1.5)), Vector((-d[0], -d[1], 0)))
    pl = Place(room, d, (hit[0].x, hit[0].y), zf)
    ev = evaluate(room, solid, pl, room.env_points(0.45), room.niche_samples(), room.niche_border())
    if ev is None:
        raise RuntimeError("the picked place does not fit on the fine mesh")
    facts = ev[1]
    log(f"picked ridge {ridge} at {size} m, heading {ang}, {facts}")
    tools = cutters(room, pl, facts['back_exit_m'])
    tb = bmesh.new()
    for t in tools:
        tb.from_mesh(t.data)
    tools_bvh = BVHTree.FromBMesh(tb)
    nb_ = bmesh.new()
    nb_.from_mesh(next(t for t in tools if t.name == 'cut_niche').data)
    niche_bvh = BVHTree.FromBMesh(nb_)
    mb_ = bmesh.new()
    mb_.from_mesh(next(t for t in tools if t.name == 'cut_mouth').data)
    mouth_bvh = BVHTree.FromBMesh(mb_)
    tlo = np.min([prep.get_co(t.data).min(0) for t in tools], axis=0) - 0.5
    thi = np.max([prep.get_co(t.data).max(0) for t in tools], axis=0) + 0.5
    for t in tools:
        nm = t.name
        carve(ob, t)
        log(f"  carved {nm} -> {len(ob.data.polygons)} polys")
    for t in tools:
        bpy.data.objects.remove(t, do_unlink=True)
    prep.remesh(ob)
    log(f"  smoothed {smooth_near(ob, tools_bvh, (tlo, thi))} verts at the cut")
    log(f"  niche relief on {niche_relief(ob, niche_bvh, mouth_bvh, pl.d)} verts")
    log(f"  niche relief softened on {smooth_near(ob, niche_bvh, (tlo, thi), dist=0.2, iters=2)} verts")
    prep.decimate(ob, 700000)
    prep.seal(ob)
    if args.preview:
        os.makedirs(args.preview, exist_ok=True)
        preview(ob, room, pl, args.preview, "Dwelling", facts["back_exit_m"])
    folder = os.path.join(args.out, "Dwelling")
    os.makedirs(folder, exist_ok=True)
    for o_ in bpy.data.objects:
        o_.select_set(o_ is ob)
    ob.data.materials.clear()
    bpy.ops.export_scene.fbx(filepath=os.path.join(folder, "Dwelling.fbx"), use_selection=True, object_types={"MESH"},
                             apply_unit_scale=True, axis_forward="-Z", axis_up="Y", use_mesh_modifiers=False,
                             mesh_smooth_type="FACE", add_leaf_bones=False, bake_anim=False)
    # the importer centres x/y on the bounding box and puts the lowest point at 0: the room's placement in that frame
    co = prep.get_co(ob.data)
    lo, hi = co.min(axis=0), co.max(axis=0)
    shift = np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]])
    t_imp = pl.t - shift
    # protected zones (no macro displacement): the mouth's rim and the back cut, as segments with a radius
    mouth_a = pl(room.frame(0.0, room.shell - 0.3, 1.4)) - shift
    mouth_b = pl(room.frame(0.0, room.nb + 0.35, 1.4)) - shift
    d3 = np.array([room.sock_d[0], room.sock_d[1], 0.0])
    back_a = pl(room.sock + d3 * -1.4 + [0, 0, 1.1]) - shift
    back_b = pl(room.sock + d3 * (facts['back_exit_m'] + 2.0) + [0, 0, 1.1]) - shift
    info = dict(ridge=ridge, size=size, target_m=float(max(hi[0] - lo[0], hi[1] - lo[1])), height=float(hi[2] - lo[2]),
                room_yaw_deg=math.degrees(pl.yaw), room_t=[float(x) for x in t_imp], floor_over_base=float(pl.t[2] - lo[2]),
                protect=[dict(a=[float(x) for x in mouth_a], b=[float(x) for x in mouth_b], r=2.0),
                         dict(a=[float(x) for x in back_a], b=[float(x) for x in back_b], r=1.9)] +
                        [dict(a=[float(x) for x in pl(np.array(fa, float)) - shift], b=[float(x) for x in pl(np.array(fb, float)) - shift], r=0.5)
                         for fa, fb in flue_zone(room)],                  # the flue's bore: displacement would close it on the pipe
                back_exit_m=facts['back_exit_m'], facts=facts)
    json.dump(info, open(os.path.join(args.out, "Dwelling.json"), "w"), indent=1)
    log(f"  {info}")


main()
