# exec'd by ch_build.py: wood and matting, lighting volumes, colliders, export, bake
MATS = [NAME + '_Outside', NAME + '_Inside', NAME + '_Cellar', 'TT_Ground', 'ClayCompound_Wood', 'ClayCompound_Mat', 'ClayCompound_WoodEnd']
CORNER = 0.996
from ch_wood import build as build_wood, levels, collider


def ray(o, d, m=9.0):
    r = D_BVH.ray_cast(Vector([float(x) for x in o]), Vector([float(x) for x in d]), m); return None if r[0] is None else r[3]


WD = build_wood(H, ray); WL = levels(WD); REP['wood_tris'] = len(WD[1]); REP['open_ends'] = H['open_ends']; log('wood', len(WD[1]))

# ---------------------------------------------------------------------------------------------- the earth's far side: light tight, never seen
HV, HF = [], []


def quad(p):
    b = len(HV); HV.extend(p); HF.extend([(b, b + 1, b + 2), (b, b + 2, b + 3)])


if GROUND is not None:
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
    if hull and len(HV):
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
uw = collider(WD, 'UTM_%s_Wood' % NAME)
REP['collider'] = [len(utm.data.polygons), len(uw.data.polygons)]; log('lods', json.dumps(REP['lods']), 'collider', REP['collider'])
tr = BVHTree.FromPolygons([v.co.copy() for v in objs[0].data.vertices], [tuple(p.vertices) for p in objs[0].data.polygons]); d = np.array([tr.find_nearest(Vector(p))[3] for p in P[::23]]) * 1000
REP['lod0_vs_dense_mm_mean_p99_max'] = [round(float(x), 1) for x in (d.mean(), np.percentile(d, 99), d.max())]

# ---------------------------------------------------------------------------------------------- lighting: box volumes, portals, wall tree, socket
from ch_lights import lights as light_solids
lights, REP['lights'] = light_solids(H, bpy.data.objects[NAME + '_LOD0']); REP['box_volumes'] = REP['lights']['volumes']; log('lighting', REP['lights'])
if not H.get('closed'): e = bpy.data.objects.new('1', None); bpy.context.scene.collection.objects.link(e); c2 = Vector(SU); c1 = Vector((0, 0, -1)); c0 = c1.cross(c2); e.matrix_world = Matrix.Translation(SP) @ Matrix((c0, c1, c2)).transposed().to_4x4()
for i, o_ in enumerate([o for o in OPEN if o[6] == 'door']):   # where the door prefabs stand
    s_ = bpy.data.objects.new('socket_door_%02d' % (i + 1), None); bpy.context.scene.collection.objects.link(s_); s_.location = (o_[0] + o_[2][0] * 0.15, o_[1] + o_[2][1] * 0.15, o_[5])
bpy.context.view_layer.update()
for o in bpy.context.scene.objects: o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]; path = os.path.join(OUT, NAME + '.fbx')
bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True, mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
if ZO:                                                         # for the engine: origin on the lower floor (the tools keep the plan's own heights)
    for o in bpy.context.scene.objects: o.matrix_world = Matrix.Translation((0, 0, ZO)) @ o.matrix_world
    bpy.context.view_layer.update(); bpy.ops.export_scene.fbx(filepath=path[:-4] + '_engine.fbx', use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True, mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
log('exported', round(os.path.getsize(path) / 1e6, 1), 'MB'); json.dump(REP, open(os.path.join(OUT, 'report.json'), 'w'), indent=1)

# ---------------------------------------------------------------------------------------------- 5 what the bake needs (ch_bake.py)
np.savez(os.path.join(OUT, 'state.npz'), P=P, F=F, D_N=D_N, ZN=ZN, stm=stm); REP['seconds'] = round(time.time() - T0); json.dump(REP, open(os.path.join(OUT, 'report.json'), 'w'), indent=1); log('DONE')
