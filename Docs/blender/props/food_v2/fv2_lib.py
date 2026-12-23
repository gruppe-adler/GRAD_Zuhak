"""Food props v2: high-poly pieces with photo-scanned materials, baked onto light low-poly meshes.
Vertex attributes drive the look: 'col' = base tint, 'msk' = (dirt, soot, glow). Scans give all surface detail.
Paths: FV2_SCANS (Poly Haven downloads, see fetch_scans.py), FV2_OUT (staging folder, never inside the addon)."""
import bpy, math, os, random
import numpy as np
from mathutils import Matrix, Euler, Vector
SC = os.environ["FV2_SCANS"]; OUT = os.environ["FV2_OUT"]

# ---------- noise (value noise, vectorised; used for shapes and masks only, never as albedo) ----------
def _h(i, j, k, s):
    n = (i*374761393 + j*668265263 + k*2147483647 + s*1274126177) & 0xffffffff
    n = ((n ^ (n >> 13))*1274126177) & 0xffffffff
    n = ((n ^ (n >> 16))*2246822519) & 0xffffffff
    return ((n ^ (n >> 15)) & 0xffffff)/0xffffff
def vnoise(p, s=0):
    p = np.asarray(p, float); f = np.floor(p); i = f.astype(np.int64); t = p-f; t = t*t*(3-2*t); r = 0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                w = (t[:,0] if a else 1-t[:,0])*(t[:,1] if b else 1-t[:,1])*(t[:,2] if c else 1-t[:,2])
                r = r+w*_h(i[:,0]+a, i[:,1]+b, i[:,2]+c, s)
    return r*2-1
def fbm(p, f, o=4, s=0, g=.5):
    r = 0; a = 1; t = 0; p = np.asarray(p, float)
    for k in range(o): r = r+a*vnoise(p*f*2**k+17.3*k, s+k); t += a; a *= g
    return r/t
def ss(a, b, x): t = np.clip((x-a)/(b-a), 0, 1); return t*t*(3-2*t)
def mix(a, b, t): t = np.asarray(t)[:, None]; return np.asarray(a)*(1-t)+np.asarray(b)*t

# ---------- meshes ----------
class M:
    """verts, faces (list of int arrays), col, msk, uv(per vert or None)"""
    def __init__(s, v, f, col=(1,1,1), msk=(0,0,0), uv=None):
        s.v = np.asarray(v, float); s.f = [np.asarray(f)] if not isinstance(f, list) else f; n = len(s.v)
        s.c = np.broadcast_to(np.asarray(col, float), (n, 3)).copy(); s.m = np.broadcast_to(np.asarray(msk, float), (n, 3)).copy()
        s.uv = np.zeros((n, 2)) if uv is None else np.asarray(uv, float)
    def xf(s, loc=(0,0,0), rot=(0,0,0), sc=1):
        R = np.array(Euler(rot).to_matrix()); s.v = (s.v*sc)@R.T+np.asarray(loc); return s
    def copy(s): r = M(s.v.copy(), [f.copy() for f in s.f]); r.c = s.c.copy(); r.m = s.m.copy(); r.uv = s.uv.copy(); return r
    def normals(s):
        n = np.zeros_like(s.v)
        for f in s.f:
            a = np.cross(s.v[f[:,1]]-s.v[f[:,0]], s.v[f[:,-1]]-s.v[f[:,0]])
            for k in range(f.shape[1]): np.add.at(n, f[:,k], a)
        return n/np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
def join(ms):
    o = 0; F = {}
    for m in ms:
        for f in m.f: F.setdefault(f.shape[1], []).append(f+o)
        o += len(m.v)
    r = M(np.vstack([m.v for m in ms]), [np.vstack(x) for x in F.values()])
    r.c = np.vstack([m.c for m in ms]); r.m = np.vstack([m.m for m in ms]); r.uv = np.vstack([m.uv for m in ms]); return r
