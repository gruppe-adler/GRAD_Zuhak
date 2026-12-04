"""Poplar 6: opacity maps with their own mip chain, so that leaves do not vanish at a distance.

    python p6_mips.py            (system Python with numpy + Pillow, after p6_textures.py)

Workbench builds mips with a plain average. A leaf sprite is mostly gaps, so in the small mips its alpha averages
out below the cut and the whole card disappears (seen on trees of about 50 px on screen). The vanilla maps scale
the alpha up per mip instead. Here every atlas cell gets, per mip, the smallest gain (>= 1) that keeps the share
of visible texels of the full-size cell. Output: GZ_Poplar_<name>_A.dds (8-bit, all mips) in the stage
folder; import with ContainsMips 1, GenerateMips 0.
"""
import json
import struct
import sys
import numpy as np
from PIL import Image, ImageFilter

WORK = "C:/Users/nomisum/Documents/GZ_Poplar_work"
CUT = 0.5  # alpha test assumed for the engine
IMPOSTOR_CLOSE = 5  # the billboards are made solid: gaps narrower than this (texels) are filled, the outline stays


def solid(image):
    """Opacity with the small gaps between leaves closed (grow, then shrink back)."""
    closed = image.filter(ImageFilter.MaxFilter(IMPOSTOR_CLOSE)).filter(ImageFilter.MinFilter(IMPOSTOR_CLOSE))
    return Image.fromarray(np.maximum(np.asarray(image), np.asarray(closed)))


def cell_grid():
    """(cell width, cell height, columns, rows) of both atlases, as written by p6_bake.py / p6_textures.py."""
    info = json.load(open(WORK + "/atlas/cells.json"))
    far = json.load(open(WORK + "/atlas/impostor.json"))['cells']
    cw, ch = info['cell_w'], info['cell_h']
    fw, fh = far[0]['cell_w'], far[0]['cell_h']
    return {"Crown": (cw, ch, 2048 // cw, info['rows']),
            "Impostor": (fw, fh, 2048 // fw, max(c['row'] for c in far) + 1)}


def chain(alpha, grid):
    """All mips of a square alpha image, each cell's coverage held."""
    cw, ch, cols, rows = grid
    size = alpha.shape[0]
    boxes = [alpha]
    while boxes[-1].shape[0] > 1:
        b = boxes[-1]
        h = b.shape[0] // 2
        boxes.append(b.reshape(h, 2, h, 2).mean((1, 3)))
    cells = [(c * cw, r * ch) for r in range(rows) for c in range(cols)]
    want = [(alpha[y:y + ch, x:x + cw] > CUT).mean() for x, y in cells]
    mips = [alpha]
    for level in range(1, len(boxes)):
        box = boxes[level]
        out = box.copy()
        scale = box.shape[0] / size
        for (x, y), target in zip(cells, want):
            x0 = min(int(round(x * scale)), box.shape[0] - 1)
            y0 = min(int(round(y * scale)), box.shape[0] - 1)
            x1 = max(int(round((x + cw) * scale)), x0 + 1)
            y1 = max(int(round((y + ch) * scale)), y0 + 1)
            part = box[y0:y1, x0:x1]
            if target == 0 or part.max() <= 0:
                continue
            # texels above the cut after a gain g: part > CUT / g. Pick the level that lets `target` of them through.
            ordered = np.sort(part, axis=None)[::-1]
            n = min(max(int(round(target * part.size)), 1), part.size)
            threshold = max(float(ordered[n - 1]), 1e-3)
            gain = min(max(CUT / threshold * 1.02, 1.0), 6.0)
            out[y0:y1, x0:x1] = np.minimum(part * gain, 1.0)
        mips.append(out)
    return boxes, mips


def write_dds(path, mips):
    size = mips[0].shape[0]
    header = struct.pack('<4s7I44x', b'DDS ', 124, 0x1 | 0x2 | 0x4 | 0x8 | 0x1000 | 0x20000, size, size, size, 0,
                         len(mips))
    header += struct.pack('<8I', 32, 0x20000, 0, 8, 0xFF, 0, 0, 0)  # 8-bit luminance
    header += struct.pack('<5I', 0x1000 | 0x8 | 0x400000, 0, 0, 0, 0)
    assert len(header) == 128
    with open(path, 'wb') as f:
        f.write(header)
        for mip in mips:
            v = (np.clip(mip, 0, 1) * 255 + 0.5).astype(np.uint8)
            f.write(v.tobytes())


if __name__ == '__main__':
    for name, grid in cell_grid().items():
        if len(sys.argv) > 1 and name not in sys.argv[1:]:
            continue
        image = Image.open("%s/stage/GZ_Poplar_%s_A.png" % (WORK, name)).convert("L")
        if name == "Impostor":
            image = solid(image)
        a = np.asarray(image, np.float32) / 255.0
        boxes, mips = chain(a, grid)
        write_dds("%s/stage/GZ_Poplar_%s_A.dds" % (WORK, name), mips)
        print(name, "share of visible texels per mip (plain average -> held)")
        for level in range(0, min(len(mips), 11)):
            print("  mip %2d  %.3f -> %.3f" % (level, (boxes[level] > CUT).mean(), (mips[level] > CUT).mean()))
