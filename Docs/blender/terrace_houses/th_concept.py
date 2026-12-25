"""Terrace houses, block model of the concept: four houses on one grid, two stairs, a sample village. Nothing here is a game asset.
  blender --factory-startup -b --python-exit-code 1 --python th_concept.py -- <out dir> <village|houses|plans|section|check>
House space: x 0..W, y 0 (front, down the slope) .. T, z 0 = living floor = roof of the house below, -R = stable floor, +R = own roof.
The next row stands T further back and R higher: its stable is behind this house, its front door opens on this roof."""
import bpy, math, os, sys
from mathutils import Vector
R, T, WALL, SLAB = 3.4, 6.4, 0.5, 0.45; WIDTH = {'A': 10, 'B': 12, 'C': 8, 'D': 10, 'lane': 2, 'front': 6.1}; NAME = {'A': 'Stable house', 'B': 'Veranda house', 'C': 'Skylight house', 'D': 'Timber house'}
OUT, WHAT = sys.argv[sys.argv.index('--') + 1:][:2]; os.makedirs(OUT, exist_ok=True); BOX = []
GAP = (4.55, T)                                                # the way across the roofs: no side parapet here


def box(x0, x1, y0, y1, z0, z1, m='clay', tag=''): BOX.append((x0, x1, y0, y1, z0, z1, m, tag))


def wall(ax, at, a0, a1, z0, z1, holes=(), th=WALL, m='clay'):
    """wall along ax ('x' or 'y') whose low face lies at `at`; holes (centre, width, sill above z0, height, kind)"""
    b = lambda u0, u1, w0, w1, mm=m, d=0.0, tag='': u1 - u0 > 1e-3 and w1 - w0 > 1e-3 and (box(u0, u1, at - d, at + th + d, w0, w1, mm, tag) if ax == 'x' else box(at - d, at + th + d, u0, u1, w0, w1, mm, tag))
    u = a0
    for c, w, s, h, k in sorted(holes):
        b(u, c - w / 2, z0, z1); b(c - w / 2, c + w / 2, z0, z0 + s); b(c - w / 2, c + w / 2, z0 + s + h, z1); b(c - w / 2 - .15, c + w / 2 + .15, z0 + s + h, z0 + s + h + .10, 'wood', .02); u = c + w / 2
        if k == 'door': (box(c - w / 2, c + w / 2, at + .18, at + .24, z0 + s, z0 + s + h, 'wood', 'leaf') if ax == 'x' else box(at + .18, at + .24, c - w / 2, c + w / 2, z0 + s, z0 + s + h, 'wood', 'leaf'))
        if k == 'win': b(c - .02, c + .02, z0 + s, z0 + s + h, 'wood', -.22); b(c - w / 2, c + w / 2, z0 + s + h * .5 - .02, z0 + s + h * .5 + .02, 'wood', -.22)
    b(u, a1, z0, z1)


D, W_ = (lambda c: (c, 1.1, 0, 2.1, 'door')), (lambda c, w=.8, h=.9: (c, w, .95, h, 'win')); P = lambda c: (c, 1.1, 0, 2.1, 'pass'); V = lambda c: (c, .45, 1.6, .4, 'vent')


def slab(W, z, holes=(), y0=0, y1=T, x0=0):
    """floor or roof, holes (x0, x1, y0, y1)"""
    if not holes: return box(x0, W, y0, y1, z - SLAB, z, 'earth')
    a, b, c, d = holes[0]; box(x0, a, y0, y1, z - SLAB, z, 'earth'); box(b, W, y0, y1, z - SLAB, z, 'earth'); box(a, b, y0, c, z - SLAB, z, 'earth'); box(a, b, d, y1, z - SLAB, z, 'earth')


def flight(x, y, dx, dy, n=17, run=.25, w=1.0, z=-R, m='clay'):
    for i in range(n):
        u0, u1 = i * run, (i + 1) * run; z1 = z + R * (i + 1) / n; lo = max(z, z1 - .55)
        if dx: a = sorted((x + dx * u0, x + dx * u1)); box(a[0], a[1], y, y + w, lo, z1, m, 'step')
        else: a = sorted((y + dy * u0, y + dy * u1)); box(x, x + w, a[0], a[1], lo, z1, m, 'step')


def posts(ps, z0, z1, carved=False):
    for x, y in ps: box(x - .09, x + .09, y - .09, y + .09, z0, z1 - .14, 'wood'); box(x - .35, x + .35, y - .1, y + .1, z1 - .14, z1, 'wood'); carved and box(x - .13, x + .13, y - .13, y + .13, z0, z0 + .25, 'wood')


