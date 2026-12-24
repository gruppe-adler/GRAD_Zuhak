# exec'd by ch_build.py: wood and matting, lighting volumes, colliders, export, bake
MATS = [NAME + '_Outside', NAME + '_Inside', NAME + '_Cellar', 'TT_Ground', 'ClayCompound_Wood', 'ClayCompound_Mat']
CORNER = 0.996
ST_ = H['stairs'][1]; SE_ = [ST_['start'][k] + ST_['dir'][k] * ST_['n'] * ST_['run'] for k in (0, 1)]
STB = [min(ST_['start'][0], SE_[0]) - 0.5 * abs(ST_['dir'][1]), max(ST_['start'][0], SE_[0]) + 0.5 * abs(ST_['dir'][1]), min(ST_['start'][1], SE_[1]) - 0.5 * abs(ST_['dir'][0]), max(ST_['start'][1], SE_[1]) + 0.5 * abs(ST_['dir'][0])]
SOLID_ = [b[:4] for b in H['bodies']] + [STB, H['landing'][:4]]
inside_body = lambda x, y, m=0.0: any(b[0] - m < x < b[1] + m and b[2] - m < y < b[3] + m for b in SOLID_)


# ---------------------------------------------------------------------------------------------- wood: poplar poles as they grew
class Parts:
    def __init__(s): s.v, s.f, s.uv, s.m, s.n, s.t = [], [], [], [], [], []

    def tri(s, ids, uv, m, tag): s.f.append(ids); s.uv.append(uv); s.m.append(m); s.t.append(tag)


WOOD = Parts()


def pole(p0, p1, r0, r1, sides=8, segs=5, bend=0.02, tag='beam', flat=1.0, rs=rng):
    p0, p1 = np.array(p0, float), np.array(p1, float); d = p1 - p0; L = np.linalg.norm(d); d /= L
    a = np.cross(d, [0, 0, 1.0]) if abs(d[2]) < 0.9 else np.array([1.0, 0, 0]); a /= np.linalg.norm(a); b = np.cross(d, a)
    ph, ph2, tw = rs.uniform(0, 6.28, 3); base = len(WOOD.v); u0, v0 = rs.uniform(0, 4, 2); lob = rs.uniform(-0.12, 0.12, 3)
    for i in range(segs + 1):
        t = i / segs; c = p0 + d * L * t + a * bend * L * 0.35 * (math.sin(3.1 * t + ph) - math.sin(ph) * (1 - t) - math.sin(3.1 + ph) * t) + b * bend * L * 0.25 * (math.sin(4.3 * t + ph2) - math.sin(ph2) * (1 - t) - math.sin(4.3 + ph2) * t)
        r = (r0 + (r1 - r0) * t) * (1 + 0.07 * math.sin(7 * t + tw))
        for k in range(sides):
            an = 6.28318 * k / sides + tw; rr = r * (1 + lob[0] * math.cos(2 * an) + lob[1] * math.cos(3 * an + 1))
            WOOD.v.append(c + a * math.cos(an) * rr + b * math.sin(an) * rr * flat)
    circ = 6.28 * (r0 + r1) / 2 / 0.8
    for i in range(segs):
        for k in range(sides):
            q = [base + i * sides + k, base + i * sides + (k + 1) % sides, base + (i + 1) * sides + (k + 1) % sides, base + (i + 1) * sides + k]
            uv = [(u0 + circ * k / sides, v0 + L / 0.8 * i / segs), (u0 + circ * (k + 1) / sides, v0 + L / 0.8 * i / segs), (u0 + circ * (k + 1) / sides, v0 + L / 0.8 * (i + 1) / segs), (u0 + circ * k / sides, v0 + L / 0.8 * (i + 1) / segs)]
            WOOD.tri((q[0], q[1], q[2]), (uv[0], uv[1], uv[2]), 4, tag); WOOD.tri((q[0], q[2], q[3]), (uv[0], uv[2], uv[3]), 4, tag)
    for e, rev in ((0, True), (segs, False)):                     # ends
        ids = [base + e * sides + k for k in range(sides)]; rr = r0 if e == 0 else r1
        uv = [(u0 + rr * math.cos(6.28 * k / sides) / 0.8, v0 + rr * math.sin(6.28 * k / sides) / 0.8) for k in range(sides)]
        for k in range(1, sides - 1):
            i3 = (0, k + 1, k) if rev else (0, k, k + 1); WOOD.tri(tuple(ids[x] for x in i3), tuple(uv[x] for x in i3), 4, tag)


