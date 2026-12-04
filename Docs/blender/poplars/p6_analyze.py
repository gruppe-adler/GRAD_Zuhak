"""Poplar 6 (purchased): split one source tree into wood parts, twigs and leaf sprays.

Run inside Blender with the working copy of the source blend open:
    exec(open(r".../p6_analyze.py").read())
Result is kept in bpy.app.driver_namespace['p6'].
Source layout: slot 0 trunk, 1 limbs (joined to trunk), 2/3 branches, 4 twig pieces, 5 leaf stalks, 6-9 leaves.
"""
import bpy
import collections
import numpy as np
from mathutils.kdtree import KDTree

TREE = bpy.app.driver_namespace.get('p6_tree', 'Poplar V6_8m')
# target leaf counts of the sprays and how often each occurs: uneven on purpose, equal groups look stamped out
SPRAY_SIZES, SPRAY_ODDS = (16, 26, 38, 54, 72), (0.16, 0.20, 0.26, 0.22, 0.16)

ob = bpy.data.objects[TREE]
me = ob.data
nv, npoly = len(me.vertices), len(me.polygons)
co = np.empty(nv * 3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
edges = np.empty(len(me.edges) * 2, np.int32); me.edges.foreach_get('vertices', edges); edges = edges.reshape(-1, 2)
loop_vert = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', loop_vert)
loop_start = np.empty(npoly, np.int32); me.polygons.foreach_get('loop_start', loop_start)
face_mat = np.empty(npoly, np.int32); me.polygons.foreach_get('material_index', face_mat)

# connected components
lab = np.arange(nv)
while True:
    mn = np.minimum(lab[edges[:, 0]], lab[edges[:, 1]])
    new = lab.copy()
    np.minimum.at(new, edges[:, 0], mn)
    np.minimum.at(new, edges[:, 1], mn)
    while True:
        jump = new[new]
        if (jump == new).all():
            break
        new = jump
    if (new == lab).all():
        break
    lab = new
ids, comp = np.unique(lab, return_inverse=True)
count = np.bincount(comp)
comp_mat = np.zeros(len(ids), int)
comp_mat[comp[loop_vert[loop_start]]] = face_mat
# the trunk component also holds the limbs (slot 1); a forked tree has several such pieces
comp_mat[comp[loop_vert[loop_start]][face_mat <= 1]] = 0
comp_mat[comp[np.argmin(co[:, 2])]] = 0
order = np.argsort(comp, kind='stable')
start = np.concatenate([[0], np.cumsum(count)])


def verts_of(c):
    return order[start[c]:start[c + 1]]


def tree_of(slots):
    index = np.where(np.isin(comp_mat[comp], slots))[0]
    kd = KDTree(len(index))
    for i, v in enumerate(index):
        kd.insert(co[v], i)
    kd.balance()
    return index, kd


# twig pieces that touch end to wood form one twig (union-find); a piece that starts on a branch is not merged further
branch_index, branch_kd = tree_of([0, 2, 3])
stem_index, stem_kd = tree_of([4])
group = {c: c for c in np.where(comp_mat == 4)[0]}


def find(c):
    while group[c] != c:
        group[c] = group[group[c]]
        c = group[c]
    return c


base = {}
for c in list(group):
    v = verts_of(c)
    a, b = co[v[:3]].mean(0), co[v[-3:]].mean(0)
    da, db = branch_kd.find(a)[2], branch_kd.find(b)[2]
    base[c] = a if da <= db else b
    if min(da, db) < 0.009:
        continue  # rooted on a branch
    best = (0.009, None, None)
    for p in (a, b):
        for _, i, d in stem_kd.find_range(p, 0.009):
            k = comp[stem_index[i]]
            if k != c and d < best[0]:
                best = (d, k, p)
    if best[1] is not None:
        group[find(c)] = find(best[1])
        base[c] = best[2]
root = {c: find(c) for c in group}

# leaf stalks hang on twig pieces, leaf blades on stalk tips
stalk_root, stalk_tip = {}, {}
for c in np.where(comp_mat == 5)[0]:
    v = verts_of(c)
    best = (9.0, None, None)
    for p in co[v]:
        _, i, d = stem_kd.find(p)
        if d < best[0]:
            best = (d, comp[stem_index[i]], p)
    stalk_root[c] = root[best[1]]
    stalk_tip[c] = co[v[np.argmax(((co[v] - best[2]) ** 2).sum(1))]]
stalks = list(stalk_root)
tip_kd = KDTree(len(stalks))
for i, c in enumerate(stalks):
    tip_kd.insert(stalk_tip[c], i)
tip_kd.balance()

twigs = collections.defaultdict(lambda: {'stems': [], 'stalks': [], 'leaves': []})
for c, r in root.items():
    twigs[r]['stems'].append(c)
for c, r in stalk_root.items():
    twigs[r]['stalks'].append(c)
for c in np.where(comp_mat >= 6)[0]:
    best = (9.0, None)
    for p in co[verts_of(c)]:
        _, i, d = tip_kd.find(p)
        if d < best[0]:
            best = (d, i)
    twigs[stalk_root[stalks[best[1]]]]['leaves'].append(c)
twigs = {r: t for r, t in twigs.items() if t['leaves']}


def leaf_points(twig_ids):
    return np.concatenate([co[verts_of(c)] for r in twig_ids for c in twigs[r]['leaves']])


# every twig hangs on the branch vertex nearest to any of its pieces; that point is its base
parent = {}
for r, t in twigs.items():
    best = (9.0, None, None)
    for c in t['stems']:
        for p in co[verts_of(c)]:
            _, i, d = branch_kd.find(p)
            if d < best[0]:
                best = (d, comp[branch_index[i]], p)
    parent[r], base[r] = best[1], best[2]

# sprays: k-means of the twigs that sit on the same branch
by_branch = collections.defaultdict(list)
for r in twigs:
    by_branch[parent[r]].append(r)
rng = np.random.default_rng(6)
sprays = []
for branch, members in by_branch.items():
    centre = {r: leaf_points([r]).mean(0) for r in members}
    free = sorted(members, key=lambda r: float(centre[r][2]))  # grow from the bottom of the branch upwards
    groups = []
    while free:
        target = rng.choice(SPRAY_SIZES, p=SPRAY_ODDS)
        group = [free.pop(0)]
        total = len(twigs[group[0]]['leaves'])
        while free and total < target:
            mid = np.mean([centre[r] for r in group], axis=0)
            # nearest twig, with some noise so that the groups interlock instead of slicing the branch evenly
            nxt = min(free, key=lambda r: float(np.linalg.norm(centre[r] - mid)) * rng.uniform(0.7, 1.3))
            free.remove(nxt)
            group.append(nxt)
            total += len(twigs[nxt]['leaves'])
        groups.append(group)
    # left-over crumbs join the nearest other group of the branch
    size = lambda g: sum(len(twigs[r]['leaves']) for r in g)
    for g in [g for g in groups if size(g) < 12]:
        if len(groups) > 1:
            groups.remove(g)
            mid = np.mean([centre[r] for r in g], axis=0)
            min(groups, key=lambda o: float(np.linalg.norm(np.mean([centre[r] for r in o], axis=0) - mid))).extend(g)
    sprays += [{'branch': branch, 'twigs': g} for g in groups]


def spray_frame(s):
    """Local frame of a spray. The origin is its joint: the lowest point where it hangs on the branch.
    Cards are built, scaled and turned around that point and the wind weight is zero there."""
    leaves = leaf_points(s['twigs'])
    bases = np.array([base[r] for r in s['twigs']])
    pts = np.vstack([leaves, bases])
    c = pts.mean(0)
    _, _, vt = np.linalg.svd(pts - c, full_matrices=False)
    axis = vt[0] if vt[0][2] >= 0 else -vt[0]
    axis = axis + np.array([0, 0, 0.6])  # poplar shoots point up; keeps flat clumps from lying sideways
    axis /= np.linalg.norm(axis)
    origin = bases[np.argmin(bases @ axis)]
    up = leaves.mean(0) - origin
    up /= np.linalg.norm(up)
    q = pts - c
    q = q - np.outer(q @ up, up)
    _, _, vt2 = np.linalg.svd(q, full_matrices=False)
    side = vt2[0] - up * (vt2[0] @ up)
    side /= np.linalg.norm(side)
    normal = np.cross(side, up)
    t = (pts - origin) @ up
    u = (pts - origin) @ side
    # a second joint higher up the same branch, pointing at the leaves that stick out furthest from the first axis
    second = None
    if len(s['twigs']) >= 4:
        height = (bases - origin) @ up
        joint = bases[np.argsort(height)[int(len(bases) * rng.uniform(0.35, 0.65))]]
        mids = np.array([leaf_points([r]).mean(0) for r in s['twigs']])
        rel = mids - origin
        away = np.linalg.norm(rel - np.outer(rel @ up, up), axis=1) + 0.5 * np.maximum(rel @ up, 0)
        chosen = [s['twigs'][i] for i in np.argsort(away)[::-1][:max(2, len(s['twigs']) // 3)]]
        target = leaf_points(chosen)
        up2 = target.mean(0) - joint
        up2 /= np.linalg.norm(up2)
        up2 = up2 + np.array([0, 0, 0.35])
        up2 /= np.linalg.norm(up2)
        reach = float(np.percentile((target - joint) @ up2, 97))
        if reach > 0.08:
            second = {'origin': joint, 'up': up2, 'length': reach}
    return {'second': second, 'origin': origin, 'up': up, 'side': side, 'normal': normal,
            'length': float(t.max() - min(t.min(), 0.0)), 'below': float(-min(t.min(), 0.0)),
            'width': 2 * float(np.percentile(np.abs(u), 99)),
            'leaves': sum(len(twigs[r]['leaves']) for r in s['twigs'])}


for s in sprays:
    s.update(spray_frame(s))

L = np.array([s['length'] for s in sprays])
W = np.array([s['width'] for s in sprays])
N = np.array([s['leaves'] for s in sprays])
print(TREE, 'twigs', len(twigs), 'sprays', len(sprays))
for label, a in (('length cm', L * 100), ('width cm', W * 100), ('leaves', N)):
    print('  ', label, 'p5/50/95', np.percentile(a, [5, 50, 95]).round().astype(int).tolist())

bpy.app.driver_namespace['p6'] = dict(
    tree=TREE, co=co, comp=comp, comp_mat=comp_mat, verts_of=verts_of, twigs=twigs, sprays=sprays, base=base,
    parent=parent, loop_vert=loop_vert, loop_start=loop_start, face_mat=face_mat)