def shell(W, low, front, stairhole, roofhole=(), notch=None, right=(), left=()):
    for z0, z1, h in ((-R, -SLAB, low), (0, R - SLAB, front)):
        up = z0 == 0
        if h is not None: wall('x', 0, 0, W, z0, z1, h)
        wall('x', T - WALL, 0, W, z0, z1); wall('y', 0, WALL, T - WALL, z0, z1, left if up else ()); wall('y', W - WALL, WALL, T - WALL, z0, z1, right if up else ())
    slab(W, 0, [stairhole]); box(0, W, 0, T, -R - .3, -R, 'earth')
    if notch: nx, ny = notch; box(nx, W, 0, ny, R - SLAB, R, 'earth'); slab(W, R, roofhole, ny)
    else: slab(W, R, roofhole)
    nx, ny = notch or (0, 0); h = .5
    box(nx, W, 0, .3, R, R + h, 'clay', 'parapet')
    if notch: box(.3, nx, ny, ny + .3, R, R + h); box(nx, nx + .3, .3, ny + .3, R, R + h)
    for x in (0, W - .3):
        y0 = ny if notch and x == 0 else .3; box(x, x + .3, y0, GAP[0], R, R + h)
    n = int(W / .62)
    for i in range(n):
        x = .35 + i * (W - .7) / (n - 1); f = ny if notch and x < nx else 0; box(x - .065, x + .065, f - .32, f + .1, R - SLAB - .16, R - SLAB - .03, 'wood', 'beam')


