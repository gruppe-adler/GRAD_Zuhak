"""New layer masks for the cliffs, after photos of Shahr-e Zuhak: python zuhak_masks.py <folder with geometry .npz> <old *_NMO.tif / ''> <out folder> <cliff> ...
Every colour change follows the shape of the model (LOD0), not noise:
R (layer 2) dust: slopes, ledges and hollows where it would settle, thinning out below ledges along the way water runs.
G (layer 3) violet-red: whole ribs and blocks; the wall is cut into pieces along its creases and each piece is one rock or the other.
B (layer 4) orange-brown beds, 0.5 to 1.2 m thick, right below the heights where the model really has ledges, and thin runs in its gullies.
Noise only roughens the edges. Next to the plateau slot everything fades to layer 1, as before.
Geometry: P (tri,3,3) metres, N normals, U uv, M material name (see red_geo.py)."""
import sys, os, hashlib, numpy as np, cv2, tifffile
from scipy.ndimage import map_coordinates
from scipy.spatial import cKDTree
import scipy.sparse as sp
from scipy.sparse.csgraph import dijkstra
R = 4096
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


def noise(p, f, seed, oct=3):
    """smooth 3D noise, mean .5, about 0..1; f = 1 / size in metres (one per axis or one for all)"""
    o = np.zeros(len(p), np.float32); amp = 1.; tot = 0
    for k in range(oct):
        g = np.random.default_rng(seed + k).random((64, 64, 64), np.float32); o += amp * map_coordinates(g, (p * np.float32(f) * 2 ** k + 7.3 * k).T, order=1, mode='grid-wrap', prefilter=False); tot += amp; amp *= .5
    return np.clip((o / tot - .5) * 1.9 + .5, 0, 1)