def ball(n=16, r=10):
    """unit sphere, quads + pole tris; +z axis"""
    v = [(0,0,-1)]
    for i in range(1, r):
        t = -math.pi/2+math.pi*i/r
        for j in range(n): a = 2*math.pi*j/n; v.append((math.cos(t)*math.cos(a), math.cos(t)*math.sin(a), math.sin(t)))
    v.append((0,0,1)); q = []; t3 = []; L = len(v)-1
    for i in range(r-2):
        for j in range(n): a = 1+i*n+j; b = 1+i*n+(j+1)%n; q.append((a, b, b+n, a+n))
    for j in range(n): t3 += [(0, 1+(j+1)%n, 1+j), (L, 1+(r-2)*n+j, 1+(r-2)*n+(j+1)%n)]
    return M(v, [np.array(q), np.array(t3)])
def lathe(prof, segs=128, sub=.004, wob=0., seed=0, col=(1,1,1), msk=(0,0,0)):
    """closed profile [(r,z)] from the axis (outside bottom) to the axis (inside bottom); resampled to `sub` metres"""
    P = [np.array(prof[0], float)]
    for a, b in zip(prof, prof[1:]):
        a = np.array(a, float); b = np.array(b, float); n = max(1, int(np.linalg.norm(b-a)/sub))
        P += [a+(b-a)*k/n for k in range(1, n+1)]
    P = np.array(P)
    for _ in range(2): P[1:-1] = (P[:-2]+2*P[1:-1]+P[2:])/4
    P[:,0] = np.maximum(P[:,0], 1e-4); n = len(P); a = np.arange(segs)*2*math.pi/segs
    v = np.stack([np.outer(P[:,0], np.cos(a)), np.outer(P[:,0], np.sin(a)), np.repeat(P[:,1:], segs, 1)], -1).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(n-1), np.arange(segs), indexing="ij"); A = i*segs+j; B = i*segs+(j+1)%segs
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    m = M(v, np.stack([A, B, B+segs, A+segs], -1).reshape(-1, 4), col, msk, np.stack([np.tile(a, n), np.repeat(d, segs)], -1))
    if wob: m.v[:, :2] *= 1+wob*fbm(m.v*[1,1,.6], 7, 3, seed)[:, None]; m.v[:,2] += wob*.12*fbm(m.v*[1,1,0], 6, 2, seed+5)*ss(0, .03, m.v[:,2])
    return m
def sheet(w, h, nx, ny, fn):
    """thin closed slab from a height function fn(x,y)->(X,Y,ztop,zbot,col,msk) on a w x h grid"""
    x, y = np.meshgrid(np.linspace(-.5, .5, nx), np.linspace(-.5, .5, ny), indexing="ij"); x = x.ravel(); y = y.ravel()
    X, Y, t, b, c, m = fn(x, y); n = len(x)
    i, j = np.meshgrid(np.arange(nx-1), np.arange(ny-1), indexing="ij"); a = (i*ny+j).ravel(); q = np.stack([a, a+ny, a+ny+1, a+1], -1)
    e = np.r_[np.arange(0, (nx-1)*ny, ny), np.arange((nx-1)*ny, nx*ny-1), np.arange(nx*ny-1, ny-1, -ny), np.arange(ny-1, 0, -1)]; e2 = np.roll(e, -1)
    r = M(np.vstack([np.stack([X, Y, t], -1), np.stack([X, Y, b], -1)]), np.vstack([q, q[:, ::-1]+n, np.stack([e, e+n, e2+n, e2], -1)]))
    r.c = np.vstack([c, c]); r.m = np.vstack([m, m]); u_ = np.stack([x*w, y*h], -1); r.uv = np.vstack([u_, u_+.02*np.sign(u_)]); return r
def discmap(x, y, p=1.0):
    """square -> disc"""
    u = x*2; v = y*2; return u*np.sqrt(1-v*v/2)*.5, v*np.sqrt(1-u*u/2)*.5