def house(k):
    W = WIDTH[k]
    if k == 'A':                                               # plain farmhouse over a wide stable
        shell(W, [(7.6, 1.6, 0, 2.1, 'door'), V(2.0), V(4.4)], [W_(2.3), D(5.0), W_(7.9)], (1.6, 4.85, 4.85, 5.9)); flight(.6, 4.9, 1, 0)
        posts([(3.3, 2.9), (6.4, 2.9)], -R, -SLAB); box(.5, .62, 1.2, 4.2, -R, -R + 1, 'wood'); box(.62, 1.35, 1.2, 4.2, -R, -R + .55, 'wood', 'manger'); wall('y', 6.6, .5, 4.7, 0, R - SLAB, [P(3.6)], .35); box(.5, 1.5, .5, 3.9, 0, .4, 'clay', 'bench')
        box(8.6, 9.5, .7, 1.7, 0, .55, 'clay', 'hearth')
    if k == 'B':                                               # open veranda across two thirds of the front, living room and kitchen behind it
        shell(W, [(9.2, 1.4, 0, 2.1, 'door'), D(2.6), V(5.6)], None, (.5, 1.55, 1.9, 5.15)); flight(.5, .9, 0, 1); wall('x', 0, 0, 4.6, 0, R - SLAB, [W_(2.7, 1.0)]); wall('y', 4.1, .5, T - .5, 0, R - SLAB, [P(3.6)]); wall('x', 2.3, 4.6, W - .5, 0, R - SLAB, [D(6.1), W_(7.6), D(9.6)]); box(W - .5, W, 0, .5, 0, R - SLAB)
        posts([(4.9, .2), (6.85, .2), (9.0, .2), (11.2, .2)], 0, R - SLAB - .1, True); box(4.6, W - .5, .1, .3, R - SLAB - .1, R - SLAB, 'wood')
        for a, b in ((4.9, 5.45), (6.85, 9.0), (9.0, 11.4)): box(a, b, .15, .25, .75, .83, 'wood'); [box(a + (b - a) * (i + .5) / 6 - .03, a + (b - a) * (i + .5) / 6 + .03, .17, .23, 0, .75, 'wood') for i in range(6)]
        wall('y', 8.3, 2.8, T - .5, 0, R - SLAB, (), .35); wall('y', 4.1, .5, T - .5, -R, -SLAB, [P(1.4)]); posts([(7.6, 3.0), (9.7, 3.4)], -R, -SLAB); wall('x', 3.1, 1.6, 4.1, -R, -SLAB, [P(3.0)], .3); box(10.4, 11.4, 4.8, 5.8, 0, .55, 'clay', 'hearth')
    if k == 'C':                                               # narrow, one tall room under a stepped timber skylight, five posts, benches all round
        s = (2.95, 2.55); shell(W, [D(5.9), V(2.4)], [W_(2.0, .6, .7), D(6.6)], (6.4, 7.5, 1.9, 5.15), [(s[0] - .8, s[0] + .8, s[1] - .8, s[1] + .8)]); flight(6.5, .9, 0, 1); wall('y', 5.4, .5, T - .5, 0, R - SLAB, [P(1.3)], .4)
        posts([(1.75, 1.35), (4.15, 1.35), (1.75, 3.75), (4.15, 3.75), (4.15, 2.55)], 0, R - SLAB)
        for i, q in enumerate((.95, .74, .53)): [box(*b, R + .16 * i, R + .16 * (i + 1), 'wood') for b in ((s[0] - q, s[0] + q, s[1] - q, s[1] - q + .16), (s[0] - q, s[0] + q, s[1] + q - .16, s[1] + q), (s[0] - q, s[0] - q + .16, s[1] - q + .16, s[1] + q - .16), (s[0] + q - .16, s[0] + q, s[1] - q + .16, s[1] + q - .16))]
        box(.5, 1.6, .5, 5.9, 0, .45, 'clay', 'bench'); box(1.6, 5.4, 4.2, 5.9, 0, .45, 'clay', 'bench'); box(2.6, 3.3, 2.2, 2.9, 0, .3, 'clay', 'hearth'); wall('y', 3.7, .5, T - .5, -R, -SLAB, [P(3.0)], .35)
    if k == 'D':                                               # stone and timber courses, a terrace of its own cut out of the front corner, a shade roof on top
        shell(W, [(7.4, 1.4, 0, 2.1, 'door'), V(2.2), V(4.6)], None, (5.2, 8.45, 4.85, 5.9), notch=(4.2, 2.4), left=()); flight(9.45, 4.9, -1, 0)
        wall('x', 0, 4.2, W, 0, R - SLAB, [W_(5.9), W_(8.0)]); wall('y', 4.2, .5, 2.4, 0, R - SLAB, [D(1.45)]); wall('x', 2.4, 0, 4.7, 0, R - SLAB, [W_(1.3), D(3.1)]); wall('y', 4.35, 2.9, T - .5, 0, R - SLAB, [P(4.1)], .35)
        BOX[:] = [b for b in BOX if not (b[6] == 'clay' and b[0] == 0 and b[1] == .5 and b[4] >= 0 and b[5] <= R - SLAB + .01 and b[2] >= .5 and b[2] < 2.4)]; wall('y', 0, 2.9, T - .5, 0, R - SLAB); box(0, .3, 0, 2.4, 0, .55); box(.3, 4.2, 0, .3, 0, .55)
        for z in (-2.5, -1.6, -.75, .75, 1.6, 2.35):            # the timber courses that hold the stone walls in an earthquake
            f0 = 4.2 if z > 0 else 0; op = [(5.9, .8, .95, 1.85), (8.0, .8, .95, 1.85)] if z > 0 else [(7.4, 1.4, -R, -1.3), (2.2, .45, -1.8, -1.4), (4.6, .45, -1.8, -1.4)]; lace(f0, W, -.03, .06, z, op); box(W - .06, W + .03, 0, T, z, z + .13, 'wood', 'lace'); box(-.03, .06, 2.4 if z > 0 else 0, T, z, z + .13, 'wood', 'lace')
            if z > 0: lace(0, 4.2, 2.37, 2.46, z, [(1.3, .8, .95, 1.85), (3.1, 1.1, 0, 2.1)])
        posts([(6.1, .7), (9.3, .7), (6.1, 3.7), (9.3, 3.7)], R, R + 2.25); box(5.7, 9.7, .4, 4.0, R + 2.25, R + 2.37, 'mat'); posts([(3.0, 2.6), (6.6, 2.7)], -R, -SLAB); box(8.5, 9.5, 1.5, 2.5, 0, .55, 'clay', 'hearth'); BOX[:] = [(*b[:6], 'stone', b[7]) if b[6] == 'clay' and (b[5] <= -.4) and b[7] not in ('step',) else b for b in BOX]
    if k == 'lane':                                            # public stair beside a house: from the terrace in front of it up to its roof, 17 steps and a landing
        for i in range(17): box(0, 2, i * .27, (i + 1) * .27, -.4 + R * i / 17 - .6, R * (i + 1) / 17, 'stone', 'step')
        box(0, 2, 17 * .27, T, -R, R, 'stone'); box(0, 2, 0, 17 * .27, -R, -.9, 'stone')
    if k == 'front':                                           # stair along the front of the lowest row: from the ground up to the living floor
        flight(0, -1.35, 1, 0, 17, .27, 1.25, -R, 'stone'); box(17 * .27, 17 * .27 + 1.5, -1.35, -.1, -R, 0, 'stone')


