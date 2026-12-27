"""Height map of the monk-eagle relief from its reference picture: adler_height.npz, read by adler_relief.py.
One height for everything: the mesh takes the coarse shape, the texture the rest, so both always show the same figure.
Run once with a normal Python (numpy, scipy, opencv, onnxruntime), not in Blender:
  python adler_depth.py <reference jpg> <Depth-Anything-V2-Small model.onnx> [preview.jpg]
The model (Apache 2.0, onnx-community/depth-anything-v2-small) only measures the picture; nothing of it ends up in the game."""
import os, sys
import cv2
import numpy as np
import onnxruntime as ort
from scipy import ndimage as ni

SUB = 4                              # height pixels per picture pixel
X0, X1, Y0, Y1 = 27, 389, 7, 498     # the stele in the picture
PANEL_W, PANEL_H = 1.38, 2.24        # m, the relief field of the panel
STRETCH = 1.08                       # the stele is wider than the field: a little taller, the rest stays plain stone above it
FRAME, DEPTH_M = 0.655, 0.56         # depth value of the stele's frame (= wall face + 3 cm), m per unit of depth

img = cv2.imread(sys.argv[1])[..., ::-1].astype(np.float32) / 255
H, W = img.shape[:2]
net = ort.InferenceSession(sys.argv[2], providers=["CPUExecutionProvider"])
D = np.zeros((H * SUB, W * SUB), np.float32)
for scale, w8 in ((518, 1.0), (770, 1.0), (1022, 2.0)):
    h, w = [int(round(x * scale / max(H, W) / 14)) * 14 for x in (H, W)]
    for flip in (0, 1):
        x = cv2.resize(img, (w, h), interpolation=cv2.INTER_CUBIC)
        x = x[:, ::-1] if flip else x
        x = ((x - [.485, .456, .406]) / [.229, .224, .225]).transpose(2, 0, 1)[None].astype(np.float32)
        d = net.run(None, {net.get_inputs()[0].name: x})[0][0]
        d = d[:, ::-1] if flip else d
        D += cv2.resize((d - d.min()) / (d.max() - d.min()), (W * SUB, H * SUB), interpolation=cv2.INTER_CUBIC) * w8 / 8
up = lambda a: cv2.resize(a.astype(np.float32), (W * SUB, H * SUB), interpolation=cv2.INTER_CUBIC)
# the stele: warm stone against the grey backdrop, the biggest piece of it (a neighbour looks in at the left edge)
warm = ni.binary_opening(ni.gaussian_filter(img[..., 0] - img[..., 2], 0.8) > 0.045, iterations=2)
lab, n = ni.label(warm)
stele = ni.binary_fill_holes(lab == 1 + np.argmax(ni.sum(warm, lab, range(1, n + 1))))
stele = np.clip(ni.gaussian_filter(up(ni.binary_erosion(stele, iterations=1)), 2.0), 0, 1)
# brightness without the drawn outlines, in two sizes of detail
lum = img @ np.array([.299, .587, .114], np.float32)
ink = np.clip((ni.maximum_filter(lum, 5) - lum - 0.10) / 0.12, 0, 1) * (ni.minimum_filter(img.max(-1), 1) < 0.35)
lum = np.where(ink > 0.5, ni.median_filter(lum, 7), lum)
L = up(ni.gaussian_filter(lum, 0.5))
g = lambda a, s: ni.gaussian_filter(a, s * SUB)
mid, fine = np.clip(g(L, 1.2) - g(L, 7), -0.16, 0.16), np.clip(L - g(L, 1.2), -0.12, 0.12)
h = 0.03 + (D - FRAME) * DEPTH_M
h = np.where(h > 0.05, 0.05 + (h - 0.05) * 0.75, h)          # hands and base: a little flatter
h = np.where(h < -0.115, -0.115 + (h + 0.115) * 0.4, h)
h = h + 0.050 * mid + 0.055 * fine
h = np.where(h > 0.075, 0.075 + 0.03 * np.tanh((h - 0.075) / 0.03), h)          # no flat clipped patches
edge = ni.distance_transform_edt(stele > 0.5) / SUB
h = np.maximum(h, np.where(edge < 9, 0.022 + 0.035 * mid, -1))          # the measured depth drops towards the backdrop: not a groove round the stele
h = np.maximum(h, -0.130) * stele
cove = np.clip((-h - 0.035) / 0.05, 0, 1) * stele
# into the field, standing on its lower edge
c = (slice(Y0 * SUB, Y1 * SUB), slice(X0 * SUB, X1 * SUB))
w = (X1 - X0) * SUB
full = int(round(w * PANEL_H / PANEL_W))
high = min(int(round((Y1 - Y0) * SUB * STRETCH)), full)
out = {}
for k, a in (("height", h), ("stele", stele), ("cove", cove)):
    f = np.zeros((full, w), np.float32)
    f[full - high:] = cv2.resize(a[c], (w, high), interpolation=cv2.INTER_LINEAR)
    out[k] = f
np.savez_compressed(os.path.join(os.path.dirname(os.path.abspath(__file__)), "adler_height.npz"), height=np.round((out["height"] + 0.2) / 0.4 * 65535).clip(0, 65535).astype(np.uint16),
                    stele=(out["stele"].clip(0, 1) * 255).astype(np.uint8), cove=(out["cove"].clip(0, 1) * 255).astype(np.uint8))
print("height", out["height"].shape, "from %.3f to %.3f m" % (out["height"].min(), out["height"].max()))
if len(sys.argv) > 3:          # lit from the upper left
    z = out["height"]
    px = PANEL_W / w
    gy, gx = np.gradient(z, px)
    nn = 1 / np.sqrt(gx ** 2 + gy ** 2 + 1)
    s = np.clip((-gx * -0.55 + -gy * -0.55 + 0.63) * nn, 0, 1)
    cv2.imwrite(sys.argv[3], np.hstack([(s * 255).astype(np.uint8), ((z + .14) / .26 * 255).clip(0, 255).astype(np.uint8)]))