class Field:
    """height field used to drop pieces so they rest on each other"""
    def __init__(s, R=.5, res=.002, h0=None):
        s.R = R; s.res = res; s.n = int(2*R/res)+1; g = np.linspace(-R, R, s.n); s.X, s.Y = np.meshgrid(g, g, indexing="ij")
        s.H = np.zeros((s.n, s.n)) if h0 is None else h0(s.X, s.Y)
    def ij(s, x, y): return np.clip(np.rint((x+s.R)/s.res).astype(int), 0, s.n-1), np.clip(np.rint((y+s.R)/s.res).astype(int), 0, s.n-1)
    def at(s, x, y): return s.H[s.ij(np.asarray(x), np.asarray(y))]
    def blur(s, r):
        k = int(r/s.res); H = s.H.copy()
        for ax in (0, 1):
            for _ in range(2):
                c = np.cumsum(np.concatenate([np.repeat(H.take([0], ax), k+1, ax), H, np.repeat(H.take([-1], ax), k, ax)], ax), ax)
                H = (c.take(range(2*k+1, c.shape[ax]), ax)-c.take(range(0, c.shape[ax]-2*k-1), ax))/(2*k+1)
        return H
    def add(s, m):
        i, j = s.ij(m.v[:,0], m.v[:,1])
        for a in (-1, 0, 1):
            for b in (-1, 0, 1): np.maximum.at(s.H, (np.clip(i+a, 0, s.n-1), np.clip(j+b, 0, s.n-1)), m.v[:,2])
    def lowest(s, rng, R, size, tries=14):
        r = R*np.sqrt(rng.random(tries)); a = rng.random(tries)*6.283; x = r*np.cos(a); y = r*np.sin(a)
        h = np.max([s.at(x+u*size, y+v*size) for u in (-1, 0, 1) for v in (-1, 0, 1)], 0)+.10*r; k = h.argmin(); return x[k], y[k]
    def drop(s, m, x, y, sink=0.0, q=90):
        m.v[:, :2] += [x, y]; i, j = s.ij(m.v[:,0], m.v[:,1]); d = s.H[i, j]-m.v[:,2]; low = m.v[:,2] < np.median(m.v[:,2])
        m.v[:,2] += np.percentile(d[low], q)-sink; s.add(m); return m

# ---------- materials ----------
_im = {}
def img(p, nc=False):
    if p not in _im:
        i = bpy.data.images.load(p); i.colorspace_settings.name = "Non-Color" if nc else "sRGB"
        a = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(a); a = a.reshape(-1, 4)[::97, :3]
        if not nc: a = np.where(a <= .04045, a/12.92, ((a+.055)/1.055)**2.4)
        _im[p] = (i, a.mean(0))
    return _im[p]
