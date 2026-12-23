"""Packs CC0 tiling PBR sets (ambientCG or Poly Haven downloads) into the project's BCR / NMO TIFFs for the
desert dwelling's big surfaces - better than the flat AI atlas for walls / floor / cliff around the dwelling.

  blender --factory-startup -b --python dwelling_tiling.py -- <folder with the downloaded maps> <out folder>

ambientCG 2K-JPG zips contain  <ID>_2K_<map>.jpg  with maps Color, Normal (DirectX already), Roughness, AmbientOcclusion, Metalness.
Poly Haven sets contain       <id>_<map>.jpg       with maps diff, nor (DirectX), rough, ao.
Delete the size suffix yourself or leave the files as they are; the script finds the maps by keyword.
The normal G channel is NOT flipped here (both sources ship DirectX) - unlike the Tripo atlas in dwelling_clean.py.

BCR.RGB = albedo, BCR.A = roughness; NMO.R = normal X, NMO.G = normal Y, NMO.B = metalness, NMO.A = AO.
Output stems = the folder name: pack each downloaded set into its own folder, run once per folder.
"""
import bpy, os, struct, sys
import numpy as np

KEYS = {                    # keyword in the file name -> map (first hit wins; 'Color' checked before 'Normal' suffixes)
    'albedo': ['color', 'diff', 'basecolor', 'albedo'],
    'normal': ['normal', 'nor'],
    'rough': ['roughness', 'rough', 'disp'],
    'ao': ['ambientocclusion', 'ao', 'occ'],
    'metal': ['metalness', 'metal', 'metallic'],
}


def load(path):
    im = bpy.data.images.load(path)
    im.colorspace_settings.name = 'Non-Color'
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


def find(files, keys):
    for k in keys:
        for f in files:
            if k in f.lower() and f.lower().endswith(('.jpg', '.png', '.jpeg', '.tif')):
                return f
    return None


def main():
    src, out = sys.argv[sys.argv.index('--') + 1:][:2]
    files = sorted(os.listdir(src))
    stem = 'DW_' + os.path.basename(os.path.normpath(src)).replace(' ', '_')
    names = {k: find(files, v) for k, v in KEYS.items()}
    print('maps for', stem, ':', names, flush=True)
    if not (names['albedo'] and names['normal'] and names['rough']):
        print('  missing maps - check the folder')
        return
    b = load(os.path.join(src, names['albedo']))
    n = load(os.path.join(src, names['normal']))
    r = load(os.path.join(src, names['rough']))
    ao = load(os.path.join(src, names['ao']))[..., 0] if names['ao'] else np.full(b.shape[:2], 255, np.uint8)
    me = load(os.path.join(src, names['metal']))[..., 0] if names['metal'] else np.zeros(b.shape[:2], np.uint8)
    if b.shape != n.shape:
        print('  map sizes differ - resample first', b.shape, n.shape)
        return

    bcr = b.copy()
    bcr[..., 3] = r[..., 0]
    nmo = n.copy()
    nmo[..., 2] = me
    nmo[..., 3] = ao
    os.makedirs(out, exist_ok=True)
    tiff(os.path.join(out, stem + '_BCR.tif'), bcr)
    tiff(os.path.join(out, stem + '_NMO.tif'), nmo)
    print('packed', stem, b.shape[1], 'x', b.shape[0])


main()
