"""Poplar 6: where each texel of the trunk-bark column comes from in the source trunk photo.

Run inside Blender once (before p6_textures.py), with the source blend open. Writes atlas/bark_map.npz (per texel the
source UV) and atlas/bark_layout.json (where the two columns sit in the bark sheet; p6_build.py maps the stems with it).

The stems of the game trees are regular ring meshes with a plain cylindrical mapping, so the source trunk's unwrap is
re-projected: for every (angle, height) a ray from the trunk's axis finds the source surface and its UV. That makes
the column seamless around the trunk. Column "foot" is the real trunk's lowest FOOT_M (furrowed base, knots), used
once; it fades at its top into column "stem", the calm branch bark, which repeats every STEM_M going up
(p6_textures.py makes that one).
"""
import bpy
import json
import math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.interpolate import poly_3d_calc

SOURCE = 'Poplar V6_8m'
ATLAS = "C:/Users/nomisum/Documents/GZ_Poplar_work/atlas"
SHEET = 2048                 # px of the bark sheet
WIDTH, PAD = 600, 40         # px of one column's content and of the wrapped margin on each side
FOOT_M = 2.0                 # m of trunk in the foot column (the source trunk's own unwrap ends there)
# the stem column is two stacked tiles of the branch bark, each one wrap wide and two wraps high; FADE_M is the stretch
# at the foot column's top that blends into it
STEM_M, FADE_M = 1.28, 0.2

me = bpy.data.objects[SOURCE].data
co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3).astype(float)
zmin = co[:, 2].min()
foot = co[co[:, 2] < zmin + 0.05].mean(0)
co -= (foot[0], foot[1], zmin)
uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)

faces = [p for p in me.polygons if p.material_index == 0]  # the trunk's own unwrap
verts = [list(p.vertices) for p in faces]
points = [Vector(c) for c in co]
tree = BVHTree.FromPolygons(points, verts)
trunk = co[sorted({v for f in verts for v in f})]
levels = np.arange(0.0, trunk[:, 2].max(), 0.05)
centres = []
for z in levels:
    near = trunk[np.abs(trunk[:, 2] - z) < 0.06]
    centres.append((near[:, :2].max(0) + near[:, :2].min(0)) / 2)
centres = np.array(centres)


def sample(z_values):
    """Source UV for a column: rows at the heights z_values, WIDTH angles each."""
    out = np.full((len(z_values), WIDTH, 2), np.nan, np.float32)
    directions = [Vector((math.cos(a), math.sin(a), 0.0)) for a in (np.arange(WIDTH) + 0.5) / WIDTH * math.tau]
    for row, z in enumerate(z_values):
        z = max(float(z), 0.012)
        origin = Vector((float(np.interp(z, levels, centres[:, 0])), float(np.interp(z, levels, centres[:, 1])), z))
        for column, direction in enumerate(directions):
            hit, _, index, _ = tree.ray_cast(origin, direction, 1.0)
            if hit is None:
                continue
            face = faces[index]
            weights = poly_3d_calc([points[v] for v in verts[index]], hit)
            loops = range(face.loop_start, face.loop_start + face.loop_total)
            out[row, column] = sum((uv[i] * w for i, w in zip(loops, weights)), np.zeros(2))
    return out


up = (np.arange(SHEET) + 0.5) / SHEET  # v of every sheet row, bottom first
np.savez_compressed(ATLAS + "/bark_map.npz", foot=sample(up * FOOT_M))
layout = {'width': WIDTH, 'pad': PAD, 'foot_px': PAD, 'stem_px': WIDTH + 3 * PAD, 'foot_m': FOOT_M, 'stem_m': STEM_M,
          'fade_m': FADE_M, 'sheet': SHEET}
json.dump(layout, open(ATLAS + "/bark_layout.json", "w"), indent=1)
missed = np.isnan(np.load(ATLAS + "/bark_map.npz")['foot'][..., 0])
print('texels without a hit: %d' % missed.sum())
