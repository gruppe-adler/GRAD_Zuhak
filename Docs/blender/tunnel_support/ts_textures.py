"""Packs Poly Haven (CC0) sets into Enfusion BCR / NMO TIFFs for the tunnel support kit.

  blender --factory-startup -b --python ts_textures.py -- <folder with <id>_diff/_nor/_rough/_ao.jpg> <out folder>

BCR.RGB = albedo, BCR.A = roughness; NMO.R = normal X, NMO.G = normal Y (the DirectX map as downloaded), NMO.B = metalness (0),
NMO.A = ambient occlusion. Uncompressed RGBA TIFF written by hand, so nothing premultiplies the alpha."""
import bpy, os, struct, sys
import numpy as np

SETS = {                       # Poly Haven id -> addon texture stem
    'rough_wood': 'TT_Sup_Timber',
    'brown_mud_dry': 'TT_Sup_Wall',
    'rocks_ground_08': 'TT_Sup_Rubble',
    'rocky_trail': 'TT_Sup_Stone',
}


def load(path):
    im = bpy.data.images.load(path)
    im.colorspace_settings.name = 'Non-Color'      # the stored values, untouched
    w, h = im.size
    px = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(px)
    bpy.data.images.remove(im)
    return np.round(px.reshape(h, w, 4)[::-1] * 255).astype(np.uint8)      # top row first


def tiff(path, rgba):
    h, w = rgba.shape[:2]
    data = rgba.tobytes()
    tags = [(256, 3, 1, w), (257, 3, 1, h), (258, 3, 4, None), (259, 3, 1, 1), (262, 3, 1, 2), (273, 4, 1, None), (277, 3, 1, 4),
            (278, 4, 1, h), (279, 4, 1, len(data)), (284, 3, 1, 1), (338, 3, 1, 2)]
    ifd_at = 8
    bits_at = ifd_at + 2 + 12 * len(tags) + 4
    data_at = bits_at + 8
    out = [b'II', struct.pack('<HI', 42, ifd_at), struct.pack('<H', len(tags))]
    for tag, typ, count, val in tags:
        if tag == 258:
            val = bits_at
        if tag == 273:
            val = data_at
        out.append(struct.pack('<HHII', tag, typ, count, val))
    out += [struct.pack('<I', 0), struct.pack('<4H', 8, 8, 8, 8), data]
    with open(path, 'wb') as f:
        f.write(b''.join(out))


def main():
    src, out = sys.argv[sys.argv.index('--') + 1:][:2]
    os.makedirs(out, exist_ok=True)
    for pid, stem in SETS.items():
        diff, nor, rough, ao = (load(os.path.join(src, '%s_%s.jpg' % (pid, k))) for k in ('diff', 'nor', 'rough', 'ao'))
        bcr = diff.copy()
        bcr[..., 3] = rough[..., 0]
        nmo = nor.copy()
        nmo[..., 2] = 0
        nmo[..., 3] = ao[..., 0]
        tiff(os.path.join(out, stem + '_BCR.tif'), bcr)
        tiff(os.path.join(out, stem + '_NMO.tif'), nmo)
        print('packed', stem, bcr.shape[1], 'px')


main()
