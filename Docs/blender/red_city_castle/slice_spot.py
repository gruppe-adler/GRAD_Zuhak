"""Cross sections through the finished castle at marker barrels.

    blender --background --factory-startup --python slice_spot.py -- <marker> [...]

Per marker one row: plan view, section along X, section along Y (18 x 14 m,
rock brown, air dark, barrel yellow). Writes _scratch/diag/slice.png.
"""
import bpy, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    path = os.path.join(HERE, name)
    ns = {"__file__": path, "__name__": "lib"}
    exec(compile(open(path, encoding="utf-8").read(), path, "exec"), ns)
    return ns


markers = load("markers.py")["MARKERS"]
L = load("lighting.py")
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "_scratch", "game.blend"))
solid, origin = L["solid_grid"]()
VS = L["VS"]
SCALE = 7


def panel(p, fixed):
    c = np.round(np.array(p) / VS).astype(int) - origin
    axes = [a for a in range(3) if a != fixed]
    half = [int(9 / VS), int(7 / VS) if axes[1] == 2 else int(9 / VS)]
    index = [None, None, None]
    index[fixed] = c[fixed]
    ranges = [np.clip(np.arange(c[a] - h, c[a] + h), 0, solid.shape[a] - 1) for a, h in zip(axes, half)]
    index[axes[0]], index[axes[1]] = np.meshgrid(*ranges, indexing="ij")
    s = solid[tuple(index)]
    img = np.where(s.T[::-1][..., None], (0.62, 0.36, 0.24), (0.08, 0.09, 0.12))
    h, w = img.shape[:2]
    img[h // 2 - 1:h // 2 + 2, w // 2 - 1:w // 2 + 2] = (1.0, 0.9, 0.1)
    img = np.repeat(np.repeat(img, SCALE, 0), SCALE, 1)
    full = np.full((int(18 / VS) * SCALE, int(18 / VS) * SCALE, 3), 0.5)
    full[:img.shape[0], :img.shape[1]] = img
    return full


names = sys.argv[sys.argv.index("--") + 1:]
rows = []
for name in names:
    p = np.array(markers[name]) + (0, 0, 0.6)
    parts = [panel(p, 2), np.ones((int(18 / VS) * SCALE, 8, 3)), panel(p, 0), np.ones((int(18 / VS) * SCALE, 8, 3)), panel(p, 1)]
    rows += [np.concatenate(parts, 1), np.ones((10, sum(x.shape[1] for x in parts), 3))]
    print(name, "plan view | section looking along X (right = rear) | section looking along Y")
sheet = np.concatenate(rows, 0).astype(np.float32)
h, w = sheet.shape[:2]
rgba = np.ones((h, w, 4), np.float32)
rgba[..., :3] = sheet[::-1]
img = bpy.data.images.new("slice", w, h, alpha=True)
img.pixels = rgba.ravel()
img.filepath_raw = os.path.join(HERE, "_scratch", "diag", "slice.png")
img.file_format = "PNG"
img.save()
