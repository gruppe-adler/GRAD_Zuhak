"""Tiling layers of the Mosque_01 v5 look: CC0 photo scans graded to the colours of the Meshy reference.

    python -I mosque_v5_layers.py <download_dir>

Plaster scans: the mosque's own source folder (Poly Haven, OpenGL normals, green is flipped here).
Concrete: Poly Haven concrete_floor_worn_02, downloaded into <download_dir> if missing (DirectX normals).
BCR: RGB albedo, A roughness.  NMO: R normal X, G normal Y (DirectX), B metal (0), A AO.
"""
import glob, json, os, sys, urllib.request

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "..", "Prefabs", "Structures", "Mosque_01", "_Layers"))
SCANS = r"D:\gronom\Auftraege\2016\GruppeAdler\Modding\bamiyan_highway\blender\mosque\textures"
RES = 2048

# name: (scan, target albedo sRGB, albedo contrast, normal strength, metres per repeat)
LAYERS = {
    "Plaster":   ("beige_wall_001", (186, 165, 137), 1.0, 1.0, 2.0),
    "Band":      ("beige_wall_002", (158, 132, 103), 1.0, 1.0, 1.6),
    "Joint":     ("white_stucco", (208, 201, 189), 1.0, 0.8, 1.2),
    "PlasterOld": ("worn_plaster_wall", (170, 152, 128), 0.45, 0.6, 2.0),
    "Trim":      ("white_stucco", (176, 163, 146), 1.0, 1.0, 1.0),
    "Concrete":  ("concrete_floor_worn_02", (158, 149, 136), 0.85, 1.0, 2.0),
    "ConcreteDark": ("concrete_floor_worn_02", (124, 115, 102), 1.1, 1.0, 1.7),
    "Dome":      ("beige_wall_001", (192, 171, 143), 1.0, 0.7, 2.0),
    "Rib":       ("beige_wall_002", (172, 148, 118), 0.8, 0.8, 1.2),
}
PREFIX = "MosqueV5Layer_"


def to_linear(v):
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def to_srgb(v):
    return np.where(v <= 0.0031308, v * 12.92, 1.055 * np.maximum(v, 0) ** (1 / 2.4) - 0.055)


def read(path):
    a = np.array(Image.open(path))
    a = a.astype(np.float32) / (65535.0 if a.dtype != np.uint8 else 255.0)
    if a.shape[:2] != (RES, RES):
        planes = [a] if a.ndim == 2 else [a[..., i] for i in range(a.shape[2])]
        # a non-square scan (beige_wall_002 is 4:1) is repeated to a square first, so it keeps its scale
        planes = [np.tile(p, (max(1, p.shape[1] // p.shape[0]), 1)) for p in planes]
        planes = [np.array(Image.fromarray(p, "F").resize((RES, RES), Image.LANCZOS)) for p in planes]
        a = planes[0] if a.ndim == 2 else np.stack(planes, -1)
    return a


def grey(a):
    return a if a.ndim == 2 else a[..., 0]


def fetch(download, name):
    folder = os.path.join(download, name)
    os.makedirs(folder, exist_ok=True)
    ua = {"User-Agent": "asset-fetch/1.0"}
    get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=ua), timeout=300).read()
    files = None
    for key in ("Diffuse", "nor_dx", "Rough", "AO"):
        if glob.glob(os.path.join(folder, key + ".*")):
            continue
        files = files or json.loads(get("https://api.polyhaven.com/files/" + name))
        if key in files:
            entry = files[key]["2k"]
            fmt = "png" if "png" in entry else "jpg"
            open(os.path.join(folder, key + "." + fmt), "wb").write(get(entry[fmt]["url"]))
    return folder


def maps(download, scan):
    """(albedo, normal DirectX xy, roughness, ao) of one scan."""
    local = os.path.join(SCANS, scan)
    if os.path.isdir(local):
        pick = lambda tag: glob.glob(os.path.join(local, "*_%s_*" % tag))[0]
        normal = read(pick("nor_gl"))[..., :2].copy()
        normal[..., 1] = 1.0 - normal[..., 1]
        return read(pick("diff"))[..., :3], normal, grey(read(pick("rough"))), np.ones((RES, RES), np.float32)
    folder = fetch(download, scan)
    pick = lambda key: glob.glob(os.path.join(folder, key + ".*"))
    ao = grey(read(pick("AO")[0])) if pick("AO") else np.ones((RES, RES), np.float32)
    return read(pick("Diffuse")[0])[..., :3], read(pick("nor_dx")[0])[..., :2], grey(read(pick("Rough")[0])), ao


def save(name, rgb, alpha):
    rgba = (np.clip(np.dstack([rgb, alpha]), 0, 1) * 255 + 0.5).astype(np.uint8)
    Image.fromarray(rgba, "RGBA").save(os.path.join(OUT, name + ".tif"), compression="tiff_adobe_deflate",
                                    tiffinfo={317: 2})       # horizontal prediction: same pixels, a fifth smaller than LZW


def main(download):
    os.makedirs(OUT, exist_ok=True)
    for name, (scan, target, contrast, relief, _) in LAYERS.items():
        albedo, normal, rough, ao = maps(download, scan)
        goal = to_linear(np.array(target, np.float32) / 255.0)
        linear = to_linear(albedo)
        linear = linear * (goal / np.maximum(linear.reshape(-1, 3).mean(0), 1e-4))
        linear = goal + (linear - goal) * contrast
        normal = 0.5 + (normal - 0.5) * relief
        save(PREFIX + name + "_BCR", to_srgb(np.clip(linear, 0, 1)), np.clip(rough, 0.55, 1.0))
        save(PREFIX + name + "_NMO", np.dstack([normal, np.zeros((RES, RES), np.float32)]), ao)
        print("layer", name, "<-", scan, "rough %.2f" % rough.mean())


if __name__ == "__main__":
    main(sys.argv[1])