def mat(name, scan=None, m=.3, rough=(.55, .8), metal=0., bump=.4, detail=1., grime=.5, dust=.25, gcol=(.05, .032, .018), gray=0., ph=None, uv=False, sheen=0.):
    """scan: Poly Haven texture folder, normalised to mean 1 and multiplied with 'col'. ph: Poly Haven model, own colour and UVs."""
    ma = bpy.data.materials.new(name); ma.use_nodes = True; nt = ma.node_tree; N = nt.nodes; L = nt.links.new
    b = next(n for n in N if n.type == "BSDF_PRINCIPLED"); out = next(n for n in N if n.type == "OUTPUT_MATERIAL")
    def nd(t, **k):
        n = N.new("ShaderNode"+t)
        for a, v in k.items(): setattr(n, a, v)
        return n
    def math_(op, a, c=None, clamp=False):
        n = nd("Math", operation=op, use_clamp=clamp)
        for i, x in enumerate((a, c)):
            if x is None: continue
            if isinstance(x, (int, float)): n.inputs[i].default_value = x
            else: L(x, n.inputs[i])
        return n.outputs[0]
    def mixc(f, a, c, bt="MIX"):
        n = nd("Mix", data_type="RGBA", blend_type=bt); s = [x for x in n.inputs if x.enabled]
        for q, x in zip(s, (f, a, c)):
            if isinstance(x, (int, float)): q.default_value = x
            elif isinstance(x, tuple): q.default_value = (*x, 1)
            else: L(x, q)
        return next(o for o in n.outputs if o.enabled)
    tc = nd("TexCoord").outputs["Object"]; uvn = nd("UVMap", uv_map="src").outputs[0]
    def tex(p, nc=False, size=None, u=False):
        t = nd("TexImage", image=img(p, nc)[0])
        if u: L(uvn, t.inputs[0]) if size is None else None
        if size is not None:
            mp = nd("Mapping"); mp.inputs["Scale"].default_value = (1/size,)*3; L(uvn if u else tc, mp.inputs[0]); L(mp.outputs[0], t.inputs[0])
            if not u: t.projection = "BOX"; t.projection_blend = .25
        return t.outputs[0]
    col = nd("Attribute", attribute_name="col").outputs["Color"]; msk = nd("SeparateColor"); L(nd("Attribute", attribute_name="msk").outputs["Color"], msk.inputs[0])
    if ph:
        d = f"{SC}/{ph}/textures/{ph}_"; dif = tex(d+"diff_2k.jpg", u=True)
        if gray: g_ = nd("RGBToBW"); L(dif, g_.inputs[0]); dif = mixc(gray, dif, g_.outputs[0])
        base = mixc(1., dif, col, "MULTIPLY")
        s = nd("SeparateColor"); arm = os.path.exists(d+"arm_2k.jpg"); L(tex(d+("arm_2k.jpg" if arm else "rough_2k.jpg"), True, u=True), s.inputs[0]); rg = s.outputs[1]; met = s.outputs[2] if arm else 0.
        rg = math_("ADD", math_("MULTIPLY", rg, rough[1]-rough[0]), rough[0]); metv = math_("MULTIPLY", met, 1.)
        nm = nd("NormalMap", uv_map="src"); L(tex(d+"nor_gl_2k.jpg", True, u=True), nm.inputs["Color"]); nm.inputs["Strength"].default_value = bump; nrm = nm.outputs[0]
    else:
        p = f"{SC}/{scan}/"; i, mean = img(p+"Diffuse.jpg"); t = tex(p+"Diffuse.jpg", size=m, u=uv)
        n1 = nd("VectorMath", operation="DIVIDE"); L(t, n1.inputs[0]); n1.inputs[1].default_value = [float(x) for x in np.maximum(mean, .01)]
        src = n1.outputs[0]
        if gray: g_ = nd("RGBToBW"); L(src, g_.inputs[0]); src = mixc(gray, src, g_.outputs[0])
        nn = mixc(detail, (1., 1., 1.), src); vm = nd("VectorMath", operation="MULTIPLY"); L(nn, vm.inputs[0]); L(col, vm.inputs[1]); base = vm.outputs[0]
        rt = tex(p+"Rough.jpg", True, size=m, u=uv); rmean = float(img(p+"Rough.jpg", True)[1][0]); bw = nd("RGBToBW"); L(rt, bw.inputs[0])
        rg = math_("ADD", math_("MULTIPLY", math_("SUBTRACT", bw.outputs[0], rmean), 2.2), (rough[0]+rough[1])/2); rg = math_("MINIMUM", math_("MAXIMUM", rg, rough[0]), rough[1]); metv = metal
        bp = nd("Bump"); hp = p+"Displacement.jpg"; bp.inputs["Strength"].default_value = bump; bp.inputs["Distance"].default_value = .0015
        L(tex(hp if os.path.exists(hp) else p+"Diffuse.jpg", True, size=m, u=uv), bp.inputs["Height"]); nrm = bp.outputs[0]
    # weathering: grime in cavities, dust settled on top, painted dirt and soot
    ao = nd("AmbientOcclusion", samples=8); ao.inputs["Distance"].default_value = .02; no = nd("TexNoise"); no.inputs["Scale"].default_value = 38; no.inputs["Detail"].default_value = 6; L(tc, no.inputs["Vector"])
    nv = math_("MULTIPLY", math_("SUBTRACT", no.outputs[0], .38), 3.2, True)
    cav = math_("MULTIPLY", math_("POWER", math_("SUBTRACT", 1., ao.outputs["AO"]), 1.3), grime*1.8)
    gr = math_("ADD", math_("MULTIPLY", cav, math_("ADD", math_("MULTIPLY", nv, .7), .45)), math_("MULTIPLY", msk.outputs[0], math_("ADD", math_("MULTIPLY", nv, .8), .2)), True)
    dirt = tex(f"{SC}/clay_plaster/Diffuse.jpg", size=.3)
    dk = mixc(.55, dirt, gcol)
    base = mixc(gr, base, dk)
    ge = nd("SeparateXYZ"); L(nd("NewGeometry").outputs["Normal"], ge.inputs[0])
    du = math_("MULTIPLY", math_("MULTIPLY", math_("MAXIMUM", ge.outputs[2], 0.), nv), dust, True)
    dl = nd("VectorMath", operation="MULTIPLY"); L(dirt, dl.inputs[0]); dl.inputs[1].default_value = (1.9, 1.95, 2.1); base = mixc(du, base, dl.outputs[0])
    so = math_("MULTIPLY", msk.outputs[1], math_("ADD", math_("MULTIPLY", nv, .5), .6), True); base = mixc(so, base, (.011, .009, .008))
    cover = math_("MAXIMUM", math_("MULTIPLY", gr, .8), math_("MAXIMUM", du, so))
    rg = math_("ADD", math_("MULTIPLY", rg, math_("SUBTRACT", 1., cover)), math_("MULTIPLY", cover, .92))
    mt = math_("MULTIPLY", metv, math_("SUBTRACT", 1., cover))
    L(base, b.inputs["Base Color"]); L(rg, b.inputs["Roughness"]); L(mt, b.inputs["Metallic"]); L(nrm, b.inputs["Normal"])
    e1 = nd("Emission"); L(base, e1.inputs[0]); cc = nd("CombineColor"); L(rg, cc.inputs[0]); L(mt, cc.inputs[1]); L(msk.outputs[2], cc.inputs[2]); e2 = nd("Emission"); L(cc.outputs[0], e2.inputs[0])
    ma["b"] = b.name; ma["e1"] = e1.name; ma["e2"] = e2.name; ma["o"] = out.name; return ma
