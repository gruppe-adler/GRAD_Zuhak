"""Flattens the pixels of a baked <model>_NMO.tif where the bake ray missed or hit a fold (tilt at the clamp of cave_shell_bake.py, 0.85),
with a soft edge, so they shade like the plain mesh instead of as dark specks. Cavity AO there goes back towards 1.
  python clean_nmo.py <NMO.tif> [...]      in place; the untouched bake stays beside it as <NMO>.raw"""
import os, shutil, sys
import numpy as np
from PIL import Image, ImageFilter

Image.MAX_IMAGE_PIXELS = None
for path in sys.argv[1:]:
    if not os.path.exists(path + '.raw'):
        shutil.copy2(path, path + '.raw')
    im = Image.open(path + '.raw')
    im.load()
    assert im.mode == 'RGBA', (path, im.mode)
    a = np.asarray(im).astype(np.float32) / 255
    bad = np.hypot(a[..., 0] * 2 - 1, a[..., 1] * 2 - 1) > 0.835
    grown = Image.fromarray((bad * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(2))
    w = np.clip(np.asarray(grown).astype(np.float32) / 255 * 1.6, 0, 1)
    for c, flat in ((0, 0.5), (1, 0.5)):
        a[..., c] = a[..., c] * (1 - w) + flat * w
    a[..., 3] = a[..., 3] * (1 - w) + np.maximum(a[..., 3], 0.9) * w
    Image.fromarray((a * 255 + 0.5).astype(np.uint8), 'RGBA').save(path, compression='tiff_lzw')
    print('CLEAN', os.path.basename(path), im.size, 'bad %.3f %% -> %.4f %%' % (100 * bad.mean(), 100 * (np.hypot(a[..., 0] * 2 - 1, a[..., 1] * 2 - 1) > 0.835).mean()))
