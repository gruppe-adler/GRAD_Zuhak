"""Writes previews/tunnel_plan.png: plan view and front elevation of the network
over the solid reference, with every entrance numbered.

Exec inside Blender after the reference is loaded.
"""
import bpy, math, os
import numpy as np
import openvdb as vdb

HERE = os.path.dirname(os.path.abspath(__file__))
base = {"__file__": os.path.join(HERE, "show_plan.py"), "__name__": "x"}
src = open(os.path.join(HERE, "show_plan.py")).read().split("solid, origin = solid_grid()")[0]
exec(src, base)
NODES, EDGES, HALLS, VS = base["NODES"], base["EDGES"], base["HALLS"], base["VS"]
solid, origin = base["solid_grid"]()

PPM = 16  # pixels per metre
X0, X1, Y0, Y1, Z0, Z1 = -57, 57, -21, 21, -1, 24

FONT = {
    "0": "111101101101111", "1": "010110010010111", "2": "111001111100111", "3": "111001111001111",
    "4": "101101111001001", "5": "111100111001111", "6": "111100111101111", "7": "111001001001001",
    "8": "111101111101111", "9": "111101111001111", "A": "010101111101101", "B": "110101110101110",
    "C": "111100100100111", "D": "110101101101110", "E": "111100110100111", "F": "111100110100100",
    "L": "100100100100111", "N": "101111111111101", "O": "111101101101111", "P": "111101111100100",
    "R": "110101110101101", "T": "111010010010010", "V": "101101101101010", "I": "111010010010111",
    "W": "101101111111101", " ": "000000000000000", "-": "000000111000000",
}


def text(img, s, x, y, color, k=4):
    for ch in s:
        for i, bit in enumerate(FONT[ch]):
            if bit == "1":
                img[y + (i // 3) * k:y + (i // 3) * k + k, x + (i % 3) * k:x + (i % 3) * k + k] = color
        x += 4 * k


def line(img, p, q, color, r):
    n = int(max(abs(q[0] - p[0]), abs(q[1] - p[1]))) + 1
    for t in np.linspace(0, 1, n):
        u, v = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
        img[max(int(v) - r, 0):int(v) + r + 1, max(int(u) - r, 0):int(u) + r + 1] = color


def box(img, u, v, r, color):
    img[max(v - r, 0):v + r + 1, max(u - r, 0):u + r + 1] = color


def sample(index, count, lo):
    return np.clip(np.round((lo + (np.arange(count) + 0.5) / PPM) / VS).astype(int) - origin[index], 0, solid.shape[index] - 1)


W = (X1 - X0) * PPM
# plan: shade by the height of the top surface
top = np.where(solid.any(2), (solid.shape[2] - 1 - np.argmax(solid[:, :, ::-1], 2) + origin[2]) * VS, -5.0)
H = (Y1 - Y0) * PPM
t = top[np.ix_(sample(0, W, X0), sample(1, H, Y0))].T[::-1]
plan = np.where(t[..., None] < -1, np.array([0.09, 0.09, 0.11]), (0.18 + np.clip(t / 24, 0, 1) * 0.55)[..., None] * np.array([1.0, 0.86, 0.76]))
# front elevation: silhouette, darker where the mass is thin
thick = solid.sum(1) * VS
He = (Z1 - Z0) * PPM
e = thick[np.ix_(sample(0, W, X0), sample(2, He, Z0))].T[::-1]
elev = np.where(e[..., None] <= 0, np.array([0.09, 0.09, 0.11]), (0.22 + np.clip(e / 30, 0, 1) * 0.42)[..., None] * np.array([1.0, 0.86, 0.76]))

LOWER, STAIR, UPPER, ENTRY = (1.0, 0.62, 0.1), (0.2, 0.9, 0.4), (0.3, 0.7, 1.0), (1.0, 0.95, 0.2)
to_plan = lambda p: ((p[0] - X0) * PPM, (Y1 - p[1]) * PPM)
to_elev = lambda p: ((p[0] - X0) * PPM, (Z1 - (p[2] + 1.0)) * PPM)

for img, proj in ((plan, to_plan), (elev, to_elev)):
    for name, (sx, sy, sz) in HALLS.items():
        x, y, z = NODES[name][0]
        a = proj((x - sx / 2, y + sy / 2, z + sz - 1.0))
        b = proj((x + sx / 2, y - sy / 2, z - 1.0))
        img[int(a[1]):int(b[1]), int(a[0]):int(b[0])] = (0.85, 0.35, 0.15)
    for a, b, kind, w, h in EDGES:
        pa, pb = NODES[a][0], NODES[b][0]
        color = STAIR if kind == "stairs" else (UPPER if min(pa[2], pb[2]) > 6.5 else LOWER)
        line(img, proj(pa), proj(pb), color, 4)

mouths = sorted((n for n, v in NODES.items() if v[1] == "mouth"), key=lambda n: (NODES[n][0][0], NODES[n][0][1]))
for i, name in enumerate(mouths, 1):
    for img, proj in ((plan, to_plan), (elev, to_elev)):
        u, v = (int(c) for c in proj(NODES[name][0]))
        box(img, u, v, 8, ENTRY)
        side = -34 if NODES[name][0][1] >= 0 else 12
        text(img, str(i), u - 8, max(v + (side if img is plan else (-34 if i % 2 else 14)), 2), (1, 1, 1))
    print(i, name, NODES[name][0])

text(plan, "PLAN   REAR", 12, 12, (1, 1, 1), 5)
text(plan, "FRONT", 12, H - 40, (1, 1, 1), 5)
text(elev, "FRONT ELEVATION", 12, 12, (1, 1, 1), 5)
sheet = np.concatenate([plan, np.ones((8, W, 3)), elev], 0).astype(np.float32)
h, w = sheet.shape[:2]
rgba = np.ones((h, w, 4), np.float32)
rgba[..., :3] = sheet[::-1]
im = bpy.data.images.new("plan_sheet", w, h, alpha=True)
im.pixels = rgba.ravel()
im.filepath_raw = os.path.join(HERE, "previews", "tunnel_plan.png")
im.file_format = "PNG"
im.save()
bpy.data.images.remove(im)