def route(ms, k):
    for m in ms: nt = m.node_tree; nt.links.new(nt.nodes[m[k]].outputs[0], nt.nodes[m["o"]].inputs[0])

# ---------- objects ----------
import time; T0 = time.time()
def tick(s): print(f"T {time.time()-T0:6.1f} {s}", flush=True)
def strip(me):
    for n in ("col", "msk"):
        a = me.attributes.get(n)
        if a: me.attributes.remove(a)
def obj(name, parts):
    """parts: [(M, material)] -> one high-poly object"""
    m = join([p[0] for p in parts]); me = bpy.data.meshes.new(name); fs = []; mi = []
    o = 0
    for k, (p, _) in enumerate(parts):
        for f in p.f: fs += (f+o).tolist(); mi += [k]*len(f)
        o += len(p.v)
    me.from_pydata(m.v.tolist(), [], fs); me.polygons.foreach_set("material_index", mi); me.polygons.foreach_set("use_smooth", [True]*len(fs))
    for n, d in (("col", m.c), ("msk", m.m)): a = me.color_attributes.new(n, "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", np.c_[d, np.ones(len(d))].astype(np.float32).ravel())
    li = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", li); me.uv_layers.new(name="src").data.foreach_set("uv", m.uv[li].astype(np.float32).ravel())
    for _, ma in parts: me.materials.append(ma)
    me.validate(); ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); return ob
