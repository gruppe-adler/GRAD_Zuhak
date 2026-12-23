"""blender -b --factory-startup --python-exit-code 1 -P fv2_build.py -- <asset> [asset...]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fv2_lib import *
P = "Bamiyan_Food_"; pi = math.pi
# ---------- shared pieces ----------
def m_dough(n="dough", **k): return mat(n, "macro_flour", .12, **{**dict(rough=(.55, .85), bump=.35, detail=1.2, grime=.35, dust=.08, gcol=(.16, .08, .035)), **k})
def m_wet(n="wet", r=(.12, .3), **k): return mat(n, "leather_white", .1, **{**dict(rough=r, bump=.25, detail=1.3, grime=.45, dust=.05, gcol=(.05, .02, .008)), **k})
def m_tin(n="tin", **k): return mat(n, "metal_plate_02", .8, **{**dict(rough=(.28, .6), metal=1., bump=.25, detail=.75, gray=.92, grime=1.1, dust=.35), **k})
def m_clay(n="clay", sz=.32, det=.5, **k): return mat(n, "brown_mud_dry", sz, **{**dict(rough=(.6, .95), bump=.32, detail=det, gray=.55, grime=1.3, dust=.55, gcol=(.03, .02, .013)), **k})
def m_wood(n="wood", s="wood_table_worn", sz=.7, **k): return mat(n, s, sz, uv=True, **{**dict(rough=(.55, .9), bump=1., detail=1.25, grime=1.1, dust=.4), **k})
def m_tray(n="trayed", **k): return mat(n, ph="brass_pan_01", **{**dict(rough=(.22, .85), bump=.6, grime=1.1, dust=.3, gray=.62), **k})   # real tarnished pan base, see tray()
TERRA = (.36, .135, .06)
def clay_vessel(prof, seed, col=TERRA, wob=.035, soot=0, chips=5, sub=.003, segs=160, dirt_h=.03, ridge=1., cs=1.):
    """hand-thrown pot: throwing ridges, chipped rim, foot dirt, uneven firing"""
    v = lathe(prof, segs, sub, wob, seed, col); p = v.v; r = np.hypot(p[:,0], p[:,1]); n = v.normals(); top = p[:,2].max(); R = r.max()
    p += n*(ridge*(.0009*np.sin(p[:,2]*2*pi/.011+fbm(p, 12, 2, seed)*3)+.0012*fbm(p, 60, 3, seed+1)))[:, None]
    rng = np.random.default_rng(seed); chip = np.zeros(len(p)); rr = r[p[:,2] > top-.006].mean()
    for _ in range(chips):
        a = rng.uniform(0, 2*pi); c = np.array([rr*math.cos(a), rr*math.sin(a), top]); s = rng.uniform(.004, .011)*cs; d = np.linalg.norm((p-c)*[1, 1, 1.4], axis=1)+.002*cs*fbm(p, 220, 2, seed+3); k = ss(s, s*.55, d); chip = np.maximum(chip, k); p -= n*(k*s*.42)[:, None]
    fire = fbm(p, 9, 3, seed+7); v.c = v.c*(1+.28*fire[:, None])*(1-.3*ss(.15, .6, fbm(p, 16, 4, seed+9)))[:, None]; v.c = mix(v.c, np.array([.50, .27, .15]), chip*.8)
    v.m[:,0] = .75*ss(dirt_h*1.3, 0, p[:,2]+.012*fbm(p, 25, 3, seed+2))+.45*ss(.0, .45, fbm(p, 20, 4, seed+4)); stain = ss(.0, .5, fbm(p, 11, 4, seed+21)); v.c = v.c*(1-.42*stain[:, None]*[.8, 1, 1.05]); v.m[:,1] = .3*ss(.12, .55, fbm(p, 8, 4, seed+23))+soot*ss(top*.75, 0, p[:,2]+.03*fbm(p, 14, 3, seed+6))*(n[:,2] < .4); return v
def tray(R, h, seed, dent=1.):
    """hammered tin-plated tray, rolled rim, dents and food stains"""
    pr = [(0, 0), (R*.86, 0), (R*.93, h*.45), (R*.985, h*.95), (R, h), (R*1.004, h-.002), (R, h-.004), (R*.97, h*.72), (R*.925, h*.45+.0022), (R*.855, .0022), (0, .0022)]
    # the last half is the upper face: build it as outside -> rim -> inside
    pr = [(0, 0), (R*.86, 0), (R*.94, h*.45), (R*.985, h-.003), (R, h-.003), (R*1.006, h), (R, h+.002), (R*.98, h), (R*.932, h*.45+.002), (R*.855, .0022), (0, .0022)]
    v = lathe(pr, 192, .004, 0, seed); p = v.v; r = np.hypot(p[:,0], p[:,1])
    dz = .0016*fbm(p*[1,1,0], 9, 3, seed)*dent*ss(0, .05, r)+.0004*fbm(p*[1,1,0], 55, 2, seed+1); rng = np.random.default_rng(seed)
    for _ in range(5): a = rng.uniform(0, 6.28); c = R*rng.uniform(.8, 1); dd = np.hypot(p[:,0]-c*math.cos(a), p[:,1]-c*math.sin(a)); dz = dz-ss(.03, 0, dd)*rng.uniform(.001, .0035)*dent
    p[:,2] += dz-dz.min(); a = np.arctan2(p[:,1], p[:,0]); p[:, :2] *= 1+.008*dent*np.sin(2*a+seed)[:, None]
    t = fbm(p, 8, 4, seed+3); v.c = mix(np.array([.80, .78, .74]), np.array([.46, .37, .27]), ss(-.1, .5, t)); v.uv = np.array([.303, 1-.693])+np.c_[p[:,0], p[:,1]]/R*.283; v.m[:,0] = .55*ss(.05, .5, fbm(p, 13, 4, seed+5))+.6*ss(R*.80, R*.9, r)*ss(R*.99, R*.92, r)*.6
    v.m[:,1] = .35*(v.normals()[:,2] < 0); return v
def bread(L, W, seed, kind="naan"):
    """flat bread with real relief: finger grooves, blisters, thick rim; browning follows the relief"""
    rng = np.random.default_rng(seed); nb = 95 if kind == "naan" else 60; B = [(rng.uniform(-.47, .47), rng.uniform(-.47, .47), rng.uniform(.004, .017), rng.uniform(.4, 1)) for _ in range(nb)]
    def fn(x, y):
        X, Y = discmap(x, y); X = X*L; Y = Y*W; q = np.c_[X, Y, X*0+seed]
        if kind == "naan": Y = Y*(1+.16*X/L*2)
        an = np.arctan2(Y/W, X/L); s = 1+.05*fbm(np.c_[np.cos(an), np.sin(an), an*0+seed], 1.3, 3, seed); X = X*s; Y = Y*s
        e = 1-np.maximum(abs(x), abs(y))*2; rim = ss(0, .05, e)
        if kind == "naan":
            t = .0085*np.sqrt(np.clip(e/.09, 0, 1))+.0045*ss(.24, .1, e)*rim
            g = np.sin(Y*2*pi/.021+.9*fbm(q, 9, 2, seed+1)); fld = ss(.13, .22, e); t -= .0052*ss(.35, 1, g)*fld*(.7+.3*np.sin(X*2*pi/.017+seed))
        else:
            t = .0048*np.sqrt(np.clip(e/.05, 0, 1)); fold = Y > 0
        bl = np.zeros(len(X))
        for bx, by, br, bh in B: d = np.hypot(X-bx*L, Y-by*W)/br; bl = np.maximum(bl, bh*np.sqrt(np.clip(1-d*d, 0, 1))*br*.38)
        bl = bl*rim; t = t+bl+.0011*fbm(q, 45, 4, seed+2)*rim+.002*fbm(q, 14, 2, seed+3)*rim; t = np.maximum(t, .0006)
        brown = ss(-.35, .75, fbm(q, 11, 4, seed+4)*.9+bl/.0048*.75+(t-.007)/.012*(kind == "naan")-.12)
        ch = ss(.42, .95, bl/.0055+.7*fbm(q, 36, 4, seed+5)+.25*fbm(q, 7, 2, seed+6)-.05)
        if kind == "naan": c = mix(np.array([.62, .43, .235]), np.array([.40, .195, .065]), brown)
        else:
            br2 = ss(-.3, .28, fbm(q, 16, 4, seed+4)+bl/.006*.5); c = mix(np.array([.56, .36, .16]), np.array([.27, .10, .026]), br2)
            c = mix(c, np.array([.24, .20, .06]), .35*ss(0, .4, fbm(q, 22, 3, seed+11))*(1-br2))
        c = mix(c, np.array([.035, .017, .009]), ch*(.85 if kind == "naan" else .8)); c = mix(c, np.array([.74, .63, .47]), .4*ss(.1, .5, fbm(q, 19, 4, seed+8))*(1-ch)*(kind == "naan"))
        return X, Y, t, X*0, c, np.c_[.12*ss(.2, .6, fbm(q, 25, 3, seed+9)), X*0, X*0]
    return sheet(1, 1, 230, 150, fn)
def lay(m, F, x=0, y=0, a=0, soft=.028, lift=.0, stiff=0):
    """drape a flat piece over the height field"""
    m.xf(rot=(0, 0, a)); m.v[:, :2] += [x, y]; i = F.ij(m.v[:,0], m.v[:,1]); H = F.H; b = np.maximum(F.blur(soft)[i], F.blur(.006)[i]-.0015)
    if stiff:
        F.H = (H > stiff).astype(float); w = F.blur(soft); F.H = np.where(H > stiff, H, 0); g = np.maximum(F.blur(soft)/np.maximum(w, .02), 0); w = w[i]; b = np.maximum(g[i]*ss(0, .06, w)-.010*(1-ss(.0, .5, w)), (lambda: (setattr(F, 'H', H), F.blur(.005)[i])[1])()-.0015); F.H = H
    m.v[:,2] += b+lift; F.add(m); return m
def grain(L, r, n=8, k=6, bend=0.):
    b = ball(n, k); b.v = b.v[:, [2, 0, 1]]*[L/2, r, r]; s = np.sign(b.v[:,0])*np.abs(b.v[:,0]/(L/2))**.7*(L/2); b.v[:,0] = s; b.v[:,2] += bend*(b.v[:,0]/(L/2))**2; return b
def scatter(base, pos, rots, cols, scl=None, msk=None):
    """many copies of one small mesh, vectorised"""
    n = len(pos); k = len(base.v); R = np.array([Euler(r).to_matrix() for r in rots]); s = np.ones(n) if scl is None else scl
    v = np.einsum("nij,kj->nki", R, base.v)*s[:, None, None]+np.asarray(pos)[:, None]; o = np.arange(n)*k
    r = M(v.reshape(-1, 3), [(f[None]+o[:, None, None]).reshape(-1, f.shape[1]) for f in base.f]); r.c = np.repeat(np.asarray(cols), k, 0); r.m = np.repeat(np.zeros((n, 3)) if msk is None else msk, k, 0); return r
def lump(dims, seed, rough=.22, n=40, r=26):
    b = ball(n, r); p = b.v; d = np.sign(p)*np.abs(p)**.72; b.v = d*(1+rough*fbm(p+seed*3.1, 1.7, 4, seed))[:, None]*np.array(dims)/2; return b
def meat(dims, seed, char=.5):
    b = lump(dims, seed, .34); q = b.v; fib = fbm(q*[1, 5, 5]+seed, 90, 3, seed); b.v += b.normals()*(.0017*fib+.0012*fbm(q, 200, 3, seed+1))[:, None]
    t = fbm(q+seed, 55, 4, seed+2); b.c = mix(np.array([.070, .021, .008]), np.array([.215, .078, .026]), ss(-.35, .45, fib+t*.6)); b.c = mix(b.c, np.array([.40, .23, .09]), .6*ss(.34, .6, fbm(q+seed, 28, 3, seed+3)))
    k = char*1.5*ss(-.12, .32, fbm(q+seed, 42, 4, seed+4)+.4*b.normals()[:,2]*0); b.c = mix(b.c, np.array([.014, .009, .007]), np.minimum(k, 1)); return b
def raisin(seed, dark=True):
    b = ball(18, 12); p = b.v; w = np.abs(fbm(p*[.7, 1, 1]+seed*5, 2.6, 3, seed)); b.v = p*(1-.42*ss(.22, 0, w))[:, None]*[.0062, .0042, .0036]
    b.c[:] = (.045, .016, .010) if dark else (.36, .19, .045); b.c *= (.6+1.1*ss(0, .3, w))[:, None]; return b
def flakes(n, rng, xy, F, size=(.0025, .006), col=(.10, .13, .035)):
    b = M([(-.5, -.3, 0), (.1, -.42, .1), (.5, 0, 0), (.05, .4, .1), (-.5, .25, .05), (-.02, 0, .16)], np.array([(0,1,5),(1,2,5),(2,3,5),(3,4,5),(4,0,5),(1,0,5),(2,1,5),(3,2,5),(4,3,5),(0,4,5)]))
    z = F.at(xy[:,0], xy[:,1]); return scatter(b, np.c_[xy, z+.0004], np.c_[rng.uniform(-.5, .5, (n, 2)), rng.uniform(0, 6.3, n)], np.array(col)*rng.uniform(.4, 1.6, (n, 1)), rng.uniform(*size, n))
def pool(F, R, level, thick, seed, col, thr=0., f=16, sz=.0022, cx=0, cy=0, edge=.12):
    """sauce that lies over what is under it: surface where the mask is positive, rounded meniscus at the edge"""
    B = F.blur(.009); g = np.arange(-R, R, sz); X, Y = np.meshgrid(g, g, indexing="ij"); q = np.c_[X.ravel(), Y.ravel(), 0*X.ravel()]; r = np.hypot(q[:,0], q[:,1])/R
    k = fbm(q, f, 4, seed)-thr-ss(.55, 1., r)*1.2; h = B[F.ij(q[:,0]+cx, q[:,1]+cy)]; H = F.H[F.ij(q[:,0]+cx, q[:,1]+cy)]; z = np.minimum(np.maximum(h, H*.6+h*.4), 9)+thick*np.sqrt(np.clip(k/edge, 0, 1))+.0004*fbm(q, 70, 2, seed+1)*ss(0, .1, k)-.004*ss(0, -.05, k)
    n = len(g); i, j = np.meshgrid(np.arange(n-1), np.arange(n-1), indexing="ij"); a = (i*n+j).ravel(); fq = np.stack([a, a+n, a+n+1, a+1], -1); ok = (k[fq] > -.03).any(1); fq = fq[ok]; u, inv = np.unique(fq, return_inverse=True)
    m = M(np.c_[q[u, 0]+cx, q[u, 1]+cy, z[u]], inv.reshape(-1, 4), col); m.c *= (1+.12*fbm(q[u], 40, 3, seed+2))[:, None]; m.k = k[u]; F.add(m); return m
def cloth(name, W, H, scan, tile, col, seed, tint2=None):
    """worn cloth lying on the ground: soft folds, turned corners, wavy hem, stains"""
    def fn(x, y):
        X = x*W; Y = y*H; q = np.c_[X, Y, X*0+seed]; e = .5-np.maximum(abs(x), abs(y)); X = X+.012*fbm(q, 5, 3, seed); Y = Y+.012*fbm(q+9, 5, 3, seed+1)
        w1 = fbm(q*[1, .35, 1], 7, 3, seed+2); w2 = fbm(q*[.4, 1, 1], 6, 3, seed+3); z = .0105*ss(.25, 0, abs(w1))*ss(-.2, .4, fbm(q, 3, 2, seed+4))+.008*ss(.2, 0, abs(w2))*ss(0, .4, fbm(q, 3, 2, seed+8)); z += .006*ss(.09, 0, e)*(1+fbm(q, 15, 2, seed+5)); z *= .15+.85*ss(.22, .42, np.maximum(abs(x), abs(y))); z += .0016*np.exp(-(X/.004)**2)+.0016*np.exp(-(Y/.004)**2)
        s = ss(.12, .5, fbm(q, 7, 4, seed+6)); c = np.asarray(col)*(1-.25*s[:, None])*(1+.12*fbm(q, 4, 3, seed+7))[:, None]; ol = ss(.3, .42, fbm(q, 12, 3, seed+10)); c = mix(c, c*[.45, .36, .25], ol); return X, Y, z+.0018, z, c, np.c_[.10+.55*s*.7+.3*ss(.03, 0, e), 0*X, 0*X]
    hp = obj(name, [(sheet(1, 1, 200, 170, fn), mat("cloth", scan, tile, uv=False, rough=(.8, .97), bump=.8, grime=.5, dust=.3, gray=.92))]); return hp, low(hp, 1700), .005
def bowl_inside(prof_r, z0, depth): return lambda X, Y: z0+depth*np.clip(np.hypot(X, Y)/prof_r, 0, 1.3)**2.4

# ---------- dishes ----------
def ashak(n):
    rng = np.random.default_rng(3); R = .165; pr = [(0, .006), (.055, .006), (.058, 0), (.072, 0), (.075, .010), (.125, .040), (.158, .078), (R, .092), (R-.003, .096), (R-.009, .094), (.146, .076), (.115, .045), (.07, .020), (0, .016)]
    b = clay_vessel(pr, 11, (.40, .17, .075)); rr = np.hypot(b.v[:,0], b.v[:,1]); inn = (b.normals()[:,2] > .2)&(b.v[:,2] > .017); b.c = mix(b.c, np.array([.50, .30, .13]), .75*inn); sm = ss(.0, .4, fbm(b.v, 26, 4, 5))*inn*ss(.08, .05, b.v[:,2]*0+abs(b.v[:,2]-.08)); b.c = mix(b.c, np.array([.30, .075, .02]), sm*.7)
    F = Field(.2, .0015, bowl_inside(.15, .016, .075)); D = []
    k = 0
    for ring, cnt, rad in ((0, 12, .112), (1, 9, .078), (2, 7, .088), (2, 5, .045), (3, 3, .02)):
        for i in range(cnt):
            a = i*2*pi/cnt+ring*.5+rng.uniform(-.2, .2); D.append(ashak_piece(k, rng)); lay(D[-1], F, rad*math.cos(a), rad*math.sin(a), a+pi/2+rng.uniform(-.6, .6), .012); k += 1
    y = pool(F, .135, 0, .0055, 21, (.73, .68, .56), -.16, 17); s = pool(F, .098, 0, .0052, 22, (.235, .042, .008), .0, 21); s.c = mix(s.c, np.array([.34, .10, .014]), ss(.1, 0, s.k))
    N_ = 620; xy = rng.normal(0, .036, (N_, 2)); L = [scatter(lump((1, .8, .7), t, .5, 9, 7), np.c_[xy[t::4], F.at(xy[t::4, 0], xy[t::4, 1])+.0012], rng.uniform(0, 6, (len(xy[t::4]), 3)), np.array([.14, .048, .02])*rng.uniform(.5, 1.7, (len(xy[t::4]), 1)), rng.uniform(.003, .0068, len(xy[t::4]))) for t in range(4)]
    mi = flakes(330, rng, rng.normal(0, .046, (330, 2)), F)
    food = obj("food", [(join(D), m_dough(rough=(.25, .5))), (y, m_wet("yog", (.18, .36))), (s, m_wet("sauce", (.08, .22))), (join(L), m_wet("mince", (.25, .5), grime=.8)), (mi, m_wet("mint", (.7, .9)))])
    v = obj("bowl", [(b, m_clay(rough=(.28, .7), bump=.5))]); bake(n, [(food, low(food, 4200, .0022, 1), .006), (v, low(v, 1700), .003)], [cyl(.075, .165, 0, .095, 14)], lods=LO)
def ashak_piece(k, rng):
    L = .066; W = .040
    def fn(x, y):
        X, Y = discmap(x, y); X = X*L; Y = Y*W; e = 1-np.maximum(abs(x), abs(y))*2; q = np.c_[X, Y, X*0+k]; Y = Y+.9*X*X/L*(1 if k % 2 else -1); b = ss(.22, .6, e); t = .0016+.0095*b*(1+.35*fbm(q, 60, 3, k)); cr = np.sin(np.arctan2(y, x)*34)*ss(.24, .1, e)*ss(0, .05, e); t += .0007*cr
        c = mix(np.array([.70, .58, .38]), np.array([.33, .36, .14]), .55*ss(-.1, .5, fbm(q, 75, 3, k+4))*b); return X, Y, t, X*0, c, np.zeros((len(X), 3))
    return sheet(1, 1, 64, 40, fn)
def bolani(n):
    F = Field(.35, .002, lambda X, Y: 0*X+.0035); T = tray(.28, .026, 31); D = []
    for i, (x, y, a) in enumerate(((-.05, -.05, .3), (.055, .055, 2.6), (-.02, .03, 1.5), (.02, -.03, 3.9), (-.035, .015, .9))):
        b = bread(.30, .30, 40+i, "bolani"); b.v[:,1] = np.where(b.v[:,1] > 0, b.v[:,1], b.v[:,1]*.06); b.v[:,1] -= .065; e = b.v[:,2] > 1e-9; b.v[:,2] *= 1.7; D.append(lay(b, F, x, y, a, .022, stiff=.0045 if i else 0))
    rng = np.random.default_rng(5); xy = rng.uniform(-.24, .24, (260, 2)); xy = xy[np.hypot(*xy.T) < .235]; cr = scatter(lump((1, .7, .45), 2, .5, 8, 6), np.c_[xy, F.at(*xy.T)+.0006], rng.uniform(0, 6, (len(xy), 3)), np.array([.30, .13, .04])*rng.uniform(.3, 1.6, (len(xy), 1)), rng.uniform(.0012, .005, len(xy)))
    f = obj("food", [(join(D), m_dough(rough=(.32, .7), bump=.6)), (cr, m_dough("crumb"))]); t = obj("tray", [(T, m_tray())]); bake(n, [(f, low(f, 4600, .0022, 1), .005), (t, low(t, 1500), .004)], [cyl(.25, .28, 0, .035, 16)], lods=LO)
def nutbowl(kind, i, x, y, ph):
    rng = np.random.default_rng(70+i); pr = [(0, .005), (.04, .004), (.046, 0), (.056, 0), (.06, .008), (.088, .032), (.104, .060), (.106, .066), (.102, .067), (.097, .060), (.082, .034), (.05, .016), (0, .013)]
    v = clay_vessel(pr, 80+i, [(.33, .13, .06), (.24, .115, .06), (.42, .20, .10), (.20, .10, .055)][i], .05, chips=4)
    ins = lambda X, Y: np.interp(np.hypot(X, Y), [0, .05, .082, .097, .102], [.013, .016, .034, .060, .067])   # the real inner wall of 'pr'
    F = Field(.13, .0012, ins); D = []; LP = []; cnt = {"almond": 330, "raisin": 900, "apricot": 85, "walnut": 44}[kind]
    for k in range(cnt):
        s = rng.uniform(.82, 1.15); x_, y_ = F.lowest(rng, .083, .006 if kind in ('almond', 'raisin') else .013)
        if kind == "almond":
            b = ball(20, 14); p = b.v; w = 1-.42*p[:,0]; rid = np.abs(np.sin(np.arctan2(p[:,1], p[:,2])*9+2*fbm(p, 2, 2, k))); b.v = np.c_[p[:,0]*.0118, p[:,1]*w*.0071, p[:,2]*w*.0043]*(1-.05*rid[:, None]*(1-abs(p[:, :1]))); b.c = np.array([.21, .078, .026])*rng.uniform(.65, 1.35)*(.72+.5*rid[:, None]); b.c = mix(b.c, np.array([.50, .34, .20]), .8*(rng.random() < .12)*ss(-.1, .1, fbm(p+k, 1.5, 2, k)))
        elif kind == "raisin": b = raisin(k, rng.random() < .72); s *= 1.12
        elif kind == "apricot":
            b = ball(34, 20); p = b.v; w = np.abs(fbm(p+k*2, 2.2, 4, k)); lp = ball(9, 5); lp.v = lp.v*[.0180, .0151, .0060]; b.v = p*(1-.3*ss(.18, 0, w))[:, None]*[.0185, .0155, .0062]; b.v[:,2] -= .0045*np.exp(-(np.hypot(p[:,0], p[:,1])/.45)**2)*np.sign(p[:,2]); b.c = mix(np.array([.16, .045, .010]), np.array([.50, .17, .025]), ss(0, .25, w))*rng.uniform(.55, 1.2)
        else:
            b = ball(48, 32); p = b.v; w = np.abs(fbm(p*[1, 1, .6]+k*2, 3.2, 4, k)); lp = ball(10, 7); lp.v = lp.v*[.0166, .0159, .0186]; b.v = p*(1-.17*ss(.2, 0, w)+.05*ss(.12, .02, abs(p[:,1])))[:, None]*[.0165, .0158, .0185]; b.c = mix(np.array([.13, .062, .028]), np.array([.40, .235, .12]), ss(.0, .3, w))*rng.uniform(.7, 1.2)
        ro = (rng.uniform(-.5, .5), rng.uniform(-.5, .5), rng.uniform(0, 6.3)) if kind != "walnut" else rng.uniform(0, 6, 3); b.xf(rot=ro, sc=s); o_ = b.v[0].copy(); D.append(F.drop(b, x_, y_, .0012, 80))
        if kind in ("apricot", "walnut"): LP.append(lp.xf(rot=ro, sc=s).xf(b.v[0]-o_))
    if LP: lo_ = seen(join(LP)); return join(D).xf((x, y, 0)), v.xf((x, y, 0)), lo_.xf((x, y, 0))   # big pieces: a body each
    lo_ = pile_low(F, 0, 0, .0022 if kind in ('almond', 'raisin') else .0012, ins); back = lo_.copy(); f = join(D)
    from mathutils.kdtree import KDTree                                          # dark backing right behind the skin: rays that slip between the pieces hit fruit, not nothing
    pv = f.v[::7]; pc = f.c[::7]; kd = KDTree(len(pv)); [kd.insert(q, i_) for i_, q in enumerate(pv)]; kd.balance(); back.c = pc[[kd.find(q)[1] for q in back.v]]*.4; back.v = back.v-back.normals()*.0035
    f = join([f, back]).xf((x, y, 0)); v.xf((x, y, 0)); lo_.xf((x, y, 0)); return f, v, lo_
def seen(m):
    """drop the faces nobody can see from above: no escape in any upward direction"""
    from mathutils.bvhtree import BVHTree; from mathutils import Vector
    P = [tuple(int(i) for i in q) for f in m.f for q in f]; t = BVHTree.FromPolygons([tuple(v) for v in m.v], P); dirs = [Vector((math.cos(a)*math.cos(e), math.sin(a)*math.cos(e), math.sin(e))) for e in (.25, .6, 1.0, 1.4) for a in np.arange(8)*pi/4+e]; out = []
    for f in m.f:
        k = []
        for q in f: v = m.v[q]; n = Vector(np.cross(v[1]-v[0], v[-1]-v[0])).normalized(); c = Vector(v.mean(0))+n*.0004; k.append(sum(n.dot(u) > .05 and t.ray_cast(c, u)[0] is None for u in dirs) >= 2)
        out.append(f[np.array(k)])
    used = np.unique(np.concatenate([f.ravel() for f in out])); mp = np.zeros(len(m.v), int); mp[used] = np.arange(len(used)); return M(m.v[used], [mp[f] for f in out if len(f)])
def pile_low(F, cx, cy, blur, floor, res=.0021):
    """low-poly skin of a pile, taken from its height field: no hidden faces, one clean UV island"""
    g = np.arange(-.1, .1, res); X, Y = np.meshgrid(g, g, indexing="ij"); X = X.ravel(); Y = Y.ravel(); H = F.blur(blur)[F.ij(X, Y)]; k = (H-Field(F.R, F.res, floor).blur(blur)[F.ij(X, Y)] > .0015) & (np.hypot(X, Y) < .092); n = len(g)
    i, j = np.meshgrid(np.arange(n-1), np.arange(n-1), indexing="ij"); a = (i*n+j).ravel(); q = np.stack([a, a+n, a+n+1, a+1], -1); q = q[k[q].sum(1) >= 2]; u, inv = np.unique(q, return_inverse=True); z = np.where(k[u], H[u], np.minimum(H[u], floor(X[u], Y[u])-.004))   # rim goes under the bowl surface
    return M(np.c_[X[u]+cx, Y[u]+cy, z], inv.reshape(-1, 4))
def nuts(n):
    prs = []; c = []; mats = dict(almond=dict(r=(.5, .75)), raisin=dict(r=(.3, .6)), apricot=dict(r=(.3, .6)), walnut=dict(r=(.6, .85)))
    for i, (k, x, y) in enumerate((("almond", -.125, -.115), ("raisin", .118, -.105), ("apricot", -.105, .118), ("walnut", .128, .122))):
        f, v, lo_ = nutbowl(k, i, x, y, None); fo = obj("f_"+k, [(f, m_wet("m_"+k, mats[k]["r"], dust=.16, grime=.55))]); vo = obj("v_"+k, [(v, m_clay("c_"+k, sz=.18, det=.35))]); ho = obj("l_"+k, [(lo_, m_wet("tmp"+k))]); prs += [(fo, low(ho, 2600 if k in ('almond', 'raisin') else 3400), .007 if k in ('almond', 'raisin') else .0035), (vo, low(vo, 750), .003)]; c.append(cyl(.056, .106, 0, .075, 10, x, y))
    for o in [o for o in bpy.data.objects if o.name.startswith('l_') and not o.name.endswith('_lp')]: bpy.data.objects.remove(o)
    bake(n, prs, c, lods=LO, ang=80)
def kabuli(n):
    rng = np.random.default_rng(9); R = .27; T = tray(R, .030, 51); T.v[:, 0] *= 1.22
    hf = lambda X, Y: .0035+np.maximum(0, .105*(1-ss(0, 1.1, np.hypot(X/.235, Y/.19))))*(1+.22*fbm(np.c_[X.ravel(), Y.ravel(), 0*X.ravel()], 14, 3, 4).reshape(X.shape))
    F = Field(.36, .002, hf); g = []; MT = []
    for i, (x, y, a) in enumerate(((-.05, .015, .4), (.045, -.035, 1.5), (.03, .058, 2.4), (-.085, -.055, 3), (.12, .02, .8))): m = meat((.068, .050, .036), 60+i, .22); m.xf(rot=(rng.uniform(-.3, .3), rng.uniform(-.3, .3), a)); MT.append(F.drop(m, x, y, .012, 60))
    under = sheet(1, 1, 200, 160, lambda x, y: (lambda X, Y: (X, Y, hf(X, Y)-.0012, X*0+.001, np.tile([.40, .22, .085], (len(X), 1)), np.zeros((len(X), 3))))(*(lambda u: (u[0]*.50, u[1]*.405))(discmap(x, y))))
    N_ = 30000; r = np.sqrt(rng.uniform(0, 1, N_*2)); a = rng.uniform(0, 6.28, N_*2); xy = np.c_[r*np.cos(a)*.245, r*np.sin(a)*.197][:N_]; far = rng.random(N_) < .03; xy[far] *= 1.12; z = hf(xy[:,0], xy[:,1])
    e = .003; sx = (hf(xy[:,0]+e, xy[:,1])-z)/e; sy = (hf(xy[:,0], xy[:,1]+e)-z)/e; bc = mix(np.array([.66, .47, .245]), np.array([.40, .20, .07]), rng.uniform(0, 1, N_)**1.5); rice = scatter(grain(.0078, .00135, 6, 6, .0004), np.c_[xy, z+rng.uniform(0, .0022, N_)], np.c_[np.arctan(sy)+rng.normal(0, .35, N_), -np.arctan(sx)+rng.normal(0, .35, N_), rng.uniform(0, 6.3, N_)], bc, rng.uniform(.8, 1.2, N_)); F.add(rice)
    K = []
    for i in range(170):
        q = rng.normal(0, 1, 2)*[.085, .066]; c = grain(rng.uniform(.03, .055), .0015, 6, 14, rng.uniform(-.008, .008)); c.v[:,1] *= .8; c.v[:,1] += .004*np.sin(c.v[:,0]*rng.uniform(60, 160)); c.c[:] = np.array([.52, .125, .012])*rng.uniform(.45, 1.1); c.xf(rot=(rng.uniform(-.2, .2), rng.uniform(-.25, .25), rng.uniform(0, 6))); K.append(F.drop(c, *q, .001, 70))
    Z = []
    for i in range(130): cand = rng.normal(0, 1, (7, 2))*[.10, .08]; q = cand[np.argmin([max(F.at(c[0]+u, c[1]+w) for u in (-.005, 0, .005) for w in (-.005, 0, .005))-hf(np.array([c[0]]), np.array([c[1]]))[0] for c in cand])]; b = raisin(i, rng.random() < .8).xf(rot=(rng.uniform(-.4, .4), rng.uniform(-.4, .4), rng.uniform(0, 6)), sc=rng.uniform(1., 1.45)); Z.append(F.drop(b, *q, .0015, 70))
    f = obj("food", [(under, m_wet("u", (.4, .7))), (rice, m_wet("rice", (.3, .5), grime=.3)), (join(K), m_wet("carrot", (.18, .4))), (join(Z), m_wet("rais", (.25, .5))), (join(MT), mat("meat", "brown_leather", .16, rough=(.2, .5), bump=.7, detail=1.6, grime=.6, dust=0, gcol=(.05, .018, .006)))]); t = obj("tray", [(T, m_tray(gray=.8))])
    bake(n, [(f, low(f, 8500, .0019, 1), .006), (t, low(t, 1500), .004)], [cyl(.24, .30, 0, .03, 14), cyl(.22, .06, .028, .10, 12)], lods=LO)
def mantu_piece(k, rng):
    b = ball(72, 40); p = b.v; a = np.arctan2(p[:,1], p[:,0]); z = p[:,2]; r = np.hypot(p[:,0], p[:,1]); up = ss(.0, .9, z); pl = np.sin(a*8+k)*.5+.5; R = r*(1-.20*pl*up)*(1+.05*fbm(p+k, 1.7, 3, k)); sq = 1+.10*np.cos(4*a+k)*ss(-.6, .3, z); q = np.c_[np.cos(a)*R*sq*.031, np.sin(a)*R*sq*.031, np.where(z < 0, z*.55, z)*.019+.0105+.008*np.exp(-(r/.2)**2)*(z > 0)*(1+.4*np.sin(a*4+k))]
    t = fbm(q+k, 60, 3, k); b.v = q; b.c = mix(np.array([.62, .465, .265]), np.array([.36, .185, .08]), .75*ss(-.1, .45, t+.25*(1-up)-.1)); b.c *= (1-.22*pl*up)[:, None]; return b
def mantu(n):
    rng = np.random.default_rng(12); H = .15; pr = [(0, .001), (.155, 0), (.175, .008), (.183, .03), (.187, H-.01), (.196, H-.004), (.204, H), (.203, H+.003), (.19, H+.001), (.183, H-.01), (.180, H-.052), (.176, H-.055), (0, H-.055)]
    v = lathe(pr, 200, .004, 0, 7); p = v.v; r = np.hypot(p[:,0], p[:,1]); nn = v.normals(); d = np.zeros(len(p))
    for _ in range(15): a = rng.uniform(0, 6.28); z = rng.uniform(.02, .14); c = np.array([.185*math.cos(a), .185*math.sin(a), z]); d += ss(rng.uniform(.018, .045), 0, np.linalg.norm(p-c, axis=1))*rng.uniform(.001, .0045)*(r > .17)
    p[:, :2] -= (p[:, :2]/np.maximum(r, 1e-3)[:, None])*d[:, None]; p[:, :2] *= 1+.012*np.sin(2*np.arctan2(p[:,1], p[:,0]))[:, None]; p[:,2] += .0009*fbm(p, 11, 3, 4)*ss(0, .02, p[:,2]); out = (r > .15)
    v.c = mix(np.array([.50, .48, .44]), np.array([.27, .23, .18]), ss(-.2, .4, fbm(p, 9, 4, 3))); v.m[:,1] = 1.*ss(.12, .01, p[:,2]+.05*fbm(p*[1, 1, .4], 13, 4, 6))*(nn[:,2] < .5)*out+(p[:,2] < .004); v.m[:,0] = .75*ss(.0, .4, fbm(p*[1, 1, .25], 24, 4, 8))*out+.25
    holes = [];                                                                   # perforated steaming tray
    for i in range(1, 9):
        for j in range(i*6): a = 2*pi*j/(i*6); c = cyl(.0032, .0032, H-.0552, H-.0544, 9, .02*i*math.cos(a), .02*i*math.sin(a)); c.c[:] = (.012, .01, .009); c.m[:,1] = 1; holes.append(c)
    F = Field(.2, .0015, lambda X, Y: 0*X+H-.055); D = []; k = 0
    for cnt, rad in ((12, .138), (8, .083), (3, .030), (7, .108), (3, .045)):
        for i in range(cnt):
            if k in (4, 26): k += 1; continue
            a = i*2*pi/cnt+rad*20; b = mantu_piece(k, rng).xf(rot=(rng.uniform(-.16, .16), rng.uniform(-.16, .16), rng.uniform(0, 6)), sc=rng.uniform(.92, 1.1)); D.append(F.drop(b, rad*math.cos(a)+rng.uniform(-.004, .004), rad*math.sin(a), .004, 55)); k += 1
    y = pool(F, .15, 0, .0045, 77, (.72, .67, .55), -.17, 15); s = pool(F, .125, 0, .0042, 78, (.22, .036, .007), -.04, 19); xy = rng.normal(0, .048, (420, 2)); L = scatter(lump((1, .8, .7), 3, .5, 9, 7), np.c_[xy, F.at(*xy.T)+.001], rng.uniform(0, 6, (420, 3)), np.array([.14, .05, .02])*rng.uniform(.5, 1.7, (420, 1)), rng.uniform(.003, .0065, 420))
    f = obj("food", [(join(D), m_dough(rough=(.24, .5), bump=.2)), (y, m_wet("yog", (.18, .36))), (s, m_wet("sauce", (.08, .22))), (L, m_wet("mince", (.25, .5))), (flakes(300, rng, rng.normal(0, .058, (300, 2)), F), m_wet("mint", (.7, .9)))])
    hd = []                                                                        # riveted bail lugs
    for sx in (-1, 1):
        a = np.linspace(0, pi, 24); pth = np.c_[sx*(.186+.026*np.sin(a)), -.036*np.cos(a), .108+.012*np.sin(a)]; hd.append(tube(pth, .0042, 10)); hd[-1].c[:] = (.33, .30, .26); hd[-1].m[:,0] = .5
        for q in (-.036, .036): b = ball(12, 8).xf((sx*.187, q, .108), sc=.0075); b.c[:] = (.4, .37, .33); hd.append(b)
    po = obj("pot", [(join([v]+hd+holes), m_tin(rough=(.34, .66)))]); bake(n, [(f, low(f, 4800, .0024, 1), .006), (po, low(po, 3000), .004)], [cyl(.18, .203, 0, H+.01, 14)], lods=LO)
def tube(path, r, n=10):
    p = np.asarray(path, float); k = len(p); t = np.gradient(p, axis=0); t /= np.linalg.norm(t, axis=1)[:, None]; u = np.cross(t, [.13, .21, .97]); u /= np.linalg.norm(u, axis=1)[:, None]; w = np.cross(t, u); a = np.arange(n)*2*pi/n; r = np.broadcast_to(r, (k,))
    v = (p[:, None]+r[:, None, None]*(np.cos(a)[None, :, None]*u[:, None]+np.sin(a)[None, :, None]*w[:, None])).reshape(-1, 3); i, j = np.meshgrid(np.arange(k-1), np.arange(n), indexing="ij"); A = i*n+j; B = i*n+(j+1)%n; L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; v = np.vstack([v, p[:1], p[-1:]]); jj = np.arange(n); j2 = (jj+1)%n
    return M(v, [np.stack([A, B, B+n, A+n], -1).reshape(-1, 4), np.vstack([np.c_[j2, jj, jj*0+k*n], np.c_[jj+(k-1)*n, j2+(k-1)*n, jj*0+k*n+1]])], uv=np.vstack([np.c_[np.repeat(L, n), np.tile(a*r.mean(), k)], [[0, 0], [L[-1], 0]]]))
def watermelon(s, seed, L=1.12):
    b = ball(220, 130); p = b.v; a = np.arctan2(p[:,1], p[:,0]); z = p[:,2]; v = p*[1, 1, L]*s*(1+.022*fbm(p, 1.6, 3, seed)+.012*np.cos(a*10)*(1-z*z)*.35)[:, None]; v[:,2] -= .035*s*np.exp(-((1-abs(z))/.02))*np.sign(z)
    w = a*10/(2*pi)+(.22*fbm(p, 5, 4, seed)+.16*fbm(p*[1, 1, 2], 14, 4, seed+1)); d = np.abs((w % 1)-.5)*2; st = ss(.38, .60, d+.22*fbm(p, 22, 4, seed+2)); vein = ss(.10, 0, np.abs(fbm(p, 13, 4, seed+3)))*.5
    c = mix(np.array([.175, .235, .075]), np.array([.022, .052, .014]), np.maximum(st, vein*.55)); g = ss(.86, .96, p@np.array([.55, -.6, -.58])+.05*fbm(p, 8, 3, seed)); c = mix(c, np.array([.50, .38, .13]), g*.85); sc = ss(.25, .36, fbm(p*[1, 1, .25], 24, 4, seed+5)); c = mix(c, np.array([.30, .22, .12]), sc*.75)
    b.v = v; b.c = c; b.m[:,0] = .75*ss(.0, .5, fbm(p, 5, 4, seed+6))+.3*g; return b
def melon(s, seed, L=1.35):
    b = ball(260, 170); p = b.v; w1 = np.abs(fbm(p, 9, 3, seed)); w2 = np.abs(fbm(p+7, 12, 3, seed+1)); net = np.maximum(ss(.055, .0, w1), ss(.05, 0, w2)); a = np.arctan2(p[:,1], p[:,0]); rib = np.cos(a*9)*(1-p[:,2]**2); b.v = p*[1, 1, L]*s*(1+.02*fbm(p, 1.5, 3, seed)+.012*rib+.011*net)[:, None]
    c = mix(np.array([.47, .30, .065]), np.array([.32, .27, .07]), ss(-.3, .4, fbm(p, 3, 3, seed+2)-.3*rib)); b.c = mix(c, np.array([.60, .50, .33]), net); b.c = mix(b.c, np.array([.16, .085, .03]), .8*ss(.35, .5, fbm(p, 7, 4, seed+4))); b.m[:,0] = .7*ss(0, .5, fbm(p, 4, 4, seed+6)); return b
def melons(n):
    w = list(load_ph("wooden_bowl_01", size=.66).values())[0]; w.c[:] = (.85, .8, .75); w.m[:,0] = .5*ss(.05, .5, fbm(w.v, 9, 4, 3)); pr = []; z0 = .05
    F = Field(.36, .003, None); rr = np.hypot(w.v[:,0], w.v[:,1]); 
    up = w.copy(); i = F.ij(up.v[:,0], up.v[:,1]); nz = up.normals()[:,2]; ok = nz > .3; g = np.full(F.H.shape, np.nan); g[i[0][ok], i[1][ok]] = up.v[ok, 2]
    from numpy.polynomial import polynomial as PP
    c = np.polyfit(rr[ok]**2, up.v[ok, 2], 2); F.H = np.clip(np.polyval(c, F.X**2+F.Y**2), 0, .3); lo = []
    A = [("w1", watermelon(.105, 3), (.095, .055), (1.35, .2, .3)), ("w2", watermelon(.094, 9), (-.085, .10), (1.5, .5, 2.2)), ("m1", melon(.082, 5), (-.045, -.105), (1.45, .15, 1.2))]
    # rest each melon on the bowl: raise until no surface point is below the bowl, then push apart horizontally if they meet
    prs = []; cc = []
    pos = [(x, y) for _, _, (x, y), _ in A]
    for k, (nm, m, (x, y), rot) in enumerate(A):
        m.xf(rot=rot); m.v[:, :2] += [x, y]; i = F.ij(m.v[:,0], m.v[:,1]); m.v[:,2] += np.percentile((F.H[i]-m.v[:,2])[m.v[:,2] < 0], 99.5)-.002
        ma = mat("m"+nm, "leather_white", .12, rough=(.22, .5) if nm[0] == "w" else (.5, .8), bump=.12 if nm[0] == "w" else .4, detail=1.2, grime=.6, dust=.55); o = obj(nm, [(m, ma)]); prs.append((o, low(o, 1900), .006)); c0 = m.v.mean(0); cc.append(c0); print("melon", nm, c0, np.ptp(m.v, axis=0))
    for a in range(3):
        for b in range(a): print("gap", a, b, np.linalg.norm(cc[a]-cc[b]))
    o = obj("bowl", [(w, mat("mb", ph="wooden_bowl_01", rough=(.45, 1.), bump=1., grime=.8, dust=.55))]); prs.append((o, low(o, 3200), .004)); bake(n, prs, [cyl(.14, .32, 0, .17, 12), cyl(.2, .1, .15, .27, 10)], lods=LO)
def naan(n):
    rng = np.random.default_rng(2); F = Field(.4, .002); D = []
    for i in range(7): D.append(lay(bread(.44*rng.uniform(.93, 1.05), .255*rng.uniform(.93, 1.05), 200+i), F, rng.uniform(-.032, .032), rng.uniform(-.024, .024), rng.uniform(-.3, .3)+(pi if i % 2 else 0), .03, stiff=.002 if i else 0))
    t = D[-1]; N_ = 420; k = rng.choice(230*150, N_); k = k[np.hypot(D[-1].v[k,0]/.22, D[-1].v[k,1]/.125) < .85]; sd = scatter(grain(.0032, .0008, 6, 5), t.v[k]+[0, 0, .0005], np.c_[rng.uniform(-.3, .3, (len(k), 2)), rng.uniform(0, 6, len(k))], np.where(rng.random((len(k), 1)) < .55, [[.012, .010, .010]], [[.52, .38, .21]]))
    # one torn-off corner, crumbs beside it
    f = obj("food", [(join(D), m_dough(rough=(.6, .92), bump=.8, detail=1.5, dust=.12)), (sd, m_dough("seed"))]); bake(n, [(f, low(f, 7600), .003)], [cyl(.17, .2, 0, .10, 12)], lods=LO)
def tea(n): t = obj("tray", [(tray(.27, .024, 91, 1.4), m_tray(gray=.35, grime=1.3))]); bake(n, [(t, low(t, 1800), .004)], [cyl(.24, .27, 0, .022, 16)], lods=LO)
def yogurt(n):
    pr = [(0, .004), (.07, .004), (.078, 0), (.09, .002), (.125, .07), (.142, .14), (.132, .205), (.112, .235), (.118, .252), (.121, .259), (.114, .262), (.105, .250), (.101, .236), (.118, .20), (.12, .17), (0, .17)]
    v = clay_vessel(pr, 7, TERRA, .03, chips=7, dirt_h=.09, ridge=.6, soot=.75); p = v.v; r = np.hypot(p[:,0], p[:,1]); a = np.arctan2(p[:,1], p[:,0]); nn = v.normals(); q = np.c_[np.cos(a)*2, np.sin(a)*2, a*0]; run = fbm(q, 4, 3, 31); L = .264-.13*ss(.12, .6, run); k = ss(L-.004, L+.004, p[:,2])*(r > .10)*ss(-.2, .05, fbm(q, 6, 3, 8)); v.v += nn*(k*.0022)[:, None]; v.c = mix(v.c, np.array([.60, .52, .37]), k*(.55+.45*ss(-.3, .2, fbm(p, 60, 4, 77)))); v.m[:,0] *= 1-.7*k; v.m[:,1] *= 1-k
    F = Field(.13, .0015); 
    def fn(x, y):
        X, Y = discmap(x, y); X = X*.232; Y = Y*.232; q = np.c_[X, Y, 0*X]; rr = np.hypot(X, Y)/.116; w = fbm(q, 22, 4, 5); cr = ss(.05, 0, np.abs(fbm(q, 9, 3, 6)))*ss(-.1, .3, fbm(q, 7, 2, 7)); z = .212+.0035*ss(.75, 1, rr)+.0014*w-.0022*cr-.017*np.exp(-(((X-.035)/.03)**2+((Y+.02)/.022)**2)**1.6); c = mix(np.array([.72, .665, .53]), np.array([.56, .45, .25]), ss(-.1, .5, w+.5*ss(.7, 1, rr))); return X, Y, z, z-.012, c, np.c_[.18*ss(.25, .55, fbm(q, 30, 3, 9)), 0*X, 0*X]
    y = sheet(1, 1, 120, 120, fn); y.v[:, :2] *= .995*np.minimum(1, .1145/np.maximum(np.hypot(y.v[:,0], y.v[:,1]), 1e-6))[:, None]
    f = obj("yog", [(y, m_wet("yog", (.2, .42), bump=.15))]); o = obj("jar", [(v, m_clay())]); bake(n, [(f, low(f, 900), .005), (o, low(o, 3000), .004)], [cyl(.085, .142, 0, .14, 12), cyl(.142, .118, .14, .26, 12)], lods=LO)
def grill(n):
    rng = np.random.default_rng(17); W = .72; D_ = .29; z0 = .30; z1 = .44; T = .0025; S = []
    def plate(a, u, v, nu, nv, sd, amp=.0022, fl=0.):
        a = np.array(a, float); u = np.array(u, float); v = np.array(v, float); nn = np.cross(u, v); nn /= np.linalg.norm(nn); g, h = np.meshgrid(np.linspace(0, 1, nu), np.linspace(0, 1, nv), indexing="ij"); g = g.ravel(); h = h.ravel(); p = a+g[:, None]*u+h[:, None]*v+(u/np.linalg.norm(u))*((g*2-1)*h*fl)[:, None]; ed = np.minimum(np.minimum(g, 1-g)*np.linalg.norm(u), np.minimum(h, 1-h)*np.linalg.norm(v)); p = p+nn*(amp*3*fbm(p, 6, 3, sd)*ss(0, .05, ed))[:, None]
        i, j = np.meshgrid(np.arange(nu-1), np.arange(nv-1), indexing="ij"); q = (i*nv+j).ravel(); q = np.stack([q, q+nv, q+nv+1, q+1], -1); N0 = len(p); e = np.r_[np.arange(0, (nu-1)*nv, nv), np.arange((nu-1)*nv, nu*nv-1), np.arange(nu*nv-1, nv-1, -nv), np.arange(nv-1, 0, -1)]; e2 = np.roll(e, -1); m = M(np.vstack([p, p-nn*T]), np.vstack([q, q[:, ::-1]+N0, np.stack([e, e+N0, e2+N0, e2], -1)])); S.append(m)
    x0, x1, y0, y1 = -W/2, W/2, -D_/2, D_/2; tp = .014
    plate((x0+tp, y0+tp, z0), (W-2*tp, 0, 0), (0, D_-2*tp, 0), 120, 34, 1); plate((x0+tp, y0+tp, z0), (W-2*tp, 0, 0), (0, -tp, z1-z0), 140, 30, 2, fl=tp); plate((x1-tp, y1-tp, z0), (-(W-2*tp), 0, 0), (0, tp, z1-z0), 140, 30, 3, fl=tp); plate((x0+tp, y1-tp, z0), (0, -(D_-2*tp), 0), (-tp, 0, z1-z0), 40, 30, 4, fl=tp); plate((x1-tp, y0+tp, z0), (0, D_-2*tp, 0), (tp, 0, z1-z0), 40, 30, 5, fl=tp)
    rim = tube([(x0-tp*.3, y0-tp*.6, z1), (0, y0-tp*.6, z1-.003), (x1+tp*.3, y0-tp*.6, z1), (x1+tp*.3, y1+tp*.6, z1), (0, y1+tp*.6, z1+.002), (x0-tp*.3, y1+tp*.6, z1), (x0-tp*.3, y0-tp*.6, z1)], .0055, 8); S.append(rim)
    for sx in (-1, 1):
        for sy in (-1, 1):                                                     # legs: bent angle iron, each splayed differently
            a = np.array([sx*(W/2-.05), sy*(D_/2-.012), z0+.05]); b = np.array([sx*(W/2-.01+rng.uniform(0, .02)), sy*(D_/2+.045+rng.uniform(0, .015)), 0]); 
            for dx, dy in ((.013, 0), (0, .013)):
                t = np.linspace(0, 1, 40)[:, None]; c = a*(1-t)+b*t+np.c_[.004*fbm(np.c_[t*3, t*0+sx, t*0+sy], 1, 2, 5), t*0, t*0]; o1 = np.array([-sx*dx, -sy*dy, 0]); o2 = np.array([dy*.17*sx+.0, dx*.17*sy, 0]); V = np.stack([c-o1*0, c+o1*2, c+o1*2+o2, c+o2], 1).reshape(-1, 3); i = np.arange(39)[:, None]*4; q = np.concatenate([np.c_[i+k, i+(k+1) % 4, i+4+(k+1) % 4, i+4+k] for k in range(4)]); S.append(M(V, np.vstack([q, [[3, 2, 1, 0]], [[156, 157, 158, 159]]])))
    for sx in (-1, 1): a = np.linspace(0, pi, 20); S.append(tube(np.c_[sx*(W/2-.002+.034*np.sin(a)), -.05*np.cos(a), z0+.085-.012*np.sin(a)], .0042, 8))
    m = join(S); p = m.v; hot = ss(z0-.01, z1, p[:,2])*ss(z1+.03, z1-.05, p[:,2]); t = fbm(p, 9, 4, 3); m.c = mix(np.array([.105, .078, .06]), np.array([.21, .085, .032]), ss(-.15, .35, t)); m.c = mix(m.c, np.array([.20, .18, .165]), .5*ss(.2, .5, fbm(p, 30, 4, 6))); inn = (np.abs(p[:,0]) < W/2-.004)&(np.abs(p[:,1]) < D_/2-.002)&(p[:,2] > z0-.001); m.m[:,1] = .55*ss(z0+.10, z1, p[:,2]+.03*fbm(p, 14, 3, 8)); m.m[:,0] = .45*ss(.05, .5, fbm(p*[1, 1, .35], 16, 4, 9))+.5*ss(.09, 0, p[:,2]); m.c = mix(m.c, np.array([.42, .36, .30]), .45*ss(.3, .5, fbm(p*[1, 1, .3], 20, 4, 19))*inn)
    F = Field(.4, .003, lambda X, Y: z0+.004+.022*(1-ss(.0, .9, np.hypot(X/.40, Y/.145)))+.004*fbm(np.c_[X.ravel(), Y.ravel(), 0*X.ravel()], 20, 3, 2).reshape(X.shape)); C = []
    bed = sheet(1, 1, 170, 50, lambda x, y: (lambda X, Y: (X, Y, F.at(X, Y)+.0005*fbm(np.c_[X, Y, 0*X], 150, 3, 4), 0*X+z0+.001, mix(np.array([.30, .27, .245]), np.array([.12, .105, .095]), ss(-.2, .5, fbm(np.c_[X, Y, 0*X], 30, 4, 5))), np.c_[0*X, 0*X, .25*ss(.25, .5, fbm(np.c_[X, Y, 0*X], 14, 3, 7))*(abs(Y) < .115)]))(x*(W-2*tp-.004), y*(D_-2*tp-.004)))
    for i in range(170):
        d = rng.uniform(.018, .042); b = ball(26, 18); q = b.v; 
        for _ in range(9): u = rng.normal(size=3); u /= np.linalg.norm(u); h = rng.uniform(.55, .85); e = q@u; q = q-np.maximum(e-h, 0)[:, None]*u
        b.v = q*[d*.62, d*.5, d*.42]; b.v += b.normals()*(.0012*fbm(b.v+i, 120, 3, i))[:, None]; ash = ss(-.15, .35, fbm(b.v+i, 45, 4, i+3)+.45*b.normals()[:,2]-.1); b.c = mix(np.array([.020, .018, .017]), np.array([.40, .37, .34]), ash*rng.uniform(.5, 1)); cr = ss(.045, .0, np.abs(fbm(b.v+i, 48, 3, i+5))); b.m[:,2] = cr*ss(0, .4, rng.uniform(-.35, 1))*(1-.6*ash)*.8
        b.xf(rot=rng.uniform(0, 6, 3)); C.append(F.drop(b, rng.normal(0, .15)*1. if rng.random() < .8 else rng.uniform(-.3, .3), rng.uniform(-.10, .10), .003, 70))
    keep = [c for c in C if abs(c.v[:,0]).max() < W/2-tp-.002 and abs(c.v[:,1]).max() < D_/2-tp+.004]
    g = obj("grill", [(m, mat("iron", "rusty_metal_04", .5, rough=(.55, .95), metal=.55, bump=.7, detail=.8, grime=.9, dust=.45, gray=.45))]); co = obj("coal", [(join([bed]+keep), mat("coalm", "burned_ground_01", .3, rough=(.75, .98), bump=.7, detail=.7, grime=.2, dust=.0))])
    bake(n, [(g, low(g, 3600), .004), (co, low(co, 5200, .0035), .008)], [box(x0, y0-.01, z0-.02, x1, y1+.01, z1), box(x0+.02, y0-.03, 0, x0+.08, y1+.03, z0), box(x1-.08, y0-.03, 0, x1-.02, y1+.03, z0)], emissive=True, lods=LO)
# ---------- loose extras, placed as prefab children ----------
def skewer(n, seed=1):
    rng = np.random.default_rng(seed*31); L = .44; x = np.linspace(-L/2, L/2, 120); w = .0055*np.clip((L/2-x)/.03, .08, 1); t = .0011; tw = ss(-L/2+.10, -L/2+.03, x)*7; V = []
    for sg, sh in ((1, 1), (1, -1), (-1, -1), (-1, 1)): V.append(np.c_[x, sg*w*np.cos(tw)-sh*t*np.sin(tw), sg*w*np.sin(tw)+sh*t*np.cos(tw)])
    V = np.stack(V, 1).reshape(-1, 3); i = np.arange(119)[:, None]*4; b = M(V, np.vstack([np.c_[i+(k+1) % 4, i+k, i+4+k, i+4+(k+1) % 4] for k in range(4)]+[[[0, 1, 2, 3]], [[479, 478, 477, 476]]])); a = np.linspace(0, 2*pi, 26); lp = tube(np.c_[-L/2-.011+.012*np.cos(a), .012*np.sin(a), 0*a], .0022, 8); s = join([b, lp]); s.c = mix(np.array([.20, .175, .155]), np.array([.12, .055, .025]), ss(-.1, .4, fbm(s.v, 40, 3, 2))); s.m[:,1] = .8*ss(-.1, .0, s.v[:,0]); s.m[:,0] = .4
    X = -.105; B = []; k = 0
    while X < .088:
        ty = "fat" if k % 3 == 2 else "meat"; d = (.014, .026, .021) if ty == "fat" else (rng.uniform(.027, .035), rng.uniform(.029, .037), rng.uniform(.023, .030)); m = meat(d, seed*50+k, .62 if ty == "meat" else .45)
        if ty == "fat": m.c = mix(m.c, np.array([.42, .24, .085]), .72*ss(.45, -.2, fbm(m.v+k, 60, 3, k)))
        m.xf((X+d[0]/2, rng.uniform(-.002, .002), rng.uniform(-.0015, .0015)), (rng.uniform(0, 6), rng.uniform(-.18, .18), rng.uniform(-.18, .18))); B.append(m); X += d[0]*.93; k += 1
    if seed % 2: m = ball(40, 26); p = m.v; m.v = p*[.015, .0165, .0165]*(1-.07*ss(.12, 0, np.abs(fbm(p, 2.4, 3, 4))))[:, None]; m.c = mix(np.array([.27, .024, .008]), np.array([.014, .008, .006]), ss(-.2, .25, fbm(p, 2.2, 4, 6))); m.xf((X+.013, 0, 0)); B.append(m)
    f = obj("meat", [(join(B), mat("mt", "brown_leather", .16, rough=(.22, .6), bump=.7, detail=1.6, grime=.7, dust=.0, gcol=(.03, .012, .006)))]); o = obj("blade", [(s, mat("bl", "metal_plate_02", .4, rough=(.35, .75), metal=.9, bump=.2, grime=.8, dust=0, gray=.8))]); bake(n, [(f, low(f, 2100, .0018), .004), (o, low(o, 500), .002)], [box(-L/2-.02, -.017, -.014, L/2, .017, .014)], res=1024, lods=LO, gamemat="metal")
def chutney(n):
    pr = [(0, .003), (.028, .003), (.032, 0), (.04, 0), (.046, .010), (.058, .030), (.062, .040), (.0605, .042), (.057, .040), (.052, .028), (.036, .012), (0, .009)]; v = clay_vessel(pr, 5, (.46, .41, .30), .03, chips=6, ridge=.35, cs=.5); rng = np.random.default_rng(4); F = Field(.08, .0008, lambda X, Y: 0*X+.0275)
    def fn(x, y): X, Y = discmap(x, y); X = X*.106; Y = Y*.106; q = np.c_[X, Y, 0*X]; w = fbm(q, 60, 4, 3); rr = np.hypot(X, Y)/.053; return X, Y, .0285+.0022*w+.0012*ss(.8, 1, rr), 0*X+.0255, mix(np.array([.028, .060, .007]), np.array([.085, .115, .014]), ss(-.3, .4, w)), np.zeros((len(X), 3))
    s = sheet(1, 1, 90, 90, fn); F.add(s); xy = rng.normal(0, .022, (420, 2)); xy = xy[np.hypot(*xy.T) < .048]; k = flakes(len(xy), rng, xy, F, (.002, .005), (.07, .12, .02)); se = scatter(grain(.003, .0011, 6, 5), np.c_[xy[::7], F.at(*xy[::7].T)+.0006], rng.uniform(0, 6, (len(xy[::7]), 3)), np.tile([.40, .06, .012], (len(xy[::7]), 1)))
    f = obj("ch", [(join([s, k, se]), m_wet("chm", (.12, .35), dust=0))]); o = obj("cb", [(v, mat("glz", "leather_white", .1, rough=(.16, .55), bump=.2, detail=.7, grime=1.5, dust=.35))]); bake(n, [(f, low(f, 700), .004), (o, low(o, 900), .0025)], [cyl(.04, .062, 0, .042, 10)], res=1024, lods=LO)
def cloth_a(n): bake(n, [cloth("cl", .64, .52, "hess", .1, (1, 1, 1), 3)] if False else [cloth("cl", .64, .52, "gingham_check", .1, (.30, .085, .06), 3)], [box(-.3, -.24, 0, .3, .24, .006)], lods=LO)
def teapot(n):
    d = load_ph("tea_set_01"); print({k: (len(v.v), np.ptp(v.v, axis=0).round(3).tolist()) for k, v in d.items()}); ks = [k for k in d if "teapot" in k.lower() or "tea_pot" in k.lower() or k.lower().endswith("pot")]
    ks = ks or [max(d, key=lambda k: np.ptp(d[k].v[:,2]))]; b = bpy.data; import json
    m = load_group("tea_set_01", ks); m.c[:] = (.88, .85, .78); p = m.v; z = p[:,2]; h = z.max(); m.m[:,0] = .42*ss(.05, .5, fbm(p, 16, 4, 3))+.5*ss(.02, 0, z); m.m[:,1] = .8*ss(h*.33, 0, z+.02*fbm(p, 20, 3, 4))
    o = obj("pot", [(m, mat("tp", ph="tea_set_01", rough=(.12, .7), bump=1., grime=1.2, dust=.45))]); sp = np.ptp(p, axis=0); bake(n, [(o, low(o, 5200), .003)], [cyl(.06, .075, 0, float(h), 10)], res=2048, lods=LO)
def load_group(model, names):
    bpy.ops.object.select_all(action="DESELECT"); bpy.ops.import_scene.gltf(filepath=f"{SC}/{model}/{model}.gltf"); keep = []
    for o in list(bpy.context.selected_objects):
        if o.name in names: keep.append(o)
        else: bpy.data.objects.remove(o)
    ms = []
    for o in keep:
        me = o.data; me.transform(o.matrix_world); me.calc_loop_triangles(); uv = me.uv_layers[0].data; key = {}; V = []; U = []; F = []
        for t in me.loop_triangles:
            f = []
            for l in t.loops:
                k = (me.loops[l].vertex_index, tuple(round(c, 6) for c in uv[l].uv))
                if k not in key: key[k] = len(V); V.append(tuple(me.vertices[k[0]].co)); U.append(k[1])
                f.append(key[k])
            F.append(f)
        ms.append(M(V, np.array(F), uv=U)); bpy.data.objects.remove(o)
    m = join(ms); m.v -= [*(m.v.min(0)+m.v.max(0))[:2]/2, m.v[:,2].min()]; return m
def cup(n):
    pr = [(0, .004), (.017, .004), (.019, 0), (.0225, 0), (.0235, .006), (.036, .026), (.043, .049), (.0445, .054), (.0435, .0552), (.0418, .053), (.034, .028), (.02, .0095), (0, .0075)]; v = clay_vessel(pr, 3, (.72, .69, .61), .016, chips=3, sub=.0014, segs=130, dirt_h=.008, ridge=.1, cs=.35); p = v.v; r = np.hypot(p[:,0], p[:,1]); inn = v.normals()[:,2] > .15; band = ss(.0022, .0012, np.abs(p[:,2]-.044))*(~inn); v.c = mix(v.c, np.array([.03, .055, .16]), band*ss(-.5, 0, fbm(p, 45, 3, 4))*.85); st = ss(.036, .0385, p[:,2])*ss(.044, .0395, p[:,2])*inn+.35*(p[:,2] < .038)*inn; v.c = mix(v.c, np.array([.26, .12, .035]), st*.85); v.m[:,0] = np.clip(v.m[:,0]+.5*ss(-.05, .45, fbm(p, 55, 4, 9))+.4*ss(.012, .0, p[:,2]), 0, 1); hl = np.abs(np.arctan2(p[:,1], p[:,0])-.9+.12*fbm(p, 70, 3, 11)); v.c = mix(v.c, np.array([.10, .06, .03]), ss(.03, .008, hl)*ss(.012, .03, p[:,2])*.85)
    s = lathe([(0, .03), (.0335, .03), (.0345, .0312), (0, .0312)], 70, .003, 0, 3, (.13, .046, .007)); o = obj("cup", [(v, mat("cu", "leather_white", .1, rough=(.10, .4), bump=.12, detail=.6, grime=1.3, dust=.25))]); t = obj("tea", [(s, m_wet("te", (.03, .08), bump=0, dust=0, grime=.2))]); bake(n, [(o, low(o, 2000), .0012), (t, low(t, 80), .002)], [cyl(.023, .044, 0, .055, 8)], res=1024, lods=LO)
def sweets(n):
    rng = np.random.default_rng(8); v = tray(.075, .018, 15, .5); F = Field(.1, .001, lambda X, Y: 0*X+.0035); D = []; G = []
    for k in range(80):                                                        # noql: sugar-coated almonds; gur: broken raw sugar
        x_, y_ = F.lowest(rng, .054, .006); g = k % 5 == 0; b = lump((.020, .016, .013), k, .4, 30, 20) if g else lump((.0165, .0115, .010), k, .16, 30, 20); b.v += b.normals()*(.0006*fbm(b.v+k, 380, 2, k))[:, None]; b.c[:] = np.array([.25, .105, .028] if g else [.70, .64, .53])*rng.uniform(.72, 1.05); b.c *= (1+.25*fbm(b.v+k, 160, 3, k))[:, None]; b.xf(rot=rng.uniform(0, 6, 3)); D.append(F.drop(b, x_, y_, .0012, 80))
    f = obj("sw", [(join(D), m_dough(rough=(.5, .85), bump=.5, dust=.2, grime=.8))]); o = obj("sd", [(v, m_tray(gray=.9))]); bake(n, [(f, low(f, 2800, .0012), .004), (o, low(o, 700), .003)], [cyl(.065, .075, 0, .03, 10)], res=1024, lods=LO)
def pomegranate(n):
    m = load_group("food_pomegranate_01", [o for o in ph_names("food_pomegranate_01")]); s = .088/np.ptp(m.v, axis=0)[:2].max(); m.v *= s; m.c[:] = (.72, .62, .55); p = m.v; m.c = mix(m.c, m.c*[.42, .40, .33], ss(.15, .5, fbm(p, 38, 4, 3))); m.m[:,0] = .55*ss(.0, .5, fbm(p, 24, 4, 5)); o = obj("pg", [(m, mat("pgm", ph="food_pomegranate_01", rough=(.35, 1.), bump=1., grime=.6, dust=.5))]); bake(n, [(o, low(o, 1500), .002)], [cyl(.025, .044, 0, .04, 8), cyl(.044, .015, .04, .085, 8)], res=1024, lods=LO)
def ph_names(model):
    bpy.ops.object.select_all(action="DESELECT"); bpy.ops.import_scene.gltf(filepath=f"{SC}/{model}/{model}.gltf"); r = [o.name for o in bpy.context.selected_objects if o.type == "MESH"]
    for o in list(bpy.context.selected_objects): bpy.data.objects.remove(o)
    return r
def board(n):
    """serving board from three uneven split planks on two battens; every plank has its own piece of grain"""
    rng = np.random.default_rng(6); B = []; y = -.215
    for i, w in enumerate((.152, .128, .146)):
        L = .60+rng.uniform(-.02, .015)
        def fn(x, yy, i=i, w=w, L=L):
            X = x*L+[.006, -.008, .004][i]; Y = yy*w; q = np.c_[X, Y, 0*X+i*3]; e = np.minimum((.5-abs(x))*L, (.5-abs(yy))*w); Y = Y+.0022*fbm(np.c_[X, 0*X+np.sign(yy)*i, 0*X], 11, 3, i); z = .034+.0022*(yy*2)**2*[1, -1, 1][i]-.0028*ss(.006, 0, e)*(1+.6*fbm(q, 40, 2, i))+.0007*fbm(q*[.12, 1, 1], 130, 3, i); cut = np.zeros(len(X))
            for c in range(9): a = rng2[i][c]; d = np.abs((X-a[0])*math.sin(a[2])-(Y-a[1])*math.cos(a[2])); l = np.abs((X-a[0])*math.cos(a[2])+(Y-a[1])*math.sin(a[2])); cut = np.maximum(cut, ss(.0009, 0, d)*(l < a[3]))
            z = z-.0011*cut; g = [.9, 1.08, .8][i]; st = ss(.1, .4, fbm(q, 13, 4, 5)); c = np.tile(np.array([.21, .125, .068])*g, (len(X), 1)); c = mix(c, c*[.42, .36, .30], st); c = mix(c, np.array([.33, .25, .16]), cut*.5); return X, Y, z, 0*X+.014, c, np.c_[.3*ss(.0, .5, fbm(q, 8, 4, 8))+.25*ss(.02, 0, e), 0*X, 0*X]
        rng2 = {k: np.c_[rng.uniform(-.25, .25, 9), rng.uniform(-.06, .06, 9), rng.uniform(.6, 2.2, 9), rng.uniform(.015, .06, 9)] for k in range(3)}
        b = sheet(L, w, 260, 70, fn); b.uv = b.uv+[i*.37, i*.71]; b.v[:,1] += y+w/2; B.append(b); y += w+.0035
    for x in (-.2, .205): b = sheet(.05, .40, 40, 120, lambda u, v: (u*.05+x, v*.40, 0*u+.0155, 0*u, np.tile([.16, .095, .05], (len(u), 1)), np.c_[0*u+.4, 0*u, 0*u])); b.uv = b.uv[:, ::-1]+[.13+x, .5]; B.append(b)
    o = obj("bd", [(join(B), m_wood())]); bake(n, [(o, low(o, 1500), .003)], [box(-.3, -.215, 0, .3, .215, .036)], lods=LO, gamemat="wood")
def churn(n):
    """stave-built butter churn with rope bands and dasher"""
    rng = np.random.default_rng(14); H = .34; B = []; K = 11
    for i in range(K):
        a0 = 2*pi*i/K; wa = 2*pi/K*.985; h = H+rng.uniform(-.006, .006); g = rng.uniform(.7, 1.15); dr = rng.uniform(-.0022, .0022)
        def fn(x, y): z = (x+.5)*h; a = a0+y*wa; r = .100-.030*(x+.5)+dr+.0008*fbm(np.c_[z*.15, a*.1, 0*a+i], 130, 3, i)-.0022*ss(.4, .5, abs(y)); q = np.c_[z*.2, a*.1, 0*a+i]; r = r-.012*0; return z, a, r, r-.014, np.tile(np.array([.19, .105, .055])*g, (len(x), 1)), np.c_[.55*ss(.08, 0, z)+.3*ss(.1, .5, fbm(np.c_[z, a*.1, 0*a+i], 14, 4, 3)), 0*x, 0*x]
        s = sheet(H, .055, 130, 22, fn); z, a, r = s.v.T; s.v = np.c_[np.cos(a)*r, np.sin(a)*r, z]; s.uv = s.uv+[i*.31, i*.173]; s.f = [f[:, ::-1] for f in s.f]; B.append(s)
    lid = lathe([(0, H-.02), (.062, H-.02), (.066, H-.018), (.074, H-.004), (.075, H+.008), (.071, H+.013), (0, H+.012)], 90, .003, .02, 4, (.23, .14, .075)); lid.uv = lid.v[:, :2]+.4; lid.m[:,0] = .35; bot = cyl(.09, .09, .008, .016, 40); bot.c[:] = (.1, .06, .03)
    a = np.linspace(0, 1, 90); st = tube(np.c_[.0035*fbm(np.c_[a*4, 0*a, 0*a], 1, 3, 1), .0035*fbm(np.c_[a*4, 0*a+3, 0*a], 1, 3, 2), H-.02+.19*a], .0118+.0014*fbm(np.c_[a*6, 0*a, 0*a], 1, 3, 5), 18); st.uv += .77; st.c[:] = (.30, .19, .10); st.c *= (1-.45*ss(.55, 1, (st.v[:,2]-H)/.17))[:, None]; st.m[:,0] = .3
    rp = []
    for z0, turns in ((.075, 3), (.235, 3)):
        t = np.linspace(0, turns*2*pi, 260*turns); z = z0+.0082*t/(2*pi); r = .100-.030*z/H+.0052
        for s2 in range(2): ph = t*26+s2*pi; rp.append(tube(np.c_[np.cos(t)*(r+.0021*np.cos(ph)), np.sin(t)*(r+.0021*np.cos(ph)), z+.0021*np.sin(ph)], .0025, 6))
    rp = join(rp); rp.c[:] = (.27, .185, .095); rp.m[:,0] = .45
    o = obj("chn", [(join(B+[lid, bot, st]), m_wood(sz=.55)), (rp, mat("rope", "rough_linen", .05, rough=(.85, .97), bump=.8, detail=.7, grime=1., dust=.4))]); bake(n, [(o, low(o, 5200, .0028), .006)], [cyl(.1, .075, 0, H+.01, 10), cyl(.013, .013, H, H+.17, 6)], lods=LO, gamemat="wood")
def claycup(n):
    pr = [(0, .004), (.026, .004), (.029, 0), (.033, .001), (.038, .045), (.043, .088), (.0445, .096), (.0425, .0985), (.0395, .096), (.035, .05), (.032, .03), (0, .03)]; v = clay_vessel(pr, 23, (.34, .14, .07), .035, chips=3, sub=.002, dirt_h=.012, ridge=.45, cs=.5); 
    def fn(x, y): X, Y = discmap(x, y); X = X*.079; Y = Y*.079; q = np.c_[X, Y, 0*X]; rr = np.hypot(X, Y)/.0407; fo = ss(.3, .55, rr+.5*fbm(q, 40, 3, 3)); bb = np.abs(fbm(q, 260, 2, 5)); return X, Y, .078+.0016*fo*(1-bb)+.001*ss(.85, 1, rr), 0*X+.0745, mix(np.array([.70, .645, .515]), np.array([.62, .53, .37]), fo*bb*2), np.zeros((len(X), 3))
    s = sheet(1, 1, 90, 90, fn); f = obj("la", [(s, m_wet("lam", (.12, .3), bump=.1))]); o = obj("cc", [(v, m_clay(sz=.13, det=.3))]); bake(n, [(f, low(f, 500), .003), (o, low(o, 1100), .0025)], [cyl(.033, .044, 0, .098, 8)], res=1024, lods=LO)
LO = (.4, .13)
A = dict(Ashak_Bowl=ashak, Bolani_Platter=bolani, DriedFruit_Nuts_Bowls=nuts, Kabuli_Pulao_Platter=kabuli, Kebab_Skewers_Grill=grill, Mantu_Steamer=mantu, Melons_And_Pomegranates=melons, Naan_Stack=naan, Tea_And_Sweets_Tray=tea, Yogurt_And_Lassi_Jars=yogurt,
    Prop_KebabSkewer_01=lambda n: skewer(n, 1), Prop_KebabSkewer_02=lambda n: skewer(n, 2), Prop_ChutneyBowl=chutney, Prop_Dastarkhan=cloth_a, Prop_Teapot=teapot, Prop_TeaCup=cup, Prop_SweetsDish=sweets, Prop_Pomegranate=pomegranate, Prop_ServingBoard=board, Prop_ButterChurn=churn, Prop_ClayCup=claycup)
if __name__ == "__main__":
    import time
    for a in sys.argv[sys.argv.index("--")+1:]:
        t = time.time(); bpy.ops.wm.read_factory_settings(use_empty=True); random.seed(1); A[a](P+a); print("DONE", a, round(time.time()-t, 1))
