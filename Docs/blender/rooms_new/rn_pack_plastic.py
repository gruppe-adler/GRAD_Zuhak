"""Packs the ambientCG Plastic010 2K-JPG set (CC0) into Enfusion's layout for the window tarps:
   BCR.RGB = Color (sRGB), BCR.A = Roughness;  NMO.R = NormalDX x, NMO.G = NormalDX y (DirectX, as delivered), NMO.B = 0 (not metal), NMO.A = 1 (no baked AO)
   blender --factory-startup -b --python-exit-code 1 --python rn_pack_plastic.py
Output: <staging>\props\_tex\RoomProp_Plastic_BCR.tif / _NMO.tif, RoomProp_Plastic{Blue,Grey,Clear}_BCR.tif (film colour + dust) (8 bit RGBA TIFF, same writer as rn_build.py)"""
import bpy, os, struct
import numpy as np
ROOT = os.environ.get('RN_OUT', r"C:\Users\nomisum\Documents\Shashpul_rooms_new")
SRC = os.path.join(ROOT, 'tex', 'Plastic010', 'Plastic010_2K-JPG_%s.jpg')
DST = os.path.join(ROOT, 'props', '_tex')
os.makedirs(DST, exist_ok=True)


def load(kind, cs):
    im = bpy.data.images.load(SRC % kind)
    im.colorspace_settings.name = cs
    w, h = im.size
    a = np.array(im.pixels[:], np.float32).reshape(h, w, 4)
    return a


def save_tiff(path, rgba8):
    h, w = rgba8.shape[:2]
    ch = 4
    tags = [(256, 3, 1, w), (257, 3, 1, h), (258, 3, ch, None), (259, 3, 1, 1), (262, 3, 1, 2), (273, 4, 1, None),
            (277, 3, 1, ch), (278, 4, 1, h), (279, 4, 1, h * w * ch), (338, 3, 1, 2), (284, 3, 1, 1)]
    tags.sort()
    ifd = 8
    n = len(tags)
    bits_at = ifd + 2 + 12 * n + 4
    data_at = bits_at + 8
    o = [b'II', struct.pack('<HI', 42, ifd), struct.pack('<H', n)]
    for t, ty, c, v in tags:
        if t == 258:
            v = bits_at
        if t == 273:
            v = data_at
        o.append(struct.pack('<HHII', t, ty, c, v) if not (ty == 3 and c == 1) else struct.pack('<HHIHH', t, ty, c, v, 0))
    o.append(struct.pack('<I', 0))
    o.append(struct.pack('<4H', 8, 8, 8, 8))
    o.append(np.ascontiguousarray(rgba8).tobytes())
    open(path, 'wb').write(b''.join(o))


col = load('Color', 'sRGB')
rgh = load('Roughness', 'Non-Color')
nrm = load('NormalDX', 'Non-Color')
# sRGB bytes of the colour: read the file's own bytes through Blender's display transform-free path (sRGB image -> linear floats): convert back
lin = np.clip(col[..., :3], 0, 1)
srgb = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(lin, 1 / 2.4) - 0.055)
# weathered outdoor film is duller than the scanned new plastic (mean 0.36 read as wet sheet metal in the 2026-12-22 previews):
# RN_PLASTIC_ROUGH is added to the roughness (default 0.2 -> mean ~0.56); 0 = the scan as delivered
rgh = np.clip(rgh + float(os.environ.get('RN_PLASTIC_ROUGH', '0.2')), 0, 1)
bcr = np.concatenate([srgb, rgh[..., :1]], -1)
nmo = np.stack([nrm[..., 0], nrm[..., 1], np.zeros_like(nrm[..., 0]), np.ones_like(nrm[..., 0])], -1)
# Blender images are bottom-up: flip so the TIFF (top-down) matches the JPG
save_tiff(os.path.join(DST, 'RoomProp_Plastic_BCR.tif'), np.round(bcr[::-1] * 255).astype(np.uint8))
save_tiff(os.path.join(DST, 'RoomProp_Plastic_NMO.tif'), np.round(nmo[::-1] * 255).astype(np.uint8))
print('mean colour', srgb.reshape(-1, 3).mean(0), 'mean roughness', float(rgh[..., 0].mean()), flush=True)

# --- 2026-12-22: one BCR per film, the film colour and dust baked in (the emat Color multiplies the whole map, so dust in a shared
#     map would turn blue on the blue tarp). Dust = ambientCG SurfaceImperfections017 (CC0, scanned sand/dirt overlay): its colour,
#     brought up to the dust of this valley, laid on by its opacity map; dusty spots are matt. Emat Color for these maps: 1 1 1.
DSRC = os.path.join(ROOT, 'tex', 'SurfaceImperfections017', 'SurfaceImperfections017_2K-JPG_%s.jpg')
SRC_D = SRC
SRC = DSRC
dcol = load('Color', 'sRGB')[..., :3]
dop = load('Opacity', 'Non-Color')[..., :1]
SRC = SRC_D
DUST = np.array([0.25, 0.19, 0.125], np.float32)                    # linear: the tan dust of the valley floor
dcol = dcol * (DUST / dcol.reshape(-1, 3).mean(0))                 # keep the scan's variation, at the dust's mean colour
FILMS = {   # name: (linear film colour = the former emat tint, dust amount, roughness of the clean film)
    'Blue': ((0.06, 0.17, 0.50), 0.55, None),
    'Grey': ((0.16, 0.16, 0.15), 0.9, None),
    'Clear': ((0.50, 0.53, 0.51), 0.7, -0.12),                    # clear film stays a little glossier where it is clean
}
for fn, (fc, amt, rofs) in FILMS.items():
    k = np.clip((dop - 0.12) * float(amt) * 1.6, 0.0, 1.0)            # clean film between the dust patches
    film = lin * np.array(fc, np.float32)
    c = film * (1.0 - k) + dcol * k
    r = rgh[..., :1] + (rofs or 0.0)
    r = np.clip(r * (1.0 - k) + 0.88 * k, 0, 1)
    c = np.clip(c, 0, 1)
    sc = np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)
    out = np.concatenate([sc, r], -1)
    save_tiff(os.path.join(DST, 'RoomProp_Plastic%s_BCR.tif' % fn), np.round(out[::-1] * 255).astype(np.uint8))
    print('film', fn, 'mean srgb', sc.reshape(-1, 3).mean(0).round(3), 'dust cover', float(k.mean()), 'rough', float(r.mean()), flush=True)
print('packed to', DST)

# --- opacity for the glass films (MatPBRBasicGlass, alpha blend): clean film lets light through, dust makes it more opaque.
#     All four channels the same (the shader's channel is not checked). The emats scale it with AlphaMul per film.
ka = np.clip((dop - 0.12) * 1.6, 0.0, 1.0)
op = np.clip(0.5 + 0.5 * ka, 0, 1)
save_tiff(os.path.join(DST, 'RoomProp_PlasticFilm_A.tif'), np.round(np.repeat(op, 4, -1)[::-1] * 255).astype(np.uint8))
print('film opacity mean', float(op.mean()), flush=True)
