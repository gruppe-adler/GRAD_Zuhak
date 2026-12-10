"""Blend freshly baked cliff textures toward the ORIGINAL ones ("tone in tone").

    out = base + strength * (new - base)         per pixel, per channel (incl. NMO alpha = AO)

  base = the file currently installed in Prefabs/Rocks/Cliffs/<Cliff>/ (must be the original / git HEAD version)
  new  = <staging>/<Cliff>_<MASK|NMO>.tif  (full-strength bake, produced by fix_all_cliff_lines.sh phase1+phase2)

Only <Cliff>_MASK.tif and <Cliff>_NMO.tif are written. MCR (colour bake) is intentionally NOT shipped, emats are untouched.

  python -I Docs/blender/cliffs/blend_cliff_textures.py --staging <dir> --strength 0.3 [--only A,B] [--dry]

Run it with Workbench closed or accept that it imports the changed files; write all files in one go.
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
HERE = os.path.dirname(os.path.abspath(__file__))
CLIFFS_DIR = os.path.abspath(os.path.join(HERE, "..", "..", "..", "Prefabs", "Rocks", "Cliffs"))


def load(p):
    im = Image.open(p)
    mode = "RGBA" if im.mode in ("RGBA", "LA", "P") or "A" in im.getbands() else "RGB"
    return np.asarray(im.convert(mode), dtype=np.float32), mode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--staging", required=True)
    ap.add_argument("--strength", type=float, required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    only = {s.strip() for s in a.only.split(",") if s.strip()}
    done = skipped = 0
    for f in sorted(os.listdir(a.staging)):
        if not f.endswith(".tif"):
            continue
        for kind in ("MASK", "NMO"):
            if f.endswith(f"_{kind}.tif"):
                cliff = f[: -len(f"_{kind}.tif")]
                break
        else:
            continue
        if only and cliff not in only:
            continue
        dst = os.path.join(CLIFFS_DIR, cliff, f)
        if not os.path.exists(dst):
            print("skip (no installed file)", f); skipped += 1; continue
        new, nm = load(os.path.join(a.staging, f))
        base, bm = load(dst)
        if new.shape != base.shape:
            print("skip (shape differs)", f, new.shape, base.shape); skipped += 1; continue
        out = np.clip(base + a.strength * (new - base), 0, 255).round().astype(np.uint8)
        print(f"{f}: mean|new-base|={np.abs(new-base).mean():.2f} -> mean|out-base|={np.abs(out.astype(np.float32)-base).mean():.2f}")
        if not a.dry:
            Image.fromarray(out, bm).save(dst, compression="tiff_lzw")
        done += 1
    print(f"BLEND_DONE written={done} skipped={skipped} strength={a.strength}")


if __name__ == "__main__":
    sys.exit(main())
