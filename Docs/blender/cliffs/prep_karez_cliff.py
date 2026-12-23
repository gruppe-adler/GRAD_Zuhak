"""The cliff of the karez outlet (2026-12-23, user: 'a natural opening in the cliff, enterable via crouch, the cliff surface needs to
accommodate this'). Before, K_Outlet sat in Cliff_TunnelCrouch, carved for another passage: it stuck in the face without an opening.
One of the Tripo ridges is searched for a face the gallery fits behind, then a cave mouth is carved: wide and rough at the face,
narrowing to the gallery's own section 0.3 m in front of the piece, wandering, asymmetric. The result goes through
integrate_meshy_cliffs.py (KAREZ_CLIFF_SRC), so the mouth gets the cliff's own textures, in all three colours.

Frame of the piece (karez_build.py build_k_outlet): y into the rock, the piece's front at y 0, socket "1" at y 4.5 / z 0.10.

  blender -b --factory-startup --python-exit-code 1 -P Docs/blender/cliffs/prep_karez_cliff.py -- <prepped ridges> <out>
          [--only 02,07] [--scales 22,26] [--pick N] [--search-only] [--preview DIR]
"""
import argparse, importlib.util, json, math, os, sys, time
import bmesh, bpy
import numpy as np
from mathutils import Vector, noise
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))


def mod(name):
    sp = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    m = importlib.util.module_from_spec(sp)
    src = open(sp.origin, encoding="utf-8").read()
    if name != "prep_tripo_ridges":             # both prep scripts call main() at their end
        src = src[:src.rindex("\nmain()")]
    m.__file__ = sp.origin
    exec(compile(src, sp.origin, "exec"), m.__dict__)
    return m


prep = mod("prep_tripo_ridges")
dw = mod("prep_dwelling_cliff")
log = prep.log

FACE = 3.0                       # the cave: from the face (y -FACE) to the gallery
K_HW, K_BULGE, K_H = 0.62, 0.05, 1.64
PIECE = 4.5
FLOORS = (0.5, 0.9, 1.4)
BACK_R = 0.42                    # the cut round the gallery pieces: ring + this, inside their 0.6 m walls