def mat_sheet(x0, x1, y0, y1, z, bz):
    """woven reed mats laid over the beams: they hang a little between them"""
    nx_, ny_ = max(4, int((x1 - x0) / 0.33)), max(4, int((y1 - y0) / 0.33)); base = len(WOOD.v); o = rng.uniform(0, 3, 2)
    xs_, ys_ = np.linspace(x0, x1, nx_ + 1), np.linspace(y0, y1, ny_ + 1); pp = np.array([[x, y, 0] for x in xs_ for y in ys_], np.float32); w = gn(pp, 1.4, SEED + 88)
    for (x, y, _), k in zip(pp, w): WOOD.v.append(np.array([x, y, z + 0.022 * k]))
    for i in range(nx_):
        for j in range(ny_):
            q = [base + i * (ny_ + 1) + j, base + (i + 1) * (ny_ + 1) + j, base + (i + 1) * (ny_ + 1) + j + 1, base + i * (ny_ + 1) + j + 1]
            uv = [((WOOD.v[k][0] + o[0]) / 0.75, (WOOD.v[k][1] + o[1]) / 0.75) for k in q]
            WOOD.tri((q[0], q[2], q[1]), (uv[0], uv[2], uv[1]), 5, 'mat'); WOOD.tri((q[0], q[3], q[2]), (uv[0], uv[3], uv[2]), 5, 'mat')


def ray(o, d, m=9.0):
    r = D_BVH.ray_cast(Vector([float(x) for x in o]), Vector([float(x) for x in d]), m); return None if r[0] is None else r[3]


for n, axis in H['beams'].items():
    x0, x1, y0, y1, z0, z1, _ = ROOMS[n]; k = 0 if axis == 'y' else 1; a0, a1 = (x0, x1) if k == 0 else (y0, y1); b0, b1 = (y0, y1) if k == 0 else (x0, x1)
    op = H.get('open', {}).get(n, ()); mat_sheet(x0 - 0.12, x1 + 0.12, y0 - 0.12 + 0.17 * (-1 in op), y1 + 0.12 - 0.17 * (1 in op), z1 - 0.10, 0); p = a0 + rng.uniform(0.22, 0.38)
    while p < a1 - 0.15:
        r0 = rng.uniform(0.055, 0.085); z = z1 - 0.115 - r0; e = [b0 - 0.2, b1 + 0.2]; sk = rng.uniform(-0.05, 0.05)
        for s in (0, 1):                                        # pole ends stand out of an outside wall
            q = [p, (b0 - 0.75) if s == 0 else (b1 + 0.75)]; q = q if k == 0 else q[::-1]
            if not inside_body(q[0], q[1]): e[s] += (-1 if s == 0 else 1) * (0.45 + rng.uniform(0.05, 0.30))
        A0 = [p + sk, e[0], z + rng.uniform(-.015, .015)]; A1 = [p - sk, e[1], z + rng.uniform(-.015, .015)]
        if k: A0, A1 = [A0[1], A0[0], A0[2]], [A1[1], A1[0], A1[2]]
        if rng.rand() < 0.5: A0, A1 = A1, A0
        pole(A0, A1, r0 * 1.12, r0 * 0.88, sides=7, segs=5, bend=0.018); p += rng.uniform(0.46, 0.66)
for x, y, d, w, h, z, kind in OPEN:
    if kind == 'pass': continue
    q = UPV(d); n = 4 if kind == 'door' else 3
    for i in range(n):                                         # lintel: crooked poles side by side through the wall
        t = -0.25 + 0.5 * i / (n - 1); r = rng.uniform(0.045, 0.06); o = 0.24 + rng.uniform(-.06, .08); zz = z + h + (0.075 if kind == 'door' else 0.03)
        c = np.array([x + d[0] * t, y + d[1] * t]); s = rng.uniform(-.02, .02)
        pole([c[0] - q[0] * (w / 2 + o), c[1] - q[1] * (w / 2 + o), zz + s], [c[0] + q[0] * (w / 2 + o), c[1] + q[1] * (w / 2 + o), zz - s], r, r * 0.85, sides=6, segs=3, bend=0.02, tag='lintel')
    if kind == 'win':                                         # a few sticks keep the goats out
        m = max(2, int(w / 0.17)); c = np.array([x + d[0] * 0.10, y + d[1] * 0.10])
        for i in range(m):
            u = (-0.5 + (i + 0.5) / m) * w + rng.uniform(-.02, .02); pole([c[0] + q[0] * u, c[1] + q[1] * u, z - 0.06], [c[0] + q[0] * (u + rng.uniform(-.03, .03)), c[1] + q[1] * (u), z + h + 0.03], 0.017, 0.013, sides=5, segs=3, bend=0.03, tag='stick')
        zz = z + h * rng.uniform(0.42, 0.6); pole([c[0] - q[0] * (w / 2 + .06) + d[0] * .02, c[1] - q[1] * (w / 2 + .06) + d[1] * .02, zz], [c[0] + q[0] * (w / 2 + .06) + d[0] * .02, c[1] + q[1] * (w / 2 + .06) + d[1] * .02, zz + rng.uniform(-.03, .03)], 0.018, 0.014, sides=5, segs=3, bend=0.02, tag='stick')