def load_ph(model, pick=None, size=None, tris=None):
    """Poly Haven model -> {object name: M}, bottom centre at the origin"""
    bpy.ops.object.select_all(action="DESELECT"); bpy.ops.import_scene.gltf(filepath=f"{SC}/{model}/{model}.gltf"); r = {}
    for o in list(bpy.context.selected_objects):
        if o.type == "MESH" and (pick is None or pick in o.name):
            me = o.data; me.transform(o.matrix_world); me.calc_loop_triangles(); n = len(me.vertices); v = np.array([x.co for x in me.vertices]); uv = me.uv_layers[0].data
            # split vertices at UV seams so UVs can be stored per vertex
            key = {}; V = []; U = []; F = []
            for t in me.loop_triangles:
                f = []
                for l in t.loops:
                    vi = me.loops[l].vertex_index; u = tuple(round(c, 6) for c in uv[l].uv); k = (vi, u)
                    if k not in key: key[k] = len(V); V.append(v[vi]); U.append(u)
                    f.append(key[k])
                F.append(f)
            V = np.array(V); V -= [*(V.min(0)+V.max(0))[:2]/2, V[:,2].min()]
            if size: V *= size/np.ptp(V, axis=0)[:2].max()
            r[o.name] = M(V, np.array(F), uv=U)
        bpy.data.objects.remove(o)
    return r
def act(o): bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
def mod(o, t, **k):
    act(o); m = o.modifiers.new(t, t)
    for a, v in k.items(): setattr(m, a, v)
    bpy.ops.object.modifier_apply(modifier=m.name)
def low(hp, tris, voxel=None, smooth=0):
    tick("low "+hp.name); lp = hp.copy(); lp.data = hp.data.copy(); lp.name = hp.name+"_lp"; bpy.context.scene.collection.objects.link(lp)
    act(lp); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.remove_doubles(threshold=1e-5); bpy.ops.object.mode_set(mode="OBJECT")
    if voxel:
        mod(lp, "REMESH", mode="VOXEL", voxel_size=voxel)
        import bmesh
        bm = bmesh.new(); bm.from_mesh(lp.data); bm.verts.ensure_lookup_table(); seen = set(); keep = []   # drop hollow inner shells and crumbs
        for v in bm.verts:
            if v in seen: continue
            st = [v]; seen.add(v); c = []
            while st:
                x = st.pop(); c.append(x)
                for e in x.link_edges:
                    y = e.other_vert(x)
                    if y not in seen: seen.add(y); st.append(y)
            keep.append(c)
        big = max(len(c) for c in keep); kill = []
        for c in keep:
            fs = {f for v in c for f in v.link_faces}; vol = sum(f.calc_center_median().dot(f.normal)*f.calc_area() for f in fs)
            if vol < 0 or len(c) < big*.02: kill += c
        bmesh.ops.delete(bm, geom=kill, context="VERTS"); bm.to_mesh(lp.data); bm.free()
        tick("islands"); 
        if smooth: mod(lp, "SMOOTH", iterations=smooth, factor=.5)
    lp.data.calc_loop_triangles(); n = len(lp.data.loop_triangles)
    if n > tris: mod(lp, "TRIANGULATE"); mod(lp, "DECIMATE", ratio=tris/n)
    mod(lp, "TRIANGULATE"); lp.data.polygons.foreach_set("use_smooth", [True]*len(lp.data.polygons)); return lp
def gpu_type(p):
    for t in ("HIP", "OPTIX", "CUDA", "ONEAPI", "METAL"):
        try: p.compute_device_type = t
        except TypeError: continue
        p.get_devices()
        if any(d.type == t for d in p.devices): print("GPU", t); return