def lace(x0, x1, y0, y1, z, openings):
    for c, w, a, b in sorted(openings):
        if a - .13 < z < b + .1: box(x0, c - w / 2, y0, y1, z, z + .13, 'wood', 'lace'); x0 = c + w / 2
    box(x0, x1, y0, y1, z, z + .13, 'wood', 'lace')


def sliced(boxes, ax, at, keep):
    """boxes cut by a plane; what the plane goes through gets the dark material, as in a drawing. keep: +1 the side above, -1 below"""
    out = []
    for b in boxes:
        lo, hi = b[2 * ax], b[2 * ax + 1]
        if (hi <= at) if keep > 0 else (lo >= at): continue
        b = list(b)
        if lo < at < hi:
            c = b[:]; c[2 * ax + (0 if keep > 0 else 1)] = at; out.append(tuple(c)); c = c[:]; c[2 * ax], c[2 * ax + 1] = at - .02, at + .02; c[6] = 'cutwood' if b[6] == 'wood' else 'cut'; out.append(tuple(c))
        else: out.append(tuple(b))
    return out


def place(k, x, row, base):
    BOX.clear(); house(k); y, z = row * T, row * R; r = [(a + x, b + x, c + y, d + y, e + z, f + z, m, t) for a, b, c, d, e, f, m, t in BOX]
    if base and k in 'ABCD':                                   # rubble foot, only seen on the lowest row
        r = [(*b[:6], 'stone', b[7]) if b[6] == 'clay' and b[5] - z <= -R + 1.001 and b[7] == '' else b for b in r]
    return r


VILLAGE = [('A', 0, 0), ('lane', 10, 0), ('B', 12, 0), ('D', 24, 0), ('D', 0, 1), ('lane', 10, 1), ('C', 12, 1), ('A', 20, 1), ('C', 2, 2), ('B', 12, 2)]
COL = {'clay': (.50, .34, .20), 'earth': (.42, .29, .18), 'wood': (.17, .095, .05), 'stone': (.30, .275, .24), 'mat': (.42, .33, .17), 'hill': (.33, .27, .17), 'cut': (.035, .03, .027), 'cutwood': (.09, .035, .015)}