for x, y in H['props']:                                       # cellar: a dug-in post and a head piece under the vault
    zf = FLOOR_C - 0.1; up = ray((x, y, FLOOR_C + 0.8), (0, 0, 1)); zc = FLOOR_C + 0.8 + (up or 1.6)
    pole([x, y, zf], [x + rng.uniform(-.06, .06), y + rng.uniform(-.06, .06), zc - 0.07], 0.085, 0.07, sides=8, segs=5, bend=0.02, tag='post')
    a = rng.uniform(0, 3.14); u = np.array([math.cos(a), math.sin(a)]) * 0.42; pole([x - u[0], y - u[1], zc - 0.05], [x + u[0], y + u[1], zc - 0.03], 0.06, 0.055, sides=6, segs=2, bend=0.01, tag='post')
for x, y, z0, z1 in H.get('posts', []):                       # porch: poplar trunks with a saddle piece
    rr = rng.uniform(0.075, 0.095); pole([x, y, z0 - 0.15], [x + rng.uniform(-.05, .05), y + rng.uniform(-.03, .03), z1], rr, rr * 0.82, sides=9, segs=6, bend=0.016, tag='post')
    pole([x - 0.36, y, z1 - 0.045], [x + 0.36, y + 0.01, z1 - 0.035], 0.055, 0.05, sides=7, segs=2, bend=0.01, tag='post')
for a, b, r in H.get('headers', []): pole(a, b, r, r * 0.88, sides=8, segs=7, bend=0.008, tag='beam')
for x0, x1, y0, y1, zr, par in H['bodies']:                    # rain spout: a split trunk through the parapet
    if par:
        for tr in range(12):
            x = rng.uniform(x0 + 0.5, x1 - 0.5); s = rng.rand() < 0.65; y = y1 if s else y0; o = 1 if s else -1
            if not inside_body(x, y + o * 0.7, 0.2) and not any(abs(x - q_[0]) < 0.9 and abs(y - q_[1]) < 1 for q_ in OPEN if q_[6] == 'door'):
                pole([x, y - o * 0.4, zr + 0.02], [x + rng.uniform(-.06, .06), y + o * 0.55, zr - 0.10], 0.062, 0.05, sides=7, segs=3, bend=0.02, tag='beam', flat=0.7); break
WV = np.array(WOOD.v); WF = np.array(WOOD.f); WU = np.array(WOOD.uv); WM = np.array(WOOD.m); WT = np.array(WOOD.t)
wfn = np.cross(WV[WF[:, 1]] - WV[WF[:, 0]], WV[WF[:, 2]] - WV[WF[:, 0]]); wfn /= np.maximum(np.linalg.norm(wfn, axis=1), 1e-12)[:, None]
wacc = {}
for i, f in enumerate(WF):
    for v in f: wacc.setdefault(int(v), []).append(i)
WN = np.array([[np.sum([wfn[j] for j in wacc[int(v)] if wfn[j] @ wfn[i] > 0.35], 0) for v in f] for i, f in enumerate(WF)]); WN /= np.maximum(np.linalg.norm(WN, axis=2), 1e-9)[..., None]
REP['wood_tris'] = len(WF); log('wood', len(WF))


