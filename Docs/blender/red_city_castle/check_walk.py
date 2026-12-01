"""Walk test on the finished mesh.

Voxelises it at 0.2 m, marks every cell a standing soldier fits in (floor below,
1.8 m clear, about 0.6 m wide), links neighbours with steps of up to 0.4 m and
reports which tunnel nodes are connected to each other and to the outside.

check(object_name) prints the report and returns the unreachable node names.
"""
import bpy, os
from collections import deque
import numpy as np
import openvdb as vdb

HERE = os.path.dirname(os.path.abspath(__file__))
_ns = {}
exec(open(os.path.join(HERE, "tunnel_plan.py")).read(), _ns)
NODES, EDGES = _ns["NODES"], _ns["EDGES"]

VS = 0.2
CLEAR = 9      # cells of headroom (1.8 m)
STEP = 2       # cells of step up / down (0.4 m)


def standable(obj_name):
    me = bpy.data.objects[obj_name].data
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    me.calc_loop_triangles()
    tr = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", tr)
    grid = vdb.FloatGrid.createLevelSetFromPolygons(
        co.reshape(-1, 3).astype(np.float64), triangles=tr.reshape(-1, 3).astype(np.uint32),
        transform=vdb.createLinearTransform(voxelSize=VS), halfWidth=3)
    origin = np.floor(np.array([-58, -23, -1.0]) / VS).astype(int)
    shape = tuple(np.ceil(np.array([116, 46, 27]) / VS).astype(int))
    f = np.empty(shape, np.float32)
    grid.copyToArray(f, ijk=tuple(int(v) for v in origin))
    air = f > 0
    del f
    wide = air.copy()
    for ax in (0, 1):
        wide &= np.roll(air, 1, ax) & np.roll(air, -1, ax)
    # lowest cell may be half a step up on rough floor
    fit = np.ones(shape, bool)
    for k in range(CLEAR):
        fit &= np.roll(wide if k >= STEP else air, -k, 2)
    stand = fit & ~np.roll(air, 1, 2)
    stand[:, :, 0] = False
    stand[:, :, -CLEAR:] = False
    return stand, origin


def components(stand):
    label = np.zeros(stand.shape, np.int32)
    sizes = [0]
    nx, ny, nz = stand.shape
    cells = set(zip(*(c.tolist() for c in np.nonzero(stand))))
    n = 0
    while cells:
        n += 1
        start = cells.pop()
        queue = deque([start])
        label[start] = n
        count = 1
        while queue:
            i, j, k = queue.popleft()
            for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                for dk in range(-STEP, STEP + 1):
                    c = (i + di, j + dj, k + dk)
                    if c in cells:
                        cells.remove(c)
                        label[c] = n
                        queue.append(c)
                        count += 1
        sizes.append(count)
    return label, sizes


def near(label, origin, p, radius=1.4, height=1.0):
    c = np.round(np.array(p) / VS).astype(int) - origin
    r, h = int(radius / VS), int(height / VS)
    lo = np.maximum(c - [r, r, h], 0)
    block = label[lo[0]:c[0] + r + 1, lo[1]:c[1] + r + 1, lo[2]:c[2] + h + 1]
    found = block[block > 0]
    return found


def tunnels_only(stand, origin):
    """The standable cells that lie inside the planned corridors, nothing else."""
    keep = np.zeros(stand.shape, bool)
    for a, b, kind, width, height in EDGES:
        pa, pb = np.array(NODES[a][0]), np.array(NODES[b][0])
        n = int(np.linalg.norm(pb - pa) / VS) + 1
        r = int(round((width / 2 + 0.2) / VS))
        for t in np.linspace(0, 1, n * 2):
            c = np.round((pa + (pb - pa) * t) / VS).astype(int) - origin
            keep[c[0] - r:c[0] + r + 1, c[1] - r:c[1] + r + 1, c[2] - 4:c[2] + 6] = True
    return stand & keep


def check_tunnels(obj_name="HI_Castle", stand_origin=None):
    """Can every node be reached from the central hall without leaving the corridors?"""
    stand, origin = stand_origin or standable(obj_name)
    label, sizes = components(tunnels_only(stand, origin))
    home = near(label, origin, NODES["hCentral"][0])
    main = int(np.bincount(home).argmax()) if len(home) else -1
    missing = [n for n, (pos, kind) in NODES.items() if main not in near(label, origin, pos)]
    print(f"tunnels only: {len(NODES) - len(missing)} of {len(NODES)} nodes reachable from the central hall")
    for n in missing:
        found = near(label, origin, NODES[n][0])
        print("  cut off:", n, NODES[n][0], "regions", sorted(set(found.tolist()))[:4])
    broken = []
    for a, b, kind, width, height in EDGES:
        pa, pb = np.array(NODES[a][0]), np.array(NODES[b][0])
        length = np.linalg.norm(pb - pa)
        gaps = [round(float(s), 1) for s in np.arange(0.5, length - 0.4, 0.5)
                if main not in near(label, origin, pa + (pb - pa) * s / length, radius=0.8, height=0.8)]
        if gaps:
            broken.append((a, b, len(gaps), gaps[0], gaps[-1], round(float(length), 1)))
    for item in broken:
        print("  gap on %s - %s: %d samples between %.1f and %.1f m of %.1f" % item)
    return missing


def check(obj_name="HI_Castle"):
    stand, origin = standable(obj_name)
    label, sizes = components(stand)
    # the outside is whatever the open ground in front of and behind the castle belongs to
    outside = set()
    for x in range(-45, 46, 15):
        for y in (-14.0, 13.0):
            i, j = int(round(x / VS)) - origin[0], int(round(y / VS)) - origin[1]
            column = label[i, j, :]
            top = np.nonzero(column)[0]
            if len(top):
                outside.add(int(column[top[0]]))
    main = max(outside, key=lambda c: sizes[c]) if outside else 0
    print("walkable regions on the ground outside:", sorted(outside, key=lambda c: -sizes[c])[:5],
          "largest", sizes[main], "cells")
    missing = []
    for name, (pos, kind) in NODES.items():
        found = near(label, origin, pos)
        if main in found:
            continue
        ids = sorted(set(found.tolist()), key=lambda c: -sizes[c])[:3]
        missing.append(name)
        print(f"  NOT CONNECTED {name:12} {pos}  nearby regions {[(c, sizes[c]) for c in ids]}")
    print(f"{len(NODES) - len(missing)} of {len(NODES)} nodes walkable from outside")
    return missing