def scene(boxes, hill=False, solid=(.05, .045, .04)):
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; by = {}
    for b in boxes: by.setdefault(b[6], []).append(b)
    for m, bs in by.items():
        V, F = [], []
        for x0, x1, y0, y1, z0, z1, _, _ in bs: n = len(V); V += [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]; F += [tuple(n + i for i in f) for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))]
        me = bpy.data.meshes.new(m); me.from_pydata(V, [], F); o = bpy.data.objects.new(m, me); sc.collection.objects.link(o); mat = bpy.data.materials.new(m); me.materials.append(mat)
        if m in ('clay', 'stone') and WHAT in ('village', 'houses'): md = o.modifiers.new('b', 'BEVEL'); md.width = .035; md.segments = 2; md.limit_method = 'ANGLE'
        mat.use_nodes = True; nt = mat.node_tree; bs_ = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'); bs_.inputs['Roughness'].default_value = .95; bs_.inputs['Base Color'].default_value = (*COL[m], 1)
    if hill:
        from mathutils import noise; xs = [i * .5 for i in range(-24, 95)]; ys = [i * .5 for i in range(-20, 66)]; foot = [(b[0], b[0] + WIDTH[b_[0]], b_[2]) for b, b_ in []]; V = []
        for y in ys:
            for x in xs:
                z = -R + max(y, -.6 * 0 + min(y, 0) * .55) * (R / T) + .28 * noise.noise(Vector((x * .2, y * .2, 3))) + .06 * noise.noise(Vector((x * .9, y * .9, 7)))
                for k, hx, row in VILLAGE:
                    if hx - .1 < x < hx + WIDTH[k] + .1 and row * T - 1.6 * (row == 0) < y < row * T + T: z = min(z, row * R - R - .12)
                V.append((x, y, z))
        n = len(xs); F = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(len(ys) - 1) for i in range(n - 1)]; me = bpy.data.meshes.new('hill'); me.from_pydata(V, [], F); me.shade_smooth(); o = bpy.data.objects.new('hill', me); sc.collection.objects.link(o); mt = bpy.data.materials.new('hill'); mt.use_nodes = True; next(q for q in mt.node_tree.nodes if q.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (*COL['hill'], 1); me.materials.append(mt)
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND'); bg.inputs[0].default_value = (.72, .80, .92, 1); bg.inputs[1].default_value = .75 if WHAT in ('village', 'houses') else 2.6
    s = bpy.data.objects.new('s', bpy.data.lights.new('s', 'SUN')); s.data.energy = 3.4 if WHAT in ('village', 'houses') else 0.0; s.data.angle = .02; s.data.color = (1, .93, .82); s.rotation_euler = Vector((.55, .75, -.8)).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(s)
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 20; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 3; sc.render.threads_mode = 'FIXED'; sc.render.threads = 7; sc.view_settings.view_transform = 'AgX'; sc.view_settings.exposure = .1; sc.render.image_settings.file_format = 'PNG'; return sc


def shot(sc, name, eye, at, fov=None, ortho=None, res=(1100, 800), clip=.1, up='Y'):
    c = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(c); sc.camera = c; e, a = Vector(eye), Vector(at); c.location = e; c.rotation_euler = (a - e).to_track_quat('-Z', up).to_euler(); c.data.clip_start = clip; c.data.clip_end = 300
    if ortho: c.data.type = 'ORTHO'; c.data.ortho_scale = ortho
    else: c.data.angle = math.radians(fov)
    sc.render.resolution_x, sc.render.resolution_y = res; sc.render.filepath = os.path.join(OUT, name + '.png'); bpy.ops.render.render(write_still=True)


FRONT = {0: 1.0}
if WHAT == 'village':
    B = [b for k, x, r in VILLAGE for b in place(k, x, r, r == 0)]; BOX.clear(); house('front'); B += [(a - .2, b - .2, c, d, e, f, m, t) for a, b, c, d, e, f, m, t in BOX]
    sc = scene(B, True); shot(sc, 'village_1', (-13, -22, 11.5), (15, 6.5, 2.2), 46, res=(1600, 1000)); shot(sc, 'village_2', (41, -16, 13), (17, 7, 2.5), 48, res=(1600, 1000)); shot(sc, 'village_3', (11.0, 3.4, 5.15), (15.5, 7.4, 4.9), 74, res=(1600, 900))
if WHAT == 'houses':
    for k in 'ABCD':
        sc = scene(place(k, 0, 0, True)); W = WIDTH[k]; shot(sc, 'house_%s' % k, (-W * .55 - 3, -13.5, 7.2), (W / 2 - .1, 2.6, .2), 42, res=(1000, 800))
if WHAT == 'plans':
    for k in 'ABCD':
        for n, z in (('living', 1.3), ('stable', -R + 1.75)): W = WIDTH[k]; sc = scene(sliced([b for b in place(k, 0, 0, True) if n == 'stable' or b[5] > -.6], 2, z, -1)); shot(sc, 'plan_%s_%s' % (k, n), (W / 2, T / 2, 30), (W / 2, T / 2, 0), ortho=13, res=(1000, 560))
if WHAT == 'section':
    B = [b for k, x, r in [('A', 0, 0), ('B', 0, 1), ('D', 0, 2)] for b in place(k, x, r, r == 0)]; sc = scene(sliced(B, 0, 2.95, 1)); shot(sc, 'section', (-30, T * 1.5, 3.4), (0, T * 1.5, 3.4), ortho=23, res=(1600, 1150))
if WHAT == 'check':
    # every house has to stay inside its cell, keep the roof path free and leave head room on its stairs: then any mix of them fits
    for k in 'ABCD':
        BOX.clear(); house(k); W = WIDTH[k]; out = [b for b in BOX if (b[0] < -.04 or b[1] > W + .04 or b[3] > T + 1e-6 or (b[2] < -.04 and b[7] != 'beam'))]; path = [b for b in BOX if b[5] > R + .02 and b[4] < R + 2 and b[3] > GAP[0] + .01 and b[2] < GAP[1] - .01 and b[1] > .01 and b[0] < W - .01]
        door = [b for b in BOX if b[7] == 'leaf']; st = [b for b in BOX if b[7] == 'step']; hr = 9
        for s in st:
            cx, cy = (s[0] + s[1]) / 2, (s[2] + s[3]) / 2; over = [b[4] for b in BOX if b[0] < cx < b[1] and b[2] < cy < b[3] and b[4] >= s[5] - .01 and b[7] != 'step']; hr = min(hr, min(over + [99]) - s[5])
        top = max(b[5] for b in BOX if b[7] == 'step'); print('CHECK', k, NAME[k], 'width', W, '| outside its cell', len(out), out[:2], '| on the roof path', len(path), '| least head room on the stairs %.2f m' % hr, '| stair ends at %.2f' % top, '| doors', len(door))
    print('CHECK slope %.1f deg, lane %d steps of %.2f x 0.27, landing %.2f m' % (math.degrees(math.atan2(R, T)), 17, R / 17, T - 17 * .27))
print('DONE', WHAT)