def gpu():
    s = bpy.context.scene; s.render.engine = "CYCLES"
    try:
        p = bpy.context.preferences.addons["cycles"].preferences; gpu_type(p)
        for d in p.devices: d.use = d.type != "CPU"
        s.cycles.device = "GPU"
    except Exception as e: print("GPU off", e)
def save_tif(a, path):
    h, w = a.shape[:2]; i = bpy.data.images.new("x", w, h, alpha=True); i.colorspace_settings.name = "Non-Color"; i.alpha_mode = "CHANNEL_PACKED"
    i.pixels.foreach_set(np.ascontiguousarray(a, np.float32).ravel()); i.filepath_raw = path; i.file_format = "TIFF"; i.save()
def bake(name, pairs, col, res=2048, ang=66, emissive=False, lods=(.4, .14), gamemat="stone"):
    """pairs [(hp, lp, cage metres)], col: list of (M) convex-ish collider meshes"""
    tick("bake start"); gpu(); s = bpy.context.scene; hs = [m for h, _, _ in pairs for m in h.data.materials]
    bm_ = bpy.data.materials.new(name+"_Baked"); bm_.use_nodes = True; tn = bm_.node_tree.nodes.new("ShaderNodeTexImage"); bm_.node_tree.nodes.active = tn
    for _, l, _ in pairs:
        l.data.materials.clear(); l.data.materials.append(bm_); l.data.polygons.foreach_set("material_index", [0]*len(l.data.polygons))
        while l.data.uv_layers: l.data.uv_layers.remove(l.data.uv_layers[0])
        l.data.uv_layers.new(name="UVMap")
        strip(l.data)
    bpy.ops.object.select_all(action="DESELECT")
    for _, l, _ in pairs: l.select_set(True)
    bpy.context.view_layer.objects.active = pairs[0][1]; bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(ang), island_margin=.002, margin_method="SCALED"); bpy.ops.object.mode_set(mode="OBJECT")
    tick("uv done"); a3 = a2 = nt_ = 0
    for _, l, _ in pairs:
        l.data.calc_loop_triangles(); uv = l.data.uv_layers[0].data
        for t in l.data.loop_triangles: a3 += t.area; a2 += abs((uv[t.loops[1]].uv-uv[t.loops[0]].uv).cross(uv[t.loops[2]].uv-uv[t.loops[0]].uv))/2; nt_ += 1
    print(f"UV px/m {res*math.sqrt(a2/a3):.0f} tris {nt_}", [(l.name, len(l.data.loop_triangles)) for _, l, _ in pairs], flush=True)
    if os.environ.get("FV2_UVONLY"): os._exit(0)                                 # quick check of budget and texel density, no bake
    def run(ty, samples, sel=True):
        im = bpy.data.images.new("b", res, res, float_buffer=True); im.colorspace_settings.name = "Non-Color"; tn.image = im; s.cycles.samples = samples; r = s.render.bake; r.margin = 8; r.use_selected_to_active = sel; r.normal_space = "TANGENT"
        for k, (h, l, c) in enumerate(pairs):
            if sel: h.location.x = l.location.x = 5.*(k+1)
            r.use_clear = k == 0; r.cage_extrusion = c; r.max_ray_distance = c*2.5; bpy.ops.object.select_all(action="DESELECT"); l.select_set(True); h.select_set(sel); bpy.context.view_layer.objects.active = l
            if not sel: h.hide_render = True
            bpy.ops.object.bake(type=ty)
        for h, l, c in pairs: h.location.x = l.location.x = 0
        a = np.empty(res*res*4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im); tick(ty); return a.reshape(res, res, 4)
    route(hs, "e1"); C = run("EMIT", 12); route(hs, "e2"); R = run("EMIT", 12); route(hs, "b"); Nn = run("NORMAL", 4); A = run("AO", 24)[..., 0]
    if len(pairs) > 1:
        w = s.world or bpy.data.worlds.new("w"); s.world = w; w.light_settings.distance = .15
        for h, l, _ in pairs: h.hide_render = True
        A = A*np.clip(.35+.65*run("AO", 24, False)[..., 0]*1.15, 0, 1)
    c = np.clip(C[..., :3], 0, 1); c = np.where(c <= .0031308, c*12.92, 1.055*c**(1/2.4)-.055)
    save_tif(np.dstack([c, np.clip(R[..., 0], .06, 1)]), f"{OUT}/{name}_BCR.tif"); save_tif(np.dstack([Nn[..., 0], 1-Nn[..., 1], np.clip(R[..., 1], 0, 1), np.clip(A, .1, 1)]), f"{OUT}/{name}_NMO.tif")
    if emissive: g = np.clip(R[..., 2], 0, 1); save_tif(np.dstack([g, g, g, np.ones_like(g)]), f"{OUT}/{name}_EM.tif")
    for h, _, _ in pairs: bpy.data.objects.remove(h)
    bpy.ops.object.select_all(action="DESELECT")
    for _, l, _ in pairs: l.select_set(True)
    L0 = pairs[0][1]; bpy.context.view_layer.objects.active = L0
    if len(pairs) > 1: bpy.ops.object.join()
    export(name, L0, col, lods, gamemat); L0.data.calc_loop_triangles(); uv = L0.data.uv_layers[0].data; ar = sum(t.area for t in L0.data.loop_triangles)
    ua = sum(abs((uv[t.loops[1]].uv-uv[t.loops[0]].uv).cross(uv[t.loops[2]].uv-uv[t.loops[0]].uv))/2 for t in L0.data.loop_triangles)
    print(f"BAKED {name} tris {len(L0.data.loop_triangles)} area {ar:.2f} px/m {res*math.sqrt(ua/ar):.0f} dim {[round(x,3) for x in L0.dimensions]} col {c[C[...,3]>0].mean(0) if (C[...,3]>0).any() else 0}")
