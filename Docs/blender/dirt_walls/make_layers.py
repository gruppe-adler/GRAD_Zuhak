"""Download CC0 Poly Haven scans and pack them as Enfusion BCR (rgb, a=roughness) and NMO (nx, ny DirectX, metal, ao)."""
import io, json, os, sys, urllib.request
import numpy as np
from PIL import Image

UA = {"User-Agent": "texture-fetch/1.0"}
OUT = sys.argv[1]
ADDON = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
# linear mean colour of each layer, matched by eye to the reference picture (material tints stay at 1)
TARGET = {"Mud": (0.40, 0.285, 0.175), "Broken": (0.37, 0.262, 0.160), "Straw": (0.56, 0.45, 0.22),
          "Stone": (0.30, 0.255, 0.20), "Plates": (0.425, 0.305, 0.192), "Wood": (0.36, 0.315, 0.255),
          "Plaster": (0.50, 0.405, 0.30)}
ONLY = sys.argv[2:]                                # layer names to (re)make; none = all
DESATURATE = {"Wood": 0.45}                        # sun bleached timber goes silver


CONTRAST = {"Mud": 1.15, "Broken": 0.6, "Plates": 1.2, "Wood": 1.2, "Plaster": 1.0}   # keep the cracks crisp; flatten the speckle of the broken earth


# dry earth is matte; some scans were taken damp or polished
ROUGH = {"Broken": 238, "Plates": 232, "Wood": 222, "Plaster": 215}


def recolour(rgb, target, contrast=1.0):
    """Move the mean colour to the target in linear space, keeping the scan's local contrast."""
    lin = (rgb / 255.0) ** 2.2
    lin *= np.array(target, np.float32) / lin.reshape(-1, 3).mean(axis=0, dtype=np.float64)
    lin = np.array(target, np.float32) + (lin - np.array(target, np.float32)) * contrast
    return np.clip(lin, 0, 1) ** (1 / 2.2) * 255.0 + 0.5
LAYERS = {"Mud": "clay_block_wall", "Broken": "brown_mud_dry", "Straw": "reed_roof_03",
          "Plates": "mud_cracked_dry_riverbed_002", "Wood": "rough_wood",
          "Plaster": "beige_wall_001"}
RES = {"Plates": "4k", "Plaster": "4k"}       # tiled 3.2 m wide for big plates, so it needs the pixels


def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read()


report = json.load(open(os.path.join(OUT, "layers.json"))) if ONLY else {}
for name, slug in LAYERS.items():
    if ONLY and name not in ONLY:
        continue
    files = json.loads(get("https://api.polyhaven.com/files/" + slug))
    info = json.loads(get("https://api.polyhaven.com/info/" + slug))

    def img(key, mode):
        url = files[key][RES.get(name, "2k")]["png" if key == "nor_dx" else "jpg"]["url"]
        return np.array(Image.open(io.BytesIO(get(url))).convert(mode), np.float32)

    diff = img("Diffuse", "RGB")
    nor = img("nor_dx", "RGB")
    if nor.max() > 255:
        nor /= 257.0
    rough = img("Rough", "L")
    if name in ROUGH:
        rough = np.clip(rough - np.median(rough) + ROUGH[name], 0, 255)
    ao = img("AO", "L") if "AO" in files else np.full(rough.shape, 255.0, np.float32)
    diff = recolour(diff, TARGET[name], CONTRAST.get(name, 1.0))
    if name in DESATURATE:
        grey = diff @ np.array((0.2126, 0.7152, 0.0722), np.float32)
        diff = diff + (grey[..., None] - diff) * DESATURATE[name]
    bcr = np.dstack([diff, rough]).astype(np.uint8)
    nmo = np.dstack([nor[..., 0], nor[..., 1], np.zeros_like(rough), ao]).astype(np.uint8)
    for kind, a in (("BCR", bcr), ("NMO", nmo)):
        Image.fromarray(a, "RGBA").save(os.path.join(OUT, "DirtWallLayer_%s_%s.tif" % (name, kind)), compression="tiff_lzw")
    lin = ((diff / 255.0) ** 2.2).reshape(-1, 3).mean(axis=0, dtype=np.float64)
    report[name] = {"source": slug, "size_m": [d / 1000 for d in info.get("dimensions", [0, 0])],
                    "mean_albedo_linear": [round(float(x), 4) for x in lin]}
    print(name, report[name])
# stones: the project's dark stone layer, lifted to the reference's warm grey (its NMO is used as it is)
if not ONLY or "Stone" in ONLY:
    stone = np.array(Image.open(os.path.join(ADDON, "Prefabs", "Rocks", "Cliffs", "_Layers", "CliffLayer_StoneDark_BCR.tif"))
                     .convert("RGBA").resize((2048, 2048), Image.LANCZOS), np.float32)
    stone[..., :3] = recolour(stone[..., :3], TARGET["Stone"])
    Image.fromarray(stone.astype(np.uint8), "RGBA").save(os.path.join(OUT, "DirtWallLayer_Stone_BCR.tif"), compression="tiff_lzw")
    report["Stone"] = {"source": "CliffLayer_StoneDark", "size_m": [2.0, 2.0]}
json.dump(report, open(os.path.join(OUT, "layers.json"), "w"), indent=1)