def lighter(share):
    """wood for the lower LODs: plain decimation, UVs and normals carried by the nearest old corner of the same pole"""
    me = bpy.data.meshes.new('w'); me.from_pydata(WV.tolist(), [], WF.tolist()); l_ = me.uv_layers.new(name='u'); l_.data.foreach_set('uv', WU.astype(np.float32).ravel()); me.materials.append(None); me.materials.append(None); me.polygons.foreach_set('material_index', (WM - 4).tolist())
    o = bpy.data.objects.new('w', me); bpy.context.scene.collection.objects.link(o); m = o.modifiers.new('d', 'DECIMATE'); m.ratio = share; m.use_collapse_triangulate = True
    r = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); u = np.empty(len(r.loops) * 2, np.float32); r.uv_layers[0].data.foreach_get('uv', u)
    V_ = np.array([v.co[:] for v in r.vertices]); F_ = np.array([list(p.vertices) for p in r.polygons]); M_ = np.array([p.material_index for p in r.polygons]) + 4; bpy.data.objects.remove(o)
    return V_, F_, u.reshape(-1, 3, 2), M_, vnormals(V_, F_)[F_]


WL = [(WV, WF, WU, WM, WN), lighter(0.55), lighter(0.30)]
keep3 = np.isin(WT, ['beam', 'mat']); WL.append(WL[2])

# ---------------------------------------------------------------------------------------------- the earth's far side: light tight, never seen
HV, HF = [], []


def quad(p):
    b = len(HV); HV.extend(p); HF.extend([(b, b + 1, b + 2), (b, b + 2, b + 3)])


ub = [v for v in VOIDS if v[6] in ('cellar', 'stair')]; ht = -0.42
hx0, hx1 = min(v[0] for v in ub) - 0.45, max(v[1] for v in ub) + 0.45; hy0, hy1 = min(v[2] for v in ub) - 0.45, max(v[3] for v in ub) + 0.45; hz = FLOOR_C - 0.42
quad([(hx0, hy0, hz), (hx0, hy1, hz), (hx1, hy1, hz), (hx1, hy0, hz)])
for a, b, nrm in (((hx0, hy1), (hx0, hy0), (-1, 0)), ((hx1, hy0), (hx1, hy1), (1, 0)), ((hx0, hy0), (hx1, hy0), (0, -1)), ((hx1, hy1), (hx0, hy1), (0, 1))):
    a, b = np.array(a), np.array(b)
    if nrm == tuple(H['socket'][2]):                         # round the tunnel's joint stays open
        L = np.linalg.norm(b - a); u = (b - a) / L; m = float((np.array([sx, sy]) - a) @ u); s0, s1 = a + u * (m - 1.35), a + u * (m + 1.35); zt = FLOOR_C + 2.75
        quad([(*a, hz), (*s0, hz), (*s0, ht), (*a, ht)]); quad([(*s1, hz), (*b, hz), (*b, ht), (*s1, ht)]); quad([(*s0, zt), (*s1, zt), (*s1, ht), (*s0, ht)])
    else: quad([(*a, hz), (*b, hz), (*b, ht), (*a, ht)])
HV, HF = np.array(HV, float), np.array(HF)


def make_object(name, L, wood, hull=True):
    Fk, Kk, Mk, _ = L; Fk = np.array(Fk); nf = len(Fk); u1, u2, nr = np.zeros((nf, 3, 2)), np.full((nf, 3, 2), CORNER), VN[Fk]
    surf = np.array([len(k[0]) == 1 if isinstance(k[0], tuple) else True for k in Kk]); ck = np.array([k[0] if s else -1 for k, s in zip(Kk, surf)])
    for c in np.unique(ck[surf]):
        i = np.flatnonzero(ck == c); p = uvp(c, V[Fk[i]]); u1[i] = (p + OFFU[c]) / 32.0; u2[i] = p * AT[c, 0] + AT[c, 1:]
    for i in np.flatnonzero(~surf):
        for j in range(3): u1[i, j], nr[i, j] = KUV[Kk[i][j]]
    P_, F_, U1, U2, N_, M_ = [V], [Fk], [u1], [u2], [nr], [np.array(Mk)]; off = len(V)
    if hull:
        hn = np.cross(HV[HF[:, 1]] - HV[HF[:, 0]], HV[HF[:, 2]] - HV[HF[:, 0]]); hn /= np.linalg.norm(hn, axis=1)[:, None]
        P_.append(HV); F_.append(HF + off); off += len(HV); U1.append(HV[HF][..., :2] / 32 + HV[HF][..., 2:] / 32); U2.append(np.full((len(HF), 3, 2), CORNER)); N_.append(np.repeat(hn[:, None], 3, 1)); M_.append(np.full(len(HF), 2))
    if wood is not None:
        P_.append(wood[0]); F_.append(wood[1] + off); U1.append(wood[2]); U2.append(np.full((len(wood[1]), 3, 2), CORNER)); N_.append(wood[4]); M_.append(wood[3])
    P_, F_ = compact(np.concatenate(P_), np.concatenate(F_)); me = bpy.data.meshes.new(name); me.from_pydata(P_.tolist(), [], F_.tolist())
    for m_ in MATS: me.materials.append(bpy.data.materials.get(m_) or bpy.data.materials.new(m_))
    me.polygons.foreach_set('material_index', np.concatenate(M_))
    for nm, a in (('Float2', U1), ('Atlas', U2)): l_ = me.uv_layers.new(name=nm); l_.data.foreach_set('uv', np.concatenate(a).astype(np.float32).ravel())
    me.uv_layers[0].active_render = True; me.uv_layers.active = me.uv_layers[0]; me.polygons.foreach_set('use_smooth', np.ones(len(F_), bool)); me.update()
    assert len(me.polygons) == len(F_); me.normals_split_custom_set(np.concatenate(N_).reshape(-1, 3).tolist())
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o