def shape(P, N, seed):
    """per triangle corner: dust, crag, bed, run, all 0..1 and made from the welded mesh"""
    k = np.rint(P.reshape(-1, 3) * 500).astype(np.int64); _, first, inv = np.unique(k, axis=0, return_index=True, return_inverse=True); inv = inv.ravel(); v = P.reshape(-1, 3)[first].astype(np.float64); n = len(v); T = inv.reshape(-1, 3)
    fn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); nv = np.stack([np.bincount(T.ravel(), np.repeat(fn[:, a], 3), n) for a in range(3)], 1); nv /= np.linalg.norm(nv, axis=1, keepdims=True) + 1e-12; area = np.bincount(T.ravel(), np.repeat(np.linalg.norm(fn, axis=1) / 6, 3), n)
    e = np.unique(np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0); e = e[e[:, 0] != e[:, 1]]; i, j = np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]]; L = np.linalg.norm(v[i] - v[j], axis=1) + 1e-4
    A = sp.csr_matrix((np.ones(len(i)), (i, j)), (n, n)) + sp.identity(n); A = (sp.diags(1 / np.asarray(A.sum(1)).ravel()) @ A).tocsr()
    def blur(x, times):
        for _ in range(times): x = A @ x
        return x
    step = float(np.median(L)); reach = lambda m: max(1, int((m / step) ** 2 * .9)); s1, s2 = blur(v, reach(.5)), blur(v, min(reach(1.7), 160)); n2 = blur(nv, reach(.6)); n2 /= np.linalg.norm(n2, axis=1, keepdims=True) + 1e-9
    small, big = ((v - s1) * n2).sum(1), ((v - s2) * n2).sum(1)                       # metres in front of (+) or behind (-) the surroundings
    z = v[:, 2] - v[:, 2].min(); nz = n2[:, 2]; steep = ss(.72, .42, nz); rng = np.random.default_rng(seed)
    # ribs and blocks: grow from the proudest spots, creases are expensive to cross
    seeds = []; tree = cKDTree(v); free = np.ones(n, bool)
    for c in np.argsort(-(big + rng.random(n) * .1)):
        if free[c] and steep[c] > .3: seeds.append(c); free[tree.query_ball_point(v[c], 3.4)] = False
    h = np.minimum(big[i], big[j]) / .35; hs = np.minimum(small[i], small[j]) / .10; cost = L * (1 + 14 * np.clip(-h, 0, 1) + 8 * np.clip(-hs, 0, 1) + 10 * np.clip(1 - (nv[i] * nv[j]).sum(1), 0, 1)) * np.where(abs(v[i, 2] - v[j, 2]) > .6 * L, .6, 1.)
    _, _, src = dijkstra(sp.csr_matrix((cost, (i, j)), (n, n)), indices=np.array(seeds), min_only=True, return_predecessors=True); src = np.where(src < 0, seeds[0], src)
    sv = v[np.array(seeds)].astype(np.float32); val = noise(sv, 1 / 12, seed + 40, 2) * .65 + rng.random(len(seeds)) * .35; lut = np.zeros(n); lut[np.array(seeds)] = val; seg = lut[src]; w = area * steep; o = np.argsort(seg); cut = seg[o][np.searchsorted(np.cumsum(w[o]), w.sum() * .66)]
    crag = blur((seg > cut).astype(float) * (.72 + .28 * (seg - cut) / max(seg.max() - cut, 1e-6)), 2) * steep
    # beds: between the heights where ledges cluster
    dip = z + v[:, 0] * .03 - v[:, 1] * .018; H = np.arange(dip.min(), dip.max() + .5, .2); led = np.histogram(dip, H, weights=area * ss(.45, .8, nz))[0]; wall = np.histogram(dip, H, weights=area)[0] + 1; q = np.convolve(led / wall, [.25, .5, .25], 'same')
    pk = [H[a] + .1 for a in range(2, len(q) - 2) if q[a] == q[a - 2:a + 3].max() and q[a] > q.mean() * .8]; rng.shuffle(pk); caps = pk[:max(1, round(len(pk) * .55))]; bed = np.zeros(n)      # the harder bed that holds up a ledge lies right below it
    for c in caps: th = rng.uniform(.45, 1.15); bed = np.maximum(bed, ss(.12, 0, dip - c) * ss(th + .12, th, c - dip) * rng.uniform(.65, 1))
    bed = blur(bed, 1) * ss(.30, .55, noise(v.astype(np.float32), 1 / 13, seed + 60, 2)) * steep
    # water: every point drains to its lowest neighbour
    down = (v[i, 2] - v[j, 2]) / L; o = np.lexsort((-down, i)); u, f1 = np.unique(i[o], return_index=True); rec = np.arange(n); b = o[f1]; ok = down[b] > 0; rec[u[ok]] = j[b][ok]; ledge = ss(.70, .93, nz); acc = area.copy(); dust = ledge.copy(); dl = np.linalg.norm(v - v[rec], axis=1); dec = np.exp(-dl / 1.6)
    for c in np.argsort(-v[:, 2]):
        r = rec[c]
        if r != c: acc[r] += acc[c]; dust[r] = max(dust[r], dust[c] * dec[c])
    run = blur(ss(np.log(.5), np.log(6), np.log(acc + 1e-6)), 1) * steep * ss(.08, -.06, big)
    settle = np.maximum(ledge, ss(.50, .76, nz) * ss(.03, -.12, small) * .8) * (1 - .55 * ss(.05, .16, small)); foot = ss(2.6, .2, z) * ss(.3, .7, nz); R = np.maximum.reduce([blur(settle, 1), blur(dust, 1) * .40, foot * .6])
    return [np.clip(x, 0, 1).astype(np.float32)[T] for x in (R, crag, bed, run)], len(seeds), len(caps)


