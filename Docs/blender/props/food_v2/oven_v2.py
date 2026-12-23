"""Bamiyan_Tandoor_Oven v2: bare mud oven. Tiling mud layers (MatPBRMulti) + baked MASK / NMO / DIRT on one unique UV set.
blender -b --factory-startup --python-exit-code 1 -P oven_v2.py        (env FV2_SCANS, FV2_OUT, ADDON for the preview layers)"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fv2_lib import *
import openvdb, bmesh
N = "Bamiyan_Tandoor_Oven"; RES = 2048; H = .012; C = np.array([-.22, .05])
bpy.ops.wm.read_factory_settings(use_empty=True)
ax = [np.arange(a, b, H, dtype=np.float32) for a, b in ((-1.5, 1.42), (-1.1, 1.15), (-.14, 1.34))]; X, Y, Z = np.meshgrid(*ax, indexing="ij")
def low1(a, f, s): return np.interp(a, np.linspace(-2, 2, 400), fbm(np.c_[np.linspace(-2, 2, 400), np.zeros(400), np.zeros(400)], f, 3, s)).astype(np.float32)
def rbox(cx, cy, cz, sx, sy, sz, r, dx=0, dy=0):
    q = [abs(X-cx-dx)-sx/2+r, abs(Y-cy-dy)-sy/2+r, abs(Z-cz)-sz/2+r]; return np.sqrt(sum(np.maximum(a, 0)**2 for a in q))+np.minimum(np.maximum(np.maximum(q[0], q[1]), q[2]), 0)-r
def smin(a, b, k): h = np.clip(.5+.5*(b-a)/k, 0, 1); return b*(1-h)+a*h-k*h*(1-h)
bat = .05*(1-np.clip(Z/1.16, 0, 1.1))                                         # walls get thicker towards the foot
top1 = 1.13+.075*low1(X, 1.6, 3)-.24*ss(.75, 1.3, X); top2 = 1.10+.09*low1(Y, 1.8, 8)-.30*ss(-.45, -.98, Y)
w1 = rbox(0, .82, .5, 2.55, .33, 1.4, .055, dy=.02*low1(X, 1.5, 4))-bat; w1 = -smin(-w1, -(Z-top1), .06)
w2 = rbox(-1.12, 0, .5, .33, 1.88, 1.4, .055, dx=.02*low1(Y, 1.5, 5))-bat; w2 = -smin(-w2, -(Z-top2), .06)
pl = rbox(0, .14, .20, 2.18, 1.30, .56+.0, .06, dy=.03*low1(X, 1.4, 12))-.02*(1-np.clip(Z/.48, 0, 1))
rr = np.sqrt((X-C[0])**2+((Y-C[1])*1.03)**2)
ro = np.interp(Z, [.3, .48, .62, .80, .96, 1.06, 1.13, 1.2], [.60, .555, .54, .50, .425, .36, .315, .27]).astype(np.float32); dome = np.maximum((rr-ro)*.85, Z-1.145); lip = np.sqrt((rr-.275)**2+(Z-1.115)**2)-.05
s = smin(smin(w1, w2, .09), pl, .05); s = smin(s, smin(dome, lip, .03), .055)
ri = np.interp(Z, [.05, .2, .5, .8, 1.0, 1.1, 1.2], [.33, .37, .375, .335, .275, .232, .238]).astype(np.float32); ch = np.maximum((rr-ri)*.9, .10-Z)
arch = np.maximum(np.sqrt((X-C[0]-.02)**2+(np.maximum(Z-.17, 0))**2)-.105-.02*np.clip((-Y-.35)/.2, 0, 1), np.maximum(.075-Z, Y+.1))
s = -smin(-s, smin(ch, arch, .035), .03); s = np.maximum(s, -.06-Z); del X, Y, Z
g = openvdb.FloatGrid(1.); g.copyFromArray(s.astype(np.float32)); pts, tri, quad = g.convertToPolygons(isovalue=0., adaptivity=0.); pts = pts*H+[a[0] for a in ax]
me = bpy.data.meshes.new("hp"); me.from_pydata(pts.tolist(), [], quad[:, ::-1].tolist()+(tri[:, ::-1].tolist() if len(tri) else [])); hp = bpy.data.objects.new("hp", me); bpy.context.scene.collection.objects.link(hp)
act(hp); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.normals_make_consistent(inside=False); bpy.ops.object.mode_set(mode="OBJECT"); mod(hp, "SMOOTH", iterations=3, factor=.5); mod(hp, "SUBSURF", levels=1, render_levels=1); tick("hp mesh")
me = hp.data; n = len(me.vertices); p = np.empty(n*3); me.vertices.foreach_get("co", p); p = p.reshape(-1, 3); nn = np.empty(n*3); me.vertices.foreach_get("normal", nn); nn = nn.reshape(-1, 3)
r = np.hypot(p[:,0]-C[0], (p[:,1]-C[1])*1.03); z = p[:,2]; out = np.maximum(-smin(-1., -1., .1), 1)*0+1; inside = (r < np.interp(z, [.05, .5, .8, 1., 1.1, 1.2], [.40, .43, .39, .32, .262, .262]))&(z > .02)
tun = (abs(p[:,0]-C[0]-.02) < .13)&(p[:,1] < -.1)&(p[:,1] > -.505)&(z < .30)&(z > .02)&~inside&(p[:,1] > -.50); dm = ss(.66, .56, r)*(z > .44)*~inside; hid = inside|tun
hand = fbm(p, 4.5, 3, 1)*.017+fbm(p, 15, 3, 2)*.0055+fbm(p*[1, 1, 2.6], 42, 3, 3)*.0024                             # lumpy build-up, hand sweeps, grain
coil = .0035*np.sin(z*2*np.pi/.075+1.6*fbm(p, 5, 2, 6))*dm                                                         # the clay was built up in coils
wall = ((p[:,1] > .60)|(p[:,0] < -.90))
L = fbm(p, 2.7, 4, 21)+.40*ss(.32, .02, z)*(~inside)*(nn[:,2] < .5)+.30*wall*ss(.82, 1.1, z)+.14*wall-.75*dm-.5*(nn[:,2] > .8)*(z < .6)-9*hid; loss = ss(.36, .43, L+.05*fbm(p, 24, 3, 22))
w = np.abs(fbm(p, 3.6, 3, 31)); w2_ = np.abs(fbm(p+4, 6.5, 3, 32)); crk = np.maximum(ss(.014, .002, w)*ss(-.1, .25, fbm(p, 2, 2, 33)+.35*dm), .7*ss(.016, .002, w2_)*ss(.0, .3, fbm(p, 2.3, 2, 34)+.45*dm))*(1-loss)*~tun
d = hand+coil-loss*(.017-.007*fbm(p, 24, 4, 23))-crk*.010; d *= np.where(hid, .6, 1.)
rain = np.abs(fbm(p*[1, 1, .12], 9, 3, 41)); d -= .006*ss(.12, 0, rain)*(np.abs(nn[:,2]) < .5)*ss(.55, 1.05, z)*wall; p2 = p+nn*d[:, None]; me.vertices.foreach_set("co", p2.ravel())
# masks: R cracked plaster, G bare mud brick, B ash and loose dust; soot goes to the dirt layer
soot = np.maximum.reduce([1.*inside*ss(.10, .22, z)*.97, .95*ss(.42, .22, r)*(z > .95)*~inside, .9*ss(.56, .30, r)*(z > .72)*~inside*ss(-.35, .25, fbm(p*[1, 1, .5], 9, 4, 51)), 1.*tun*ss(.08, .20, z), .95*ss(.42, .10, np.hypot((p[:,0]-C[0]-.02)*1.15, (z-.24)*np.where(z > .24, .62, 1.7)))*(p[:,1] < -.42)*ss(-.6, .1, fbm(p*[1, 1, .5], 11, 4, 52)), .95*ss(.72, .05, np.abs(p[:,0]-C[0])+.2*fbm(p, 4, 3, 53))*ss(.72, 1.0, z)*(p[:,1] > .56)*(p[:,1] < .80)*ss(-.45, .25, fbm(p*[1, 1, .35], 7, 4, 54))])
grease = .33*ss(.05, .5, fbm(p, 6, 4, 55))*(nn[:,2] > .5)*(z < .7)*~inside; soot = np.clip(np.maximum(soot, grease), 0, 1)
R = np.clip(ss(-.05, .35, fbm(p, 2.2, 3, 61)+.12*dm)*.9, 0, 1)*(1-loss); up = ss(.55, .9, nn[:,2])
ash = np.maximum.reduce([inside*ss(.17, .10, z), tun*ss(.12, .08, z), .85*up*(z < .7)*ss(.9, .55, r)*ss(-.2, .3, fbm(p, 7, 4, 62)), .55*up*ss(.0, .4, fbm(p, 6, 4, 63))]); G = loss*(1-ash); B = ash; R = R*(1-ash)
for nme, dd in (("col", np.c_[R, G, B]), ("msk", np.c_[soot, soot, soot])): a = me.color_attributes.new(nme, "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", np.c_[dd, np.ones(n)].astype(np.float32).ravel())
me.polygons.foreach_set("use_smooth", [True]*len(me.polygons)); me.update(); tick(f"hp done {n} verts loss {loss.mean():.3f}")
def em(at):
    m = bpy.data.materials.new(at); m.use_nodes = True; t = m.node_tree; o = next(x for x in t.nodes if x.type == "OUTPUT_MATERIAL"); e = t.nodes.new("ShaderNodeEmission"); a = t.nodes.new("ShaderNodeAttribute"); a.attribute_name = at; t.links.new(a.outputs["Color"], e.inputs[0]); t.links.new(e.outputs[0], o.inputs[0]); return m
MC, MS = em("col"), em("msk"); hp.data.materials.append(MC)
# low poly: cut the underside away (it stands in the ground), decimate, upright box charts
lp = hp.copy(); lp.data = hp.data.copy(); lp.name = N+"_LOD0"; bpy.context.scene.collection.objects.link(lp); strip(lp.data); mod(lp, "DECIMATE", ratio=.12); bm = bmesh.new(); bm.from_mesh(lp.data); bmesh.ops.delete(bm, geom=[f for f in bm.faces if max(v.co.z for v in f.verts) < -.045], context="FACES"); bm.to_mesh(lp.data); bm.free()
lp.data.calc_loop_triangles(); mod(lp, "TRIANGULATE"); mod(lp, "DECIMATE", ratio=14000/len(lp.data.polygons)); mod(lp, "TRIANGULATE"); lp.data.polygons.foreach_set("use_smooth", [True]*len(lp.data.polygons)); tick("lp")
bm = bmesh.new(); bm.from_mesh(lp.data); bm.faces.ensure_lookup_table(); A6 = np.array([(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)], float); fn = np.array([f.normal for f in bm.faces]); nb = [[l.index for e in f.edges for l in e.link_faces if l != f] for f in bm.faces]
sm = fn.copy()
for _ in range(4): sm = np.array([sm[i]*1.0+sum((sm[j] for j in nb[i]), np.zeros(3)) for i in range(len(nb))]); sm /= np.linalg.norm(sm, axis=1)[:, None]+1e-9
sc = sm@A6.T; ch = sc.argmax(1)
for _ in range(12):
    q = ch.copy()
    for i, k in enumerate(nb):
        v = np.bincount(ch[k], minlength=6); b = v.argmax()
        if v[b] >= 2 and b != ch[i] and fn[i]@A6[b] > .25: q[i] = b
    ch = q
bad = (fn*A6[ch]).sum(1) < .15; ch[bad] = (fn[bad]@A6.T).argmax(1)
uvl = bm.loops.layers.uv.new("UVMap"); PR = {0: (1, 2, 1), 1: (1, 2, -1), 2: (0, 2, -1), 3: (0, 2, 1), 4: (0, 1, 1), 5: (0, 1, -1)}
for f in bm.faces:
    a, b, sg = PR[ch[f.index]]
    for l in f.loops: l[uvl].uv = (sg*l.vert.co[a]*.1+ch[f.index]*.7, l.vert.co[b]*.1)
for e in bm.edges: e.seam = len(e.link_faces) == 2 and ch[e.link_faces[0].index] != ch[e.link_faces[1].index]
bm.to_mesh(lp.data); bm.free(); act(lp); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.pack_islands(rotate=False, margin_method="SCALED", margin=.004, shape_method="AABB"); bpy.ops.object.mode_set(mode="OBJECT"); tick("uv")
lp.data.calc_loop_triangles(); uv = lp.data.uv_layers[0].data; ar = sum(t.area for t in lp.data.loop_triangles); scale = np.median([(uv[t.loops[0]].uv-uv[t.loops[1]].uv).length/max(1e-9, (Vector([lp.data.vertices[t.vertices[0]].co[k]-lp.data.vertices[t.vertices[1]].co[k] for k in PR[ch[t.polygon_index]][:2]])).length) for t in lp.data.loop_triangles]); atlas = 1/scale
gpu(); s_ = bpy.context.scene; mb = bpy.data.materials.new(N+"_Baked"); mb.use_nodes = True; tn = mb.node_tree.nodes.new("ShaderNodeTexImage"); mb.node_tree.nodes.active = tn; lp.data.materials.clear(); lp.data.materials.append(mb); lp.data.polygons.foreach_set("material_index", [0]*len(lp.data.polygons))
def run(ty, k):
    im = bpy.data.images.new("b", RES, RES, float_buffer=True); im.colorspace_settings.name = "Non-Color"; tn.image = im; s_.cycles.samples = k; b = s_.render.bake; b.margin = 10; b.use_selected_to_active = True; b.cage_extrusion = .022; b.max_ray_distance = .06; bpy.ops.object.select_all(action="DESELECT"); hp.select_set(True); lp.select_set(True); bpy.context.view_layer.objects.active = lp; bpy.ops.object.bake(type=ty)
    a = np.empty(RES*RES*4, np.float32); im.pixels.foreach_get(a); tick(ty); return a.reshape(RES, RES, 4)
K = run("EMIT", 4); hp.data.materials[0] = MS; Q = run("EMIT", 4)[..., 0]; Nn = run("NORMAL", 4); w_ = bpy.data.worlds.new("w"); s_.world = w_; w_.light_settings.distance = .3; AO = run("AO", 32)[..., 0]; one = np.ones((RES, RES))
cov = (K[..., 3] > 0).mean(); save_tif(np.dstack([np.clip(K[..., :3], 0, 1), one]), f"{OUT}/{N}_MASK.tif"); save_tif(np.dstack([Q, Q, Q, one]), f"{OUT}/{N}_DIRT.tif"); save_tif(np.dstack([Nn[..., 0], 1-Nn[..., 1], 0*one, np.clip(AO, .12, 1)]), f"{OUT}/{N}_NMO.tif")
bpy.data.objects.remove(hp)
col = []                                                                       # hollow collider: walls, plinth, ring of dome staves
def cb(*a): col.append(box(*a))
cb(-1.28, .64, 0, 1.28, 1.01, 1.12); cb(-1.31, -.95, 0, -.93, .64, 1.04); cb(-.93, -.51, 0, -.32, .64, .47); cb(-.10, -.51, 0, 1.10, .64, .47); cb(-.32, -.51, .29, -.10, -.33, .47)
for k in range(12):
    a0, a1 = k*np.pi/6, (k+1)*np.pi/6; v = [(C[0]+q*np.cos(a), C[1]+q*np.sin(a), zz) for zz, qo, qi in ((.46, .56, .37), (.8, .50, .34), (1.15, .30, .235)) for q in (qo, qi) for a in (a0, a1)]
    for o in (0, 4): col.append(M(v[o:o+8], np.array([(0,1,3,2)[::-1], (4,5,7,6), (0,1,5,4), (3,2,6,7), (1,3,7,5), (2,0,4,6)])))
export(N, lp, col, (.4, .13), "stone")
print(f"BAKED {N} tris {len(lp.data.polygons)} area {ar:.2f} atlas_m {atlas:.3f} global px/m {RES/atlas:.0f} coverage {cov:.2f}"); open(f"{OUT}/{N}.atlas", "w").write(f"{atlas:.4f}")