def stat(o):
    a = np.empty(len(o.data.polygons), np.int32); o.data.polygons.foreach_get('material_index', a); return dict(tris=len(a), **{MATS[k].replace(NAME + '_', ''): int((a == k).sum()) for k in np.unique(a)})


for o in list(bpy.data.objects): bpy.data.objects.remove(o)
objs = [make_object('%s_LOD%d' % (NAME, i), L, WL[i], i < 3) for i, L in enumerate(LODS)]
REP['lods'] = {o.name[-4:]: stat(o) for o in objs}; assert max(v for r in REP['lods'].values() for k, v in r.items() if k != 'tris') < 65000, REP['lods']
Lc = LODS[1]; Mg = np.zeros(len(Lc[2]), int)
utm = make_object('UTM_%s_Clay' % NAME, Lc, None, False)
sel_ = np.isin(WT, ['beam', 'lintel', 'post', 'stick']); me = bpy.data.meshes.new('UTM_%s_Wood' % NAME); a_, b_ = compact(WV, WF[sel_]); me.from_pydata(a_.tolist(), [], b_.tolist()); me.materials.append(bpy.data.materials['ClayCompound_Wood']); uw = bpy.data.objects.new(me.name, me); bpy.context.scene.collection.objects.link(uw)
REP['collider'] = [len(utm.data.polygons), len(b_)]; log('lods', json.dumps(REP['lods']), 'collider', REP['collider'])
tr = BVHTree.FromPolygons([v.co.copy() for v in objs[0].data.vertices], [tuple(p.vertices) for p in objs[0].data.polygons]); d = np.array([tr.find_nearest(Vector(p))[3] for p in P[::23]]) * 1000
REP['lod0_vs_dense_mm_mean_p99_max'] = [round(float(x), 1) for x in (d.mean(), np.percentile(d, 99), d.max())]

# ---------------------------------------------------------------------------------------------- lighting: box volumes, portals, wall tree, socket
from ch_lights import lights as light_solids
lights, REP['lights'] = light_solids(H, bpy.data.objects[NAME + '_LOD0']); REP['box_volumes'] = REP['lights']['volumes']; log('lighting', REP['lights'])
e = bpy.data.objects.new('1', None); bpy.context.scene.collection.objects.link(e); c2 = Vector(SU); c1 = Vector((0, 0, -1)); c0 = c1.cross(c2); e.matrix_world = Matrix.Translation(SP) @ Matrix((c0, c1, c2)).transposed().to_4x4()
for i, o_ in enumerate([o for o in OPEN if o[6] == 'door']):   # where the door prefabs stand
    s_ = bpy.data.objects.new('socket_door_%02d' % (i + 1), None); bpy.context.scene.collection.objects.link(s_); s_.location = (o_[0] + o_[2][0] * 0.15, o_[1] + o_[2][1] * 0.15, o_[5])
bpy.context.view_layer.update()
for o in bpy.context.scene.objects: o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]; path = os.path.join(OUT, NAME + '.fbx')
bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True, mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
log('exported', round(os.path.getsize(path) / 1e6, 1), 'MB'); json.dump(REP, open(os.path.join(OUT, 'report.json'), 'w'), indent=1)

# ---------------------------------------------------------------------------------------------- 5 what the bake needs (ch_bake.py)
np.savez(os.path.join(OUT, 'state.npz'), P=P, F=F, D_N=D_N, ZN=ZN, stm=stm); REP['seconds'] = round(time.time() - T0); json.dump(REP, open(os.path.join(OUT, 'report.json'), 'w'), indent=1); log('DONE')