def make(geo, nmo, out, name):
    d = np.load(f'{geo}/{name}.npz'); P, N, U, M = d['P'], d['N'], d['U'], d['M']; top = np.array(['terrain' in m for m in M]); seed = int(hashlib.md5(name.encode()).hexdigest()[:6], 16)
    tri = np.full((R, R), -1, np.int32); q = np.stack([U[..., 0] * R - .5, (1 - U[..., 1]) * R - .5], 2)
    for i, t in enumerate(np.rint(q * 16).astype(np.int32)): cv2.fillConvexPoly(tri, t, i, 8, 4)
    y, x = np.nonzero(tri >= 0); t = tri[y, x]; A, B, C = q[t, 0], q[t, 1], q[t, 2]; X = np.stack([x, y], 1); det = (B[:, 0] - A[:, 0]) * (C[:, 1] - A[:, 1]) - (C[:, 0] - A[:, 0]) * (B[:, 1] - A[:, 1]); det[abs(det) < 1e-9] = 1e-9
    b1 = ((X[:, 0] - A[:, 0]) * (C[:, 1] - A[:, 1]) - (C[:, 0] - A[:, 0]) * (X[:, 1] - A[:, 1])) / det; b2 = ((B[:, 0] - A[:, 0]) * (X[:, 1] - A[:, 1]) - (X[:, 0] - A[:, 0]) * (B[:, 1] - A[:, 1])) / det; b = np.clip(np.stack([1 - b1 - b2, b1, b2], 1), 0, 1).astype(np.float32); b /= b.sum(1, keepdims=True)
    p = np.einsum('ij,ijk->ik', b, P[t]).astype(np.float32); nz = np.einsum('ij,ij->i', b, N[t][..., 2]).astype(np.float32); a = tifffile.imread(nmo)[..., 3]; k = R // a.shape[0]; ao = a[y // k, x // k] / 255.
    (R_, G_, B_, W_), ns, nb = shape(P, N, seed); at = lambda c: np.einsum('ij,ij->i', b, c[t]); dust, crag, bed, run = map(at, (R_, G_, B_, W_)); fine = noise(p, 1 / .45, seed + 30, 3); grit = noise(p, 1 / .16, seed + 80, 2); w2 = noise(p, 1 / 2.2, seed + 9, 2) - .5; edge = (fine - .5) * .34 + (grit - .5) * .22
    r = ss(.26, .74, dust + edge) * .76; g = ss(.30, .62, crag + edge * .8); bl = np.maximum(ss(.32, .74, bed + edge) * .8, ss(.28, .75, run + edge) * .45)
    m = np.stack([r, g * (1 - r) * .95, bl * (1 - .85 * r)], 1); m[..., 1] *= 1 - .8 * m[..., 2]; m *= (.35 + .65 * ss(.12, .5, ao))[:, None]
    if top.any(): dd = cKDTree(P[top].reshape(-1, 3)).query(p, distance_upper_bound=3.2, workers=4)[0]; m *= ss(0, 1.5, np.where(np.isinf(dd), 9, dd) * (1 + .9 * w2))[:, None]
    o = np.zeros((R, R, 3), np.float32); o[y, x] = m; have = (tri >= 0).astype(np.float32)
    s = cv2.blur(have, (33, 33)); f = cv2.blur(o, (33, 33)) / np.maximum(s, 1e-6)[..., None]; near = cv2.blur(o, (5, 5)) / np.maximum(cv2.blur(have, (5, 5)), 1e-6)[..., None]; e = have[..., None]; gut = np.where((cv2.blur(have, (5, 5)) > 0)[..., None], near, f); o = np.where(e > 0, o, gut)
    tifffile.imwrite(f'{out}/{name}_MASK.tif', np.clip(np.rint(o * 255), 0, 255).astype(np.uint8), photometric='rgb', compression='lzw'); print(name, ns, 'pieces', nb, 'beds, mean', m.mean(0).round(3), 'layer 1 left', round(float((1 - m).prod(1).mean()), 2), flush=True)


if __name__ == '__main__':
    geo, nm, out = sys.argv[1:4]
    for c in sys.argv[4:]: make(geo, nm or f'Prefabs/Rocks/Cliffs/{c}/{c}_NMO.tif', out, c)