def export(name, L0, col, lods, gamemat):
    L0.name = L0.data.name = name+"_LOD0"; obs = [L0]
    for k, r in enumerate(lods):
        o = L0.copy(); o.data = L0.data.copy(); o.name = o.data.name = f"{name}_LOD{k+1}"; bpy.context.scene.collection.objects.link(o); mod(o, "DECIMATE", ratio=r); mod(o, "TRIANGULATE"); obs.append(o)
    c = obj("UTM_"+name, [(join(col), bpy.data.materials.new(gamemat))]); mod(c, "TRIANGULATE")
    while c.data.uv_layers: c.data.uv_layers.remove(c.data.uv_layers[0])
    strip(c.data)
    obs.append(c); bpy.ops.object.select_all(action="DESELECT")
    for o in obs: o.select_set(True)
    bpy.context.view_layer.objects.active = L0
    bpy.ops.export_scene.fbx(filepath=f"{OUT}/{name}.fbx", use_selection=True, object_types={"MESH"}, mesh_smooth_type="FACE", add_leaf_bones=False, bake_anim=False)
def cyl(r0, r1, z0, z1, n=12, x=0, y=0):
    a = np.arange(n)*2*math.pi/n; v = np.vstack([np.c_[np.cos(a)*r0+x, np.sin(a)*r0+y, a*0+z0], np.c_[np.cos(a)*r1+x, np.sin(a)*r1+y, a*0+z1], [[x, y, z0], [x, y, z1]]]); i = np.arange(n); j = (i+1)%n
    return M(v, [np.c_[i, j, j+n, i+n], np.vstack([np.c_[j, i, i*0+2*n], np.c_[i+n, j+n, i*0+2*n+1]])])
def box(x0, y0, z0, x1, y1, z1):
    v = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]; return M(v, np.array([(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]))