def smooth(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def floor_z(y):                  # karez_build.outlet_z
    return 0.10 * y / PIECE if y >= 0 else 0.045 * y


def cave(y):
    """(centre x, half width left, half width right, height, roughness) of the cave at y <= 0.2"""
    t = smooth((-0.35 - y) / 2.6)
    cx = 0.30 * math.sin((y + 0.35) * 0.95) * smooth((-0.35 - y) / 0.9)
    return cx, 0.66 + 0.55 * t, 0.66 + 0.95 * t ** 1.3, 1.66 + 0.75 * t, 0.10 + 0.5 * t if y < -0.45 else 0.0


class Place:
    def __init__(self, d, P, zf):            # d: into the rock; P: the face point; piece front FACE behind it
        self.d, self.side = np.array(d, float), np.array([d[1], -d[0]], float)      # x = right of +y
        self.o = np.array([P[0] + d[0] * FACE, P[1] + d[1] * FACE, zf])

    def __call__(self, p):
        p = np.asarray(p, float)
        xy = self.o[:2] + p[..., 1:2] * self.d + p[..., 0:1] * self.side
        return np.concatenate([xy, p[..., 2:3] + self.o[2]], axis=-1)


def rock_points():
    pts = []
    for y in np.arange(-FACE + 0.8, PIECE + 2.6, 0.5):
        for x, z in ((-1.45, 0.3), (1.45, 0.3), (-1.4, 1.3), (1.4, 1.3), (0, 2.45), (-0.8, 2.3), (0.8, 2.3), (0, -0.35)):
            pts.append((x * (1.25 if y < -1 else 1), y, z * (1.15 if y < -1 and z > 1 else 1)))
    return np.array(pts)


def search(solid, ridge, size):
    rock = rock_points()
    border = np.array([(x, -FACE + 0.7, z) for x, z in ((-1.9, 0.4), (-1.9, 1.4), (2.2, 0.4), (2.2, 1.4), (-0.9, 2.9), (0, 3.0), (0.9, 2.9), (0, 3.7), (-2.4, 0.9), (2.7, 0.9))])
    walk = np.array([(x, -FACE - s, z) for s in np.arange(0.9, 5.0, 0.5) for x in (-0.7, 0, 0.7) for z in (0.35, 0.9, 1.6)])
    lo, hi = solid.co.min(0), solid.co.max(0)
    mid = (lo + hi) / 2
    R = float(np.linalg.norm(hi[:2] - lo[:2]))
    found = []
    for ang in range(0, 360, 8):
        out = np.array([math.cos(math.radians(ang)), math.sin(math.radians(ang))])
        side = np.array([-out[1], out[0]])
        for lat in np.arange(-R / 2, R / 2, 0.8):
            for zf in FLOORS:
                o = mid[:2] + side * lat + out * R
                h = solid.bvh.ray_cast(Vector((*o, zf + 1.0)), Vector((*-out, 0)))
                if h[0] is None or h[1].z > 0.75 or Vector((h[1].x, h[1].y)).dot(Vector(out)) < 0.35:
                    continue
                pl = Place(-out, (h[0].x, h[0].y), zf)
                rk = solid.inside(pl(rock)).mean()
                if rk < 0.985 or solid.inside(pl(walk)).mean() > 0.04:
                    continue
                bd = solid.inside(pl(border)).mean()
                if bd < 0.75:
                    continue
                # straight on behind the piece until it is out of the rock
                L = None
                for k in range(0, 81):
                    q = np.array([(x, PIECE + 0.25 * k, z) for x in (-1.2, 0, 1.2) for z in (0.2, 1.1, 2.2)])
                    if not solid.inside(pl(q)).any():
                        L = 0.25 * k
                        break
                if L is None:
                    continue
                # a recess in the face, rock leaning over the mouth, stream ground in front that is lower than the floor
                over = solid.inside(pl(np.array([(x, -FACE - s, 3.2) for x in (-0.6, 0.6) for s in (0.2, 0.7, 1.3)]))).mean()
                cheeks = solid.inside(pl(np.array([(sx * w, -FACE - s, 1.0) for sx in (-1, 1) for w in (2.2, 3.2) for s in (0.4, 1.2, 2.2)]))).mean()
                top = 0.0
                for hgt in np.arange(3.0, 14.0, 0.5):
                    if not solid.inside(pl(np.array([[0, -FACE + 1.5, hgt]])))[0]:
                        break
                    top = hgt
                score = 2 * over + 2 * cheeks + 0.5 * bd - 0.10 * L + 0.10 * min(top, 8)
                found.append((float(score), ridge, size, ang, float(lat), zf, dict(over=float(over), cheeks=float(cheeks), border=float(bd), back_exit=L, rock_above=float(top))))
    found.sort(key=lambda f: -f[0])
    log(f"  ridge {ridge} at {size}: {len(found)} places" + (f", best {found[0]}" if found else ""))
    return found


def chunk(p):
    q = Vector(p) * 1.6
    q.z *= 1.6
    return max(noise.cell(noise.voronoi(q)[1][0] * 7.31), 0) * 0.35 + 0.25 * max(noise.fractal(Vector(p) * 2.1, 0.8, 2.0, 3), 0)


def cave_cutter(pl):
    rings = []
    ys = list(np.arange(-FACE - 2.4, -0.45, 0.14)) + [-0.42, -0.25, 0.0, 0.25]
    th = np.linspace(0, math.pi, 27)
    for y in ys:
        cx, wl, wr, H, rough = cave(y)
        zf = floor_z(y) - 0.16                      # below the piece's streambed, which is the floor one sees
        r = []
        for a in th:                                # right foot over the arch to the left foot; the apex leans to one side
            c, s = math.cos(a), math.sin(a)
            w = wr if c > 0 else wl
            x = cx + w * math.copysign(abs(c) ** 0.72, c)
            z = zf + 0.16 + H * max(s, 0) ** 0.8 if s > 0.02 else zf
            if y > -0.45:                           # the rim in front of the gallery: its own section
                x = (K_HW + K_BULGE + 0.0) * math.copysign(abs(c) ** 0.72, c)
                z = floor_z(y) + (K_H + 0.02) * max(s, 0) ** 0.8 if s > 0.02 else zf
            elif s > 0.05:
                k = rough * chunk((x + 3.1, y, z))
                x += k * c
                z += k * s * 0.7
            r.append(pl(np.array([x, y, z])))
        rings.append(r)
    return dw._sweep(rings, "cut_cave")


def back_cutter(pl, exit_len):
    rings = []
    for y in (0.17, PIECE, PIECE + exit_len + 2.0):
        z0 = floor_z(min(y, PIECE))
        hw, H = K_HW + K_BULGE + BACK_R, K_H + BACK_R
        r = [pl(np.array([hw * math.copysign(abs(math.cos(a)) ** 0.6, math.cos(a)), y, z0 + H * max(math.sin(a), 0) ** 0.7])) for a in np.linspace(0, math.pi, 21)]
        r = [pl(np.array([hw, y, z0 - BACK_R]))] + r + [pl(np.array([-hw, y, z0 - BACK_R]))]
        rings.append(r)
    return dw._sweep(rings, "cut_back")


def relief(ob, bvh, pl):
    """Broken rock on the carved cave after the remesh (away from the void only); the rim at the gallery stays exact"""
    me = ob.data
    me.update()
    co = prep.get_co(me)
    vn = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("normal", vn)
    vn = vn.reshape(-1, 3)
    loc = np.stack([(co[:, :2] - pl.o[:2]) @ pl.side, (co[:, :2] - pl.o[:2]) @ pl.d, co[:, 2] - pl.o[2]], axis=1)
    cand = np.nonzero((loc[:, 1] < -0.75) & (loc[:, 1] > -FACE - 1.5) & (np.abs(loc[:, 0]) < 3) & (loc[:, 2] > 0.1) & (loc[:, 2] < 4))[0]
    n = 0
    for i in cand:
        h = bvh.find_nearest(Vector(co[i]), 0.12)
        if h[0] is None:
            continue
        p = Vector(co[i])
        strata = 0.5 + 0.5 * math.sin(co[i][2] * 9 + 2.0 * noise.noise(p * 0.7))
        k = smooth((-0.75 - loc[i, 1]) / 0.6)
        co[i] -= vn[i] * k * (0.05 * strata + 0.10 * max(noise.fractal(p * 2.4, 0.8, 2.0, 4), 0) + 0.06 * max(noise.cell(noise.voronoi(p * 2.6)[1][0] * 5.1), 0))
        n += 1
    me.vertices.foreach_set("co", co.astype(np.float32).ravel())
    me.update()
    return n


def preview(ob, pl, out, tag):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light, sh.color_type, sh.single_color, sh.show_cavity, sh.show_shadows = "STUDIO", "SINGLE", (0.6, 0.5, 0.4), True, True
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y = 900, 600
    bpy.ops.mesh.primitive_plane_add(size=300, location=(0, 0, pl.o[2] - 0.16))
    ground = bpy.context.object
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    for k, (eye, look, lens) in {"far": ((-7, -FACE - 22, 4), (0, -FACE, 3), 32), "front": ((1.0, -FACE - 7, 1.6), (0, -FACE, 1.4), 26),
                                 "side": ((-4.5, -FACE - 4.5, 1.6), (0.2, -FACE + 0.4, 1.1), 26), "in": ((0.1, -FACE - 0.6, 1.1), (0, 0, 0.7), 20)}.items():
        e, l = Vector(pl(np.array(eye, float))), Vector(pl(np.array(look, float)))
        cam.location, cam.data.lens = e, lens
        cam.rotation_euler = (l - e).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(out, f"{tag}_{k}.png")
        bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(ground, do_unlink=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src"); ap.add_argument("out")
    ap.add_argument("--only", default=""); ap.add_argument("--scales", default="20,24,28")
    ap.add_argument("--pick", type=int, default=0); ap.add_argument("--preview", default="")
    ap.add_argument("--search-only", action="store_true"); ap.add_argument("--at", default="")
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
    os.makedirs(a.out, exist_ok=True)
    if a.at:                                       # ridge,size,heading,lat,floor,back_exit  (a line of the candidates)
        r = a.at.split(",")
        best = (0, r[0], float(r[1]), float(r[2]), float(r[3]), float(r[4]), dict(back_exit=float(r[5])))
    else:
        found, t0 = [], time.time()
        for ridge in a.only.split(",") if a.only else ["%02d" % i for i in range(1, 11)]:
            for size in map(float, a.scales.split(",")):
                found += search(dw.Solid(dw.load_ridge(a.src, ridge, size)), ridge, size)
        found.sort(key=lambda f: -f[0])
        json.dump(found[:60], open(os.path.join(a.out, "candidates_%s.json" % (a.only.replace(",", "_") or "all")), "w"), indent=0)
        log(f"search {time.time() - t0:.0f} s, {len(found)} places")
        if a.search_only or not found:
            return
        best = found[a.pick]
    _, ridge, size, ang, lat, zf, facts = best
    ob = dw.load_ridge(a.src, ridge, size, fine=True)
    bvh = BVHTree.FromObject(ob, bpy.context.evaluated_depsgraph_get())
    co = prep.get_co(ob.data)
    lo, hi = co.min(0), co.max(0)
    mid, R = (lo + hi) / 2, float(np.linalg.norm((hi - lo)[:2]))
    out = np.array([math.cos(math.radians(ang)), math.sin(math.radians(ang))])
    o = mid[:2] + np.array([-out[1], out[0]]) * lat + out * R
    h = bvh.ray_cast(Vector((*o, zf + 1.0)), Vector((*-out, 0)))
    pl = Place(-out, (h[0].x, h[0].y), zf)
    log(f"picked ridge {ridge} at {size}, heading {ang}, lat {lat}, floor {zf}, {facts}")
    cc, cb = cave_cutter(pl), back_cutter(pl, facts["back_exit"])
    tb = bmesh.new(); tb.from_mesh(cc.data); tc = BVHTree.FromBMesh(tb)
    for t in (cc, cb):
        dw.carve(ob, t)
        bpy.data.objects.remove(t, do_unlink=True)
    prep.remesh(ob)
    box = (pl(np.array([0, -FACE, 1.0])) - 5, pl(np.array([0, -FACE, 1.0])) + 5)
    log(f"  smoothed {dw.smooth_near(ob, tc, box, dist=0.25, iters=5)}, relief on {relief(ob, tc, pl)}, softened {dw.smooth_near(ob, tc, box, dist=0.3, iters=2)}")
    prep.decimate(ob, 700000)
    prep.seal(ob)
    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        preview(ob, pl, a.preview, f"r{ridge}_{size:.0f}_{ang:.0f}")
    folder = os.path.join(a.out, "Karez")
    os.makedirs(folder, exist_ok=True)
    for x in bpy.data.objects:
        x.select_set(x is ob)
    ob.data.materials.clear()
    bpy.ops.export_scene.fbx(filepath=os.path.join(folder, "Karez.fbx"), use_selection=True, object_types={"MESH"}, apply_unit_scale=True,
                             axis_forward="-Z", axis_up="Y", use_mesh_modifiers=False, mesh_smooth_type="FACE", add_leaf_bones=False, bake_anim=False)
    co = prep.get_co(ob.data)
    lo, hi = co.min(0), co.max(0)
    shift = np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]])
    q = lambda *p: [float(v) for v in pl(np.array(p, float)) - shift]
    # piece frame -> cliff frame: yaw about z, then t (as Dwelling.json's room_yaw_deg / room_t)
    info = dict(ridge=ridge, size=size, target_m=float(max(hi[0] - lo[0], hi[1] - lo[1])), height=float(hi[2] - lo[2]),
                room_yaw_deg=math.degrees(math.atan2(-pl.d[0], pl.d[1])), room_t=q(0, 0, 0), room_box=[-2.6, -8.5, 2.6, 0.5],
                protect=[dict(a=q(0, -1.6, 0.9), b=q(0, 0.4, 0.9), r=1.7), dict(a=q(0, 0.4, 0.9), b=q(0, PIECE + facts["back_exit"] + 2, 0.9), r=1.6)],
                back_exit_m=facts["back_exit"], facts=facts, at=[ridge, size, ang, lat, zf, facts["back_exit"]])
    json.dump(info, open(os.path.join(a.out, "Karez.json"), "w"), indent=1)
    log(f"  {info}")


main()
