"""Dry run of the tunnel plan: carve it into a coarse solid and walk it.

Takes seconds instead of a full build. Needs REF_Meshy_Castle in the file.
"""
import os
import numpy as np
import openvdb as vdb

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name):
    path = os.path.join(HERE, name)
    ns = {"__file__": path, "__name__": "x"}
    exec(compile(open(path).read(), path, "exec"), ns)
    return ns


def run():
    geo, walk = _load("build_geometry.py"), _load("check_walk.py")
    VS = walk["VS"]
    BAND = geo["BAND"]
    grid = geo["source_grid"]()
    mesh_pts, tris, quads = grid.convertToPolygons(isovalue=0.0)
    all_tris = np.concatenate([np.asarray(tris), np.asarray(quads)[:, [0, 1, 2]], np.asarray(quads)[:, [0, 2, 3]]])
    coarse = vdb.FloatGrid.createLevelSetFromPolygons(
        np.asarray(mesh_pts, np.float64), triangles=all_tris.astype(np.uint32),
        transform=vdb.createLinearTransform(voxelSize=VS), halfWidth=3)
    origin = np.floor(np.array([-58, -23, -1.0]) / VS).astype(int)
    shape = tuple(np.ceil(np.array([116, 46, 27]) / VS).astype(int))
    f = np.empty(shape, np.float32)
    coarse.copyToArray(f, ijk=tuple(int(v) for v in origin))
    axes = [(np.arange(shape[i], dtype=np.float32) + origin[i]) * VS for i in range(3)]
    air = np.full(shape, 9.0, np.float32)
    steps = np.full(shape, 9.0, np.float32)
    for s in geo["voids"]():
        idx = [np.where((axes[i] >= s.lo[i]) & (axes[i] <= s.hi[i]))[0] for i in range(3)]
        sl = tuple(slice(v[0], v[-1] + 1) for v in idx)
        gx, gy, gz = np.meshgrid(*[axes[i][sl[i]] for i in range(3)], indexing="ij")
        p = np.stack([gx.ravel(), gy.ravel(), gz.ravel()], 1)
        f[sl] = np.minimum(f[sl], s.slab(p).reshape(f[sl].shape))
        air[sl] = np.minimum(air[sl], s.air(p, 0.0).reshape(f[sl].shape))
        if getattr(s, "stairs", False):
            steps[sl] = np.minimum(steps[sl], s.treads(p).reshape(f[sl].shape))
    free = np.minimum(np.maximum(f, -air), steps) > 0

    wide = free.copy()
    for ax in (0, 1):
        wide &= np.roll(free, 1, ax) & np.roll(free, -1, ax)
    fit = np.ones(shape, bool)
    for k in range(walk["CLEAR"]):
        fit &= np.roll(wide if k >= walk["STEP"] else free, -k, 2)
    stand = fit & ~np.roll(free, 1, 2)
    stand[:, :, 0] = False
    stand[:, :, -walk["CLEAR"]:] = False
    return walk["check_tunnels"](stand_origin=(stand, origin))
